"""Train three candidate models and log every run to MLflow.

    python src/train.py

For each candidate: fit on 80% of data/raw/customers.csv, evaluate on the other 20%, and log
parameters, metrics (roc_auc, recall, precision, f1) and the fitted pipeline to the MLflow
experiment "telco-churn". The data's DVC hash is logged too, so every run says which data it saw.
Nothing is registered here: choosing the winner is select_best.py's job.
"""

import hashlib
import warnings

import mlflow
import mlflow.sklearn
import pandas as pd
from sklearn.metrics import f1_score, precision_score, recall_score, roc_auc_score
from sklearn.model_selection import train_test_split

from config import EXPERIMENT, FEATURES, MLFLOW_URI, RAW_DATA, TARGET, quiet_mlflow_logs
from model import CANDIDATES, build_pipeline

warnings.filterwarnings("ignore")
quiet_mlflow_logs()


def main() -> None:
    df = pd.read_csv(RAW_DATA)
    data_md5 = hashlib.md5(RAW_DATA.read_bytes()).hexdigest()
    X_train, X_test, y_train, y_test = train_test_split(
        df[FEATURES], df[TARGET], test_size=0.2, stratify=df[TARGET], random_state=42
    )
    mlflow.set_tracking_uri(MLFLOW_URI)
    mlflow.set_experiment(EXPERIMENT)

    for name in CANDIDATES:
        with mlflow.start_run(run_name=name):
            pipe = build_pipeline(name).fit(X_train, y_train)
            proba = pipe.predict_proba(X_test)[:, 1]
            pred = (proba >= 0.5).astype(int)
            metrics = {
                "roc_auc": roc_auc_score(y_test, proba),
                "recall": recall_score(y_test, pred),
                "precision": precision_score(y_test, pred),
                "f1": f1_score(y_test, pred),
            }
            mlflow.log_params({"model": name, "train_rows": len(X_train), "data_md5": data_md5})
            mlflow.log_metrics({k: round(v, 4) for k, v in metrics.items()})
            info = mlflow.sklearn.log_model(pipe, name="model", input_example=X_test.head(3))
            mlflow.set_tag("model_uri", info.model_uri)  # where select_best.py finds this model
            print(
                f"{name:<20} roc_auc={metrics['roc_auc']:.3f} recall={metrics['recall']:.3f} "
                f"f1={metrics['f1']:.3f}",
                flush=True,
            )


if __name__ == "__main__":
    main()
