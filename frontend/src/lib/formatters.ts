import type { ScheduleDetail } from "../types";
import { weekDays, weekLabel } from "./week";

export function formatScheduleText(board: ScheduleDetail) {
  const { workspace, schedule, employees, assignments, shift_templates, warnings } = board;
  const start = schedule.week_start_date;
  const names = new Map(employees.map((e) => [e.id, e.employee_name.replace(/\s+/g, " ")]));
  const shifts = [...shift_templates].sort((a, b) => a.start_time.localeCompare(b.start_time));
  const lines = [`Lịch làm việc · ${workspace.name}`, weekLabel(start)];

  for (const day of weekDays(start)) {
    lines.push("", `${day.name} ${day.label}`);
    const slots = [];
    for (const shift of shifts) {
      const matches = (row: { shift_date: string; shift_template_id: number }) =>
        row.shift_date === day.iso && row.shift_template_id === shift.id;
      const staff = assignments.filter(matches).map((a) => names.get(a.availability_id));
      const missing = warnings.find(matches)?.missing;
      if (!staff.length && !missing) continue;
      const time = `${shift.start_time.slice(0, 5)}–${shift.end_time.slice(0, 5)}`;
      const people = staff.join(", ") || "Chưa có người";
      slots.push(`• ${shift.name} ${time}: ${people}${missing ? ` (thiếu ${missing} người)` : ""}`);
    }
    lines.push(...(slots.length ? slots : ["Không có ca"]));
  }
  return lines.join("\n");
}
