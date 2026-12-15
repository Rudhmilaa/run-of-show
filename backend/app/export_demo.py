"""Generate the two public walkthroughs using an isolated database."""
import json
from pathlib import Path
from tempfile import TemporaryDirectory

from fastapi.testclient import TestClient
from app.main import create_app


def export(directory: Path):
    with TestClient(create_app(directory / "demo.db")) as client:
        catalog = client.get("/api/scenarios").raise_for_status().json()
        results = {}
        for item in catalog:
            key = item["id"]
            initial = client.get("/api/scenario", params={"id": key}).raise_for_status().json()
            version = initial["published_version"]["id"]
            repair = client.post("/api/repairs", json={
                "scenario_id": key, "version_id": version,
                "closure": initial["scenario"]["closure"], "time_limit_seconds": 5,
            }).raise_for_status().json()
            if repair["hard_violations"] or not repair["proven_optimal"]:
                raise ValueError(f"Invalid repair for {key}")
            request = {"repair_id": repair["repair_id"], "base_version_id": version}
            published = client.post("/api/versions", json=request).raise_for_status().json()
            conflict = client.post("/api/versions", json=request)
            if conflict.status_code != 409:
                raise ValueError("Expected stale version")
            results[key] = dict(initial=initial, repair=repair, published=published,
                                stale=conflict.json()["message"])
        destination = Path(__file__).resolve().parents[2] / "frontend/public/demo.json"
        destination.parent.mkdir(exist_ok=True)
        destination.write_text(json.dumps(dict(catalog=catalog, results=results)))


if __name__ == "__main__":
    with TemporaryDirectory() as tmp:
        export(Path(tmp))
