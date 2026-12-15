"""Independent constraint checks. This module does not import the solver."""

from __future__ import annotations

from app.models import Assignment, LockedConflict, Scenario, Session, Violation
from app.timeutil import range_label, slot_label


def overlaps(start: int, end: int, other_start: int, other_end: int) -> bool:
    return start < other_end and other_start < end


def is_locked(session: Session, scenario: Scenario) -> bool:
    if session.original_start_slot is None:
        return False
    return session.original_start_slot < scenario.cutoff_slot


def session_map(scenario: Scenario) -> dict[str, Session]:
    return {session.id: session for session in scenario.sessions}


def room_map(scenario: Scenario):
    return {room.id: room for room in scenario.rooms}


def speaker_map(scenario: Scenario):
    return {speaker.id: speaker for speaker in scenario.speakers}


def _speaker_covers(scenario: Scenario, session: Session, start: int, end: int) -> list[Violation]:
    found = speaker_map(scenario)
    violations: list[Violation] = []
    for speaker_id in session.speaker_ids:
        speaker = found.get(speaker_id)
        if speaker is None:
            violations.append(
                Violation(
                    code="unknown_speaker",
                    message=f"Speaker {speaker_id} is not in this scenario.",
                    session_id=session.id,
                    start_slot=start,
                )
            )
            continue
        covered = any(
            window.start_slot <= start and end <= window.end_slot for window in speaker.availability
        )
        if not covered:
            violations.append(
                Violation(
                    code="speaker_unavailable",
                    message=(
                        f"{speaker.name} is not available "
                        f"{range_label(start, end, scenario.slot_minutes, scenario.day_start_label)}."
                    ),
                    session_id=session.id,
                    start_slot=start,
                )
            )
    return violations


def placement_violations(
    scenario: Scenario,
    session: Session,
    room_id: str,
    start_slot: int,
    occupied: list[tuple[Session, Assignment, str]],
    *,
    ignore_closure: bool = False,
) -> list[Violation]:
    """Check one seat against room rules and the occupied blockers.

    `occupied` entries are (session, assignment, kind). Kind is `locked`,
    `immovable`, or `chosen` and only changes the overlap code.
    """
    end = start_slot + session.duration_slots
    rooms = room_map(scenario)
    violations: list[Violation] = []
    room = rooms.get(room_id)
    if room is None:
        return [
            Violation(
                code="unknown_room",
                message=f"Room {room_id} is not in this scenario.",
                session_id=session.id,
                room_id=room_id,
                start_slot=start_slot,
            )
        ]
    if start_slot < scenario.day_start_slot or end > scenario.day_end_slot:
        violations.append(
            Violation(
                code="outside_day",
                message="That interval runs outside the published day.",
                session_id=session.id,
                room_id=room_id,
                start_slot=start_slot,
            )
        )
    if session.original_start_slot is None or start_slot != session.original_start_slot:
        if start_slot < scenario.cutoff_slot:
            violations.append(
                Violation(
                    code="before_cutoff",
                    message=(
                        "That start is before the planning cutoff at "
                        f"{slot_label(scenario.cutoff_slot, scenario.slot_minutes, scenario.day_start_label)}."
                    ),
                    session_id=session.id,
                    room_id=room_id,
                    start_slot=start_slot,
                )
            )
    if session.attendees > room.capacity:
        violations.append(
            Violation(
                code="insufficient_capacity",
                message=f"{room.name} seats {room.capacity}, and this session needs {session.attendees}.",
                session_id=session.id,
                room_id=room_id,
                start_slot=start_slot,
            )
        )
    for feature in session.required_features:
        if feature not in room.features:
            violations.append(
                Violation(
                    code="missing_feature",
                    message=f"{room.name} does not have {feature}.",
                    session_id=session.id,
                    room_id=room_id,
                    feature=feature,
                    start_slot=start_slot,
                )
            )
    if (
        not ignore_closure
        and scenario.closure is not None
        and scenario.closure.room_id == room_id
        and overlaps(start_slot, end, scenario.closure.start_slot, scenario.closure.end_slot)
    ):
        violations.append(
            Violation(
                code="room_closed",
                message=(
                    f"{room.name} is closed "
                    f"{range_label(scenario.closure.start_slot, scenario.closure.end_slot, scenario.slot_minutes, scenario.day_start_label)}, "
                    "which overlaps this placement."
                ),
                session_id=session.id,
                room_id=room_id,
                start_slot=start_slot,
            )
        )
    violations.extend(_speaker_covers(scenario, session, start_slot, end))
    for other, assignment, kind in occupied:
        if other.id == session.id:
            continue
        other_end = assignment.start_slot + other.duration_slots
        interval_hits = overlaps(start_slot, end, assignment.start_slot, other_end)
        if not interval_hits:
            continue
        shares_room = assignment.room_id == room_id
        shares_speaker = bool(set(session.speaker_ids) & set(other.speaker_ids))
        if not shares_room and not shares_speaker:
            continue
        when = range_label(assignment.start_slot, other_end, scenario.slot_minutes, scenario.day_start_label)
        where = rooms[assignment.room_id].name if assignment.room_id in rooms else assignment.room_id
        if shares_room:
            if kind == "locked":
                code = "overlaps_locked"
                message = f"Overlaps {other.title}, which already started and stays in {where} ({when})."
            elif kind == "immovable":
                code = "overlaps_immovable"
                message = f"Overlaps {other.title}, which has only one legal placement ({where}, {when})."
            elif kind == "chosen":
                code = "overlaps_chosen"
                message = f"Overlaps the chosen assignment of {other.title} ({where}, {when})."
            else:
                code = "room_overlap"
                message = f"Overlaps {other.title} in {where} ({when})."
        else:
            code = "speaker_overlap"
            message = f"A speaker is already in {other.title} ({when})."
        violations.append(
            Violation(
                code=code,
                message=message,
                session_id=session.id,
                room_id=room_id,
                other_session_id=other.id,
                start_slot=start_slot,
            )
        )
    return violations


def locked_closure_conflicts(scenario: Scenario) -> list[LockedConflict]:
    if scenario.closure is None:
        return []
    rooms = room_map(scenario)
    conflicts: list[LockedConflict] = []
    for session in scenario.sessions:
        if not is_locked(session, scenario):
            continue
        assert session.original_room_id is not None and session.original_start_slot is not None
        if session.original_room_id != scenario.closure.room_id:
            continue
        end = session.original_start_slot + session.duration_slots
        if not overlaps(session.original_start_slot, end, scenario.closure.start_slot, scenario.closure.end_slot):
            continue
        room_name = rooms[session.original_room_id].name
        conflicts.append(
            LockedConflict(
                session_id=session.id,
                room_id=session.original_room_id,
                start_slot=session.original_start_slot,
                end_slot=end,
                closure_start_slot=scenario.closure.start_slot,
                closure_end_slot=scenario.closure.end_slot,
                message=(
                    f"{session.title} already started in {room_name} and runs until "
                    f"{slot_label(end, scenario.slot_minutes, scenario.day_start_label)}, into the closure. "
                    "It stays in place. Moving it is an operator decision."
                ),
            )
        )
    return conflicts


def validate(scenario: Scenario, assignments: list[Assignment]) -> list[Violation]:
    """Hard violations for a full repair. Locked closure overlaps are not hard violations."""
    sessions = session_map(scenario)
    violations: list[Violation] = []
    seen: dict[str, Assignment] = {}
    for assignment in assignments:
        session = sessions.get(assignment.session_id)
        if session is None:
            violations.append(
                Violation(
                    code="unknown_session",
                    message=f"Session {assignment.session_id} is not in this scenario.",
                    session_id=assignment.session_id,
                    room_id=assignment.room_id,
                    start_slot=assignment.start_slot,
                )
            )
            continue
        if assignment.session_id in seen:
            violations.append(
                Violation(
                    code="duplicate_assignment",
                    message=f"{session.title} is assigned more than once.",
                    session_id=session.id,
                    room_id=assignment.room_id,
                    start_slot=assignment.start_slot,
                )
            )
            continue
        seen[assignment.session_id] = assignment

    for session in scenario.sessions:
        if is_locked(session, scenario):
            assignment = seen.get(session.id)
            if assignment is None:
                violations.append(
                    Violation(
                        code="locked_moved",
                        message=f"{session.title} already started and is missing from the repair.",
                        session_id=session.id,
                    )
                )
                continue
            if (
                assignment.room_id != session.original_room_id
                or assignment.start_slot != session.original_start_slot
            ):
                violations.append(
                    Violation(
                        code="locked_moved",
                        message=f"{session.title} already started and its published room or time changed.",
                        session_id=session.id,
                        room_id=assignment.room_id,
                        start_slot=assignment.start_slot,
                    )
                )

    occupied: list[tuple[Session, Assignment, str]] = []
    for session_id, assignment in seen.items():
        session = sessions[session_id]
        ignore_closure = is_locked(session, scenario)
        violations.extend(
            placement_violations(
                scenario,
                session,
                assignment.room_id,
                assignment.start_slot,
                occupied,
                ignore_closure=ignore_closure,
            )
        )
        kind = "locked" if ignore_closure else "schedule"
        occupied.append((session, assignment, kind))
    return violations
