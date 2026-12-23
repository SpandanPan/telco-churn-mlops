"""DAG 1: train_pipeline. Get the data, train the candidates, crown the best one.

    pull_data     dvc pull: the exact data version the Git commit points at
    train         src/train.py: three models, every run logged to MLflow
    select_best   src/select_best.py: best roc_auc -> Model Registry @champion -> models/champion/

Triggered by hand (schedule=None). In production it could run weekly, or when drift is found.
"""

import sys
from datetime import datetime
from pathlib import Path

from airflow import DAG
from airflow.providers.standard.operators.bash import BashOperator

REPO = Path(__file__).resolve().parents[2]
PY = sys.executable  # the .venv Python that runs Airflow, so MLflow and scikit-learn match

with DAG(
    dag_id="train_pipeline",
    start_date=datetime(2026, 11, 1),
    schedule=None,
    catchup=False,
    tags=["mlops", "churn"],
):
    pull = BashOperator(task_id="pull_data", bash_command=f"cd {REPO} && dvc pull")
    train = BashOperator(task_id="train", bash_command=f"cd {REPO} && {PY} src/train.py")
    select = BashOperator(task_id="select_best", bash_command=f"cd {REPO} && {PY} src/select_best.py")

    pull >> train >> select
