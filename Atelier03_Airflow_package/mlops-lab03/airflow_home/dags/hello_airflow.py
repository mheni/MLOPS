"""Dag 'hello_airflow': first Dag of Atelier 03."""
import pendulum
from airflow.providers.standard.operators.bash import BashOperator
from airflow.sdk import dag, task


@dag(
    dag_id="hello_airflow",
    schedule=None,                      # manual runs only
    start_date=pendulum.datetime(2026, 1, 1, tz="UTC"),
    catchup=False,
    tags=["atelier03"],
)
def hello_airflow():
    say_hello = BashOperator(task_id="say_hello", bash_command="echo 'Bonjour depuis Airflow' && date")

    @task
    def produce() -> int:
        import sys
        print(f"Python {sys.version}")
        return 42

    @task
    def consume(value: int) -> None:
        print(f"Valeur recue via XCom : {value}")

    say_hello >> consume(produce())


hello_airflow()
