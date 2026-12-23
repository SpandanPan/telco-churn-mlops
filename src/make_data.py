"""Generate the dataset: synthetic telecom customers, so the demo needs no download.

    python src/make_data.py

Writes
  data/raw/customers.csv            5,000 historical customers with the known outcome (churned 0/1)
  data/incoming/2026-11-01.csv ...  14 days x 300 new customers to score (no outcome)

The story: on 8 November the company raises prices. From that day new customers arrive with
higher monthly charges, which is the data drift the monitoring will catch.
"""

from datetime import date, timedelta

import numpy as np
import pandas as pd

from config import INCOMING_DIR, RAW_DATA

START = date(2026, 11, 1)
DAYS, PER_DAY, PRICE_RISE_DAY = 14, 300, 8


def customers(n: int, rng: np.random.Generator, price_rise: float = 0.0) -> pd.DataFrame:
    contract = rng.choice(["month-to-month", "one-year", "two-year"], n, p=[0.55, 0.25, 0.20])
    internet = rng.choice(["dsl", "fiber", "none"], n, p=[0.35, 0.45, 0.20])
    base = np.where(internet == "fiber", 85, np.where(internet == "dsl", 60, 30))
    df = pd.DataFrame(
        {
            "tenure_months": rng.integers(1, 73, n),
            "monthly_charges": np.round(base + rng.normal(0, 12, n) + price_rise, 2).clip(18, 150),
            "support_calls": rng.poisson(1.2, n),
            "num_services": rng.integers(1, 9, n),
            "contract": contract,
            "internet_service": internet,
            "payment_method": rng.choice(
                ["electronic_check", "credit_card", "bank_transfer", "mailed_check"],
                n,
                p=[0.35, 0.25, 0.25, 0.15],
            ),
            "senior_citizen": rng.choice([0, 1], n, p=[0.84, 0.16]),
            "paperless_billing": rng.choice([0, 1], n, p=[0.4, 0.6]),
        }
    )
    # Churn risk: short tenure, month-to-month, high charges, many support calls.
    logit = (
        -1.2
        - 0.045 * df["tenure_months"]
        + 1.3 * (df["contract"] == "month-to-month")
        - 0.9 * (df["contract"] == "two-year")
        + 0.028 * (df["monthly_charges"] - 65)
        + 0.45 * df["support_calls"]
        + 0.5 * (df["payment_method"] == "electronic_check")
        + 0.3 * df["senior_citizen"]
        - 0.08 * df["num_services"]
    )
    df["churned"] = (rng.random(n) < 1 / (1 + np.exp(-logit))).astype(int)
    return df


def main() -> None:
    rng = np.random.default_rng(42)
    RAW_DATA.parent.mkdir(parents=True, exist_ok=True)
    train = customers(5000, rng)
    train.insert(0, "customer_id", [f"C{i:05d}" for i in range(1, len(train) + 1)])
    train.to_csv(RAW_DATA, index=False)
    print(
        f"{RAW_DATA.relative_to(RAW_DATA.parents[2])}: {len(train):,} customers, "
        f"churn rate {train['churned'].mean():.1%}"
    )

    INCOMING_DIR.mkdir(parents=True, exist_ok=True)
    next_id = 100001
    for d in range(DAYS):
        day = START + timedelta(days=d)
        rise = 18.0 if d + 1 >= PRICE_RISE_DAY else 0.0
        df = customers(PER_DAY, rng, price_rise=rise).drop(columns=["churned"])
        df.insert(0, "customer_id", [f"N{next_id + i}" for i in range(len(df))])
        next_id += len(df)
        df.to_csv(INCOMING_DIR / f"{day.isoformat()}.csv", index=False)
    print(
        f"data/incoming/: {DAYS} daily files x {PER_DAY} customers "
        f"(prices rise by 18 from {START + timedelta(days=PRICE_RISE_DAY - 1)})"
    )


if __name__ == "__main__":
    main()
