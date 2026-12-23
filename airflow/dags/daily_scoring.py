"""DAG 2: daily_scoring. Every day: score the new customers, then check them for drift.

    batch_score   src/batch_score.py --date {{ ds }}: champion from MLflow -> predictions table
    check_drift   src/drift.py --date {{ ds }}: PSI per feature vs training data -> drift_daily

{{ ds }} is the run's date (YYYY-MM-DD), so each run works on its own day's file.
catchup=True with a start and end date: when unpaused, Airflow creates one run for every
day from 1 to 14 November and works through them in order (max_active_runs=1). That is a
backfill: two weeks of "nightly" jobs in a couple of minutes.
"""

import sys
from datetime import datetime, timedelta
from pathlib import Path

from airflow import DAG
from airflow.providers.standard.operators.bash import BashOperator

REPO = Path(__file__).resolve().parents[2]
PY = sys.executable

with DAG(
    dag_id="daily_scoring",
    start_date=datetime(2026, 11, 1),
    end_date=datetime(2026, 11, 14),
    schedule="@daily",
    catchup=True,
    max_active_runs=1,
    default_args={"retries": 1, "retry_delay": timedelta(seconds=20)},
    tags=["mlops", "churn"],
):
    score = BashOperator(
        task_id="batch_score",
        bash_command=f"cd {REPO} && {PY} src/batch_score.py --date {{{{ ds }}}}",
    )
    drift = BashOperator(
        task_id="check_drift",
        bash_command=f"cd {REPO} && {PY} src/drift.py --date {{{{ ds }}}}",
    )

    score >> drift
