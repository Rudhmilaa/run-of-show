"""SQLite versions of a published schedule and unpublished repair drafts."""

from __future__ import annotations

import sqlite3
import threading
from pathlib import Path

from app.models import Assignment, RepairResponse, ScheduleVersion, Scenario
from app.scenarios import load_scenario, original_assignments, scenario_at_version
from app.validator import validate

DEFAULT_DB = Path(__file__).resolve().parents[1] / "data" / "runofshow.db"


class StaleVersion(Exception):
    def __init__(self, base_version_id: str, current_version_id: str):
        self.base_version_id = base_version_id
        self.current_version_id = current_version_id
        super().__init__(base_version_id)


class NotFound(Exception):
    def __init__(self, message: str):
        self.message = message
        super().__init__(message)


class InvalidRepair(Exception):
    def __init__(self, messages: list[str]):
        self.messages = messages
        super().__init__("; ".join(messages))


class Database:
    def __init__(self, path: Path | None = None):
        self.path = path or DEFAULT_DB
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self._lock = threading.Lock()
        with self._connect() as connection:
            connection.executescript(
                """
                CREATE TABLE IF NOT EXISTS scenarios (
                    id TEXT PRIMARY KEY,
                    payload TEXT NOT NULL
                );
                CREATE TABLE IF NOT EXISTS versions (
                    id TEXT PRIMARY KEY,
                    scenario_id TEXT NOT NULL,
                    number INTEGER NOT NULL,
                    kind TEXT NOT NULL,
                    parent_id TEXT,
                    base_version_id TEXT,
                    assignments TEXT NOT NULL,
                    unplaced TEXT NOT NULL,
                    published INTEGER NOT NULL,
                    label TEXT NOT NULL
                );
                CREATE TABLE IF NOT EXISTS repairs (
                    id TEXT PRIMARY KEY,
                    scenario_id TEXT NOT NULL,
                    base_version_id TEXT NOT NULL,
                    payload TEXT NOT NULL,
                    published_version_id TEXT
                );
                """
            )

    def _connect(self) -> sqlite3.Connection:
        connection = sqlite3.connect(self.path, check_same_thread=False)
        connection.row_factory = sqlite3.Row
        return connection

    def seed_if_empty(self) -> None:
        with self._lock, self._connect() as connection:
            for scenario_id in ("northline", "over-capacity"):
                scenario = load_scenario(scenario_id)
                connection.execute(
                    "INSERT INTO scenarios (id, payload) VALUES (?, ?) "
                    "ON CONFLICT(id) DO UPDATE SET payload = excluded.payload",
                    (scenario.id, scenario.model_dump_json()),
                )
                row = connection.execute(
                    "SELECT id FROM versions WHERE scenario_id = ? AND published = 1 LIMIT 1",
                    (scenario.id,),
                ).fetchone()
                if row is None:
                    self._insert_original(connection, scenario)

    def _insert_original(self, connection: sqlite3.Connection, scenario: Scenario) -> None:
        version_id = f"ver_{scenario.id}_1"
        assignments = original_assignments(scenario)
        connection.execute(
            """
            INSERT INTO versions (
                id, scenario_id, number, kind, parent_id, base_version_id,
                assignments, unplaced, published, label
            ) VALUES (?, ?, 1, 'original', NULL, NULL, ?, '[]', 1, ?)
            """,
            (
                version_id,
                scenario.id,
                _dump_assignments(assignments),
                "Published schedule",
            ),
        )

    def published_head(self, scenario_id: str) -> ScheduleVersion:
        with self._lock, self._connect() as connection:
            row = connection.execute(
                """
                SELECT * FROM versions
                WHERE scenario_id = ? AND published = 1
                ORDER BY number DESC LIMIT 1
                """,
                (scenario_id,),
            ).fetchone()
        if row is None:
            raise NotFound(f"No published schedule for {scenario_id}.")
        return _version_from_row(row)

    def list_versions(self, scenario_id: str) -> list[ScheduleVersion]:
        with self._lock, self._connect() as connection:
            rows = connection.execute(
                "SELECT * FROM versions WHERE scenario_id = ? ORDER BY number",
                (scenario_id,),
            ).fetchall()
        return [_version_from_row(row) for row in rows]

    def get_version(self, version_id: str) -> ScheduleVersion:
        with self._lock, self._connect() as connection:
            row = connection.execute("SELECT * FROM versions WHERE id = ?", (version_id,)).fetchone()
        if row is None:
            raise NotFound(f"Version {version_id} was not found.")
        return _version_from_row(row)

    def save_repair(self, repair: RepairResponse) -> None:
        with self._lock, self._connect() as connection:
            connection.execute(
                """
                INSERT INTO repairs (id, scenario_id, base_version_id, payload, published_version_id)
                VALUES (?, ?, ?, ?, NULL)
                """,
                (repair.repair_id, repair.scenario_id, repair.base_version_id, repair.model_dump_json()),
            )

    def get_repair(self, repair_id: str) -> RepairResponse:
        with self._lock, self._connect() as connection:
            row = connection.execute("SELECT payload FROM repairs WHERE id = ?", (repair_id,)).fetchone()
        if row is None:
            raise NotFound(f"Repair {repair_id} was not found.")
        return RepairResponse.model_validate_json(row["payload"])

    def publish(self, repair_id: str, base_version_id: str) -> ScheduleVersion:
        with self._lock, self._connect() as connection:
            row = connection.execute("SELECT * FROM repairs WHERE id = ?", (repair_id,)).fetchone()
            if row is None:
                raise NotFound(f"Repair {repair_id} was not found.")
            repair = RepairResponse.model_validate_json(row["payload"])
            head = connection.execute(
                """
                SELECT * FROM versions
                WHERE scenario_id = ? AND published = 1
                ORDER BY number DESC LIMIT 1
                """,
                (repair.scenario_id,),
            ).fetchone()
            if head is None:
                raise NotFound(f"No published schedule for {repair.scenario_id}.")
            current_id = head["id"]
            if repair.base_version_id != base_version_id or current_id != base_version_id or row["published_version_id"]:
                raise StaleVersion(base_version_id, current_id)
            scenario = scenario_at_version(load_scenario(repair.scenario_id), _version_from_row(head))
            violations = validate(scenario, repair.assignments)
            if violations or repair.status not in {"optimal", "feasible"}:
                messages = [item.message for item in violations] or [
                    f"Repair status is {repair.status}, so it cannot be published."
                ]
                raise InvalidRepair(messages)
            number = int(head["number"]) + 1
            version_id = f"ver_{repair.scenario_id}_{number}"
            connection.execute(
                """
                INSERT INTO versions (
                    id, scenario_id, number, kind, parent_id, base_version_id,
                    assignments, unplaced, published, label
                ) VALUES (?, ?, ?, 'repair', ?, ?, ?, ?, 1, ?)
                """,
                (
                    version_id,
                    repair.scenario_id,
                    number,
                    current_id,
                    base_version_id,
                    _dump_assignments(repair.assignments),
                    _dump_ids(repair.unplaced_session_ids),
                    f"Published repair {number}",
                ),
            )
            connection.execute(
                "UPDATE repairs SET published_version_id = ? WHERE id = ?",
                (version_id, repair_id),
            )
        return self.get_version(version_id)

    def reset(self, scenario_id: str) -> ScheduleVersion:
        with self._lock, self._connect() as connection:
            scenario = load_scenario(scenario_id)
            connection.execute(
                "INSERT INTO scenarios (id, payload) VALUES (?, ?) "
                "ON CONFLICT(id) DO UPDATE SET payload = excluded.payload",
                (scenario.id, scenario.model_dump_json()),
            )
            connection.execute("DELETE FROM repairs WHERE scenario_id = ?", (scenario.id,))
            connection.execute("DELETE FROM versions WHERE scenario_id = ?", (scenario.id,))
            self._insert_original(connection, scenario)
        return self.published_head(scenario_id)


def _dump_assignments(assignments: list[Assignment]) -> str:
    return "[" + ",".join(item.model_dump_json() for item in assignments) + "]"


def _dump_ids(ids: list[str]) -> str:
    import json

    return json.dumps(ids)


def _version_from_row(row: sqlite3.Row) -> ScheduleVersion:
    import json

    return ScheduleVersion(
        id=row["id"],
        scenario_id=row["scenario_id"],
        number=row["number"],
        kind=row["kind"],
        parent_id=row["parent_id"],
        base_version_id=row["base_version_id"],
        assignments=[Assignment.model_validate(item) for item in json.loads(row["assignments"])],
        unplaced_session_ids=json.loads(row["unplaced"]),
        published=bool(row["published"]),
        label=row["label"],
    )
