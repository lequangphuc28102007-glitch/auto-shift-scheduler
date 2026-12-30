"use client";

import { useRouter } from "next/navigation";
import { useState, useTransition } from "react";
import { decideSwap } from "../../../../lib/api";
import type { ScheduleDetail } from "../../../../types";

export default function SwapRequests({ board }: { board: ScheduleDetail }) {
  const router = useRouter();
  const [pending, start] = useTransition();
  const [error, setError] = useState("");

  function describe(assignmentId: number, employeeId: number) {
    const cell = board.assignments.find((a) => a.id === assignmentId)!;
    const shift = board.shift_templates.find((s) => s.id === cell.shift_template_id)!;
    const employee = board.employees.find((e) => e.id === employeeId)!;
    const day = cell.shift_date.slice(5).split("-").reverse().join("/");
    return `${employee.employee_name} · ${day} · ${shift.name} ${shift.start_time.slice(0, 5)}–${shift.end_time.slice(0, 5)}`;
  }

  function decide(id: number, status: "approved" | "rejected") {
    setError("");
    start(async () => {
      const result = await decideSwap(board.schedule.id, id, status);
      if (!result.data) setError(result.error);
      router.refresh();
    });
  }

  return (
    <section className="panel weeks" style={{ marginBlock: 20 }}>
      <h2 className="boardTitle">Đổi ca chờ duyệt ({board.pending_swaps.length})</h2>
      {error && <p role="alert">{error}</p>}
      {board.pending_swaps.map((swap) => (
        <article key={swap.id}>
          <div className="weekText">
            <strong>{describe(swap.assignment_id, swap.requester_id)}</strong>
            <p>Đổi với {describe(swap.target_assignment_id, swap.target_id)}</p>
          </div>
          <div className="tools">
            <button className="outline" disabled={pending} onClick={() => decide(swap.id, "rejected")}>
              Từ chối
            </button>
            <button className="primary" disabled={pending} onClick={() => decide(swap.id, "approved")}>
              Duyệt đổi ca
            </button>
          </div>
        </article>
      ))}
    </section>
  );
}
