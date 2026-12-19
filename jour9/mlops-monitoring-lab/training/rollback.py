"""Move the "champion" alias back to the "previous" version (or to --to-version N).

After this, restart the model service so that its pods load the champion again:
    kubectl -n iris rollout restart deployment/model-service
"""
import argparse
import sys

from mlflow import MlflowClient
from mlflow.exceptions import MlflowException

MODEL_NAME = "iris-classifier"


def main(argv=None):
    parser = argparse.ArgumentParser(description="Roll the champion alias back")
    parser.add_argument("--to-version", help="version to restore (default: alias 'previous')")
    args = parser.parse_args(argv)

    client = MlflowClient()
    try:
        current = client.get_model_version_by_alias(MODEL_NAME, "champion")
        target = args.to_version or client.get_model_version_by_alias(MODEL_NAME, "previous").version
    except MlflowException as exc:
        print(f"Rollback impossible: {exc}")
        return 1

    client.set_registered_model_alias(MODEL_NAME, "champion", target)
    client.set_registered_model_alias(MODEL_NAME, "previous", current.version)
    client.set_model_version_tag(MODEL_NAME, current.version, "validation_status", "rolled_back")
    client.set_model_version_tag(MODEL_NAME, target, "validation_status", "approved")
    print(f"'champion' moved from version {current.version} to version {target}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
