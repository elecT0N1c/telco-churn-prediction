import logging
from pathlib import Path

import pandas as pd

from churn.artifacts import run_output, write_json
from churn.cleaning import CUSTOMER_ID, NUMERIC_FEATURES, TARGET, clean_features, clean_target
from churn.data_io import read_csv

LOGGER = logging.getLogger(__name__)


def summarize(frame: pd.DataFrame) -> dict:
    labels = clean_target(frame)
    features = clean_features(frame)
    missing = {}
    for column in frame:
        values = frame[column].astype("string").str.strip()
        total = int((values.isna() | values.eq("")).sum())
        if total:
            missing[column] = total

    counts = {"No": int(labels.eq(0).sum()), "Yes": int(labels.eq(1).sum())}
    groups = pd.DataFrame({"contract": features["Contract"], "churn": labels})
    contracts = groups.groupby("contract", dropna=False)["churn"].agg(
        customers="size", churned="sum"
    )
    contracts["churn_rate"] = contracts["churned"] / contracts["customers"]
    contracts = contracts.reset_index()
    contract_names = contracts["contract"]
    contracts["contract"] = contract_names.astype(object).where(contract_names.notna(), None)

    numeric = {}
    for column in NUMERIC_FEATURES:
        values = features[column].dropna()
        numeric[column] = {
            "valid_count": len(values),
            "min": float(values.min()) if len(values) else None,
            "median": float(values.median()) if len(values) else None,
            "max": float(values.max()) if len(values) else None,
        }

    duplicate_ids = None
    if CUSTOMER_ID in frame.columns:
        ids = frame[CUSTOMER_ID].astype("string").str.strip().dropna()
        duplicate_ids = int(ids[ids.ne("")].duplicated().sum())
    return {
        "rows": len(frame),
        "columns": len(frame.columns),
        "target": TARGET,
        "label_counts": counts,
        "label_shares": {label: count / len(frame) for label, count in counts.items()},
        "missing_counts": missing,
        "duplicate_rows": int(frame.duplicated().sum()),
        "duplicate_customer_ids": duplicate_ids,
        "numeric_summary": numeric,
        "churn_by_contract": contracts.to_dict("records"),
    }


def run_eda(data_path: Path, run_dir: Path) -> Path:
    summary = summarize(read_csv(data_path))
    with run_output(run_dir, "eda") as (staging, destination):
        write_json(staging / "summary.json", summary)
    LOGGER.info(
        "EDA complete: %s rows, %s labels, output %s",
        summary["rows"],
        summary["label_counts"],
        destination,
    )
    return destination
