"""Dag 'movielens_training_pipeline': scheduled ML training pipeline on MovieLens."""
from datetime import timedelta
from pathlib import Path

import pendulum
from airflow.providers.standard.operators.bash import BashOperator
from airflow.providers.standard.operators.empty import EmptyOperator
from airflow.sdk import Param, dag, task

from ml_lab import movielens as ml


def alert_on_failure(context):
    """Failure callback: append a line to an alerts file (replace by e-mail/Slack in real life)."""
    ti = context["task_instance"]
    alerts = ml.lab_home() / "alerts.log"
    alerts.parent.mkdir(parents=True, exist_ok=True)
    with alerts.open("a", encoding="utf-8") as f:
        f.write(f"FAILED dag={ti.dag_id} task={ti.task_id} run={context['run_id']}\n")


@dag(
    dag_id="movielens_training_pipeline",
    description="Download, validate, prepare, train, evaluate and promote a MovieLens model",
    schedule="@daily",
    start_date=pendulum.datetime(2026, 1, 1, tz="UTC"),
    catchup=False,
    max_active_runs=1,
    default_args={
        "owner": "mlops-student",
        "retries": 2,
        "retry_delay": timedelta(seconds=20),
        "on_failure_callback": alert_on_failure,
    },
    params={
        "min_user_ratings": Param(20, type="integer", minimum=1, description="Minimum ratings per user"),
        "max_rmse": Param(1.10, type="number", description="Promotion threshold on test RMSE"),
        "simulate_failure": Param(False, type="boolean", description="Force a failure in validate_data"),
    },
    tags=["mlops", "movielens", "atelier03"],
)
def movielens_training_pipeline():
    home = ml.lab_home()

    @task
    def download_data() -> str:
        return ml.download_movielens(home / "data" / "raw")

    @task
    def validate_data(data_dir: str, params=None) -> dict:
        if params and params.get("simulate_failure"):
            raise RuntimeError("Simulated failure requested through the simulate_failure param")
        return ml.validate_movielens(data_dir)

    @task
    def prepare_data(data_dir: str, stats: dict, params=None) -> dict:
        print(f"Validated input: {stats}")
        return ml.prepare_dataset(data_dir, home / "data" / "processed",
                                  min_user_ratings=params["min_user_ratings"])

    @task
    def train_model(prep: dict, run_id=None) -> str:
        model_path = home / "models" / "runs" / f"{run_id}.json"
        return ml.train_bias_model(prep["train_path"], model_path)["model_path"]

    @task
    def evaluate_model(model_path: str, prep: dict) -> dict:
        return ml.evaluate_model(model_path, prep["test_path"])

    @task.branch
    def decide(metrics: dict, params=None) -> str:
        ok = ml.should_promote(metrics, params["max_rmse"])
        print(f"Metrics={metrics} -> promote={ok}")
        return "promote_model" if ok else "skip_promotion"

    @task
    def promote_model(model_path: str, metrics: dict) -> str:
        return ml.promote_model(model_path, metrics, home / "models" / "production")

    skip_promotion = EmptyOperator(task_id="skip_promotion")

    notify = BashOperator(
        task_id="notify",
        bash_command="echo 'Pipeline finished for logical date {{ ds }}'",
        trigger_rule="none_failed_min_one_success",
    )

    data_dir = download_data()
    stats = validate_data(data_dir)
    prep = prepare_data(data_dir, stats)
    model = train_model(prep)
    metrics = evaluate_model(model, prep)
    branch = decide(metrics)
    promoted = promote_model(model, metrics)
    branch >> [promoted, skip_promotion]
    [promoted, skip_promotion] >> notify


movielens_training_pipeline()
