"""Quality gate: promote the "challenger" model version to "champion" if it is good enough.

Rules (both must pass):
  1. challenger accuracy on the test set >= --min-accuracy
  2. challenger accuracy >= current champion accuracy (no regression)

On success: alias "champion" -> challenger, alias "previous" -> old champion (for rollback),
            tag validation_status=approved, exit code 0.
On failure: tag validation_status=rejected, champion unchanged, exit code 1
            (a CI/CD step that runs this script stops the pipeline).

Usage:  python promote.py --min-accuracy 0.9
        python promote.py --holdout-csv data/holdout.csv     # evaluate on recent production data
"""
import argparse
import sys

import mlflow.sklearn
from mlflow import MlflowClient
from mlflow.exceptions import MlflowException
from sklearn.metrics import accuracy_score

from iris_data import load_csv, load_splits

MODEL_NAME = "iris-classifier"


def get_version(client, alias):
    try:
        return client.get_model_version_by_alias(MODEL_NAME, alias)
    except MlflowException:
        return None


def evaluate(version, X_test, y_test):
    """Re-evaluate a registered version on the test set (do not trust logged metrics blindly)."""
    model = mlflow.sklearn.load_model(f"models:/{MODEL_NAME}/{version.version}")
    return accuracy_score(y_test, model.predict(X_test))


def main(argv=None):
    parser = argparse.ArgumentParser(description="Promote challenger to champion (quality gate)")
    parser.add_argument("--min-accuracy", type=float, default=0.9)
    parser.add_argument("--holdout-csv", help="evaluation data (default: the Iris test split)")
    args = parser.parse_args(argv)

    client = MlflowClient()
    # Champion AND challenger are evaluated on the SAME data. For retraining, this must be
    # RECENT production data: the question is "which model is better on today's flowers?"
    if args.holdout_csv:
        X_test, y_test = load_csv(args.holdout_csv)
        print(f"Evaluation data: {args.holdout_csv} ({len(y_test)} rows)")
    else:
        _, X_test, _, y_test = load_splits()

    challenger = get_version(client, "challenger")
    if challenger is None:
        print("No model version with alias 'challenger': run train.py first.")
        return 1
    champion = get_version(client, "champion")

    challenger_acc = evaluate(challenger, X_test, y_test)
    print(f"Challenger: version {challenger.version}, accuracy {challenger_acc:.3f}")

    reasons = []
    if challenger_acc < args.min_accuracy:
        reasons.append(f"accuracy {challenger_acc:.3f} < minimum {args.min_accuracy:.3f}")
    if champion is not None and champion.version != challenger.version:
        champion_acc = evaluate(champion, X_test, y_test)
        print(f"Champion:   version {champion.version}, accuracy {champion_acc:.3f}")
        if challenger_acc < champion_acc:
            reasons.append(f"accuracy {challenger_acc:.3f} < champion {champion_acc:.3f}")
    else:
        print("Champion:   none yet")

    if reasons:
        client.set_model_version_tag(MODEL_NAME, challenger.version, "validation_status", "rejected")
        print("REJECTED: " + "; ".join(reasons))
        return 1

    if champion is not None and champion.version != challenger.version:
        client.set_registered_model_alias(MODEL_NAME, "previous", champion.version)
    client.set_registered_model_alias(MODEL_NAME, "champion", challenger.version)
    client.set_model_version_tag(MODEL_NAME, challenger.version, "validation_status", "approved")
    print(f"APPROVED: version {challenger.version} is now 'champion'")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
