import numpy as np
import pandas as pd

CUSTOMER_ID = "customerID"
TARGET = "Churn"
LABEL_VALUES = {"No": 0, "Yes": 1}
LABEL_NAMES = {value: name for name, value in LABEL_VALUES.items()}

NUMERIC_FEATURES = ("tenure", "MonthlyCharges", "TotalCharges")
CATEGORICAL_FEATURES = (
    "gender",
    "SeniorCitizen",
    "Partner",
    "Dependents",
    "PhoneService",
    "MultipleLines",
    "InternetService",
    "OnlineSecurity",
    "OnlineBackup",
    "DeviceProtection",
    "TechSupport",
    "StreamingTV",
    "StreamingMovies",
    "Contract",
    "PaperlessBilling",
    "PaymentMethod",
)
FEATURES = NUMERIC_FEATURES + CATEGORICAL_FEATURES


def clean_features(frame: pd.DataFrame) -> pd.DataFrame:
    missing_columns = [column for column in FEATURES if column not in frame.columns]
    if missing_columns:
        raise ValueError(f"Missing feature columns: {', '.join(missing_columns)}")

    cleaned = pd.DataFrame(index=frame.index)
    for column in FEATURES:
        values = frame[column].astype("string").str.strip().replace("", pd.NA)
        if column in NUMERIC_FEATURES:
            try:
                values = pd.to_numeric(values, errors="raise").astype(float)
            except ValueError as error:
                raise ValueError(f"Invalid numeric value in {column}.") from error
            if np.isinf(values).any():
                raise ValueError(f"Infinite numeric value in {column}.")
        else:
            values = values.astype(object).where(values.notna(), np.nan)
        cleaned[column] = values
    return cleaned


def fill_zero_tenure_total_charges(cleaned_features: pd.DataFrame) -> pd.DataFrame:
    zero_tenure = cleaned_features["tenure"].eq(0).fillna(False)
    total_charges = cleaned_features["TotalCharges"]
    filled = total_charges.mask(zero_tenure & total_charges.isna(), 0.0)
    return cleaned_features.assign(TotalCharges=filled)


def clean_target(frame: pd.DataFrame) -> pd.Series:
    if TARGET not in frame.columns:
        raise ValueError(f"Missing target column: {TARGET}")
    labels = frame[TARGET].astype("string").str.strip().map(LABEL_VALUES)
    if labels.isna().any():
        raise ValueError(f"{TARGET} labels must be Yes or No.")
    return labels.astype(int)
