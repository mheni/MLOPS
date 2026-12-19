"""Smoke test of the whole stack (standard library only).

Usage:  python tests/smoke_test.py                                        # NodePort of the frontend
        BASE_URL=http://localhost:8080 python tests/smoke_test.py               # via kubectl port-forward
        BASE_URL=http://localhost:5001 SKIP_FRONTEND=1 python tests/smoke_test.py  # directly on the backend
In the cluster (Job), BASE_URL=http://frontend.
"""
import json
import os
import sys
import urllib.error
import urllib.request

BASE_URL = os.getenv("BASE_URL", "http://localhost:30080").rstrip("/")
CHECK_FRONTEND = os.getenv("SKIP_FRONTEND", "0") != "1"
FAILURES = []


def call(method, path, payload=None):
    data = json.dumps(payload).encode() if payload is not None else None
    req = urllib.request.Request(BASE_URL + path, data=data, method=method,
                                 headers={"Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=10) as resp:
            return resp.status, resp.read().decode()
    except urllib.error.HTTPError as err:
        return err.code, err.read().decode()


def check(name, condition, detail=""):
    print(f"[{'PASS' if condition else 'FAIL'}] {name} {detail}")
    if not condition:
        FAILURES.append(name)


def main() -> int:
    status, body = call("GET", "/api/health")
    check("health is OK", status == 200, f"-> {status} {body.strip()}")

    status, body = call("GET", "/api/stats")
    total_before = json.loads(body)["total"] if status == 200 else 0

    samples = {
        "setosa": {"sepal_length": 5.1, "sepal_width": 3.5, "petal_length": 1.4, "petal_width": 0.2},
        "versicolor": {"sepal_length": 6.0, "sepal_width": 2.9, "petal_length": 4.5, "petal_width": 1.5},
        "virginica": {"sepal_length": 6.9, "sepal_width": 3.1, "petal_length": 5.4, "petal_width": 2.1},
    }
    for expected, payload in samples.items():
        status, body = call("POST", "/api/predict", payload)
        label = json.loads(body).get("prediction") if status == 201 else None
        check(f"predict {expected}", status == 201 and label == expected, f"-> {status} {label}")

    status, body = call("POST", "/api/predict", {"sepal_length": -1})
    check("invalid input rejected", status == 400, f"-> {status} {body.strip()}")

    status, body = call("GET", "/api/stats")
    total_after = json.loads(body)["total"] if status == 200 else -1
    check("3 predictions stored in the database", total_after - total_before == 3,
          f"-> {total_before} then {total_after}")

    status, body = call("GET", "/api/history?limit=3")
    check("history returns 3 rows", status == 200 and len(json.loads(body)) == 3)

    if CHECK_FRONTEND:
        status, body = call("GET", "/")
        check("front-end page is served", status == 200 and "Iris classifier" in body)

    print("\nRESULT:", "ALL TESTS PASSED" if not FAILURES else f"{len(FAILURES)} FAILURE(S): {FAILURES}")
    return 1 if FAILURES else 0


if __name__ == "__main__":
    sys.exit(main())
