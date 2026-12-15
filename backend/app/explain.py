"""Label alternate seats from checks, not from solver search nodes."""

from __future__ import annotations

from app.models import (
    AlternatePlacement,
    Assignment,
    Scenario,
    Session,
    SessionChange,
    Summary,
    Violation,
    ViolationTally,
)
from app.timeutil import range_label, shift_label, slot_label
from app.validator import (
    is_locked,
    locked_closure_conflicts,
    overlaps,
    placement_violations,
    room_map,
    session_map,
    validate,
)

Blocker = tuple[Session, Assignment, str]


def _published(session: Session) -> Assignment | None:
    if session.original_room_id is None or session.original_start_slot is None:
        return None
    return Assignment(
        session_id=session.id,
        room_id=session.original_room_id,
        start_slot=session.original_start_slot,
    )


def immovable_assignments(scenario: Scenario) -> dict[str, Assignment]:
    """Sessions with exactly one legal seat once locked, and then immovable, sessions are fixed."""
    blockers: list[Blocker] = []
    for session in scenario.sessions:
        original = _published(session)
        if original is None or not is_locked(session, scenario):
            continue
        blockers.append((session, original, "locked"))

    found: dict[str, Assignment] = {}
    progressed = True
    while progressed:
        progressed = False
        for session in scenario.sessions:
            if is_locked(session, scenario) or session.id in found or _published(session) is None:
                continue
            legal: list[tuple[str, int]] = []
            latest = scenario.day_end_slot - session.duration_slots
            for room in scenario.rooms:
                for start in range(scenario.cutoff_slot, latest + 1):
                    if placement_violations(scenario, session, room.id, start, blockers):
                        continue
                    legal.append((room.id, start))
                    if len(legal) > 1:
                        break
                if len(legal) > 1:
                    break
            if len(legal) == 1:
                room_id, start = legal[0]
                assignment = Assignment(session_id=session.id, room_id=room_id, start_slot=start)
                found[session.id] = assignment
                blockers.append((session, assignment, "immovable"))
                progressed = True
    return found


def _obvious(session: Session, scenario: Scenario, chosen: Assignment | None) -> set[tuple[str, int]]:
    slots: set[tuple[str, int]] = set()
    if session.original_room_id is not None and session.original_start_slot is not None:
        slots.add((session.original_room_id, session.original_start_slot))
        for room in scenario.rooms:
            slots.add((room.id, session.original_start_slot))
        for delta in (-10, -8, -6, -4, -2, 2, 4, 6, 8, 10):
            slots.add((session.original_room_id, session.original_start_slot + delta))
    if scenario.closure is not None:
        slots.add((scenario.closure.room_id, scenario.closure.start_slot))
        slots.add((scenario.closure.room_id, scenario.closure.end_slot))
    if chosen is not None:
        slots.add((chosen.room_id, chosen.start_slot))
    return slots


def _in_day(scenario: Scenario, session: Session, start: int) -> bool:
    return scenario.cutoff_slot <= start and start + session.duration_slots <= scenario.day_end_slot


def _overlap_facts(
    scenario: Scenario,
    session: Session,
    room_id: str,
    start: int,
    repaired: dict[str, Assignment],
) -> list[str]:
    rooms = room_map(scenario)
    sessions = session_map(scenario)
    end = start + session.duration_slots
    facts: list[str] = []
    for other_id, assignment in repaired.items():
        if other_id == session.id:
            continue
        other = sessions[other_id]
        other_end = assignment.start_slot + other.duration_slots
        if not overlaps(start, end, assignment.start_slot, other_end):
            continue
        shares_room = assignment.room_id == room_id
        shares_speaker = bool(set(session.speaker_ids) & set(other.speaker_ids))
        if not shares_room and not shares_speaker:
            continue
        where = rooms[assignment.room_id].name
        when = range_label(assignment.start_slot, other_end, scenario.slot_minutes, scenario.day_start_label)
        published = _published(other)
        still_published = (
            published is not None
            and published.room_id == assignment.room_id
            and published.start_slot == assignment.start_slot
        )
        if still_published:
            facts.append(
                f"Overlaps the chosen assignment of {other.title} ({where}, {when}). "
                f"{other.title} still fits its published room and time, so taking this slot changes an additional published assignment."
            )
        else:
            facts.append(f"Overlaps the chosen assignment of {other.title} ({where}, {when}).")
    return facts


def _displacement_fact(
    scenario: Scenario,
    session: Session,
    start: int,
    chosen: Assignment | None,
) -> str | None:
    if session.original_start_slot is None or chosen is None:
        return None
    displacement = abs(start - session.original_start_slot)
    chosen_displacement = abs(chosen.start_slot - session.original_start_slot)
    when = slot_label(start, scenario.slot_minutes, scenario.day_start_label)
    return (
        f"Starts at {when}, {_slot_phrase(displacement)} from the published start, "
        f"compared with {_slot_phrase(chosen_displacement)} for the chosen assignment."
    )


def _slot_phrase(count: int) -> str:
    return "1 slot" if count == 1 else f"{count} slots"


def _chosen_facts(scenario: Scenario, session: Session, chosen: Assignment, only_legal: bool) -> list[str]:
    facts: list[str] = []
    if only_legal:
        facts.append("The only placement that satisfies the hard constraints.")
    original = _published(session)
    if original is None:
        facts.append("Placed from an unpublished session.")
        return facts
    rooms = room_map(scenario)
    same_room = chosen.room_id == original.room_id
    same_start = chosen.start_slot == original.start_slot
    if same_room and same_start:
        facts.append("Keeps the published room and start.")
        return facts
    start_label = slot_label(chosen.start_slot, scenario.slot_minutes, scenario.day_start_label)
    original_label = slot_label(original.start_slot, scenario.slot_minutes, scenario.day_start_label)
    if not same_room and same_start:
        facts.append(
            f"Moves from {rooms[original.room_id].name} to {rooms[chosen.room_id].name} and keeps the published start, {start_label}."
        )
    elif same_room and not same_start:
        delta = chosen.start_slot - original.start_slot
        facts.append(
            f"Stays in {rooms[chosen.room_id].name} and moves from {original_label} to {start_label} "
            f"({shift_label(delta, scenario.slot_minutes)})."
        )
    else:
        delta = chosen.start_slot - original.start_slot
        facts.append(
            f"Moves from {rooms[original.room_id].name} at {original_label} to "
            f"{rooms[chosen.room_id].name} at {start_label} ({shift_label(delta, scenario.slot_minutes)})."
        )
    return facts


def _alternates(
    scenario: Scenario,
    session: Session,
    chosen: Assignment | None,
    blockers: list[Blocker],
    repaired: dict[str, Assignment],
) -> tuple[list[AlternatePlacement], list[ViolationTally], int]:
    rooms = {room.id: index for index, room in enumerate(scenario.rooms)}
    obvious = _obvious(session, scenario, chosen)
    feasible: list[tuple[str, int]] = []
    rejected: dict[tuple[str, int], list[Violation]] = {}
    latest = scenario.day_end_slot - session.duration_slots
    for room in scenario.rooms:
        for start in range(scenario.cutoff_slot, latest + 1):
            violations = placement_violations(scenario, session, room.id, start, blockers)
            if violations:
                rejected[(room.id, start)] = violations
            else:
                feasible.append((room.id, start))

    only_legal = len(feasible) == 1
    feasible_set = set(feasible)

    def displacement(start: int) -> int:
        if session.original_start_slot is None:
            return 0
        return abs(start - session.original_start_slot)

    ranked = sorted(feasible, key=lambda item: (displacement(item[1]), rooms[item[0]], item[1]))
    shown_candidates: set[tuple[str, int]] = set()
    if chosen is not None:
        shown_candidates.update(item for item in ranked if displacement(item[1]) <= displacement(chosen.start_slot))
    shown_candidates.update(item for item in ranked if item in obvious)
    for item in ranked:
        if len(shown_candidates) >= 8:
            break
        shown_candidates.add(item)
    hidden_candidates = len(feasible_set - shown_candidates - ({(chosen.room_id, chosen.start_slot)} if chosen else set()))
    if chosen is not None and (chosen.room_id, chosen.start_slot) in feasible_set:
        hidden_candidates = len([item for item in feasible if item not in shown_candidates and item != (chosen.room_id, chosen.start_slot)])

    alternates: list[AlternatePlacement] = []
    if chosen is not None:
        alternates.append(
            AlternatePlacement(
                session_id=session.id,
                room_id=chosen.room_id,
                start_slot=chosen.start_slot,
                label="chosen_assignment",
                facts=_chosen_facts(scenario, session, chosen, only_legal and (chosen.room_id, chosen.start_slot) in feasible_set),
            )
        )
    for room_id, start in sorted(shown_candidates, key=lambda item: (displacement(item[1]), rooms[item[0]], item[1])):
        if chosen is not None and room_id == chosen.room_id and start == chosen.start_slot:
            continue
        facts = _overlap_facts(scenario, session, room_id, start, repaired)
        compared = _displacement_fact(scenario, session, start, chosen)
        if compared:
            facts.append(compared)
        alternates.append(
            AlternatePlacement(
                session_id=session.id,
                room_id=room_id,
                start_slot=start,
                label="candidate_considered",
                facts=facts,
            )
        )

    tallies: dict[str, int] = {}
    violation_rows: list[AlternatePlacement] = []
    for (room_id, start), violations in rejected.items():
        if not _in_day(scenario, session, start):
            continue
        if (room_id, start) not in obvious:
            tallies[violations[0].code] = tallies.get(violations[0].code, 0) + 1
            continue
        violation_rows.append(
            AlternatePlacement(
                session_id=session.id,
                room_id=room_id,
                start_slot=start,
                label="constraint_violation",
                violations=violations,
                facts=[item.message for item in violations],
            )
        )
    violation_rows.sort(key=lambda item: (item.start_slot, rooms.get(item.room_id, 0)))
    alternates.extend(violation_rows)
    counts = [ViolationTally(code=code, count=count) for code, count in sorted(tallies.items())]
    return alternates, counts, hidden_candidates


def explain(scenario: Scenario, assignments: list[Assignment]) -> tuple[list[SessionChange], Summary, list, list[Violation]]:
    sessions = session_map(scenario)
    repaired = {assignment.session_id: assignment for assignment in assignments}
    fixed = immovable_assignments(scenario)
    base_blockers: list[Blocker] = []
    for session in scenario.sessions:
        original = _published(session)
        if original is not None and is_locked(session, scenario):
            base_blockers.append((session, original, "locked"))
    for session_id, assignment in fixed.items():
        base_blockers.append((sessions[session_id], assignment, "immovable"))

    changes: list[SessionChange] = []
    room_changes = 0
    time_changes = 0
    displacement = 0
    changed_count = 0
    for session in scenario.sessions:
        if is_locked(session, scenario):
            continue
        original = _published(session)
        repaired_assignment = repaired.get(session.id)
        unplaced = repaired_assignment is None
        room_changed = bool(
            repaired_assignment is not None
            and original is not None
            and repaired_assignment.room_id != original.room_id
        )
        start_changed = bool(
            repaired_assignment is not None
            and original is not None
            and repaired_assignment.start_slot != original.start_slot
        )
        if unplaced or room_changed or start_changed or (repaired_assignment is not None and original is None):
            changed_count += 1
        if room_changed:
            room_changes += 1
        slot_shift = None
        if start_changed and repaired_assignment is not None and original is not None:
            time_changes += 1
            slot_shift = abs(repaired_assignment.start_slot - original.start_slot)
            displacement += slot_shift
        if not (unplaced or room_changed or start_changed or (repaired_assignment is not None and original is None)):
            continue
        blockers = [item for item in base_blockers if item[0].id != session.id]
        alternates, tallies, hidden = _alternates(scenario, session, repaired_assignment, blockers, repaired)
        changes.append(
            SessionChange(
                session_id=session.id,
                original=original,
                repaired=repaired_assignment,
                room_changed=room_changed,
                start_changed=start_changed,
                time_displacement_slots=slot_shift,
                unplaced=unplaced,
                alternates=alternates,
                other_violation_counts=tallies,
                other_candidate_count=hidden,
            )
        )

    conflicts = locked_closure_conflicts(scenario)
    placed_ids = set(repaired)
    summary = Summary(
        sessions_placed=len(placed_ids),
        sessions_unplaced=len(scenario.sessions) - len(placed_ids),
        assignments_changed=changed_count,
        room_changes=room_changes,
        time_changes=time_changes,
        total_time_displacement_slots=displacement,
        locked_conflicts=len(conflicts),
    )
    return changes, summary, conflicts, validate(scenario, assignments)
