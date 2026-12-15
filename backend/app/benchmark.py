"""Compare CP-SAT and the greedy baseline on the seeded scenarios."""

from __future__ import annotations

import json
from pathlib import Path
from time import perf_counter

from app.explain import explain
from app.greedy import greedy
from app.scenarios import load_scenario
from app.solver import solve
from app.validator import validate

REPORT_PATH = Path(__file__).resolve().parents[1] / "benchmarks" / "last_result.json"


def _row(scenario, method: str, result, hard_violations, summary) -> dict:
    closure = None
    if scenario.closure is not None:
        closure = scenario.closure.model_dump()
    return {
        "scenario_id": scenario.id,
        "seed": scenario.seed,
        "parameters": scenario.parameters,
        "cutoff_slot": scenario.cutoff_slot,
        "closure": closure,
        "slot_minutes": scenario.slot_minutes,
        "method": method,
        "status": result.status,
        "proven_optimal": result.proven_optimal,
        "hard_violations": len(hard_violations),
        "unplaced": summary.sessions_unplaced,
        "unplaced_session_ids": result.unplaced_session_ids,
        "changed": summary.assignments_changed,
        "room_changes": summary.room_changes,
        "time_changes": summary.time_changes,
        "displacement_slots": summary.total_time_displacement_slots,
        "elapsed_ms": result.elapsed_ms,
    }


def run(time_limit_seconds: float = 2.0) -> list[dict]:
    rows: list[dict] = []
    for scenario_id in ("northline", "over-capacity"):
        scenario = load_scenario(scenario_id)
        for method, fn in (("cp-sat", solve), ("greedy", greedy)):
            started = perf_counter()
            if method == "cp-sat":
                result = fn(scenario, time_limit_seconds=time_limit_seconds)
            else:
                result = fn(scenario)
            if result.elapsed_ms == 0:
                result = result.model_copy(update={"elapsed_ms": int(round((perf_counter() - started) * 1000))})
            _changes, summary, _conflicts, hard = explain(scenario, result.assignments)
            # Prefer the independent validator count even if explain also ran it.
            hard = validate(scenario, result.assignments)
            rows.append(_row(scenario, method, result, hard, summary))
    return rows


def main() -> int:
    rows = run()
    REPORT_PATH.parent.mkdir(parents=True, exist_ok=True)
    REPORT_PATH.write_text(json.dumps(rows, indent=2) + "\n")
    for row in rows:
        closure = row["closure"]
        closure_text = "none" if closure is None else f"{closure['room_id']}[{closure['start_slot']},{closure['end_slot']})"
        print(
            f"scenario={row['scenario_id']} seed={row['seed']} cutoff_slot={row['cutoff_slot']} "
            f"closure={closure_text} slot_minutes={row['slot_minutes']}"
        )
        print(
            f"  method={row['method']} status={row['status']} proven_optimal={str(row['proven_optimal']).lower()} "
            f"hard_violations={row['hard_violations']} unplaced={row['unplaced']} "
            f"changed={row['changed']} room_changes={row['room_changes']} time_changes={row['time_changes']} "
            f"displacement_slots={row['displacement_slots']} elapsed_ms={row['elapsed_ms']}"
        )
    cp_sat_violations = sum(row["hard_violations"] for row in rows if row["method"] == "cp-sat")
    return 0 if cp_sat_violations == 0 else 1


if __name__ == "__main__":
    raise SystemExit(main())
