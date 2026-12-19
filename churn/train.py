import hashlib
import logging
import platform
from importlib.metadata import version
from io import BytesIO
from pathlib import Path

import joblib
from sklearn.model_selection import train_test_split

from churn.artifacts import run_output, write_json
from churn.cleaning import FEATURES, LABEL_NAMES, TARGET, clean_target
from churn.config import Settings
from churn.data_io import read_csv
from churn.evaluate import evaluate
from churn.features import build_pipeline
from churn.predict import predict_frame

LOGGER = logging.getLogger(__name__)


def run_training(settings: Settings) -> Path:
    content = settings.data_path.read_bytes()
    frame = read_csv(BytesIO(content))
    labels = clean_target(frame)
    if labels.nunique() != 2:
        raise ValueError("Training requires both Yes and No labels.")

    train_rows, test_rows, train_labels, test_labels = train_test_split(
        frame.drop(columns=TARGET),
        labels,
        test_size=settings.test_size,
        random_state=settings.random_seed,
        stratify=labels,
    )
    if train_labels.nunique() != 2 or test_labels.nunique() != 2:
        raise ValueError("The training and test splits must each contain both labels.")
    LOGGER.info("Training on %s rows, holding out %s rows", len(train_rows), len(test_rows))
    model = build_pipeline(settings.random_seed, settings.model_params)
    model.fit(train_rows, train_labels)

    predictions = predict_frame(model, test_rows)
    metrics = evaluate(test_labels, predictions)
    predictions["actual_churn"] = test_labels.map(LABEL_NAMES).to_numpy()
    estimator = model.named_steps["model"]
    experiment = {
        "configuration": {
            "random_seed": settings.random_seed,
            "test_size": settings.test_size,
            "stratified": True,
            "model": type(estimator).__name__,
            "model_parameters": estimator.get_params(),
            "feature_columns": list(FEATURES),
            "target": TARGET,
        },
        "data": {
            "path": str(settings.data_path),
            "sha256": hashlib.sha256(content).hexdigest(),
            "train_rows": len(train_rows),
            "test_rows": len(test_rows),
        },
        "environment": {
            "python": platform.python_version(),
            **{name: version(name) for name in ("numpy", "pandas", "scikit-learn", "scipy", "joblib")},
        },
    }

    with run_output(settings.run_dir, "train") as (staging, destination):
        joblib.dump(model, staging / "model.joblib")
        write_json(staging / "experiment.json", experiment)
        write_json(staging / "metrics.json", metrics)
        predictions.to_csv(staging / "test_predictions.csv", index=False)
    LOGGER.info("Training complete: ROC AUC %.4f, output %s", metrics["roc_auc"], destination)
    return destination
