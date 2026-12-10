# Source this file in EVERY terminal:  source ~/mlops-lab03/env.sh
export MLOPS_LAB_HOME="$HOME/mlops-lab03"
export AIRFLOW_HOME="$MLOPS_LAB_HOME/airflow_home"
export AIRFLOW__CORE__LOAD_EXAMPLES=False
export PYTHONPATH="$AIRFLOW_HOME/dags:$PYTHONPATH"
source "$MLOPS_LAB_HOME/.venv/bin/activate"
