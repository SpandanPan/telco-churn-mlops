"""Churn prediction API. Runs in Docker (see docker/Dockerfile and docker-compose.yml).

    GET  /health    is the model loaded, and which version
    POST /predict   one customer -> churn probability and yes/no; logged to Postgres

The model is read from models/champion/model.joblib (exported by src/select_best.py) and the
version from metadata.json. After Airflow picks a new champion: docker compose restart api.
"""

import json
import logging
import os
from contextlib import asynccontextmanager
from datetime import date
from pathlib import Path
from typing import Literal

import joblib
import pandas as pd
import psycopg2
from fastapi import FastAPI, HTTPException
from pydantic import BaseModel, ConfigDict, Field

MODEL_DIR = Path(os.environ.get("MODEL_DIR", "models/champion"))
DB_DSN = os.environ.get("DB_DSN", "")  # empty = don't log (tests, CI)
log = logging.getLogger("uvicorn.error")
STATE: dict = {}


class Customer(BaseModel):
    """The input contract: types, ranges and allowed values. Anything else gets HTTP 422."""

    model_config = ConfigDict(extra="forbid")

    customer_id: str = "unknown"
    event_date: date | None = None  # the day being scored; defaults to today
    tenure_months: int = Field(ge=0, le=100)
    monthly_charges: float = Field(ge=0, le=500)
    support_calls: int = Field(ge=0, le=50)
    num_services: int = Field(ge=1, le=10)
    contract: Literal["month-to-month", "one-year", "two-year"]
    internet_service: Literal["dsl", "fiber", "none"]
    payment_method: Literal["electronic_check", "credit_card", "bank_transfer", "mailed_check"]
    senior_citizen: Literal[0, 1]
    paperless_billing: Literal[0, 1]


class Prediction(BaseModel):
    customer_id: str
    churn_probability: float
    will_churn: bool
    model_version: str


FEATURES = [f for f in Customer.model_fields if f not in ("customer_id", "event_date")]


@asynccontextmanager
async def lifespan(app: FastAPI):
    if (MODEL_DIR / "model.joblib").exists():
        STATE["model"] = joblib.load(MODEL_DIR / "model.joblib")
        meta = json.loads((MODEL_DIR / "metadata.json").read_text())
        STATE["version"] = f"v{meta['version']}"
        log.info("loaded %s %s (%s)", meta["model_name"], STATE["version"], meta["algorithm"])
    else:
        log.warning("no model in %s yet: run the train_pipeline DAG, then restart the API", MODEL_DIR)
    yield
    STATE.clear()


app = FastAPI(title="Telco churn API", lifespan=lifespan)


def record(c: Customer, proba: float, pred: int) -> None:
    """Write one row to the predictions table. A logging failure never breaks the answer."""
    if not DB_DSN:
        return
    try:
        cols = [
            "customer_id",
            "event_date",
            "source",
            *FEATURES,
            "probability",
            "prediction",
            "model_version",
        ]
        vals = [
            c.customer_id,
            c.event_date or date.today(),
            "api",
            *[getattr(c, f) for f in FEATURES],
            proba,
            pred,
            STATE["version"],
        ]
        with psycopg2.connect(DB_DSN) as con, con.cursor() as cur:
            cur.execute(
                f"INSERT INTO predictions ({', '.join(cols)}) VALUES ({', '.join(['%s'] * len(cols))})",
                vals,
            )
    except Exception as e:  # noqa: BLE001
        log.warning("prediction not logged: %s", e)


@app.get("/health")
def health():
    return {"status": "ok" if "model" in STATE else "no model", "model_version": STATE.get("version")}


@app.post("/predict", response_model=Prediction)
def predict(c: Customer):
    if "model" not in STATE:
        raise HTTPException(status_code=503, detail="no model loaded yet")
    row = pd.DataFrame([{f: getattr(c, f) for f in FEATURES}])
    proba = round(float(STATE["model"].predict_proba(row)[0, 1]), 4)
    pred = int(proba >= 0.5)
    record(c, proba, pred)
    return Prediction(
        customer_id=c.customer_id,
        churn_probability=proba,
        will_churn=bool(pred),
        model_version=STATE["version"],
    )
