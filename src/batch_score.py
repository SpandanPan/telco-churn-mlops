"""Score one day of new customers with the champion and store the predictions.

    python src/batch_score.py --date 2026-11-01

Airflow's daily_scoring DAG runs this once per day ({{ ds }} is the day). It loads
models:/telco-churn@champion from MLflow, scores data/incoming/<date>.csv, and writes one row per
customer to the predictions table (source = 'batch'). Rerunning a day replaces that day's batch rows.
"""

import argparse
import warnings

import mlflow
import mlflow.sklearn
import pandas as pd
from mlflow.tracking import MlflowClient
from sqlalchemy import text

import db
from config import CHAMPION, FEATURES, INCOMING_DIR, MLFLOW_URI, MODEL_NAME, quiet_mlflow_logs

warnings.filterwarnings("ignore")
quiet_mlflow_logs()


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--date", required=True, help="YYYY-MM-DD, e.g. 2026-11-01")
    day = ap.parse_args().date

    path = INCOMING_DIR / f"{day}.csv"
    if not path.exists():
        print(f"no file for {day} ({path.name}); nothing to score")
        return
    df = pd.read_csv(path)

    mlflow.set_tracking_uri(MLFLOW_URI)
    version = MlflowClient().get_model_version_by_alias(MODEL_NAME, CHAMPION).version
    model = mlflow.sklearn.load_model(f"models:/{MODEL_NAME}@{CHAMPION}")
    proba = model.predict_proba(df[FEATURES])[:, 1]

    out = df[["customer_id", *FEATURES]].copy()
    out["event_date"] = day
    out["source"] = "batch"
    out["probability"] = proba.round(4)
    out["prediction"] = (proba >= 0.5).astype(int)
    out["model_version"] = f"v{version}"

    db.init()
    with db.engine().begin() as con:
        con.execute(text("DELETE FROM predictions WHERE event_date = :d AND source = 'batch'"), {"d": day})
        out.to_sql("predictions", con, if_exists="append", index=False)
    print(
        f"{day}: scored {len(out)} customers with {MODEL_NAME} v{version}; "
        f"{out['prediction'].mean():.1%} predicted to churn"
    )


if __name__ == "__main__":
    main()
