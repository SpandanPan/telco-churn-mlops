"""Data tests: the training data has the columns, types and ranges the model expects."""

from config import BINARY, CATEGORICAL, FEATURES, NUMERIC, TARGET


def test_columns_present(train_df):
    assert set(FEATURES + [TARGET]) <= set(train_df.columns)


def test_no_missing_values(train_df):
    assert not train_df[FEATURES + [TARGET]].isna().any().any()


def test_value_ranges(train_df):
    assert train_df["tenure_months"].between(0, 100).all()
    assert train_df["monthly_charges"].between(0, 500).all()
    assert (train_df[NUMERIC] >= 0).all().all()
    assert train_df[BINARY].isin([0, 1]).all().all()
    assert train_df["contract"].isin(["month-to-month", "one-year", "two-year"]).all()
    assert len(CATEGORICAL) == 3


def test_churn_rate_is_plausible(train_df):
    assert 0.10 < train_df[TARGET].mean() < 0.40
