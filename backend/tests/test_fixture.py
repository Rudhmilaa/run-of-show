import json
from pathlib import Path

from app.models import Scenario
from app.scenarios import load_scenario, original_assignments
from app.validator import locked_closure_conflicts, validate

ROOT = Path(__file__).resolve().parents[2]


def test_northline_shape_and_seed():
    scenario = load_scenario("northline")
    assert scenario.seed == 20261215
    assert scenario.cutoff_slot == 16
    assert scenario.closure is not None
    assert scenario.closure.room_id == "main-hall"
    assert scenario.closure.start_slot == 18
    assert scenario.closure.end_slot == 28
    assert len(scenario.sessions) == 50
    assert scenario.parameters["seed"] == 20261215


def test_fixture_file_matches_builder():
    import sys

    sys.path.insert(0, str(ROOT))
    from shared.build_fixtures import build_northline, build_over_capacity

    committed = json.loads((ROOT / "shared" / "fixtures" / "northline.json").read_text())
    assert build_northline() == committed
    assert build_over_capacity() == json.loads((ROOT / "shared" / "fixtures" / "over_capacity.json").read_text())


def test_published_schedule_is_valid_before_the_closure():
    scenario = load_scenario("northline")
    published = scenario.model_copy(update={"closure": None})
    assert validate(published, original_assignments(published)) == []


def test_closure_hits_three_movable_sessions_and_the_plenary():
    scenario = load_scenario("northline")
    violations = validate(scenario, original_assignments(scenario))
    closed = {item.session_id for item in violations if item.code == "room_closed"}
    assert closed == {"sponsor-showcase", "atlas", "live-editorial"}
    assert all(item.session_id != "plenary" for item in violations)
    assert [item.session_id for item in locked_closure_conflicts(scenario)] == ["plenary"]


def test_models_round_trip_the_fixture():
    raw = (ROOT / "shared" / "fixtures" / "northline.json").read_text()
    scenario = Scenario.model_validate_json(raw)
    assert scenario.model_dump() == json.loads(raw)
