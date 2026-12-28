from dataclasses import replace
from datetime import date, time, timedelta

from ortools.sat.python import cp_model

from app.services.solver import Assignment, Employee, Shift, solve

DAY = date(2026, 1, 5)
AM = Shift(DAY, 1, time(7), time(12), 1)
PM = Shift(DAY, 2, time(12), time(17), 1)
LATE = Shift(DAY, 3, time(18), time(23), 1)
AN = Employee(1, 5, 10, {})
BINH = Employee(2, 5, 10, {})
LOCK = Assignment(1, AM.key, True)


def test_busy_hard():
    result = solve([replace(AN, slots={AM.key: "busy_hard"})], [AM])
    assert result.assignments == []


def test_overlap_but_touching_allowed():
    assert len(solve([AN], [AM, replace(PM, start_time=time(11, 30))]).assignments) == 1
    assert len(solve([AN], [AM, PM]).assignments) == 2


def test_locked_over_preferred():
    other = replace(BINH, slots={AM.key: "preferred"})
    assert solve([AN, other], [AM], (LOCK,)).assignments == [LOCK]


def test_max_hours():
    assert len(solve([replace(AN, max_hours=9.99)], [AM, PM]).assignments) == 1


def test_conflicting_lock():
    result = solve([replace(AN, slots={AM.key: "busy_hard"})], [AM], (LOCK,))
    assert result.status == "INFEASIBLE"
    assert result.assignments is None


def test_shortage():
    result = solve([replace(AN, target_hours=0)], [replace(AM, required_staff=3)])
    assert result.status == "OPTIMAL"
    assert result.assignments == [Assignment(1, AM.key)]
    assert result.warnings == [
        {"shift_date": DAY.isoformat(), "shift_template_id": 1, "missing": 2}
    ]
    assert solve([], [AM]).warnings[0]["missing"] == 1


def test_target_hours():
    result = solve([AN, BINH], [AM, PM])
    assert {a.availability_id for a in result.assignments} == {1, 2}


def test_preferred():
    employee = replace(BINH, slots={AM.key: "preferred"})
    assert solve([AN, employee], [AM]).assignments == [Assignment(2, AM.key)]


def test_late_before_class():
    tomorrow = replace(AM, shift_date=DAY + timedelta(days=1))
    student = replace(AN, slots={tomorrow.key: "busy_hard"})
    # Both options deviate by five hours, isolating the early-class penalty.
    result = solve([student, replace(BINH, target_hours=10)], [LATE, tomorrow])
    assert Assignment(2, LATE.key) in result.assignments
    assert Assignment(1, LATE.key) in solve([student], [LATE, tomorrow]).assignments


def test_unknown(monkeypatch):
    def timeout(self, model):
        assert self.parameters.max_time_in_seconds == 10.0
        return cp_model.UNKNOWN

    monkeypatch.setattr(cp_model.CpSolver, "solve", timeout)
    result = solve([AN], [AM])
    assert result.status == "UNKNOWN"
    assert result.assignments is None
