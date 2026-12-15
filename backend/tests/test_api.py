from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from app.main import create_app
from app.models import Assignment, RepairResponse, Summary


@pytest.fixture
def client(tmp_path: Path):
    application = create_app(tmp_path / "runofshow.db")
    return TestClient(application)


def test_visitor_can_load_the_seeded_schedule(client: TestClient):
    response = client.get("/api/scenario")
    assert response.status_code == 200
    body = response.json()
    assert body["scenario"]["id"] == "northline"
    assert body["scenario"]["seed"] == 20261215
    assert body["published_version"]["number"] == 1
    assert len(body["published_version"]["assignments"]) == 50


def test_over_capacity_repair_publish_and_stale_retry(client: TestClient):
    scenario = client.get("/api/scenario", params={"id": "over-capacity"}).json()
    version_id = scenario["published_version"]["id"]
    repair = client.post(
        "/api/repairs",
        json={"version_id": version_id, "scenario_id": "over-capacity", "time_limit_seconds": 5},
    )
    assert repair.status_code == 200
    body = repair.json()
    assert body["proven_optimal"] is True
    assert body["unplaced_session_ids"] == ["town-hall"]
    assert body["hard_violations"] == []
    published = client.post("/api/versions", json={"repair_id": body["repair_id"], "base_version_id": version_id})
    assert published.status_code == 200
    assert published.json()["version"]["number"] == 2
    again = client.post("/api/versions", json={"repair_id": body["repair_id"], "base_version_id": version_id})
    assert again.status_code == 409
    error = again.json()
    assert error["error"] == "stale_version"
    assert error["base_version_id"] == version_id
    assert error["current_version_id"] == published.json()["version"]["id"]
    assert "published version" in error["message"]


def test_northline_repair_matches_the_spine(client: TestClient):
    scenario = client.get("/api/scenario").json()
    version_id = scenario["published_version"]["id"]
    response = client.post(
        "/api/repairs",
        json={
            "version_id": version_id,
            "scenario_id": "northline",
            "closure": scenario["scenario"]["closure"],
            "time_limit_seconds": 5,
        },
    )
    assert response.status_code == 200
    body = response.json()
    assert body["proven_optimal"] is True
    assert body["summary"]["assignments_changed"] == 3
    assert body["summary"]["room_changes"] == 2
    assert body["summary"]["time_changes"] == 1
    assert body["summary"]["total_time_displacement_slots"] == 10
    assert body["summary"]["sessions_unplaced"] == 0
    assert body["locked_conflicts"][0]["session_id"] == "plenary"
    assert body["parameters"]["seed"] == 20261215


def test_invalid_repair_is_not_published(client: TestClient):
    database = client.app.state.db
    head = database.published_head("over-capacity")
    repair = RepairResponse(
        repair_id="rep_bad",
        base_version_id=head.id,
        scenario_id="over-capacity",
        status="optimal",
        proven_optimal=True,
        stages=[],
        assignments=[
            Assignment(session_id="welcome", room_id="seminar", start_slot=0),
            Assignment(session_id="already-going", room_id="seminar", start_slot=0),
        ],
        changes=[],
        unplaced_session_ids=["town-hall", "office-hours"],
        locked_conflicts=[],
        hard_violations=[],
        summary=Summary(
            sessions_placed=2,
            sessions_unplaced=2,
            assignments_changed=2,
            room_changes=1,
            time_changes=0,
            total_time_displacement_slots=0,
            locked_conflicts=0,
        ),
        elapsed_ms=1,
        seed=20261215,
    )
    database.save_repair(repair)
    response = client.post("/api/versions", json={"repair_id": "rep_bad", "base_version_id": head.id})
    assert response.status_code == 422
    assert response.json()["error"] == "invalid_repair"


def test_reset_restores_version_one(client: TestClient):
    scenario = client.get("/api/scenario", params={"id": "over-capacity"}).json()
    version_id = scenario["published_version"]["id"]
    repair = client.post(
        "/api/repairs",
        json={"version_id": version_id, "scenario_id": "over-capacity", "time_limit_seconds": 5},
    ).json()
    assert client.post("/api/versions", json={"repair_id": repair["repair_id"], "base_version_id": version_id}).status_code == 200
    reset = client.post("/api/scenario/reset", json={"scenario_id": "over-capacity"})
    assert reset.status_code == 200
    assert reset.json()["published_version"]["number"] == 1
    assert len(reset.json()["published_version"]["assignments"]) == 4
