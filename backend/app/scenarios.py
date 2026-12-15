"""Load shared fixtures and overlay a published version onto session originals."""

from __future__ import annotations

from pathlib import Path

from app.models import Assignment, Scenario, ScheduleVersion

ROOT = Path(__file__).resolve().parents[2]
FIXTURE_DIR = ROOT / "shared" / "fixtures"

FIXTURE_FILES = {
    "northline": "northline.json",
    "over-capacity": "over_capacity.json",
}


def fixture_ids() -> list[str]:
    return list(FIXTURE_FILES)


def load_scenario(scenario_id: str) -> Scenario:
    filename = FIXTURE_FILES.get(scenario_id)
    if filename is None:
        raise KeyError(scenario_id)
    return Scenario.model_validate_json((FIXTURE_DIR / filename).read_text())


def original_assignments(scenario: Scenario) -> list[Assignment]:
    assignments: list[Assignment] = []
    for session in scenario.sessions:
        if session.original_room_id is None or session.original_start_slot is None:
            continue
        assignments.append(
            Assignment(
                session_id=session.id,
                room_id=session.original_room_id,
                start_slot=session.original_start_slot,
            )
        )
    return assignments


def scenario_at_version(scenario: Scenario, version: ScheduleVersion) -> Scenario:
    """Treat a published version as the schedule the repair must preserve."""
    if version.scenario_id != scenario.id:
        raise ValueError(f"{version.id} belongs to {version.scenario_id}, not {scenario.id}")
    placed = {assignment.session_id: assignment for assignment in version.assignments}
    unplaced = set(version.unplaced_session_ids)
    sessions = []
    for session in scenario.sessions:
        if session.id in placed:
            assignment = placed[session.id]
            sessions.append(
                session.model_copy(
                    update={
                        "original_room_id": assignment.room_id,
                        "original_start_slot": assignment.start_slot,
                    }
                )
            )
        elif session.id in unplaced:
            sessions.append(
                session.model_copy(update={"original_room_id": None, "original_start_slot": None})
            )
        else:
            raise ValueError(f"{version.id} does not mention {session.id}")
    return scenario.model_copy(update={"sessions": sessions})
