from fastapi import APIRouter, HTTPException
from sqlalchemy import select

from app.api.deps import DB, CurrentUser, OwnedWorkspace
from app.models import Schedule, ShiftTemplate, Workspace
from app.schemas.schedule import ScheduleOut
from app.schemas.workspace import (
    TemplateInput,
    TemplateOut,
    WorkspaceCreate,
    WorkspaceOut,
)

router = APIRouter(prefix="/workspaces", tags=["workspaces"])


@router.get("", response_model=list[WorkspaceOut])
def list_workspaces(db: DB, user: CurrentUser) -> list[Workspace]:
    return list(
        db.scalars(
            select(Workspace)
            .where(Workspace.owner_id == user.id)
            .order_by(Workspace.id)
        )
    )


@router.get("/{id}/schedules", response_model=list[ScheduleOut])
def list_schedules(db: DB, workspace: OwnedWorkspace) -> list[Schedule]:
    return list(
        db.scalars(
            select(Schedule)
            .where(Schedule.workspace_id == workspace.id)
            .order_by(Schedule.week_start_date.desc())
        )
    )


@router.post("", status_code=201, response_model=WorkspaceOut)
def create_workspace(data: WorkspaceCreate, db: DB, user: CurrentUser) -> Workspace:
    workspace = Workspace(owner_id=user.id, **data.model_dump())
    db.add(workspace)
    db.commit()
    return workspace


@router.get("/{id}/shift-templates", response_model=list[TemplateOut])
def list_templates(db: DB, workspace: OwnedWorkspace) -> list[ShiftTemplate]:
    return list(
        db.scalars(
            select(ShiftTemplate)
            .where(ShiftTemplate.workspace_id == workspace.id)
            .order_by(ShiftTemplate.id)
        )
    )


@router.put("/{id}/shift-templates", response_model=list[TemplateOut])
def put_templates(
    data: list[TemplateInput], db: DB, workspace: OwnedWorkspace
) -> list[ShiftTemplate]:
    """Replace the active set. Omitted templates remain inactive for historical assignments."""
    remaining = {row.id: row for row in list_templates(db, workspace)}
    by_name = {row.name: row.id for row in remaining.values()}
    if len({item.name for item in data}) != len(data):
        raise HTTPException(422, "Duplicate template name")
    for item in data:
        template_id = item.id or by_name.get(item.name)
        values = item.model_dump(exclude={"id"})
        if template_id is None:
            db.add(ShiftTemplate(workspace_id=workspace.id, **values))
            continue
        row = remaining.pop(template_id, None)
        if row is None:
            raise HTTPException(404, "Template not found")
        for key, value in values.items():
            setattr(row, key, value)
    for row in remaining.values():
        row.is_active = False
    db.commit()
    return list_templates(db, workspace)
