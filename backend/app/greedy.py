"""Deterministic first-fit repair using the same checks as the validator."""

from __future__ import annotations

import time

from app.models import Assignment, Scenario, SolverResult, StageReport
from app.validator import is_locked, placement_violations


def _original_assignment(session) -> Assignment | None:
    if session.original_room_id is None or session.original_start_slot is None:
        return None
    return Assignment(
        session_id=session.id,
        room_id=session.original_room_id,
        start_slot=session.original_start_slot,
    )


def greedy(scenario: Scenario) -> SolverResult:
    started = time.perf_counter()
    blockers: list[tuple] = []
    for other in scenario.sessions:
        original = _original_assignment(other)
        if original is None:
            continue
        kind = "locked" if is_locked(other, scenario) else "schedule"
        blockers.append((other, original, kind))

    kept: list = []
    displaced: list = []
    for session in scenario.sessions:
        original = _original_assignment(session)
        if is_locked(session, scenario) and original is not None:
            kept.append(session)
            continue
        if original is None:
            displaced.append(session)
            continue
        others = [item for item in blockers if item[0].id != session.id]
        if placement_violations(scenario, session, original.room_id, original.start_slot, others):
            displaced.append(session)
        else:
            kept.append(session)

    committed: list[tuple] = []
    assignments: list[Assignment] = []
    for session in kept:
        original = _original_assignment(session)
        assert original is not None
        assignments.append(original)
        kind = "locked" if is_locked(session, scenario) else "schedule"
        committed.append((session, original, kind))

    displaced.sort(
        key=lambda session: (
            session.original_start_slot if session.original_start_slot is not None else scenario.day_end_slot,
            -session.duration_slots,
            session.id,
        )
    )
    unplaced: list[str] = []
    for session in displaced:
        chosen = _first_fit(scenario, session, committed)
        if chosen is None:
            unplaced.append(session.id)
            continue
        assignments.append(chosen)
        committed.append((session, chosen, "schedule"))

    elapsed_ms = int(round((time.perf_counter() - started) * 1000))
    assignments.sort(key=lambda item: (item.start_slot, item.room_id, item.session_id))
    placed = len(scenario.sessions) - len(unplaced)
    return SolverResult(
        status="feasible",
        proven_optimal=False,
        stages=[
            StageReport(
                name="greedy",
                status="feasible",
                value=placed,
                limit_seconds=0,
                elapsed_ms=elapsed_ms,
            )
        ],
        assignments=assignments,
        unplaced_session_ids=unplaced,
        elapsed_ms=elapsed_ms,
        method="greedy",
    )


def _first_fit(scenario: Scenario, session, committed: list[tuple]) -> Assignment | None:
    duration = session.duration_slots
    latest = scenario.day_end_slot - duration
    original_start = session.original_start_slot
    original_room = session.original_room_id
    candidates: list[tuple[int, int, int, int, str]] = []
    for start in range(scenario.cutoff_slot, latest + 1):
        displacement = abs(start - original_start) if original_start is not None else 0
        for index, room in enumerate(scenario.rooms):
            room_changed = 0 if room.id == original_room else 1
            candidates.append((displacement, room_changed, index, start, room.id))
    candidates.sort()
    for _displacement, _room_changed, _index, start, room_id in candidates:
        if not placement_violations(scenario, session, room_id, start, committed):
            return Assignment(session_id=session.id, room_id=room_id, start_slot=start)
    return None
