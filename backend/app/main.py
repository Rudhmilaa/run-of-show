"""HTTP API for previewing and publishing a schedule repair."""

from __future__ import annotations

import uuid
from pathlib import Path

from fastapi import FastAPI, Depends, Request
from threading import BoundedSemaphore
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from app.db import DEFAULT_DB, Database, InvalidRepair, NotFound, StaleVersion
from app.explain import explain
from app.models import (
    ApiError,
    PublishRequest,
    PublishResponse,
    RepairRequest,
    RepairResponse,
    ResetRequest,
    ScenarioResponse,
)
from app.scenarios import fixture_ids, load_scenario, scenario_at_version
from app.solver import solve

OBJECTIVE = [
    "maximize_placed",
    "minimize_changes",
    "minimize_time_displacement",
    "minimize_room_changes",
    "stability_key",
]


def create_app(db_path: Path | None = None, *, sessions=None) -> FastAPI:
    app = FastAPI()
    slots = BoundedSemaphore(2)
    if sessions is None:
        app.state.db = Database(db_path or DEFAULT_DB)
        app.state.db.seed_if_empty()
        app.add_middleware(
            CORSMiddleware, allow_origins=["http://127.0.0.1:5173", "http://localhost:5173"],
            allow_methods=["*"], allow_headers=["*"],
        )

    def current_db(request: Request):
        if sessions is None:
            yield app.state.db
        else:
            with sessions.acquire(request.headers.get("x-demo-session", ""), request.method == "POST") as db:
                yield db

    @app.get("/api/health")
    def health():
        return {"ok": True}

    @app.get("/api/scenarios")
    def list_scenarios():
        return [{"id": scenario_id, "name": load_scenario(scenario_id).name} for scenario_id in fixture_ids()]

    @app.get("/api/scenario", response_model=ScenarioResponse)
    def get_scenario(id: str = "northline", database: Database = Depends(current_db)):
        try:
            scenario = load_scenario(id)
            published = database.published_head(id)
        except KeyError:
            return _error(404, "not_found", f"Scenario {id} was not found.")
        except NotFound as exc:
            return _error(404, "not_found", exc.message)
        return ScenarioResponse(
            scenario=scenario,
            published_version=published,
            versions=database.list_versions(id),
        )

    @app.post("/api/repairs", response_model=RepairResponse)
    def create_repair(body: RepairRequest, database: Database = Depends(current_db)):
        try:
            version = database.get_version(body.version_id)
            scenario = load_scenario(body.scenario_id)
        except NotFound as exc:
            return _error(404, "not_found", exc.message)
        except KeyError:
            return _error(404, "not_found", f"Scenario {body.scenario_id} was not found.")
        if version.scenario_id != body.scenario_id:
            return _error(422, "version_mismatch", "That version belongs to a different scenario.")
        try:
            working = scenario_at_version(scenario, version)
        except ValueError as exc:
            return _error(422, "version_mismatch", str(exc))
        updates = {}
        if body.closure is not None:
            updates["closure"] = body.closure
        if body.cutoff_slot is not None:
            updates["cutoff_slot"] = body.cutoff_slot
        if updates:
            working = working.model_copy(update=updates)
        limit = min(max(body.time_limit_seconds, 0.1), 10.0)
        if sessions is not None:
            limit = min(limit, 2.0)
        if not slots.acquire(blocking=False):
            return _error(503, "busy", "Both solvers are busy. Try again in a moment.")
        try:
            result = solve(working, time_limit_seconds=limit)
        finally:
            slots.release()
        changes, summary, conflicts, hard = explain(working, result.assignments)
        closure = working.closure.model_dump() if working.closure is not None else None
        repair = RepairResponse(
            repair_id=f"rep_{uuid.uuid4().hex[:12]}",
            base_version_id=version.id,
            scenario_id=working.id,
            status=result.status,
            proven_optimal=result.proven_optimal and not hard,
            stages=result.stages,
            assignments=result.assignments,
            changes=changes,
            unplaced_session_ids=result.unplaced_session_ids,
            locked_conflicts=conflicts,
            hard_violations=hard,
            summary=summary,
            elapsed_ms=result.elapsed_ms,
            seed=working.seed,
            parameters={
                "seed": working.seed,
                "scenario_id": working.id,
                "cutoff_slot": working.cutoff_slot,
                "closure": closure,
                "time_limit_seconds": limit,
                "slot_minutes": working.slot_minutes,
                "objective": OBJECTIVE,
                "num_search_workers": 1,
            },
        )
        database.save_repair(repair)
        return repair

    @app.get("/api/repairs/{repair_id}", response_model=RepairResponse)
    def get_repair(repair_id: str, database: Database = Depends(current_db)):
        try:
            return database.get_repair(repair_id)
        except NotFound as exc:
            return _error(404, "not_found", exc.message)

    @app.post("/api/versions", response_model=PublishResponse)
    def publish_version(body: PublishRequest, database: Database = Depends(current_db)):
        try:
            version = database.publish(body.repair_id, body.base_version_id)
        except NotFound as exc:
            return _error(404, "not_found", exc.message)
        except StaleVersion as exc:
            return JSONResponse(
                status_code=409,
                content=ApiError(
                    error="stale_version",
                    message=(
                        f"Repair was computed against {exc.base_version_id}, "
                        f"but the published version is {exc.current_version_id}."
                    ),
                    base_version_id=exc.base_version_id,
                    current_version_id=exc.current_version_id,
                ).model_dump(),
            )
        except InvalidRepair as exc:
            return _error(422, "invalid_repair", " ".join(exc.messages))
        return PublishResponse(version=version)

    @app.post("/api/scenario/reset", response_model=ScenarioResponse)
    def reset_scenario(body: ResetRequest, database: Database = Depends(current_db)):
        try:
            load_scenario(body.scenario_id)
        except KeyError:
            return _error(404, "not_found", f"Scenario {body.scenario_id} was not found.")
        database.reset(body.scenario_id)
        return get_scenario(body.scenario_id, database)

    return app


def _error(status_code: int, error: str, message: str) -> JSONResponse:
    return JSONResponse(status_code=status_code, content=ApiError(error=error, message=message).model_dump())


app = create_app()
