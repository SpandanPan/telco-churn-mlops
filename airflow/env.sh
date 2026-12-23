# Sourced by the Makefile and airflow/ctl.sh. Sets up Airflow for this repo only.
# Usage from a terminal:   source airflow/env.sh   (then `airflow ...` commands work)

_ENV_DIR="$(cd "$(dirname "${BASH_SOURCE[0]:-$0}")" && pwd)"
export REPO="$(cd "$_ENV_DIR/.." && pwd)"

# Use the repo's virtual environment (Airflow, MLflow, DVC, scikit-learn, all in one).
if [ -d "$REPO/.venv/bin" ]; then
  export VIRTUAL_ENV="$REPO/.venv"
  export PATH="$REPO/.venv/bin:$PATH"
fi

export AIRFLOW_HOME="$REPO/airflow/home"
export AIRFLOW__CORE__DAGS_FOLDER="$REPO/airflow/dags"
export AIRFLOW__CORE__LOAD_EXAMPLES=False
export AIRFLOW__CORE__EXECUTOR=LocalExecutor
export AIRFLOW__CORE__PARALLELISM=4
export AIRFLOW__CORE__DAGS_ARE_PAUSED_AT_CREATION=True
export AIRFLOW__DATABASE__SQL_ALCHEMY_CONN="sqlite:///$AIRFLOW_HOME/airflow.db"

# Web UI and API on port 8090, no login (single-user workspace).
export AIRFLOW_PORT="${AIRFLOW_PORT:-8090}"
export AIRFLOW__API__HOST=0.0.0.0
export AIRFLOW__API__PORT="$AIRFLOW_PORT"
export AIRFLOW__API__BASE_URL="http://localhost:$AIRFLOW_PORT"
export AIRFLOW__CORE__EXECUTION_API_SERVER_URL="http://localhost:$AIRFLOW_PORT/execution/"
export AIRFLOW__CORE__SIMPLE_AUTH_MANAGER_ALL_ADMINS=True

# The DAG processor looks for new and changed files every 30 seconds.
export AIRFLOW__DAG_PROCESSOR__REFRESH_INTERVAL=30
export AIRFLOW__DAG_PROCESSOR__MIN_FILE_PROCESS_INTERVAL=30

# The repo root on the import path (tasks run the scripts in src/).
export PYTHONPATH="$REPO${PYTHONPATH:+:$PYTHONPATH}"

# A shared secret so the scheduler, workers and API server trust each other's tokens.
if [ -f "$AIRFLOW_HOME/.jwt_secret" ]; then
  export AIRFLOW__API_AUTH__JWT_SECRET="$(cat "$AIRFLOW_HOME/.jwt_secret")"
fi

# macOS: forked task processes crash without these (Objective-C fork safety, proxy lookups).
export OBJC_DISABLE_INITIALIZE_FORK_SAFETY=YES
export no_proxy='*'

export MLFLOW_DISABLE_TELEMETRY=true
export DO_NOT_TRACK=1
export PYTHONWARNINGS="ignore::UserWarning,ignore::DeprecationWarning,ignore::FutureWarning"

# Scripts reach Postgres in Docker through the published port.
export DATABASE_URL="${DATABASE_URL:-postgresql+psycopg2://mlops:mlops@localhost:5434/telco}"
