"""Lexicographic CP-SAT repair.

Stages, in order, each pinned with an equality before the next solve:
1. maximize placed unlocked sessions
2. minimize published assignment changes
3. minimize total absolute time displacement
4. minimize room changes
5. stability key, only after 1–4 are fixed
"""

from __future__ import annotations

import time

from ortools.sat.python import cp_model

from app.models import Assignment, Scenario, Session, SolverResult, StageReport
from app.validator import is_locked, overlaps, speaker_map

STAGES = (
    ("maximize_placed", "placed", True),
    ("minimize_changes", "changes", False),
    ("minimize_time_displacement", "displacement", False),
    ("minimize_room_changes", "room_changes", False),
    ("stability_key", "stability", False),
)


def _status_name(status: int) -> str:
    if status == cp_model.OPTIMAL:
        return "optimal"
    if status == cp_model.FEASIBLE:
        return "feasible"
    if status == cp_model.INFEASIBLE:
        return "infeasible"
    return "unknown"


def _allowed_starts(scenario: Scenario, session: Session) -> list[int]:
    speakers = speaker_map(scenario)
    latest = scenario.day_end_slot - session.duration_slots
    allowed: list[int] = []
    for start in range(scenario.cutoff_slot, latest + 1):
        end = start + session.duration_slots
        if all(
            any(window.start_slot <= start and end <= window.end_slot for window in speakers[speaker_id].availability)
            for speaker_id in session.speaker_ids
            if speaker_id in speakers
        ):
            allowed.append(start)
    return allowed


def _eligible_room_indexes(scenario: Scenario, session: Session) -> list[int]:
    indexes: list[int] = []
    for index, room in enumerate(scenario.rooms):
        if session.attendees <= room.capacity and all(feature in room.features for feature in session.required_features):
            indexes.append(index)
    return indexes


class _View:
    def __init__(self, session: Session, presence, start, room, changed, displacement, room_change, stability):
        self.session = session
        self.presence = presence
        self.start = start
        self.room = room
        self.changed = changed
        self.displacement = displacement
        self.room_change = room_change
        self.stability = stability


def _build(scenario: Scenario, pins: dict[str, int]):
    model = cp_model.CpModel()
    locked = [session for session in scenario.sessions if is_locked(session, scenario)]
    movable = [session for session in scenario.sessions if not is_locked(session, scenario)]
    room_intervals: dict[int, list] = {index: [] for index in range(len(scenario.rooms))}
    speaker_intervals: dict[str, list] = {}

    for session in locked:
        assert session.original_room_id is not None and session.original_start_slot is not None
        start = session.original_start_slot
        end = start + session.duration_slots
        start_var = model.NewIntVar(start, start, f"lock_start_{session.id}")
        end_var = model.NewIntVar(end, end, f"lock_end_{session.id}")
        interval = model.NewIntervalVar(start_var, session.duration_slots, end_var, f"lock_{session.id}")
        room_index = next(index for index, room in enumerate(scenario.rooms) if room.id == session.original_room_id)
        room_intervals[room_index].append(interval)
        for speaker_id in session.speaker_ids:
            speaker_intervals.setdefault(speaker_id, []).append(interval)

    views: list[_View] = []
    constant_changes = 0
    for session in movable:
        allowed = _allowed_starts(scenario, session)
        eligible = _eligible_room_indexes(scenario, session)
        has_original = session.original_room_id is not None and session.original_start_slot is not None
        if not allowed or not eligible:
            if has_original:
                constant_changes += 1
            continue

        presence = model.NewBoolVar(f"present_{session.id}")
        start_var = model.NewIntVar(min(allowed), max(allowed), f"start_{session.id}")
        model.AddAllowedAssignments([start_var], [(start,) for start in allowed])
        room_var = model.NewIntVar(0, len(scenario.rooms) - 1, f"room_{session.id}")
        model.AddAllowedAssignments([room_var], [(index,) for index in eligible])
        end_var = model.NewIntVar(0, scenario.day_end_slot, f"end_{session.id}")
        model.Add(end_var == start_var + session.duration_slots)

        in_room = []
        for index in eligible:
            here = model.NewBoolVar(f"in_{session.id}_{index}")
            model.Add(room_var == index).OnlyEnforceIf(here)
            model.Add(room_var != index).OnlyEnforceIf(here.Not())
            active = model.NewBoolVar(f"active_{session.id}_{index}")
            model.AddBoolAnd([presence, here]).OnlyEnforceIf(active)
            model.AddBoolOr([presence.Not(), here.Not()]).OnlyEnforceIf(active.Not())
            interval = model.NewOptionalIntervalVar(
                start_var, session.duration_slots, end_var, active, f"iv_{session.id}_{index}"
            )
            room_intervals[index].append(interval)
            in_room.append(here)
            if scenario.closure is not None and scenario.rooms[index].id == scenario.closure.room_id:
                for start in allowed:
                    slot_end = start + session.duration_slots
                    if overlaps(start, slot_end, scenario.closure.start_slot, scenario.closure.end_slot):
                        model.Add(start_var != start).OnlyEnforceIf(active)
        model.Add(sum(in_room) == 1)

        for speaker_id in session.speaker_ids:
            interval = model.NewOptionalIntervalVar(
                start_var,
                session.duration_slots,
                end_var,
                presence,
                f"spk_{session.id}_{speaker_id}",
            )
            speaker_intervals.setdefault(speaker_id, []).append(interval)

        if has_original:
            original_index = next(
                index for index, room in enumerate(scenario.rooms) if room.id == session.original_room_id
            )
            same_room = model.NewBoolVar(f"same_room_{session.id}")
            model.Add(room_var == original_index).OnlyEnforceIf(same_room)
            model.Add(room_var != original_index).OnlyEnforceIf(same_room.Not())
            same_start = model.NewBoolVar(f"same_start_{session.id}")
            model.Add(start_var == session.original_start_slot).OnlyEnforceIf(same_start)
            model.Add(start_var != session.original_start_slot).OnlyEnforceIf(same_start.Not())
            unchanged = model.NewBoolVar(f"unchanged_{session.id}")
            model.AddBoolAnd([presence, same_room, same_start]).OnlyEnforceIf(unchanged)
            model.AddBoolOr([presence.Not(), same_room.Not(), same_start.Not()]).OnlyEnforceIf(unchanged.Not())
            changed = model.NewBoolVar(f"changed_{session.id}")
            model.Add(changed + unchanged == 1)
            raw_displacement = model.NewIntVar(0, scenario.day_end_slot, f"raw_disp_{session.id}")
            model.AddAbsEquality(raw_displacement, start_var - session.original_start_slot)
            displacement = model.NewIntVar(0, scenario.day_end_slot, f"disp_{session.id}")
            model.Add(displacement == raw_displacement).OnlyEnforceIf(presence)
            model.Add(displacement == 0).OnlyEnforceIf(presence.Not())
            room_change = model.NewBoolVar(f"room_change_{session.id}")
            model.AddBoolAnd([presence, same_room.Not()]).OnlyEnforceIf(room_change)
            model.AddBoolOr([presence.Not(), same_room]).OnlyEnforceIf(room_change.Not())
        else:
            changed = presence
            displacement = model.NewIntVar(0, 0, f"disp_{session.id}")
            room_change = model.NewBoolVar(f"room_change_{session.id}")
            model.Add(room_change == 0)

        stability = model.NewIntVar(0, 100 * len(scenario.rooms) + scenario.day_end_slot, f"stable_{session.id}")
        model.Add(stability == room_var * 100 + start_var).OnlyEnforceIf(presence)
        model.Add(stability == 0).OnlyEnforceIf(presence.Not())
        views.append(_View(session, presence, start_var, room_var, changed, displacement, room_change, stability))

    for intervals in room_intervals.values():
        if intervals:
            model.AddNoOverlap(intervals)
    for intervals in speaker_intervals.values():
        if len(intervals) > 1:
            model.AddNoOverlap(intervals)

    def total(variables):
        if not variables:
            return 0
        return cp_model.LinearExpr.Sum(variables)

    placed_expr = total([view.presence for view in views])
    changes_expr = total([view.changed for view in views]) + constant_changes
    displacement_expr = total([view.displacement for view in views])
    room_changes_expr = total([view.room_change for view in views])
    stability_expr = total([view.stability for view in views])
    expressions = {
        "placed": placed_expr,
        "changes": changes_expr,
        "displacement": displacement_expr,
        "room_changes": room_changes_expr,
        "stability": stability_expr,
    }
    for key, value in pins.items():
        model.Add(expressions[key] == value)
    return model, views, expressions, locked


def _read(scenario: Scenario, solver: cp_model.CpSolver, views: list[_View], locked: list[Session]):
    assignments: list[Assignment] = []
    placed_ids: set[str] = set()
    for session in locked:
        assert session.original_room_id is not None and session.original_start_slot is not None
        assignments.append(
            Assignment(
                session_id=session.id,
                room_id=session.original_room_id,
                start_slot=session.original_start_slot,
            )
        )
        placed_ids.add(session.id)
    for view in views:
        if solver.BooleanValue(view.presence):
            room = scenario.rooms[solver.Value(view.room)]
            assignments.append(
                Assignment(session_id=view.session.id, room_id=room.id, start_slot=solver.Value(view.start))
            )
            placed_ids.add(view.session.id)
    unplaced = [session.id for session in scenario.sessions if session.id not in placed_ids]
    assignments.sort(key=lambda item: (item.start_slot, item.room_id, item.session_id))
    return assignments, unplaced


def solve(scenario: Scenario, time_limit_seconds: float = 2.0) -> SolverResult:
    started = time.perf_counter()
    pins: dict[str, int] = {}
    stages: list[StageReport] = []
    best_assignments: list[Assignment] | None = None
    best_unplaced: list[str] = []
    proven = True
    overall = "optimal"
    saw_solution = False

    for name, key, maximize in STAGES:
        model, views, expressions, locked = _build(scenario, pins)
        if maximize:
            model.Maximize(expressions[key])
        else:
            model.Minimize(expressions[key])
        solver = cp_model.CpSolver()
        solver.parameters.max_time_in_seconds = time_limit_seconds
        solver.parameters.random_seed = scenario.seed
        solver.parameters.num_search_workers = 1
        stage_started = time.perf_counter()
        status = solver.Solve(model)
        elapsed_ms = int(round((time.perf_counter() - stage_started) * 1000))
        status_name = _status_name(status)
        value = int(solver.Value(expressions[key])) if status_name in {"optimal", "feasible"} else None
        stages.append(
            StageReport(
                name=name,
                status=status_name,  # type: ignore[arg-type]
                value=value,
                limit_seconds=time_limit_seconds,
                elapsed_ms=elapsed_ms,
            )
        )
        if status_name in {"optimal", "feasible"}:
            saw_solution = True
            best_assignments, best_unplaced = _read(scenario, solver, views, locked)
            assert value is not None
            pins[key] = value
            if status_name != "optimal":
                proven = False
                overall = "feasible"
            continue
        proven = False
        if saw_solution:
            overall = "feasible"
        else:
            overall = status_name
        break

    if not saw_solution:
        locked_assignments = [
            Assignment(
                session_id=session.id,
                room_id=session.original_room_id,
                start_slot=session.original_start_slot,
            )
            for session in scenario.sessions
            if is_locked(session, scenario)
            and session.original_room_id is not None
            and session.original_start_slot is not None
        ]
        placed_ids = {item.session_id for item in locked_assignments}
        best_assignments = locked_assignments
        best_unplaced = [session.id for session in scenario.sessions if session.id not in placed_ids]
        proven = False

    assert best_assignments is not None
    return SolverResult(
        status=overall,  # type: ignore[arg-type]
        proven_optimal=proven and overall == "optimal",
        stages=stages,
        assignments=best_assignments,
        unplaced_session_ids=best_unplaced,
        elapsed_ms=int(round((time.perf_counter() - started) * 1000)),
        method="cp-sat",
    )
