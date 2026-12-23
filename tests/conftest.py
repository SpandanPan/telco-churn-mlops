"""Shared test setup. Tests need no MLflow, Postgres or Docker, so they run anywhere (and in CI)."""

import sys
from pathlib import Path

import numpy as np
import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))  # so tests can `import config`, `import model`, ...
sys.path.insert(0, str(ROOT))  # so tests can `import api.main`

from make_data import customers  # noqa: E402


@pytest.fixture(scope="session")
def train_df():
    """A fresh synthetic training set, made in memory (same generator as the real data)."""
    return customers(3000, np.random.default_rng(0))
