"""Train an Iris classifier, track the run in MLflow and register a new model version.

The new version receives the alias "challenger". It does NOT go to production:
promote.py decides (quality gate).

Usage:
    python train.py --model logreg
    python train.py --model rf --n-estimators 200 --max-depth 3
    python train.py --model rf --no-register          # tracking only
    python train.py --model logreg --train-csv data/train.csv --holdout-csv data/holdout.csv
                                                      # production data (Atelier 09)

The MLflow server is given by the MLFLOW_TRACKING_URI environment variable.
"""
import argparse
import sys

import mlflow
import mlflow.sklearn
from mlflow import MlflowClient
from mlflow.models import infer_signature
from sklearn.ensemble import RandomForestClassifier
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import accuracy_score, f1_score

from iris_data import FEATURES, load_csv, load_splits

EXPERIMENT = "iris-classifier"
MODEL_NAME = "iris-classifier"


# MLflow saves scikit-learn models with "skops", a SAFE format (unlike pickle, loading a
# file cannot run arbitrary code). Types that skops does not trust by default must be
# listed explicitly: here, the internal tree structure of random forests.
TRUSTED_TYPES = {"rf": ["sklearn.tree._tree.Tree"], "logreg": None}


def build_model(args):
    if args.model == "rf":
        params = {"n_estimators": args.n_estimators, "max_depth": args.max_depth, "random_state": 42}
        return RandomForestClassifier(**params), params
    params = {"C": args.C, "max_iter": 1000, "random_state": 42}
    return LogisticRegression(**params), params


def parse_args(argv):
    parser = argparse.ArgumentParser(description="Train and register an Iris classifier")
    parser.add_argument("--model", choices=["rf", "logreg"], default="logreg")
    parser.add_argument("--n-estimators", type=int, default=100)
    parser.add_argument("--max-depth", type=int, default=None)
    parser.add_argument("--C", type=float, default=1.0)
    parser.add_argument("--no-register", action="store_true", help="track the run without registering")
    parser.add_argument("--train-csv", help="training data (from prepare_data.py) instead of the Iris dataset")
    parser.add_argument("--holdout-csv", help="evaluation data (from prepare_data.py)")
    args = parser.parse_args(argv)
    if bool(args.train_csv) != bool(args.holdout_csv):
        parser.error("--train-csv and --holdout-csv must be given together")
    return args


def load_data(args):
    if args.train_csv:
        X_train, y_train = load_csv(args.train_csv)
        X_test, y_test = load_csv(args.holdout_csv)
        return X_train, X_test, y_train, y_test, "production"
    return (*load_splits(), "iris")


def main(argv=None):
    args = parse_args(argv)
    X_train, X_test, y_train, y_test, data_source = load_data(args)
    model, params = build_model(args)

    mlflow.set_experiment(EXPERIMENT)
    with mlflow.start_run(run_name=f"{args.model}") as run:
        mlflow.log_param("model_type", type(model).__name__)
        mlflow.log_params(params)
        mlflow.log_params({"data_source": data_source, "train_rows": len(X_train), "test_rows": len(X_test)})
        if args.holdout_csv:
            mlflow.log_artifact(args.holdout_csv, "data")       # evaluation data, for traceability

        model.fit(X_train, y_train)
        predictions = model.predict(X_test)
        metrics = {
            "test_accuracy": accuracy_score(y_test, predictions),
            "test_f1_macro": f1_score(y_test, predictions, average="macro"),
        }
        mlflow.log_metrics(metrics)

        signature = infer_signature(X_train, model.predict(X_train))
        info = mlflow.sklearn.log_model(
            model,
            name="model",
            signature=signature,
            input_example=X_train[:3],
            skops_trusted_types=TRUSTED_TYPES[args.model],
            registered_model_name=None if args.no_register else MODEL_NAME,
        )

        # Reference data for drift monitoring (Atelier 08): the exact training set of this
        # model, stored WITH the run. The drift monitor downloads it for the current champion.
        header = ",".join(FEATURES + ["label"])
        rows = [",".join([*(f"{v:.2f}" for v in x), str(y)]) for x, y in zip(X_train, y_train)]
        mlflow.log_text("\n".join([header, *rows]) + "\n", "reference/train.csv")

        print(f"Run {run.info.run_id}: {type(model).__name__} {params}")
        print(f"Test accuracy: {metrics['test_accuracy']:.3f} | F1 macro: {metrics['test_f1_macro']:.3f}")

    if args.no_register:
        return None

    version = info.registered_model_version
    client = MlflowClient()
    client.set_model_version_tag(MODEL_NAME, version, "validation_status", "pending")
    client.set_registered_model_alias(MODEL_NAME, "challenger", version)
    print(f"Registered {MODEL_NAME} version {version} with alias 'challenger'")
    return version


if __name__ == "__main__":
    main(sys.argv[1:])
