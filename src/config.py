"""One place for paths, names and connection settings. Every script imports from here."""

import logging
import os
from pathlib import Path

os.environ.setdefault("MLFLOW_DISABLE_TELEMETRY", "true")

ROOT = Path(__file__).resolve().parents[1]

# Data
RAW_DATA = ROOT / "data" / "raw" / "customers.csv"  # training data, versioned with DVC
INCOMING_DIR = ROOT / "data" / "incoming"  # one file of new customers per day
REFERENCE_DATA = RAW_DATA  # drift compares new data with this

TARGET = "churned"
NUMERIC = ["tenure_months", "monthly_charges", "support_calls", "num_services"]
CATEGORICAL = ["contract", "internet_service", "payment_method"]
BINARY = ["senior_citizen", "paperless_billing"]
FEATURES = NUMERIC + CATEGORICAL + BINARY

# MLflow (a local SQLite file; the UI runs with `make mlflow-ui`)
MLFLOW_URI = f"sqlite:///{ROOT / 'mlflow.db'}"
EXPERIMENT = "telco-churn"
MODEL_NAME = "telco-churn"
CHAMPION = "champion"

# The champion is also exported as a file, for the API container (which has no MLflow)
CHAMPION_DIR = ROOT / "models" / "champion"

# Postgres in Docker Compose: localhost:5434 from the Mac, postgres:5432 inside Docker
DATABASE_URL = os.environ.get("DATABASE_URL", "postgresql+psycopg2://mlops:mlops@localhost:5434/telco")


def quiet_mlflow_logs() -> None:
    """Call after `import mlflow`: hide the ~20 database-migration INFO lines it prints on start-up."""
    for name in ("alembic", "mlflow.store.db.utils", "mlflow.utils.environment"):
        logging.getLogger(name).setLevel(logging.ERROR)
