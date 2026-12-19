import pandas as pd
from sklearn.metrics import (
    accuracy_score,
    confusion_matrix,
    f1_score,
    precision_score,
    recall_score,
    roc_auc_score,
)

from churn.cleaning import LABEL_VALUES


def evaluate(labels: pd.Series, predictions: pd.DataFrame) -> dict:
    classes = predictions["predicted_churn"].map(LABEL_VALUES)
    return {
        "test_count": len(labels),
        "positive_label": "Yes",
        "accuracy": float(accuracy_score(labels, classes)),
        "precision": float(precision_score(labels, classes, zero_division=0)),
        "recall": float(recall_score(labels, classes, zero_division=0)),
        "f1": float(f1_score(labels, classes, zero_division=0)),
        "roc_auc": float(roc_auc_score(labels, predictions["churn_probability"])),
        "confusion_matrix_labels": ["No", "Yes"],
        "confusion_matrix": confusion_matrix(labels, classes, labels=[0, 1]).tolist(),
    }
