"""Pick the best MLflow run, register it as the champion, and export it for the API.

    python src/select_best.py

1. Find the run with the highest roc_auc in the "telco-churn" experiment.
2. Register its model in the MLflow Model Registry as a new version of "telco-churn".
3. Point the alias @champion at that version (batch scoring loads models:/telco-churn@champion).
4. Export the same model to models/champion/ (model.joblib + metadata.json), because the API
   container reads a file and has no MLflow.
"""

import json
import warnings

import joblib
import mlflow
import mlflow.sklearn
from mlflow.tracking import MlflowClient

from config import CHAMPION, CHAMPION_DIR, EXPERIMENT, MLFLOW_URI, MODEL_NAME, quiet_mlflow_logs

warnings.filterwarnings("ignore")
quiet_mlflow_logs()


def main() -> None:
    mlflow.set_tracking_uri(MLFLOW_URI)
    client = MlflowClient()
    runs = mlflow.search_runs(experiment_names=[EXPERIMENT], order_by=["metrics.roc_auc DESC"])
    if runs.empty:
        raise SystemExit("no runs found: run src/train.py first")
    best = runs.iloc[0]
    print(f"best run: {best['tags.mlflow.runName']}  roc_auc={best['metrics.roc_auc']:.3f}")

    version = mlflow.register_model(best["tags.model_uri"], MODEL_NAME).version
    client.set_registered_model_alias(MODEL_NAME, CHAMPION, version)
    print(f"registered {MODEL_NAME} version {version} as @{CHAMPION}")

    model = mlflow.sklearn.load_model(f"models:/{MODEL_NAME}@{CHAMPION}")
    CHAMPION_DIR.mkdir(parents=True, exist_ok=True)
    joblib.dump(model, CHAMPION_DIR / "model.joblib")
    meta = {
        "model_name": MODEL_NAME,
        "version": str(version),
        "algorithm": best["tags.mlflow.runName"],
        "run_id": best["run_id"],
        "roc_auc": round(float(best["metrics.roc_auc"]), 4),
        "recall": round(float(best["metrics.recall"]), 4),
    }
    (CHAMPION_DIR / "metadata.json").write_text(json.dumps(meta, indent=2) + "\n")
    # readable by everyone: the API container runs as a non-root user and mounts this folder
    for path in (CHAMPION_DIR.parent, CHAMPION_DIR, *CHAMPION_DIR.iterdir()):
        path.chmod(0o755 if path.is_dir() else 0o644)
    print(f"exported to {CHAMPION_DIR.relative_to(CHAMPION_DIR.parents[1])}/")


if __name__ == "__main__":
    main()
