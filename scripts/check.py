"""Where are we? One line per stage of the demo, from data to alerts.

    python scripts/check.py        (or: make check)

Read-only: it looks at files, MLflow, Airflow's database, Postgres and the web ports, and
changes nothing. Run it before class (everything should be ✔ after a dry run) and after
`make reset` (everything after DVC should be ✘ or ·).
"""

import json
import sqlite3
import subprocess
import sys
import urllib.request
import warnings
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
warnings.filterwarnings("ignore")

from config import CHAMPION, CHAMPION_DIR, DATABASE_URL, INCOMING_DIR, MODEL_NAME, RAW_DATA  # noqa: E402

OK, BAD, INFO = "✔", "✘", "·"


def line(mark: str, stage: str, text: str) -> None:
    print(f"  {mark} {stage:<16} {text}")


def http(url: str):
    try:
        with urllib.request.urlopen(url, timeout=3) as r:
            body = r.read().decode(errors="replace")
            try:
                return json.loads(body)
            except json.JSONDecodeError:
                return body
    except Exception:  # noqa: BLE001
        return None


def main() -> None:
    print("Telco churn MLOps demo: status\n")

    # 1. data + DVC
    n_in = len(list(INCOMING_DIR.glob("*.csv")))
    line(
        OK if RAW_DATA.exists() else BAD,
        "data",
        f"customers.csv {'present' if RAW_DATA.exists() else 'MISSING (make data)'}; {n_in} daily files",
    )
    dvc_file = RAW_DATA.with_suffix(".csv.dvc")
    if dvc_file.exists():
        st = subprocess.run(["dvc", "status", "-c", "-q"], cwd=ROOT, capture_output=True)
        line(
            OK if st.returncode == 0 else BAD,
            "DVC",
            "tracked and pushed to the remote"
            if st.returncode == 0
            else "tracked, but not pushed (dvc push)",
        )
    else:
        line(BAD, "DVC", "data not tracked yet (dvc add data/raw/customers.csv)")

    # 2. MLflow
    if (ROOT / "mlflow.db").exists():
        import mlflow
        from mlflow.tracking import MlflowClient

        from config import quiet_mlflow_logs

        quiet_mlflow_logs()

        mlflow.set_tracking_uri(f"sqlite:///{ROOT / 'mlflow.db'}")
        runs = mlflow.search_runs(experiment_names=[MODEL_NAME])
        line(OK if len(runs) else BAD, "MLflow runs", f"{len(runs)} run(s) in experiment {MODEL_NAME}")
        try:
            v = MlflowClient().get_model_version_by_alias(MODEL_NAME, CHAMPION)
            line(OK, "champion", f"{MODEL_NAME} v{v.version} is @{CHAMPION}")
        except Exception:  # noqa: BLE001
            line(BAD, "champion", "no @champion yet (train_pipeline DAG)")
    else:
        line(BAD, "MLflow runs", "no mlflow.db yet")
    meta = CHAMPION_DIR / "metadata.json"
    if meta.exists():
        m = json.loads(meta.read_text())
        line(
            OK,
            "exported model",
            f"models/champion: v{m['version']} {m['algorithm']} (roc_auc {m['roc_auc']})",
        )
    else:
        line(BAD, "exported model", "models/champion/ missing")

    # 3. Airflow
    h = http("http://localhost:8090/api/v2/monitor/health")
    line(
        OK if h else BAD,
        "Airflow",
        "UI up on http://localhost:8090" if h else "not running (make airflow-up)",
    )
    adb = ROOT / "airflow" / "home" / "airflow.db"
    if adb.exists():
        con = sqlite3.connect(adb)
        for dag in ("train_pipeline", "daily_scoring"):
            rows = dict(
                con.execute(
                    "SELECT state, count(*) FROM dag_run WHERE dag_id=? GROUP BY state", (dag,)
                ).fetchall()
            )
            text = ", ".join(f"{k} {v}" for k, v in rows.items()) or "no runs yet"
            good = rows.get("success", 0) >= (14 if dag == "daily_scoring" else 1)
            line(OK if good else INFO, f"  {dag}", text)
        con.close()

    # 4. Docker Compose services
    try:
        from sqlalchemy import create_engine, text

        with create_engine(DATABASE_URL).connect() as c:
            preds = dict(
                c.execute(text("SELECT source, count(*) FROM predictions GROUP BY source")).fetchall()
            )
            days = c.execute(text("SELECT count(DISTINCT event_date) FROM drift_daily")).scalar()
            worst = c.execute(
                text(
                    "SELECT event_date, psi FROM drift_daily WHERE feature='monthly_charges' "
                    "ORDER BY event_date DESC LIMIT 1"
                )
            ).fetchone()
        line(
            OK,
            "Postgres",
            f"predictions: batch {preds.get('batch', 0)}, api {preds.get('api', 0)}; "
            f"drift_daily: {days} day(s)",
        )
        if worst:
            line(INFO, "  latest drift", f"monthly_charges PSI {worst[1]:.3f} on {worst[0]}")
    except Exception:  # noqa: BLE001
        line(BAD, "Postgres", "not reachable on localhost:5434 (docker compose up -d)")
    a = http("http://localhost:8001/health")
    line(
        OK if isinstance(a, dict) and a.get("status") == "ok" else BAD,
        "API",
        f"http://localhost:8001/docs  {a}" if a else "not running",
    )
    line(OK if http("http://localhost:8082") else BAD, "Adminer", "http://localhost:8082")
    g = http("http://localhost:3001/api/health")
    line(OK if g else BAD, "Grafana", "http://localhost:3001 (admin/admin)" if g else "not running")
    line(
        OK if http("http://localhost:9001") else BAD,
        "alerts receiver",
        "docker compose logs alerts" if http("http://localhost:9001") else "not running",
    )


if __name__ == "__main__":
    main()
