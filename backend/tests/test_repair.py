from app.explain import explain
from app.greedy import greedy
from app.models import (
    AvailabilityWindow,
    Closure,
    Room,
    Scenario,
    Session,
    Speaker,
)
from app.scenarios import load_scenario
from app.solver import solve
from app.validator import validate


def _by_id(result):
    return {item.session_id: item for item in result.assignments}


def test_solver_repairs_northline_without_hard_violations():
    scenario = load_scenario("northline")
    result = solve(scenario, time_limit_seconds=5)
    assert result.status == "optimal"
    assert result.proven_optimal
    assert validate(scenario, result.assignments) == []
    assert result.unplaced_session_ids == []
    placed = _by_id(result)
    assert placed["sponsor-showcase"].room_id == "lecture-c"
    assert placed["sponsor-showcase"].start_slot == 19
    assert placed["live-editorial"].room_id == "lecture-b"
    assert placed["live-editorial"].start_slot == 26
    assert placed["atlas"].room_id == "main-hall"
    assert placed["atlas"].start_slot == 32
    assert placed["index-surgery"].room_id == "lecture-b"
    assert placed["index-surgery"].start_slot == 20
    assert placed["plenary"].room_id == "main-hall"
    assert placed["plenary"].start_slot == 14
    assert placed["field-notes"].start_slot == 28
    assert placed["metrics"].room_id == "lecture-b"
    _changes, summary, conflicts, _hard = explain(scenario, result.assignments)
    assert summary.assignments_changed == 3
    assert summary.room_changes == 2
    assert summary.time_changes == 1
    assert summary.total_time_displacement_slots == 10
    assert summary.sessions_unplaced == 0
    assert [item.session_id for item in conflicts] == ["plenary"]


def test_greedy_takes_the_editorial_seat_and_leaves_it_unplaced():
    scenario = load_scenario("northline")
    result = greedy(scenario)
    assert validate(scenario, result.assignments) == []
    placed = _by_id(result)
    assert placed["sponsor-showcase"].room_id == "lecture-c"
    assert placed["sponsor-showcase"].start_slot == 19
    assert placed["atlas"].room_id == "lecture-b"
    assert placed["atlas"].start_slot == 26
    assert "live-editorial" not in placed
    assert result.unplaced_session_ids == ["live-editorial"]
    _changes, summary, _conflicts, _hard = explain(scenario, result.assignments)
    assert summary.sessions_unplaced == 1
    assert summary.sessions_placed < 50


def test_over_capacity_leaves_town_hall_unplaced():
    scenario = load_scenario("over-capacity")
    result = solve(scenario, time_limit_seconds=5)
    assert result.proven_optimal
    assert validate(scenario, result.assignments) == []
    assert result.unplaced_session_ids == ["town-hall"]
    placed = _by_id(result)
    assert placed["office-hours"].room_id == "seminar"
    assert placed["office-hours"].start_slot == 4
    assert placed["welcome"].room_id == "hall"
    assert placed["welcome"].start_slot == 0
    _changes, summary, _conflicts, _hard = explain(scenario, result.assignments)
    assert summary.sessions_unplaced == 1


def test_cutoff_keeps_a_session_that_already_started():
    wide = [AvailabilityWindow(start_slot=0, end_slot=12)]
    scenario = Scenario(
        id="cutoff",
        name="Cutoff",
        seed=1,
        slot_minutes=15,
        day_start_label="09:00",
        day_start_slot=0,
        day_end_slot=12,
        cutoff_slot=4,
        rooms=[
            Room(id="a", name="Room A", capacity=40, features=["slides"]),
            Room(id="b", name="Room B", capacity=40, features=["slides"]),
        ],
        speakers=[
            Speaker(id="s1", name="One", availability=wide),
            Speaker(id="s2", name="Two", availability=wide),
        ],
        sessions=[
            Session(
                id="early",
                title="Early",
                speaker_ids=["s1"],
                duration_slots=3,
                attendees=10,
                required_features=["slides"],
                original_room_id="a",
                original_start_slot=1,
            ),
            Session(
                id="later",
                title="Later",
                speaker_ids=["s2"],
                duration_slots=3,
                attendees=10,
                required_features=["slides"],
                original_room_id="a",
                original_start_slot=4,
            ),
        ],
        closure=Closure(room_id="a", start_slot=2, end_slot=8),
    )
    result = solve(scenario, time_limit_seconds=5)
    assert result.proven_optimal
    placed = _by_id(result)
    assert placed["early"].room_id == "a"
    assert placed["early"].start_slot == 1
    assert placed["later"].room_id == "b"
    assert placed["later"].start_slot == 4
    _changes, _summary, conflicts, hard = explain(scenario, result.assignments)
    assert hard == []
    assert [item.session_id for item in conflicts] == ["early"]


def test_explanations_use_only_checked_labels():
    scenario = load_scenario("northline")
    result = solve(scenario, time_limit_seconds=5)
    changes, _summary, _conflicts, _hard = explain(scenario, result.assignments)
    by_session = {change.session_id: change for change in changes}
    atlas = by_session["atlas"]
    labels = {item.label for item in atlas.alternates}
    assert labels <= {"chosen_assignment", "constraint_violation", "candidate_considered"}
    chosen = next(item for item in atlas.alternates if item.label == "chosen_assignment")
    assert chosen.room_id == "main-hall"
    assert chosen.start_slot == 32
    assert chosen.violations == []
    same_time = {(item.room_id, item.label) for item in atlas.alternates if item.start_slot == 22}
    assert ("main-hall", "constraint_violation") in same_time
    assert ("lecture-c", "constraint_violation") in same_time
    assert ("lecture-b", "constraint_violation") in same_time
    lecture_c = next(item for item in atlas.alternates if item.room_id == "lecture-c" and item.start_slot == 22)
    assert {item.code for item in lecture_c.violations} >= {"insufficient_capacity", "missing_feature"}
    lecture_b = next(item for item in atlas.alternates if item.room_id == "lecture-b" and item.start_slot == 22)
    assert any(item.code == "overlaps_immovable" for item in lecture_b.violations)
    hall_four = next(item for item in atlas.alternates if item.room_id == "main-hall" and item.start_slot == 28)
    assert hall_four.label == "candidate_considered"
    assert hall_four.violations == []
    assert any("Field Notes, Read Aloud" in fact for fact in hall_four.facts)
    assert any("additional published assignment" in fact for fact in hall_four.facts)

    desk = by_session["live-editorial"]
    desk_chosen = next(item for item in desk.alternates if item.label == "chosen_assignment")
    assert desk_chosen.room_id == "lecture-b"
    assert desk_chosen.start_slot == 26
    assert any("only placement" in fact.lower() for fact in desk_chosen.facts)
    feasible = [item for item in desk.alternates if item.label != "constraint_violation"]
    assert len(feasible) == 1
    reopen = next(item for item in desk.alternates if item.room_id == "main-hall" and item.start_slot == 28)
    assert reopen.label == "constraint_violation"
    assert any(item.code == "speaker_unavailable" for item in reopen.violations)
    lecture_c_desk = next(item for item in desk.alternates if item.room_id == "lecture-c" and item.start_slot == 26)
    assert any(item.code == "missing_feature" for item in lecture_c_desk.violations)
    river = next(item for item in desk.alternates if item.room_id == "river" and item.start_slot == 26)
    assert any(item.code == "insufficient_capacity" for item in river.violations)

    sponsor = by_session["sponsor-showcase"]
    sponsor_chosen = next(item for item in sponsor.alternates if item.label == "chosen_assignment")
    assert sponsor_chosen.room_id == "lecture-c"
    assert sponsor_chosen.start_slot == 19
    original = next(item for item in sponsor.alternates if item.room_id == "main-hall" and item.start_slot == 19)
    assert original.label == "constraint_violation"
    assert any(item.code == "room_closed" for item in original.violations)
