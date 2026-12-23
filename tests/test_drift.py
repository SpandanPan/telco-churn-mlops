"""Drift tests: PSI is ~0 for the same distribution and large for a shifted one."""

import numpy as np
import pandas as pd

from drift import psi_categorical, psi_numeric, status


def test_same_distribution_is_stable():
    rng = np.random.default_rng(1)
    a, b = pd.Series(rng.normal(60, 12, 5000)), pd.Series(rng.normal(60, 12, 300))
    assert psi_numeric(a, b) < 0.10


def test_price_rise_is_drift():
    rng = np.random.default_rng(2)
    a, b = pd.Series(rng.normal(60, 12, 5000)), pd.Series(rng.normal(78, 12, 300))
    assert psi_numeric(a, b) >= 0.25


def test_categorical_shift():
    ref = pd.Series(["a"] * 50 + ["b"] * 50)
    assert psi_categorical(ref, ref) < 0.01
    assert psi_categorical(ref, pd.Series(["a"] * 90 + ["b"] * 10)) >= 0.25


def test_bands():
    assert status(0.05) == "stable"
    assert status(0.10) == "watch"
    assert status(0.25) == "drift"
