from fastapi.testclient import TestClient
from app.hosted import hosted


def test_independent_visitors():
    with TestClient(hosted()) as client:
        assert client.get("/api/health").json()["ok"]
        assert client.get("/api/scenario").status_code == 400
        a, b = ({"X-Demo-Session": k * 32} for k in "ab")
        head = client.get("/api/scenario", headers=a).json()["published_version"]
        body = {"version_id": head["id"], "scenario_id": "northline"}
        repair = client.post("/api/repairs", headers=a, json=body).json()
        assert repair["proven_optimal"] and not repair["hard_violations"]
        assert client.post("/api/repairs", headers=a, json=body).json()["repair_id"] != repair["repair_id"]
        draft = {"repair_id": repair["repair_id"], "base_version_id": head["id"]}
        assert client.post("/api/versions", headers=b, json=draft).status_code == 404
        assert client.post("/api/versions", headers=a, json=draft).status_code == 200
        assert client.post("/api/versions", headers=a, json=draft).status_code == 409
        assert client.get("/api/scenario", headers=b).json()["published_version"]["number"] == 1
        client.post("/api/scenario/reset", headers=b, json={"scenario_id": "northline"})
        assert client.get("/api/scenario", headers=a).json()["published_version"]["number"] == 2
