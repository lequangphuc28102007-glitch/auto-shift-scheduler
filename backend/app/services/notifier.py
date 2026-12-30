import json
import logging
import os
from datetime import UTC, datetime
from http.client import HTTPException, HTTPSConnection
from zoneinfo import ZoneInfo

from pydantic import TypeAdapter, ValidationError
from redis import RedisError
from rq import Queue
from rq.exceptions import DuplicateJobError
from rq.serializers import JSONSerializer
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.database import get_engine
from app.models import Assignment, Availability, Schedule, ShiftTemplate, Workspace
from app.services import queue

logger = logging.getLogger(__name__)
chat_ids = TypeAdapter(dict[int, int])


def chat_for(workspace_id: int) -> int | None:
    raw = os.getenv("TELEGRAM_CHAT_IDS")
    if not raw:
        return None
    try:
        return chat_ids.validate_json(raw).get(workspace_id)
    except ValidationError:
        logger.warning("Invalid TELEGRAM_CHAT_IDS")
        return None


def enqueue(schedule_id: int, workspace_id: int, status: str) -> None:
    if not chat_for(workspace_id):
        return
    try:
        jobs = Queue(
            queue.QUEUE_NAME, connection=queue.redis_client(), serializer=JSONSerializer
        )
        jobs.enqueue(
            notify,
            schedule_id,
            workspace_id,
            status,
            job_id=f"telegram-{workspace_id}-{schedule_id}-{status}",
            unique=True,
        )
    except DuplicateJobError:
        return
    except RedisError:
        # The schedule was already committed. Do not report a failed save.
        logger.warning(
            "Could not enqueue Telegram notification for schedule %s", schedule_id
        )


def summary(db: Session, schedule: Schedule) -> str:
    rows = db.execute(
        select(
            Assignment.shift_date,
            ShiftTemplate.id,
            ShiftTemplate.name,
            ShiftTemplate.start_time,
            ShiftTemplate.end_time,
            Availability.employee_name,
        )
        .select_from(Assignment)
        .join(ShiftTemplate)
        .join(Availability)
        .where(
            Assignment.workspace_id == schedule.workspace_id,
            Assignment.schedule_id == schedule.id,
        )
        .order_by(
            Assignment.shift_date,
            ShiftTemplate.start_time,
            ShiftTemplate.id,
            Availability.id,
        )
    )
    shifts = {}
    for day, shift_id, name, start, end, employee in rows:
        label = f"{day:%d/%m} · {name} {start:%H:%M}–{end:%H:%M}"
        shifts.setdefault((shift_id, label), []).append(" ".join(employee.split()))
    return (
        "\n".join(
            f"{label}: {', '.join(names)}" for (_, label), names in shifts.items()
        )
        or "Chưa có ca được phân công."
    )


def notify(schedule_id: int, workspace_id: int, status: str) -> None:
    chat_id = chat_for(workspace_id)
    token = os.getenv("TELEGRAM_BOT_TOKEN")
    if not chat_id or not token:
        return
    with Session(get_engine()) as db:
        pair = db.execute(
            select(Schedule, Workspace)
            .join(Workspace)
            .where(
                Schedule.id == schedule_id,
                Schedule.workspace_id == workspace_id,
                Schedule.status == status,
            )
        ).one_or_none()
        if not pair:
            return
        schedule, store = pair
        title = f"{store.name} · Tuần {schedule.week_start_date:%d/%m/%Y}"
        if status == "collecting":
            base = os.getenv("PUBLIC_WEB_URL", "").rstrip("/")
            if not base or schedule.deadline_at <= datetime.now(UTC):
                return
            deadline = schedule.deadline_at.astimezone(ZoneInfo(store.timezone))
            text = f"{title}\nĐăng ký trước {deadline:%H:%M %d/%m}:\n{base}/s/{schedule.share_token}"
        elif status == "published":
            text = f"{title}\nLịch đã chốt\n{summary(db, schedule)}"
        else:
            return

    while len(text) > 4096:
        cut = text.rfind("\n", 0, 4097)
        if cut <= 0:
            cut = 4096
        send_message(token, chat_id, text[:cut])
        text = text[cut:].lstrip("\n")
    if text:
        send_message(token, chat_id, text)


def send_message(token: str, chat_id: int, text: str) -> None:
    body = json.dumps(
        {
            "chat_id": chat_id,
            "text": text,
            "link_preview_options": {"is_disabled": True},
        }
    )
    connection = HTTPSConnection("api.telegram.org", timeout=8)
    try:
        connection.request(
            "POST",
            f"/bot{token}/sendMessage",
            body,
            {"Content-Type": "application/json"},
        )
        response = connection.getresponse()
        if response.status != 200 or not json.load(response).get("ok"):
            raise RuntimeError("Telegram rejected notification")
    except (OSError, HTTPException, ValueError):
        # Request URLs contain the bot token and must never appear in RQ tracebacks.
        raise RuntimeError("Telegram delivery failed") from None
    finally:
        connection.close()
