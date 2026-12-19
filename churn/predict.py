import logging
from pathlib import Path

import joblib
import pandas as pd
from sklearn.pipeline import Pipeline

from churn.artifacts import run_output
from churn.cleaning import CUSTOMER_ID, LABEL_NAMES, LABEL_VALUES
from churn.data_io import read_csv

LOGGER = logging.getLogger(__name__)


def predict_frame(model: Pipeline, frame: pd.DataFrame) -> pd.DataFrame:
    probabilities = model.predict_proba(frame)
    classes = model.classes_
    positive_index = list(classes).index(LABEL_VALUES["Yes"])
    predicted = classes[probabilities.argmax(axis=1)]

    result = pd.DataFrame({"row_index": frame.index})
    if CUSTOMER_ID in frame.columns:
        result[CUSTOMER_ID] = frame[CUSTOMER_ID].to_numpy()
    result["predicted_churn"] = [LABEL_NAMES[label] for label in predicted]
    result["churn_probability"] = probabilities[:, positive_index]
    return result


def run_prediction(model_path: Path, input_path: Path, run_dir: Path) -> Path:
    frame = read_csv(input_path)
    model = joblib.load(model_path)
    predictions = predict_frame(model, frame)
    with run_output(run_dir, "predict") as (staging, destination):
        predictions.to_csv(staging / "predictions.csv", index=False)
    LOGGER.info("Prediction complete: %s rows, output %s", len(predictions), destination)
    return destination
