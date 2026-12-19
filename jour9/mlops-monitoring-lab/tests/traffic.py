"""Send prediction requests to the application, with or without DATA DRIFT.

Usage:
    python tests/traffic.py --mode normal --count 300
    python tests/traffic.py --mode drift --count 300
    python tests/traffic.py --mode drift --strength 0.5 --count 300     # milder drift

Modes:
    normal : flowers drawn from the Iris dataset (tests/iris.csv): same population as the training set
    drift  : "new supplier" scenario: petals longer (+1.2 cm) and wider (+0.5 cm), times --strength
The target is BASE_URL (default http://localhost:30080), like smoke_test.py.
Standard library only.
"""
import argparse
import csv
import json
import os
import random
import time
import urllib.error
import urllib.request
from collections import Counter
from pathlib import Path

FEATURES = ["sepal_length", "sepal_width", "petal_length", "petal_width"]
SHIFT = {"petal_length": 1.2, "petal_width": 0.5}


def load_flowers():
    with open(Path(__file__).with_name("iris.csv"), encoding="utf-8") as handle:
        return [{name: float(row[name]) for name in FEATURES} for row in csv.DictReader(handle)]


def make_flower(rng, flowers, mode="normal", strength=1.0):
    """One measurement: a real flower + tiny measurement noise (+ a shift in drift mode)."""
    base = rng.choice(flowers)
    flower = {name: base[name] + rng.gauss(0, 0.05) for name in FEATURES}
    if mode == "drift":
        for name, delta in SHIFT.items():
            flower[name] += delta * strength
    return {name: round(max(0.1, value), 1) for name, value in flower.items()}


def send(url, flower):
    request = urllib.request.Request(url, data=json.dumps(flower).encode(), method="POST",
                                     headers={"Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(request, timeout=10) as response:
            return response.status, json.loads(response.read()).get("prediction")
    except urllib.error.HTTPError as error:
        return error.code, None
    except (urllib.error.URLError, TimeoutError, ConnectionError):
        return 0, None


def main():
    parser = argparse.ArgumentParser(description="Prediction traffic generator")
    parser.add_argument("--mode", choices=["normal", "drift"], default="normal")
    parser.add_argument("--strength", type=float, default=1.0, help="drift strength (0 = none, 1 = full)")
    parser.add_argument("--count", type=int, default=300)
    parser.add_argument("--rate", type=float, default=5.0, help="requests per second")
    parser.add_argument("--seed", type=int, default=None)
    args = parser.parse_args()

    url = os.getenv("BASE_URL", "http://localhost:30080").rstrip("/") + "/api/predict"
    rng, flowers = random.Random(args.seed), load_flowers()
    predictions, statuses = Counter(), Counter()
    print(f"{args.count} requests, mode={args.mode}, strength={args.strength}, {args.rate}/s -> {url}")
    for index in range(1, args.count + 1):
        status, label = send(url, make_flower(rng, flowers, args.mode, args.strength))
        statuses[status] += 1
        if label:
            predictions[label] += 1
        if index % 50 == 0 or index == args.count:
            print(f"  {index:4d} sent | HTTP {dict(statuses)} | predictions {dict(predictions)}", flush=True)
        time.sleep(1 / args.rate)


if __name__ == "__main__":
    main()
