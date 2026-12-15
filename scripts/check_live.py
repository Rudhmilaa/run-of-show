"""Exercise real repairs in two independent sessions against a hosted service."""
import json
import secrets
import sys
from urllib.request import Request, urlopen

base = sys.argv[1].rstrip("/")
a, b = secrets.token_hex(16), secrets.token_hex(16)


def call(session, path, body=None):
    request = Request(base + "/api/" + path, headers={
        "X-Demo-Session": session, "Content-Type": "application/json",
    }, data=json.dumps(body).encode() if body else None)
    with urlopen(request, timeout=30) as response:
        return json.load(response)


with urlopen(base + "/") as page:
    assert b'id="root"' in page.read()
head = call(a, "scenario")["published_version"]
payload = {"version_id": head["id"], "scenario_id": "northline"}
draft = call(a, "repairs", payload)
assert draft["repair_id"] != call(a, "repairs", payload)["repair_id"]
assert draft["summary"]["assignments_changed"] == 3 and not draft["hard_violations"]
version = call(a, "versions", {"repair_id": draft["repair_id"], "base_version_id": head["id"]})
assert version["version"]["number"] == 2
assert call(b, "scenario")["published_version"]["number"] == 1
assert call(a, "scenario")["published_version"]["number"] == 2
print("Two live solves and isolated publish passed")
