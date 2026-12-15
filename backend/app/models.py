"""Typed request and response models. This module is the API contract."""

from __future__ import annotations

from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field


class APIModel(BaseModel):
    model_config = ConfigDict(extra="forbid")


class Room(APIModel):
    id: str
    name: str
    capacity: int = Field(ge=0)
    features: list[str]


class AvailabilityWindow(APIModel):
    start_slot: int
    end_slot: int


class Speaker(APIModel):
    id: str
    name: str
    availability: list[AvailabilityWindow]


class Session(APIModel):
    id: str
    title: str
    speaker_ids: list[str]
    duration_slots: int = Field(ge=1)
    attendees: int = Field(ge=0)
    required_features: list[str]
    original_room_id: str | None = None
    original_start_slot: int | None = None


class Closure(APIModel):
    room_id: str
    start_slot: int
    end_slot: int


class Scenario(APIModel):
    id: str
    name: str
    seed: int
    slot_minutes: int = Field(ge=1)
    day_start_label: str
    day_start_slot: int = 0
    day_end_slot: int
    cutoff_slot: int
    rooms: list[Room]
    speakers: list[Speaker]
    sessions: list[Session]
    closure: Closure | None = None
    notes: str = ""
    parameters: dict[str, Any] = Field(default_factory=dict)


class Assignment(APIModel):
    session_id: str
    room_id: str
    start_slot: int


class RepairRequest(APIModel):
    version_id: str
    scenario_id: str
    closure: Closure | None = None
    cutoff_slot: int | None = None
    time_limit_seconds: float = 2.0


class StageReport(APIModel):
    name: str
    status: Literal["optimal", "feasible", "infeasible", "unknown"]
    value: int | None
    limit_seconds: float
    elapsed_ms: int


class PlacementLabel(str):
    CHOSEN = "chosen_assignment"
    VIOLATION = "constraint_violation"
    CANDIDATE = "candidate_considered"


class Violation(APIModel):
    code: str
    message: str
    session_id: str | None = None
    room_id: str | None = None
    other_session_id: str | None = None
    feature: str | None = None
    start_slot: int | None = None


class AlternatePlacement(APIModel):
    session_id: str
    room_id: str
    start_slot: int
    label: Literal["chosen_assignment", "constraint_violation", "candidate_considered"]
    violations: list[Violation] = Field(default_factory=list)
    facts: list[str] = Field(default_factory=list)


class ViolationTally(APIModel):
    code: str
    count: int


class SessionChange(APIModel):
    session_id: str
    original: Assignment | None
    repaired: Assignment | None
    room_changed: bool
    start_changed: bool
    time_displacement_slots: int | None
    unplaced: bool
    alternates: list[AlternatePlacement] = Field(default_factory=list)
    other_violation_counts: list[ViolationTally] = Field(default_factory=list)
    other_candidate_count: int = 0


class LockedConflict(APIModel):
    session_id: str
    room_id: str
    start_slot: int
    end_slot: int
    closure_start_slot: int
    closure_end_slot: int
    message: str


class Summary(APIModel):
    sessions_placed: int
    sessions_unplaced: int
    assignments_changed: int
    room_changes: int
    time_changes: int
    total_time_displacement_slots: int
    locked_conflicts: int


class RepairResponse(APIModel):
    repair_id: str
    base_version_id: str
    scenario_id: str
    status: Literal["optimal", "feasible", "infeasible", "unknown"]
    proven_optimal: bool
    stages: list[StageReport]
    assignments: list[Assignment]
    changes: list[SessionChange]
    unplaced_session_ids: list[str]
    locked_conflicts: list[LockedConflict]
    hard_violations: list[Violation]
    summary: Summary
    elapsed_ms: int
    seed: int
    parameters: dict[str, Any] = Field(default_factory=dict)


class ScheduleVersion(APIModel):
    id: str
    scenario_id: str
    number: int
    kind: Literal["original", "repair"]
    parent_id: str | None = None
    base_version_id: str | None = None
    assignments: list[Assignment]
    unplaced_session_ids: list[str] = Field(default_factory=list)
    published: bool
    label: str


class ScenarioResponse(APIModel):
    scenario: Scenario
    published_version: ScheduleVersion
    versions: list[ScheduleVersion]


class PublishRequest(APIModel):
    repair_id: str
    base_version_id: str


class ResetRequest(APIModel):
    scenario_id: str = "northline"


class PublishResponse(APIModel):
    version: ScheduleVersion


class ApiError(APIModel):
    error: str
    message: str
    base_version_id: str | None = None
    current_version_id: str | None = None


class SolverResult(APIModel):
    status: Literal["optimal", "feasible", "infeasible", "unknown"]
    proven_optimal: bool
    stages: list[StageReport]
    assignments: list[Assignment]
    unplaced_session_ids: list[str]
    elapsed_ms: int
    method: Literal["cp-sat", "greedy"]
