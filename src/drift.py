"""Compute data drift for one day: the PSI of every feature against the training data.

    python src/drift.py --date 2026-11-08

PSI (Population Stability Index): bin the training data at its deciles, count the day's
customers into the same bins, then sum (today% - train%) * ln(today% / train%). Text features
use one bin per category. Bands: below 0.10 stable, 0.10 to 0.25 watch, 0.25 and above drift.
Reads that day's batch rows from predictions (the full daily population), writes drift_daily.
"""

import argparse

import numpy as np
import pandas as pd
from sqlalchemy import text

import db
from config import BINARY, FEATURES, NUMERIC, REFERENCE_DATA

WATCH, DRIFT = 0.10, 0.25


def shares(counts) -> np.ndarray:
    counts = np.asarray(counts, dtype=float)
    return np.clip(counts / counts.sum(), 1e-4, None)  # a tiny floor keeps ln() finite


def psi_numeric(ref: pd.Series, cur: pd.Series) -> float:
    edges = np.unique(np.quantile(ref, np.linspace(0, 1, 11)))  # deciles of the TRAINING data
    edges[0], edges[-1] = -np.inf, np.inf  # open-ended outer bins
    r = shares(np.histogram(ref, bins=edges)[0])
    c = shares(np.histogram(cur, bins=edges)[0])
    return float(np.sum((c - r) * np.log(c / r)))


def psi_categorical(ref: pd.Series, cur: pd.Series) -> float:
    ref, cur = ref.astype(str), cur.astype(str)
    levels = sorted(set(ref) | set(cur))
    r = shares([(ref == v).sum() for v in levels])
    c = shares([(cur == v).sum() for v in levels])
    return float(np.sum((c - r) * np.log(c / r)))


def status(psi: float) -> str:
    return "drift" if psi >= DRIFT else "watch" if psi >= WATCH else "stable"


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--date", required=True)
    day = ap.parse_args().date

    ref = pd.read_csv(REFERENCE_DATA)
    with db.engine().connect() as con:
        query = text("SELECT * FROM predictions WHERE event_date = :d AND source = 'batch'")
        cur = pd.read_sql(query, con, params={"d": day})
    if cur.empty:
        print(f"{day}: no predictions yet; nothing to compare")
        return

    rows = []
    for f in FEATURES:
        if f in NUMERIC:
            psi = psi_numeric(ref[f], cur[f])
        else:  # CATEGORICAL and BINARY
            psi = psi_categorical(
                ref[f].astype(int) if f in BINARY else ref[f], cur[f].astype(int) if f in BINARY else cur[f]
            )
        rows.append(
            {"event_date": day, "feature": f, "psi": round(psi, 4), "status": status(psi), "n": len(cur)}
        )
    out = pd.DataFrame(rows).sort_values("psi", ascending=False)

    db.init()
    with db.engine().begin() as con:
        con.execute(text("DELETE FROM drift_daily WHERE event_date = :d"), {"d": day})
        out.to_sql("drift_daily", con, if_exists="append", index=False)
    top = out.iloc[0]
    print(
        f"{day}: {len(cur)} customers; highest PSI {top['feature']} {top['psi']:.3f} "
        f"({top['status']}); {(out['status'] == 'drift').sum()} feature(s) in drift"
    )


if __name__ == "__main__":
    main()
