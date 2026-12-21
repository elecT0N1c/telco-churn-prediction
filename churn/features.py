from typing import Any

from sklearn.compose import ColumnTransformer
from sklearn.impute import SimpleImputer
from sklearn.linear_model import LogisticRegression
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import FunctionTransformer, OneHotEncoder, StandardScaler

from churn.cleaning import (
    CATEGORICAL_FEATURES,
    NUMERIC_FEATURES,
    clean_features,
    fill_zero_tenure_total_charges,
)


def build_pipeline(random_seed: int, model_params: dict[str, Any]) -> Pipeline:
    numeric = Pipeline(
        [
            ("impute", SimpleImputer(strategy="median", keep_empty_features=True)),
            ("scale", StandardScaler()),
        ]
    )
    categorical = Pipeline(
        [
            ("impute", SimpleImputer(strategy="constant", fill_value="__missing__")),
            ("encode", OneHotEncoder(handle_unknown="ignore")),
        ]
    )
    preprocess = ColumnTransformer(
        [
            ("numeric", numeric, list(NUMERIC_FEATURES)),
            ("categorical", categorical, list(CATEGORICAL_FEATURES)),
        ]
    )
    return Pipeline(
        [
            ("clean", FunctionTransformer(clean_features, validate=False)),
            ("fill_total_charges", FunctionTransformer(fill_zero_tenure_total_charges, validate=False)),
            ("preprocess", preprocess),
            ("model", LogisticRegression(random_state=random_seed, **model_params)),
        ]
    )
