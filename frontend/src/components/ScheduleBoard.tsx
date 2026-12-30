"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { useEffect, useRef, useState, useTransition } from "react";
import { jobStatus, patchAssignment, publish, scheduleDetail, solve } from "../lib/api";
import { statusLabels, weekDays, weekLabel } from "../lib/week";
import type { Assignment, ScheduleDetail, ShiftTemplate } from "../types";
import { CopyLink } from "./AdminHeader";

function minutes(time: string) {
  const [h, m, s = 0] = time.split(":").map(Number);
  return h * 60 + m + s / 60;
}

function duration(shift: ShiftTemplate) {
  const difference = minutes(shift.end_time) - minutes(shift.start_time);
  return difference > 0 ? difference : difference + 1440;
}

function Lock({ locked }: { locked: boolean }) {
  return (
    <svg
      width="15"
      height="15"
      viewBox="0 0 24 24"
      fill="none"
      stroke="currentColor"
      strokeWidth="2"
      strokeLinecap="round"
      aria-hidden="true"
    >
      <rect x="4" y="10" width="16" height="11" rx="2" />
      <path d={locked ? "M7 10V7a5 5 0 0 1 10 0v3" : "M7 10V7a5 5 0 0 1 10 0"} />
    </svg>
  );
}

const hours = new Intl.NumberFormat("vi-VN", { maximumFractionDigits: 2 });
const failures: Record<string, string> = {
  INFEASIBLE: "Các ca khóa xung đột với ràng buộc. Hãy kiểm tra lại ca khóa.",
  UNKNOWN: "Hết thời gian trước khi tìm được lịch. Hãy thử lại.",
  NO_SHIFTS: "Cần bật ít nhất một mẫu ca trước khi xếp lịch.",
};

export default function ScheduleBoard({
  initial,
  children,
}: {
  initial: ScheduleDetail;
  children: React.ReactNode;
}) {
  const router = useRouter();
  const [draft, setBoard] = useState(initial);
  const board = initial.schedule.status === "published" ? initial : draft;
  const { employees, assignments, schedule, warnings, job, shift_templates } = board;
  const [jobId, setJobId] = useState(schedule.status === "processing" ? job?.job_id : undefined);
  const [selected, setSelected] = useState<Assignment>();
  const [error, setError] = useState("");
  const [pending, start] = useTransition();
  const editDialog = useRef<HTMLDialogElement>(null);
  const confirm = useRef<HTMLDialogElement>(null);
  const readOnly = schedule.status !== "draft" || !!jobId;
  const days = weekDays(schedule.week_start_date);
  const shifts = new Map(shift_templates.map((t) => [t.id, t]));
  const active = shift_templates.filter((t) => t.is_active);

  useEffect(() => {
    if (!jobId) return;
    let stopped = false;
    let timer: ReturnType<typeof setTimeout>;
    async function check(id: number) {
      try {
        const result = await jobStatus(id);
        if (stopped) return;
        if (!result.data) {
          setError(result.error);
          return;
        }
        if (["queued", "running"].includes(result.data.status)) {
          timer = setTimeout(() => check(id), 1000);
          return;
        }
        const fresh = await scheduleDetail(schedule.id);
        if (stopped) return;
        if (!fresh.data) {
          setError(fresh.error);
          return;
        }
        setBoard(fresh.data);
        setJobId(fresh.data.schedule.status === "processing" ? fresh.data.job?.job_id : undefined);
      } catch {
        if (!stopped) setError("Mất kết nối khi kiểm tra lịch.");
      }
    }
    timer = setTimeout(() => check(jobId), 400);
    return () => {
      stopped = true;
      clearTimeout(timer);
    };
  }, [jobId, schedule.id]);

  function run(action: () => Promise<void>) {
    setError("");
    start(async () => {
      try {
        await action();
      } catch {
        setError("Không thể kết nối. Vui lòng tải lại trang.");
      }
    });
  }

  function calculate() {
    run(async () => {
      const result = await solve(schedule.id);
      if (!result.data) return setError(result.error);
      setJobId(result.data.job_id);
    });
  }

  function patch(cell: Assignment, change: { is_locked: boolean } | { availability_id: number }) {
    run(async () => {
      const result = await patchAssignment(cell.id, change);
      if (!result.data) return setError(result.error);
      setBoard({ ...board, assignments: assignments.map((a) => (a.id === cell.id ? result.data : a)) });
    });
  }

  function finish() {
    confirm.current?.close();
    run(async () => {
      const result = await publish(schedule.id);
      if (!result.data) return setError(result.error);
      setBoard({ ...board, schedule: { ...schedule, status: "published" } });
      router.refresh();
    });
  }

  const totalMissing = warnings.reduce((n, item) => n + item.missing, 0);
  const published = schedule.status === "published";
  return (
    <>
      <div className="heading">
        <div>
          <h1>{weekLabel(schedule.week_start_date)}</h1>
          <div className="summary">
            <span className={"badge " + (jobId ? "processing" : schedule.status)}>
              {statusLabels[jobId ? "processing" : schedule.status]}
            </span>
            {employees.length} nhân viên · {assignments.length} lượt phân ca
          </div>
        </div>
        <div className="tools">
          {published && children}
          {schedule.registration_open && !jobId && <CopyLink token={schedule.share_token} />}
          {!published && (
            <button
              className={readOnly ? "primary" : "outline"}
              disabled={pending || !!jobId || !employees.length || !active.length}
              onClick={calculate}
            >
              {jobId ? "Đang xếp lịch…" : schedule.status === "draft" ? "Xếp lại" : "Xếp lịch"}
            </button>
          )}
          {!readOnly && (
            <button className="primary" disabled={pending} onClick={() => confirm.current?.showModal()}>
              Chốt lịch
            </button>
          )}
        </div>
      </div>
      {error && (
        <p role="alert">
          {error}{" "}
          <button className="plain" onClick={() => window.location.reload()}>
            Tải lại
          </button>
        </p>
      )}
      {!jobId && job?.status === "failed" && (
        <p role="alert">{failures[job.solver_status ?? ""] ?? "Xếp lịch thất bại. Hãy thử lại."}</p>
      )}
      {jobId && <p role="status">Đang xử lý. Bảng sẽ tự cập nhật khi hoàn tất.</p>}
      {totalMissing > 0 && (
        <details className="shortage" open>
          <summary>
            Thiếu {totalMissing} lượt nhân sự trong {warnings.length} ca
          </summary>
          <ul>
            {warnings.map((w) => (
              <li key={w.shift_date + ":" + w.shift_template_id}>
                {days.find((d) => d.iso === w.shift_date)?.label} ·{" "}
                {shifts.get(w.shift_template_id)?.name} — thiếu {w.missing} người
              </li>
            ))}
          </ul>
        </details>
      )}
      {!active.length && !published && (
        <p role="alert">
          Chưa bật mẫu ca.{" "}
          <Link href={"/dashboard/settings?workspace=" + schedule.workspace_id}>Cấu hình mẫu ca</Link>
        </p>
      )}
      {!employees.length ? (
        <section className="panel empty">
          <h2>Chưa có nhân viên đăng ký</h2>
          <p>Gửi liên kết cho nhân viên rồi tải lại để xem danh sách.</p>
          <button className="outline" onClick={() => window.location.reload()}>
            Tải lại danh sách
          </button>
        </section>
      ) : (
        <section id="schedule-board" className="panel board">
          <div className="boardTitle">
            <h2>Bảng phân ca</h2>
            {schedule.status === "collecting" && !jobId ? (
              <button className="plain" onClick={() => window.location.reload()}>
                Cập nhật đăng ký
              </button>
            ) : (
              !readOnly && <p>Chọn tên ca để đổi người. Khóa ca để giữ khi xếp lại.</p>
            )}
          </div>
          <div className="tableScroll">
            <table>
              <thead>
                <tr>
                  <th scope="col">Nhân viên</th>
                  {days.map((day) => {
                    const missing = warnings.reduce(
                      (n, w) => (w.shift_date === day.iso ? n + w.missing : n),
                      0,
                    );
                    return (
                      <th key={day.iso} scope="col">
                        {day.name}
                        <small>{day.label}</small>
                        {missing > 0 && <small className="missing">Thiếu {missing}</small>}
                      </th>
                    );
                  })}
                  <th scope="col">
                    Giờ thực tế /<br /> Giờ mục tiêu
                  </th>
                </tr>
              </thead>
              <tbody>
                {employees.map((e, i) => {
                  const cells = assignments.filter((a) => a.availability_id === e.id);
                  const worked =
                    cells.reduce((sum, a) => sum + duration(shifts.get(a.shift_template_id)!), 0) / 60;
                  return (
                    <tr key={e.id} style={{ "--hue": (162 + i * 137) % 360 } as React.CSSProperties}>
                      <th scope="row">
                        <span className="person">
                          <b>{e.employee_name.trim().split(/\s+/).at(-1)?.[0].toUpperCase()}</b>
                          {e.employee_name}
                        </span>
                      </th>
                      {days.map((d) => {
                        const today = cells
                          .filter((a) => a.shift_date === d.iso)
                          .sort((a, b) =>
                            shifts
                              .get(a.shift_template_id)!
                              .start_time.localeCompare(shifts.get(b.shift_template_id)!.start_time),
                          );
                        return (
                          <td key={d.iso}>
                            {today.length ? (
                              today.map((a) => {
                                const t = shifts.get(a.shift_template_id)!;
                                const title = t.name + " " + d.label + " · " + e.employee_name;
                                return (
                                  <div className="slot" key={a.id}>
                                    <button
                                      disabled={readOnly || pending || a.is_locked}
                                      aria-label={"Đổi người ca " + title}
                                      onClick={() => {
                                        setSelected(a);
                                        editDialog.current?.showModal();
                                      }}
                                    >
                                      {t.name}
                                      <small>
                                        {t.start_time.slice(0, 5)}–{t.end_time.slice(0, 5)}
                                      </small>
                                    </button>
                                    {(!readOnly || a.is_locked) && (
                                      <button
                                        title={a.is_locked ? "Mở khóa" : "Khóa ca"}
                                        aria-label={(a.is_locked ? "Mở khóa " : "Khóa ") + title}
                                        aria-pressed={a.is_locked}
                                        disabled={pending || readOnly}
                                        onClick={() => patch(a, { is_locked: !a.is_locked })}
                                      >
                                        <Lock locked={a.is_locked} />
                                      </button>
                                    )}
                                  </div>
                                );
                              })
                            ) : schedule.status === "collecting" ? (
                              <small>
                                {active
                                  .filter((t) => e.slots[d.iso + ":" + t.id] !== "busy_hard")
                                  .map((t) => t.name)
                                  .join(", ") || "Bận"}
                              </small>
                            ) : (
                              "–"
                            )}
                          </td>
                        );
                      })}
                      <td className="totals">
                        <strong>{hours.format(worked)}</strong> / {hours.format(e.target_hours)}
                      </td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
          </div>
          {schedule.status === "collecting" && (
            <p className="footnote">Các ô hiển thị ca nhân viên có thể làm. Xếp lịch sẽ đóng đăng ký.</p>
          )}
        </section>
      )}
      <dialog ref={editDialog} aria-label="Đổi người">
        {selected && (
          <form
            onSubmit={(e) => {
              e.preventDefault();
              const id = Number(new FormData(e.currentTarget).get("employee"));
              editDialog.current?.close();
              patch(selected, { availability_id: id });
            }}
          >
            <h2>Đổi người</h2>
            <p>
              {shifts.get(selected.shift_template_id)?.name} ·{" "}
              {days.find((d) => d.iso === selected.shift_date)?.label} ·{" "}
              {employees.find((e) => e.id === selected.availability_id)?.employee_name}
            </p>
            <label>
              Nhân viên thay thế
              <select key={selected.id} name="employee" required defaultValue="">
                <option value="" disabled>
                  Chọn nhân viên
                </option>
                {employees
                  .filter((e) => e.id !== selected.availability_id)
                  .map((e) => (
                    <option
                      key={e.id}
                      value={e.id}
                      disabled={
                        e.slots[selected.shift_date + ":" + selected.shift_template_id] === "busy_hard"
                      }
                    >
                      {e.employee_name}
                    </option>
                  ))}
              </select>
            </label>
            <div className="tools">
              <button type="button" className="outline" onClick={() => editDialog.current?.close()}>
                Hủy
              </button>
              <button className="primary">Lưu thay đổi</button>
            </div>
          </form>
        )}
      </dialog>
      <dialog ref={confirm} aria-label="Chốt lịch tuần">
        <h2>Chốt lịch tuần?</h2>
        <p>
          {weekLabel(schedule.week_start_date)} · {assignments.length} lượt phân ca. Sau khi chốt, bạn
          không thể sửa hoặc xếp lại lịch.
        </p>
        {totalMissing > 0 && <p role="alert">Vẫn thiếu {totalMissing} lượt nhân sự.</p>}
        <div className="tools">
          <button className="outline" onClick={() => confirm.current?.close()}>
            Xem lại
          </button>
          <button className="primary" onClick={finish}>
            Xác nhận chốt
          </button>
        </div>
      </dialog>
    </>
  );
}
