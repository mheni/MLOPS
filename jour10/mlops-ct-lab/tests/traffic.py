"""Send prediction requests to the application, with or without DATA DRIFT,
and (optionally) the TRUE species of some flowers, as an expert would do later.

Usage:
    python tests/traffic.py --mode normal --count 300
    python tests/traffic.py --mode drift --count 400 --feedback-rate 0.5
    python tests/traffic.py --mode drift --strength 0.5 --count 300     # milder drift

Modes:
    normal : flowers drawn from the Iris dataset (tests/iris.csv): same population as the training set
    drift  : "new supplier" scenario: petals longer (+1.2 cm) and wider (+0.5 cm), times --strength
--feedback-rate: share of the predictions for which the true species is sent to
POST /api/feedback (0 = none, 1 = all). In drift mode the species does NOT change:
the "new supplier" grows bigger flowers of the same species.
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
    """List of (measurements, species) for the 150 flowers of the Iris dataset."""
    with open(Path(__file__).with_name("iris.csv"), encoding="utf-8") as handle:
        return [({name: float(row[name]) for name in FEATURES}, row["species"]) for row in csv.DictReader(handle)]


def make_flower(rng, flowers, mode="normal", strength=1.0):
    """One measurement (a real flower + tiny noise, + a shift in drift mode) and its true species."""
    base, species = rng.choice(flowers)
    flower = {name: base[name] + rng.gauss(0, 0.05) for name in FEATURES}
    if mode == "drift":
        for name, delta in SHIFT.items():
            flower[name] += delta * strength
    return {name: round(max(0.1, value), 1) for name, value in flower.items()}, species


def post(url, payload):
    request = urllib.request.Request(url, data=json.dumps(payload).encode(), method="POST",
                                     headers={"Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(request, timeout=10) as response:
            return response.status, json.loads(response.read())
    except urllib.error.HTTPError as error:
        return error.code, {}
    except (urllib.error.URLError, TimeoutError, ConnectionError):
        return 0, {}


def main():
    parser = argparse.ArgumentParser(description="Prediction traffic generator")
    parser.add_argument("--mode", choices=["normal", "drift"], default="normal")
    parser.add_argument("--strength", type=float, default=1.0, help="drift strength (0 = none, 1 = full)")
    parser.add_argument("--count", type=int, default=300)
    parser.add_argument("--rate", type=float, default=5.0, help="requests per second")
    parser.add_argument("--feedback-rate", type=float, default=0.0, help="share of predictions labelled (0 to 1)")
    parser.add_argument("--seed", type=int, default=None)
    args = parser.parse_args()

    base_url = os.getenv("BASE_URL", "http://localhost:30080").rstrip("/")
    rng, flowers = random.Random(args.seed), load_flowers()
    predictions, statuses, feedback = Counter(), Counter(), Counter()
    print(f"{args.count} requests, mode={args.mode}, strength={args.strength}, "
          f"feedback={args.feedback_rate:.0%}, {args.rate}/s -> {base_url}")
    for index in range(1, args.count + 1):
        flower, species = make_flower(rng, flowers, args.mode, args.strength)
        status, body = post(f"{base_url}/api/predict", flower)
        statuses[status] += 1
        if body.get("prediction"):
            predictions[body["prediction"]] += 1
            if rng.random() < args.feedback_rate:
                post(f"{base_url}/api/feedback", {"id": body["id"], "true_label": species})
                feedback["correct" if body["prediction"] == species else "wrong"] += 1
        if index % 50 == 0 or index == args.count:
            labelled = sum(feedback.values())
            accuracy = f" | observed accuracy {feedback['correct'] / labelled:.0%} on {labelled}" if labelled else ""
            print(f"  {index:4d} sent | HTTP {dict(statuses)} | predictions {dict(predictions)}{accuracy}", flush=True)
        time.sleep(1 / args.rate)


if __name__ == "__main__":
    main()
