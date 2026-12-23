"""API tests with FastAPI's TestClient: no server, no Docker, no database (DB_DSN is empty)."""

import json

import joblib
import pytest
from fastapi.testclient import TestClient

import api.main as api_main
from config import FEATURES, TARGET
from model import build_pipeline

GOOD = {
    "customer_id": "T1",
    "event_date": "2026-11-09",
    "tenure_months": 3,
    "monthly_charges": 104.5,
    "support_calls": 4,
    "num_services": 2,
    "contract": "month-to-month",
    "internet_service": "fiber",
    "payment_method": "electronic_check",
    "senior_citizen": 0,
    "paperless_billing": 1,
}


@pytest.fixture(scope="module")
def client(tmp_path_factory, train_df):
    """Train a small model into a temp folder, point the API at it, start the app."""
    model_dir = tmp_path_factory.mktemp("champion")
    pipe = build_pipeline("logistic_regression").fit(train_df[FEATURES], train_df[TARGET])
    joblib.dump(pipe, model_dir / "model.joblib")
    meta = {"model_name": "telco-churn", "version": "test", "algorithm": "logistic_regression"}
    (model_dir / "metadata.json").write_text(json.dumps(meta))
    api_main.MODEL_DIR = model_dir
    api_main.DB_DSN = ""
    with TestClient(api_main.app) as c:  # `with` runs the startup (lifespan) that loads the model
        yield c


def test_health(client):
    assert client.get("/health").json() == {"status": "ok", "model_version": "vtest"}


def test_predict_returns_probability(client):
    r = client.post("/predict", json=GOOD)
    assert r.status_code == 200
    body = r.json()
    assert 0 <= body["churn_probability"] <= 1
    assert body["will_churn"] == (body["churn_probability"] >= 0.5)


def test_risky_customer_scores_higher_than_loyal_one(client):
    loyal = {
        **GOOD,
        "tenure_months": 70,
        "contract": "two-year",
        "support_calls": 0,
        "monthly_charges": 40.0,
        "payment_method": "credit_card",
    }
    risky = client.post("/predict", json=GOOD).json()["churn_probability"]
    safe = client.post("/predict", json=loyal).json()["churn_probability"]
    assert risky > safe


@pytest.mark.parametrize(
    "bad",
    [
        {"contract": "weekly"},  # not an allowed value
        {"tenure_months": -1},  # out of range
        {"monthly_charges": "a lot"},  # wrong type
        {"favourite_colour": "blue"},  # unknown field (extra=forbid)
    ],
)
def test_bad_input_is_rejected(client, bad):
    assert client.post("/predict", json={**GOOD, **bad}).status_code == 422


def test_missing_field_is_rejected(client):
    payload = {k: v for k, v in GOOD.items() if k != "contract"}
    assert client.post("/predict", json=payload).status_code == 422
