"""The model definitions, shared by training and the tests. No MLflow here, so CI can import it."""

from sklearn.compose import ColumnTransformer
from sklearn.ensemble import GradientBoostingClassifier, RandomForestClassifier
from sklearn.linear_model import LogisticRegression
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import OneHotEncoder, StandardScaler

from config import BINARY, CATEGORICAL, NUMERIC

CANDIDATES = {
    "logistic_regression": lambda: LogisticRegression(max_iter=1000, class_weight="balanced"),
    "random_forest": lambda: RandomForestClassifier(
        n_estimators=200, max_depth=8, class_weight="balanced", random_state=42
    ),
    "gradient_boosting": lambda: GradientBoostingClassifier(random_state=42),
}


def build_pipeline(name: str) -> Pipeline:
    """Preprocessing + one classifier, as a single object that is saved and served whole."""
    prep = ColumnTransformer(
        [
            ("num", StandardScaler(), NUMERIC),
            ("cat", OneHotEncoder(handle_unknown="ignore"), CATEGORICAL),
            ("bin", "passthrough", BINARY),
        ]
    )
    return Pipeline([("prep", prep), ("clf", CANDIDATES[name]())])
