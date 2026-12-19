"""Write a Markdown summary of the model registry: shown on the page of a GitHub Actions
run (file $GITHUB_STEP_SUMMARY), or printed when run locally."""
import os

from mlflow import MlflowClient
from mlflow.exceptions import MlflowException

MODEL_NAME = "iris-classifier"


def main():
    client = MlflowClient()
    lines = ["## Model registry: iris-classifier", "",
             "| Alias | Version | Algorithm | Data | Test accuracy | Status |", "|---|---|---|---|---|---|"]
    for alias in ("champion", "challenger", "previous"):
        try:
            version = client.get_model_version_by_alias(MODEL_NAME, alias)
        except MlflowException:
            continue
        run = client.get_run(version.run_id)
        accuracy = run.data.metrics.get("test_accuracy")
        lines.append(f"| {alias} | {version.version} | {run.data.params.get('model_type')} | "
                     f"{run.data.params.get('data_source', 'iris')} | "
                     f"{accuracy:.3f} | {version.tags.get('validation_status', '')} |")
    text = "\n".join(lines) + "\n"
    target = os.getenv("GITHUB_STEP_SUMMARY")
    if target:
        with open(target, "a", encoding="utf-8") as handle:
            handle.write(text)
    print(text)


if __name__ == "__main__":
    main()
