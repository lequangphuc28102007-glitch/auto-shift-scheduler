from dataclasses import dataclass
from datetime import date, datetime, time, timedelta
from decimal import Decimal
from itertools import combinations

from ortools.sat.python import cp_model


@dataclass(frozen=True)
class Shift:
    shift_date: date
    shift_template_id: int
    start_time: time
    end_time: time
    required_staff: int

    @property
    def key(self) -> str:
        return f"{self.shift_date}:{self.shift_template_id}"


@dataclass(frozen=True)
class Employee:
    availability_id: int
    target_hours: Decimal | float
    max_hours: Decimal | float
    slots: dict[str, str]


@dataclass(frozen=True)
class Assignment:
    availability_id: int
    shift_key: str
    is_locked: bool = False


@dataclass
class Result:
    status: str
    assignments: list[Assignment] | None
    warnings: list[dict]


def solve(
    employees: list[Employee],
    shifts: list[Shift],
    existing: tuple[Assignment, ...] = (),
) -> Result:
    """Solve one workspace/week in store-local time. None means no solution to save."""
    model = cp_model.CpModel()
    spans = {}
    duration = {}
    for shift in shifts:
        start = datetime.combine(shift.shift_date, shift.start_time)
        end = datetime.combine(shift.shift_date, shift.end_time)
        if end < start:
            end += timedelta(days=1)
        if end == start or shift.required_staff < 0 or shift.key in spans:
            raise ValueError("Invalid or duplicate shift")
        spans[shift.key] = (start, end)
        duration[shift.key] = int((end - start).total_seconds())

    overlaps = [
        (a, b)
        for a, b in combinations(spans, 2)
        if spans[a][0] < spans[b][1] and spans[b][0] < spans[a][1]
    ]
    ids = {e.availability_id for e in employees}
    if len(ids) != len(employees):
        raise ValueError("Duplicate availability")
    assigned = {
        (i, k): model.new_bool_var(f"{i}/{k}") for i in sorted(ids) for k in spans
    }
    locked = {(a.availability_id, a.shift_key) for a in existing if a.is_locked}
    if not locked <= assigned.keys():
        raise ValueError("Unknown locked assignment")
    for pair in locked:
        model.add(assigned[pair] == 1)

    costs = []
    # One missing person outweighs the entire range of secondary costs.
    shortage_weight = 1
    for employee in employees:
        i = employee.availability_id
        if not 0 <= employee.target_hours <= employee.max_hours:
            raise ValueError("Invalid weekly hours")
        target = int(Decimal(str(employee.target_hours)) * 3600)
        limit = int(Decimal(str(employee.max_hours)) * 3600)
        worked = sum(duration[k] * assigned[i, k] for k in spans)
        model.add(worked <= limit)
        deviation = model.new_int_var(0, limit, f"deviation/{i}")
        model.add_abs_equality(deviation, worked - target)
        costs.append(deviation)
        shortage_weight += limit
        for a, b in overlaps:
            model.add_at_most_one(assigned[i, a], assigned[i, b])

        early_classes = {
            start.date()
            for k, (start, _) in spans.items()
            if start.time() == time(7) and employee.slots.get(k) == "busy_hard"
        }
        for k, (_, end) in spans.items():
            state = employee.slots.get(k, "free")
            if state == "busy_hard":
                model.add(assigned[i, k] == 0)
            elif state == "preferred":
                costs.append(-1800 * assigned[i, k])
                shortage_weight += 1800
            elif state != "free":
                raise ValueError("Unknown availability state")
            if (
                end.time() >= time(23)
                and end.date() + timedelta(days=1) in early_classes
            ):
                costs.append(3600 * assigned[i, k])
                shortage_weight += 3600

    shortages = {}
    for shift in shifts:
        k = shift.key
        needed = shift.required_staff
        count = sum(assigned[i, k] for i in ids)
        locked_count = sum((i, k) in locked for i in ids)
        model.add(count <= max(needed, locked_count))
        missing = model.new_int_var(0, needed, f"missing/{k}")
        model.add_max_equality(missing, [0, needed - count])
        shortages[k] = missing

    model.minimize(shortage_weight * sum(shortages.values()) + sum(costs))
    solver = cp_model.CpSolver()
    solver.parameters.max_time_in_seconds = 10.0
    status = solver.solve(model)
    name = solver.status_name(status)
    if status not in (cp_model.OPTIMAL, cp_model.FEASIBLE):
        return Result(name, None, [])

    assignments = [
        Assignment(i, k, (i, k) in locked)
        for (i, k), x in assigned.items()
        if solver.value(x)
    ]
    warnings = [
        {
            "shift_date": s.shift_date.isoformat(),
            "shift_template_id": s.shift_template_id,
            "missing": missing,
        }
        for s in shifts
        if (missing := solver.value(shortages[s.key]))
    ]
    return Result(name, assignments, warnings)
