"""End-to-end queue verification against the Compose stack, using only stdlib.

Run after: docker compose up -d --build --wait db backend
This script starts/scales the worker and uses unique demo run IDs.
"""
import concurrent.futures
import json
import subprocess
import time
import uuid
from urllib.error import HTTPError
from urllib.request import Request, urlopen

BASE = "http://localhost:8000/api/v1"
RUN = uuid.uuid4().hex


def request(path, payload=None, key=None, expected=200):
    headers = {"Content-Type": "application/json"}
    if key:
        headers["Idempotency-Key"] = key
    data = json.dumps(payload).encode() if payload is not None else None
    try:
        with urlopen(Request(BASE + path, data=data, headers=headers), timeout=15) as response:
            assert response.status == expected, response.status
            return json.load(response)
    except HTTPError as exc:
        if exc.code != expected:
            raise
        return json.load(exc)


def payload(test_name):
    return {
        "test_name": test_name,
        "suite": "queue-smoke",
        "repo": "smoke",
        "run_id": RUN,
        "environment": "smoke-" + RUN,
        "evidence": {"http_calls": [{"url": "https://inventory.internal/inventory/123", "status": 503}]},
    }


def enqueue(data, suffix):
    return request("/failure-jobs", data, RUN + "-" + suffix, 202)


def wait_completed(job):
    deadline = time.monotonic() + 60
    while time.monotonic() < deadline:
        result = request("/failure-jobs/" + job["id"])
        if result["status"] == "completed":
            return request("/failures/" + job["incident_id"])
        assert result["status"] != "failed", result
        time.sleep(1)
    raise AssertionError("Job did not complete: " + job["id"])


def compose(*args):
    subprocess.run(["docker", "compose", *args], check=True)


def main():
    compose("stop", "worker")
    first_payload = payload("Inventory one")
    with concurrent.futures.ThreadPoolExecutor(max_workers=4) as pool:
        jobs = list(pool.map(lambda _: enqueue(first_payload, "one"), range(4)))
    first = jobs[0]
    assert all(job["id"] == first["id"] for job in jobs), jobs
    assert request("/failure-jobs/" + first["id"])["status"] == "queued"
    queued = request("/failures/" + first["incident_id"])
    assert queued["analysis"] is None and queued["job"]["status"] == "queued"
    assert len(request("/failures?environment=smoke-" + RUN)) == 1
    request("/failure-jobs", payload("Different payload"), RUN + "-one", 409)

    # Recreate the worker pool; the queued event must survive without a worker.
    compose("up", "-d", "--build", "--scale", "worker=2", "worker")
    analyzed = wait_completed(first)
    assert analyzed["analysis"]["category"] == "DEPENDENCY_FAILURE"
    assert analyzed["analysis"]["recommended_owner"] == "Inventory Platform"
    assert analyzed["analysis"]["previous_incidents"] == 0
    assert analyzed["job"]["attempts"] == 1

    # Multiple analysis revisions of the first incident must count as one.
    request("/failures/" + first["incident_id"] + "/reanalyze", {})
    request("/failures/" + first["incident_id"] + "/reanalyze", {})
    second = enqueue(payload("Inventory two"), "two")
    result = wait_completed(second)
    assert result["analysis"]["previous_incidents"] == 1, result
    assert result["analysis"]["historical_similarity"] >= 0.9

    # Category filtering must apply before the SQL limit.
    other = payload("Locator mismatch")
    other["evidence"] = {"exception": "locator.click: strict mode violation"}
    third = enqueue(other, "three")
    wait_completed(third)
    filtered = request("/failures?environment=smoke-" + RUN + "&category=DEPENDENCY_FAILURE&limit=1")
    assert len(filtered) == 1 and filtered[0]["id"] == second["incident_id"]

    # Existing synchronous clients still work.
    synchronous = request("/failures", payload("Synchronous compatibility"), expected=201)
    assert synchronous["analysis"]["category"] == "DEPENDENCY_FAILURE"
    assert synchronous["job"] is None
    print("PASS: concurrent idempotency, conflict detection, durable queued state, worker pool, owner routing, distinct history, filtering, synchronous API")


if __name__ == "__main__":
    main()
