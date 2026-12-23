# Telco churn: an end-to-end MLOps demo

One small ML problem, carried all the way from raw data to an alert:
**will a telecom customer cancel (churn)?**

```
data (DVC) ─► train 3 models (MLflow) ─► Airflow picks the best ─► @champion in the Model Registry
                                                                      │
                     ┌────────────────────────────────────────────────┴───────────┐
                     ▼                                                            ▼
     Airflow daily_scoring DAG: batch scoring                     FastAPI in Docker: real-time scoring
                     └──────────────► Postgres: predictions ◄─────────────────────┘
                                           │
                               drift check (PSI) ─► drift_daily ─► Grafana dashboard ─► alert
                                                                                        │
     GitHub Actions on every push: ruff ─► pytest ─► docker build                 webhook receiver
```

**The story.** On 8 November the company raises prices by about 18 a month. New customers
from that day look different from the training data (`monthly_charges` shifts). The pipeline
keeps working without errors, and only the drift monitoring notices it. Grafana shows it and
fires an alert.

## What runs where

| Piece | Runs | Open it at |
|---|---|---|
| MLflow (runs, Model Registry) | `.venv`, `make mlflow-ui` | http://localhost:5002 |
| Airflow (2 DAGs) | `.venv`, `make airflow-up` | http://localhost:8090 |
| FastAPI churn API | Docker | http://localhost:8001/docs |
| Postgres (predictions, drift_daily) | Docker | localhost:5434 (mlops / mlops) |
| Adminer (Postgres in the browser) | Docker | http://localhost:8082 |
| Grafana (dashboard + alert) | Docker | http://localhost:3001 (admin / admin) |
| Alerts receiver | Docker | `docker compose logs alerts` |

For Adminer, log in with System **PostgreSQL**, Server **postgres**, Username **mlops**, Password **mlops**, Database **telco**.

## Quick start

You need Python 3.10–3.13 (uv is recommended), Git, and Docker Desktop running.

```bash
make setup          # .venv + data + git init + DVC tracking and push   (once, a few minutes)
make airflow-up     # Airflow on :8090
make train-dag      # train_pipeline: dvc pull -> train -> select_best (@champion)
make up             # Docker: postgres, api, adminer, grafana, alerts
make scoring-dag    # daily_scoring: backfills 1-14 Nov (batch score + drift)
make traffic        # real-time requests to the API
make check          # one line per stage: what is done, what is running
make test           # 21 tests; the same ones GitHub Actions runs
```

Open the Grafana dashboard **Telco churn: model monitoring**. Within a minute the alert
**Monthly charges drift** fires and `make alerts` prints the notification.

`make reset` stops everything and deletes the run state (MLflow, Airflow history, the
exported model, the Postgres volume). It keeps `.venv`, the data, Git and DVC, so you can run
the story again from training.

## Files

```
src/config.py          paths, feature lists, MLflow and Postgres settings (every script imports it)
src/make_data.py       synthetic customers + 14 daily files (price rise from 8 Nov)
src/model.py           preprocessing + classifier pipeline for the 3 candidates (no MLflow: tests use it)
src/train.py           trains the 3 candidates, logs each to MLflow
src/select_best.py     best roc_auc -> register -> @champion -> export models/champion/
src/batch_score.py     one day's file -> champion from MLflow -> predictions (source=batch)
src/drift.py           one day's PSI per feature vs training data -> drift_daily
src/db.py              Postgres connection; creates the tables from docker/init.sql
api/main.py            FastAPI: /health, /predict (validated input, logs to Postgres)
airflow/dags/          train_pipeline.py, daily_scoring.py
airflow/env.sh, ctl.sh Airflow settings for this repo; start/stop/status of its 3 processes
docker/Dockerfile      the API image (non-root);  docker/init.sql  the two tables
docker-compose.yml     postgres, api, adminer, grafana, alerts
grafana/provisioning/  data source, dashboard JSON, alert rule + contact point (all as code)
alerts/receiver.py     prints each Grafana notification (stands in for Slack / PagerDuty)
scripts/send_traffic.py  real-time traffic to the API
scripts/check.py       status of every stage
tests/                 data, model quality gate, drift maths, API contract
.github/workflows/ci.yml  lint -> test -> build (+ smoke test of the image)
```

## Data and DVC

`data/raw/customers.csv` (5,000 customers with the outcome) is tracked by DVC. Git stores
only `customers.csv.dvc`, which holds the file's md5. The DVC remote here is a local folder,
`.dvc-store/`, and it is not pushed to GitHub. After a fresh clone, `make setup` regenerates
the same data (fixed seed) and pushes it to your own local remote. In a team, the remote would
be S3, GCS or Azure Blob storage.
