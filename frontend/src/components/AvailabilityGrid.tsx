"use client";

import { useRef, useState, type FormEvent, type ReactNode } from "react";
import s from "../app/s/[token]/availability.module.css";
import { saveAvailability } from "../lib/api";
import { weekDays } from "../lib/week";
import type { PublicSchedule, SlotState } from "../types";

const states = ["free", "preferred", "busy_hard"] as const;
const labels = { free: "Rảnh", preferred: "Ưu tiên", busy_hard: "Bận" };
const next: Record<SlotState, SlotState> = {
  free: "preferred",
  preferred: "busy_hard",
  busy_hard: "free",
};

function StateIcon({ state }: { state: SlotState }) {
  return (
    <svg width="18" height="18" viewBox="0 0 24 24" stroke="currentColor" strokeWidth="2.2"
      fill="none" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
      {state === "preferred" ? (
        <path d="m12 2 3 6.5 7 1-5 5 1 7-6-3.4-6 3.4 1-7-5-5 7-1Z" fill="currentColor" />
      ) : state === "free" ? (
        <path d="m4 12 5 5L20 6" strokeWidth="2.8" />
      ) : (
        <>
          <circle cx="12" cy="12" r="9" />
          <path d="m6 6 12 12" />
        </>
      )}
    </svg>
  );
}

function readHours(value: string) {
  const normalized = value.trim().replace(",", ".");
  if (!/^\d+(\.\d{1,2})?$/.test(normalized)) return null;
  const hours = Number(normalized);
  return hours <= 168 ? hours : null;
}

export default function AvailabilityGrid({
  token, schedule, children,
}: {
  token: string;
  schedule: PublicSchedule;
  children: ReactNode;
}) {
  const shifts = schedule.shift_templates.map(({ id, name, start_time, end_time }) => ({
    id,
    name,
    times: start_time.slice(0, 5) + "–" + end_time.slice(0, 5),
  }));
  const days = weekDays(schedule.week_start_date);
  const [slots, setSlots] = useState<Record<string, SlotState>>(() =>
    Object.fromEntries(days.flatMap(({ iso }) => shifts.map(({ id }) => [`${iso}:${id}`, "free"]))),
  );
  const [editing, setEditing] = useState(false);
  const [code, setCode] = useState("");
  const [savedName, setSavedName] = useState("");
  const [pending, setPending] = useState(false);
  const [error, setError] = useState("");
  const [invalid, setInvalid] = useState("");
  const scroll = useRef<HTMLDivElement>(null);

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (pending) return;
    const form = event.currentTarget;
    const fields = new FormData(form);
    const employee_name = String(fields.get("employee_name")).trim();
    const target_hours = readHours(String(fields.get("target_hours")));
    const max_hours = readHours(String(fields.get("max_hours")));

    function reject(field: string, message: string) {
      setInvalid(field);
      setError(message);
      form.querySelector<HTMLInputElement>(`[name="${field}"]`)?.focus();
    }

    if (!employee_name) return reject("employee_name", "Hãy nhập họ và tên.");
    if (target_hours === null) {
      return reject("target_hours", "Nhập giờ mục tiêu từ 0 đến 168, tối đa 2 chữ số thập phân.");
    }
    if (max_hours === null) {
      return reject("max_hours", "Nhập giờ tối đa từ 0 đến 168, tối đa 2 chữ số thập phân.");
    }
    if (target_hours > max_hours) {
      return reject("max_hours", "Giờ tối đa phải bằng hoặc lớn hơn giờ mục tiêu.");
    }
    if (editing && !code.trim()) return reject("edit_code", "Hãy nhập mã sửa đã nhận khi đăng ký.");

    setError("");
    setInvalid("");
    setPending(true);
    try {
      const result = await saveAvailability(token, {
        employee_name, target_hours, max_hours, slots,
        ...(editing && { edit_code: code.trim() }),
      });
      if (!result.data) return setError(result.error);
      setCode(result.data.edit_code ?? code.trim());
      setSavedName(employee_name);
      scroll.current?.scrollTo(0, 0);
    } catch {
      setError("Chưa xác nhận được lịch. Hãy kiểm tra kết nối và thử lại.");
    } finally {
      setPending(false);
    }
  }

  function changeMode(edit: boolean) {
    setEditing(edit);
    setSavedName("");
    setError("");
    setInvalid("");
  }

  return (
    <form className={s.form} noValidate onSubmit={submit} onInput={() => {
      setError("");
      setInvalid("");
    }}>
      <div className={s.scroll} ref={scroll}>
        <div className={s.content}>
          {children}
          {savedName && (
            <section className={s.notice} role="status">
              <StateIcon state="free" />
              <h2>{editing ? "Đã cập nhật lịch rảnh" : "Đã lưu lịch rảnh"}</h2>
              <p>{savedName}, hãy giữ mã này để sửa lịch trước hạn gửi.</p>
              <output aria-label="Mã sửa">{code}</output>
              <button type="button" className={s.primary} onClick={() => changeMode(true)}>
                Chỉnh sửa lịch
              </button>
            </section>
          )}

          <fieldset className={s.layout} disabled={pending} hidden={!!savedName}>
            <section className={s.info}>
              <h2>Thông tin của bạn</h2>
              <label>
                Họ và tên
                <input name="employee_name" autoComplete="name" placeholder="Nhập họ và tên"
                  aria-invalid={invalid === "employee_name"} required maxLength={100} />
              </label>
              <div className={s.hours}>
                <label>
                  Giờ mục tiêu
                  <input name="target_hours" inputMode="decimal" placeholder="Ví dụ 20"
                    aria-invalid={invalid === "target_hours"} required />
                </label>
                <label>
                  Giờ tối đa
                  <input name="max_hours" inputMode="decimal" placeholder="Ví dụ 30"
                    aria-invalid={invalid === "max_hours"} required />
                </label>
              </div>
              <button type="button" className={s.toggle} aria-expanded={editing}
                onClick={() => changeMode(!editing)}>
                {editing ? "Quay lại đăng ký mới" : "Đã đăng ký? Nhập mã sửa"}
                <svg width="16" height="16" viewBox="0 0 20 20" fill="none" stroke="currentColor"
                  strokeWidth="2" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
                  <path d={editing ? "m5 12 5-5 5 5" : "m5 8 5 5 5-5"} />
                </svg>
              </button>
              {editing && (
                <label>
                  Mã sửa
                  <input name="edit_code" value={code} onChange={(e) => setCode(e.target.value)}
                    autoCapitalize="none" autoComplete="off" spellCheck={false}
                    aria-invalid={invalid === "edit_code"} maxLength={64} required />
                  <small>Nhập đúng tên đã đăng ký. Lịch mới sẽ thay thế cả 7 ngày.</small>
                </label>
              )}
            </section>

            <section className={s.grid}>
              <h2>Ca trong tuần</h2>
              <p>Chạm vào ô để đổi trạng thái.</p>
              <table className={shifts.length > 3 ? s.many : undefined} aria-label="Lịch rảnh trong tuần">
                <thead>
                  <tr>
                    <th scope="col">Ngày</th>
                    {shifts.map((shift) => (
                      <th key={shift.id} scope="col">
                        {shift.name}
                        <small>{shift.times}</small>
                      </th>
                    ))}
                  </tr>
                </thead>
                <tbody>
                  {days.map((day) => (
                    <tr key={day.iso}>
                      <th scope="row">
                        {day.name}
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
                              onClick={() => setSlots((prev) => ({ ...prev, [key]: next[prev[key]] }))}
                              aria-label={`${day.name} ${day.label}, ${shift.name} ${shift.times}, ${labels[state]}`}
                            >
                              {shifts.length > 3 && <span>{shift.name}<small>{shift.times}</small></span>}
                              <span><StateIcon state={state} />{labels[state]}</span>
                            </button>
                          </td>
                        );
                      })}
                    </tr>
                  ))}
                </tbody>
              </table>
            </section>
          </fieldset>
        </div>
      </div>

      {!savedName && (
        <footer className={s.footer}>
          <div className={s.actions}>
            {error && <p role="alert">{error}</p>}
            <div className={s.legend} aria-live="polite" aria-atomic="true">
              {states.map((state) => (
                <span className={s[state]} key={state}>
                  <StateIcon state={state} />
                  {state === "busy_hard" ? "Bận – Lịch học" : labels[state]}
                  <b>{Object.values(slots).filter((v) => v === state).length}</b>
                </span>
              ))}
            </div>
            <button type="submit" disabled={pending} className={s.primary}>
              {pending ? "Đang lưu…" : editing ? "Lưu thay đổi" : "Lưu lịch rảnh"}
            </button>
          </div>
        </footer>
      )}
    </form>
  );
}
