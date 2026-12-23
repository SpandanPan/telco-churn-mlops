"""Model tests: every candidate trains, and the champion type clears a quality gate."""

import pytest
from sklearn.metrics import roc_auc_score
from sklearn.model_selection import train_test_split

from config import FEATURES, TARGET
from model import CANDIDATES, build_pipeline

MIN_AUC = 0.75  # the quality gate: a model below this must not ship


@pytest.mark.parametrize("name", list(CANDIDATES))
def test_candidate_trains_and_predicts(name, train_df):
    pipe = build_pipeline(name).fit(train_df[FEATURES], train_df[TARGET])
    proba = pipe.predict_proba(train_df[FEATURES].head(10))[:, 1]
    assert proba.shape == (10,)
    assert ((proba >= 0) & (proba <= 1)).all()


def test_quality_gate(train_df):
    X_tr, X_te, y_tr, y_te = train_test_split(
        train_df[FEATURES], train_df[TARGET], test_size=0.25, stratify=train_df[TARGET], random_state=0
    )
    pipe = build_pipeline("logistic_regression").fit(X_tr, y_tr)
    auc = roc_auc_score(y_te, pipe.predict_proba(X_te)[:, 1])
    assert auc >= MIN_AUC, f"AUC {auc:.3f} is below the gate {MIN_AUC}"


def test_unknown_category_does_not_crash(train_df):
    pipe = build_pipeline("logistic_regression").fit(train_df[FEATURES], train_df[TARGET])
    row = train_df[FEATURES].head(1).copy()
    row["payment_method"] = "crypto"  # never seen in training
    assert pipe.predict_proba(row).shape == (1, 2)
