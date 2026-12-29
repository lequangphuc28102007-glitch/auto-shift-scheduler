"use client";

import { useState, type FormEvent } from "react";
import { saveAvailability } from "../lib/api";
import type { PublicSchedule, SlotState } from "../types";
import s from "./AvailabilityGrid.module.css";

const states = ["free", "preferred", "busy_hard"] as const;
const labels = { free: "Rảnh", preferred: "Ưu tiên", busy_hard: "Bận" };
const weekdays = ["CN", "Th 2", "Th 3", "Th 4", "Th 5", "Th 6", "Th 7"];

function StateIcon({ state }: { state: SlotState }) {
  return (
    <svg
      width="17"
      height="17"
      viewBox="0 0 24 24"
      stroke="currentColor"
      strokeWidth="2"
      fill="none"
      strokeLinecap="round"
      strokeLinejoin="round"
      aria-hidden="true"
    >
      {state === "preferred" ? (
        <path d="m12 2 3 6.5 7 1-5 5 1 7-6-3.4-6 3.4 1-7-5-5 7-1Z" fill="currentColor" />
      ) : (
        <>
          <circle cx="12" cy="12" r="9" />
          <path d={state === "free" ? "m8 12 3 3 5-6" : "M8 12h8"} />
        </>
      )}
    </svg>
  );
}

function weekFrom(start: string) {
  // Use UTC for calendar arithmetic so phone time zones never shift a slot key.
  const date = new Date(start + "T00:00:00Z");
  return Array.from({ length: 7 }, () => {
    const iso = date.toISOString().slice(0, 10);
    const day = {
      iso,
      weekday: weekdays[date.getUTCDay()],
      label: iso.slice(5).split("-").reverse().join("/"),
    };
    date.setUTCDate(date.getUTCDate() + 1);
    return day;
  });
}

export default function AvailabilityGrid({
  token,
  schedule,
}: {
  token: string;
  schedule: PublicSchedule;
}) {
  const { shift_templates: shifts, deadline_at, timezone } = schedule;
  const days = weekFrom(schedule.week_start_date);
  const firstYear = days[0].iso.slice(0, 4);
  const lastYear = days[6].iso.slice(0, 4);
  const [slots, setSlots] = useState<Record<string, SlotState>>(() =>
    Object.fromEntries(days.flatMap(({ iso }) => shifts.map(({ id }) => [`${iso}:${id}`, "free"]))),
  );
  const [editing, setEditing] = useState(false);
  const [code, setCode] = useState("");
  const [saved, setSaved] = useState(false);
  const [pending, setPending] = useState(false);
  const [error, setError] = useState("");
  const deadline = new Date(deadline_at).toLocaleString("vi-VN", {
    timeZone: timezone,
    hour: "2-digit",
    minute: "2-digit",
    day: "2-digit",
    month: "2-digit",
  });

  function cycle(key: string) {
    setSlots((current) => ({
      ...current,
      [key]: states[(states.indexOf(current[key]) + 1) % states.length],
    }));
  }

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (pending) return;
    const fields = new FormData(event.currentTarget);
    const employee_name = String(fields.get("employee_name")).trim();
    const target_hours = Number(fields.get("target_hours"));
    const max_hours = Number(fields.get("max_hours"));
    if (!employee_name) return setError("Hãy nhập họ và tên.");
    if (target_hours > max_hours) return setError("Giờ mong muốn không được vượt quá giờ tối đa.");
    setError("");
    setPending(true);
    try {
      const result = await saveAvailability(token, {
        employee_name,
        target_hours,
        max_hours,
        slots,
        ...(editing && { edit_code: code.trim() }),
      });
      if (!result.data) return setError(result.error);
      if (result.data.edit_code) setCode(result.data.edit_code);
      setSaved(true);
      window.scrollTo(0, 0);
    } catch {
      setError("Không thể xác nhận kết quả. Hãy kiểm tra kết nối và thử lại.");
    } finally {
      setPending(false);
    }
  }

  return (
    <>
      <div className={s.intro}>
        <div>
          <h1>Đăng ký lịch rảnh</h1>
          <p>
            Tuần {days[0].label}
            {firstYear !== lastYear && `/${firstYear}`} – {days[6].label}/{lastYear}
          </p>
        </div>
        <span className={s.deadline} title={timezone}>
          <svg
            width="16"
            height="16"
            viewBox="0 0 24 24"
            fill="none"
            stroke="currentColor"
            strokeWidth="2"
            strokeLinecap="round"
            aria-hidden="true"
          >
            <circle cx="12" cy="12" r="9" />
            <path d="M12 7v5l3 2" />
          </svg>
          Hạn gửi {deadline}
        </span>
      </div>
      {saved && (
        <section className={s.notice} role="status">
          <StateIcon state="free" />
          <h2>{editing ? "Đã cập nhật lịch rảnh" : "Đã gửi lịch rảnh thành công"}</h2>
          <p>Lưu mã này để sửa lịch trước hạn gửi.</p>
          <output>{code}</output>
          <button
            type="button"
            className={s.primary}
            onClick={() => {
              setEditing(true);
              setSaved(false);
            }}
          >
            Chỉnh sửa lịch
          </button>
        </section>
      )}
      <form onSubmit={submit} hidden={saved}>
        <fieldset className={s.layout} disabled={pending}>
          <section className={s.info}>
            <h2>Thông tin của bạn</h2>
            <label>
              Họ và tên
              <input
                name="employee_name"
                autoComplete="name"
                placeholder="Nhập họ và tên"
                required
                maxLength={100}
              />
            </label>
            <div className={s.hours}>
              <label>
                Giờ mong muốn
                <input
                  name="target_hours"
                  type="number"
                  inputMode="decimal"
                  min="0"
                  max="168"
                  step="0.01"
                  placeholder="VD: 20"
                  required
                />
              </label>
              <label>
                Giờ tối đa
                <input
                  name="max_hours"
                  type="number"
                  inputMode="decimal"
                  min="0"
                  max="168"
                  step="0.01"
                  placeholder="VD: 30"
                  required
                />
              </label>
            </div>
            <p>Số giờ làm việc trong tuần.</p>
            <button
              type="button"
              className={s.toggle}
              aria-expanded={editing}
              onClick={() => setEditing(!editing)}
            >
              {editing ? "Đăng ký mới" : "Đã đăng ký? Nhập mã sửa"}
            </button>
            {editing && (
              <label>
                Mã sửa
                <input
                  name="edit_code"
                  value={code}
                  onChange={(e) => setCode(e.target.value)}
                  autoCapitalize="none"
                  autoComplete="off"
                  maxLength={64}
                  required
                />
                <span>Kiểm tra đủ 7 ngày. Lịch mới sẽ thay thế lịch cũ.</span>
              </label>
            )}
          </section>

          <section className={s.grid}>
            <h2>Ca làm việc</h2>
            <p>Chạm từng ô để đổi trạng thái.</p>
            <div className={s.legend} aria-live="polite">
              {states.map((state) => (
                <span className={s[state]} key={state}>
                  <StateIcon state={state} />
                  {labels[state]} <b>{Object.values(slots).filter((v) => v === state).length}</b>
                </span>
              ))}
            </div>
            <div className={s.scroll}>
              <table>
                <thead>
                  <tr>
                    <th scope="col">Ngày</th>
                    {shifts.map((shift) => (
                      <th key={shift.id} scope="col">
                        {shift.name}
                        <small>
                          {shift.start_time.slice(0, 5)}–{shift.end_time.slice(0, 5)}
                        </small>
                      </th>
                    ))}
                  </tr>
                </thead>
                <tbody>
                  {days.map((day) => (
                    <tr key={day.iso}>
                      <th scope="row">
                        {day.weekday}
                        <small>{day.label}</small>
                      </th>
                      {shifts.map((shift) => {
                        const key = `${day.iso}:${shift.id}`;
                        const state = slots[key];
                        return (
                          <td key={key}>
                            <button
                              type="button"
                              className={s[state]}
                              onClick={() => cycle(key)}
                              aria-label={`${day.weekday} ${day.label}, ${shift.name}, ${labels[state]}`}
                            >
                              <StateIcon state={state} />
                              {labels[state]}
                            </button>
                          </td>
                        );
                      })}
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </section>

          <div className={s.actions}>
            {error && <p role="alert">{error}</p>}
            <button type="submit" className={s.primary}>
              {pending ? "Đang gửi…" : editing ? "Cập nhật lịch rảnh" : "Gửi đăng ký"}
              <svg
                width="20"
                height="20"
                viewBox="0 0 24 24"
                fill="none"
                stroke="currentColor"
                strokeWidth="2"
                strokeLinecap="round"
                strokeLinejoin="round"
                aria-hidden="true"
              >
                <path d="M4 12h16m-6-6 6 6-6 6" />
              </svg>
            </button>
          </div>
        </fieldset>
      </form>
    </>
  );
}
