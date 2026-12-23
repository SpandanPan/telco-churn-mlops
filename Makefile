# Telco churn: end-to-end MLOps demo.  `make help` lists everything.
# Each target is a shortcut; the guide shows the plain command behind every one.

SHELL := /bin/bash
VENV  := .venv
PY    := $(VENV)/bin/python
ENV   := source airflow/env.sh &&
PYVER ?= 3.12

.PHONY: help setup venv data dvc train select mlflow-ui \
        airflow-up airflow-down airflow-status airflow-dags airflow-logs \
        train-dag scoring-dag up down ps logs alerts api-restart predict traffic psql \
        lint format test check reset

help:
	@echo "Setup"
	@echo "  make setup          venv (Airflow, MLflow, DVC, ...) + data + Git/DVC tracking. Run once."
	@echo "  make data           generate data/raw/customers.csv and 14 daily files"
	@echo "  make dvc            git init + dvc init + dvc add + local remote + dvc push"
	@echo "Train by hand (Part 2)"
	@echo "  make train          src/train.py: 3 models logged to MLflow"
	@echo "  make select         src/select_best.py: best run -> @champion -> models/champion/"
	@echo "  make mlflow-ui      MLflow UI on http://localhost:5002 (Ctrl-C to stop)"
	@echo "Airflow (UI on http://localhost:8090)"
	@echo "  make airflow-up | airflow-down | airflow-status | airflow-dags | airflow-logs"
	@echo "  make train-dag      trigger train_pipeline (pull -> train -> select_best)"
	@echo "  make scoring-dag    unpause daily_scoring: backfills 1-14 Nov (score + drift)"
	@echo "Docker Compose (Docker Desktop must be running)"
	@echo "  make up             build + start postgres, api, adminer, grafana, alerts"
	@echo "  make ps | logs | down | api-restart | alerts (print alert notifications)"
	@echo "  make predict        one curl to POST /predict"
	@echo "  make traffic        send 20 customers per day to the API"
	@echo "  make psql           psql inside the Postgres container"
	@echo "Quality"
	@echo "  make lint | format | test"
	@echo "Status"
	@echo "  make check          one line per stage: what is done, what is running"
	@echo "  make reset          stop everything and delete run state (keeps venv, data, Git, DVC)"

# ── setup ─────────────────────────────────────────────────────────────────────
setup: venv data dvc
	@echo; echo "Setup done. Next: make train  (or the Airflow route: make airflow-up)"

venv:
	@if [ ! -x $(PY) ]; then \
	  if command -v uv >/dev/null 2>&1; then uv venv -q -p $(PYVER) $(VENV); \
	  else python3 -m venv $(VENV); fi; \
	fi
	@$(PY) -c 'import sys; v=sys.version_info[:2]; assert (3,10)<=v<=(3,13), f"Python {v}: Airflow 3.1 needs 3.10 to 3.13"'
	@echo "installing requirements (first time: a few minutes) ..."
	@if command -v uv >/dev/null 2>&1; then uv pip install -q -p $(PY) -r requirements.txt; \
	 else $(PY) -m pip install -q --upgrade pip && $(PY) -m pip install -q -r requirements.txt; fi
	@$(PY) -c "import airflow, mlflow, dvc, sklearn; print(f'  airflow {airflow.__version__}, mlflow {mlflow.__version__}, dvc {dvc.__version__}, scikit-learn {sklearn.__version__}')"

data:
	@if [ -f data/raw/customers.csv ]; then echo "data/raw/customers.csv already exists"; else $(PY) src/make_data.py; fi

dvc:
	@[ -d .git ] || (git init -q -b main && echo "git init")
	@[ -d .dvc ] || ($(ENV) dvc init -q && echo "dvc init")
	@$(ENV) dvc add -q data/raw/customers.csv && echo "dvc add data/raw/customers.csv"
	@mkdir -p .dvc-store
	@$(ENV) (dvc remote list | grep -q localstore || dvc remote add -d localstore ../.dvc-store) && dvc push -q && echo "dvc push -> .dvc-store/"
	@git add .dvc data/raw/customers.csv.dvc data/raw/.gitignore .dvcignore 2>/dev/null; \
	 git -c user.name="mlops-demo" -c user.email="demo@example.com" commit -q -m "Track training data with DVC" 2>/dev/null && echo "git commit" || true

# ── Part 2: by hand ──────────────────────────────────────────────────────────
train:  ; @$(ENV) python src/train.py
select: ; @$(ENV) python src/select_best.py
mlflow-ui:
	@echo "MLflow UI: http://localhost:5002  (Ctrl-C to stop)"
	@$(ENV) mlflow ui --backend-store-uri sqlite:///$$PWD/mlflow.db --port 5002

# ── Airflow ──────────────────────────────────────────────────────────────────
airflow-up:     ; @bash airflow/ctl.sh up
airflow-down:   ; @bash airflow/ctl.sh down
airflow-status: ; @bash airflow/ctl.sh status
airflow-dags:   ; @bash airflow/ctl.sh dags
airflow-logs:   ; @bash airflow/ctl.sh logs
train-dag:
	@$(ENV) airflow dags unpause train_pipeline >/dev/null 2>&1; airflow dags trigger train_pipeline >/dev/null 2>&1 \
	  && echo "triggered train_pipeline: watch it in the Grid view, http://localhost:8090/dags/train_pipeline"
scoring-dag:
	@$(ENV) airflow dags unpause daily_scoring >/dev/null 2>&1 \
	  && echo "unpaused daily_scoring: Airflow now backfills 1-14 Nov, http://localhost:8090/dags/daily_scoring"

# ── Docker Compose ───────────────────────────────────────────────────────────
up:          ; docker compose up -d --build
down:        ; docker compose down
ps:          ; docker compose ps
logs:        ; docker compose logs --tail 30
alerts:      ; docker compose logs alerts
api-restart: ; docker compose restart api
psql:        ; docker compose exec postgres psql -U mlops -d telco
predict:
	curl -s -X POST localhost:8001/predict -H 'Content-Type: application/json' \
	  -d '{"customer_id":"DEMO1","event_date":"2026-11-09","tenure_months":3,"monthly_charges":104.5,"support_calls":4,"num_services":2,"contract":"month-to-month","internet_service":"fiber","payment_method":"electronic_check","senior_citizen":0,"paperless_billing":1}'; echo
traffic: ; @$(ENV) python scripts/send_traffic.py

# ── quality ──────────────────────────────────────────────────────────────────
lint:   ; @$(ENV) ruff check . && ruff format --check .
format: ; @$(ENV) ruff format . && ruff check --fix .
test:   ; @$(ENV) pytest -v

# ── status and reset ─────────────────────────────────────────────────────────
check: ; @$(ENV) python scripts/check.py

reset:
	-@bash airflow/ctl.sh down
	-@docker compose down -v 2>/dev/null
	rm -rf airflow/home mlflow.db mlruns models
	@echo "reset done: venv, data, Git and DVC kept. Start again from Part 2."
