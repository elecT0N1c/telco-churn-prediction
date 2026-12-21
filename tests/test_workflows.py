import hashlib
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

import joblib
import pandas as pd

from churn.artifacts import run_output
from churn.cleaning import CATEGORICAL_FEATURES, clean_features, clean_target
from churn.data_io import read_csv
from churn.eda import summarize
from churn.features import build_pipeline

MAIN = Path(__file__).resolve().parents[1] / "main.py"


class WorkflowTests(unittest.TestCase):
    def setUp(self) -> None:
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name)
        self.data_path = self.root / "customers.csv"
        self.config_path = self.root / "test.toml"
        self.config_path.write_text(
            """
[paths]
dataset = "customers.csv"
logs = "logs"
runs = "runs"

[training]
random_seed = 42
test_size = 0.25

[model]
max_iter = 1000

[logging]
level = "INFO"
""".lstrip(),
            encoding="utf-8",
        )
        rows = []
        for index in range(24):
            row = dict.fromkeys(CATEGORICAL_FEATURES, "No")
            row.update(
                customerID=f"{index:03d}",
                tenure=str(index),
                MonthlyCharges=str(50 + index),
                TotalCharges=" " if index == 0 else str(50 * index),
                Contract=f"synthetic-{index}",
                Churn="Yes" if index % 4 == 0 else "No",
            )
            rows.append(row)
        pd.DataFrame(rows).to_csv(self.data_path, index=False)

    def run_cli(self, *args: str) -> subprocess.CompletedProcess:
        return subprocess.run(
            [sys.executable, "-B", str(MAIN), "--config", str(self.config_path), *args],
            cwd=self.root,
            capture_output=True,
            text=True,
            check=False,
        )

    def test_cleaning_preserves_category_and_validates_inputs(self) -> None:
        frame = read_csv(self.data_path)
        frame.loc[0, "OnlineSecurity"] = " No internet service "
        cleaned = clean_features(frame)
        self.assertEqual(frame.loc[0, "customerID"], "000")
        self.assertNotIn("customerID", cleaned)
        self.assertNotIn("Churn", cleaned)
        self.assertTrue(pd.isna(cleaned.loc[0, "TotalCharges"]))
        self.assertEqual(cleaned.loc[0, "OnlineSecurity"], "No internet service")
        self.assertEqual(clean_target(frame).iloc[0], 1)

        with self.assertRaisesRegex(ValueError, "Missing feature columns: tenure"):
            clean_features(frame.drop(columns="tenure"))
        frame.loc[0, "tenure"] = "unknown"
        with self.assertRaisesRegex(ValueError, "Invalid numeric value in tenure"):
            clean_features(frame)
        frame.loc[0, "Churn"] = ""
        with self.assertRaisesRegex(ValueError, "labels must be Yes or No"):
            clean_target(frame)

    def test_blank_total_charges_are_zero_only_for_zero_tenure(self) -> None:
        frame = read_csv(self.data_path)
        frame.loc[1, "TotalCharges"] = " "
        frame.loc[2, "tenure"] = "0"
        frame.loc[3, ["tenure", "TotalCharges"]] = [" ", " "]
        frame.loc[4, ["tenure", "TotalCharges"]] = ["0", ""]

        before_imputation = build_pipeline(42, {})[:-2].fit_transform(frame)

        self.assertEqual(before_imputation.loc[0, "TotalCharges"], 0.0)
        self.assertTrue(pd.isna(before_imputation.loc[1, "TotalCharges"]))
        self.assertEqual(before_imputation.loc[2, "TotalCharges"], 100.0)
        self.assertTrue(pd.isna(before_imputation.loc[3, "TotalCharges"]))
        self.assertEqual(before_imputation.loc[4, "TotalCharges"], 0.0)
        self.assertEqual(frame.loc[0, "TotalCharges"], " ")

    def test_eda_cli_and_logging(self) -> None:
        execution = self.run_cli("eda")
        self.assertEqual(execution.returncode, 0, execution.stderr)
        self.assertIn("EDA complete", execution.stderr)
        log_path, = (self.root / "logs").glob("*.log")
        self.assertIn("EDA complete", log_path.read_text(encoding="utf-8"))
        output, = (self.root / "runs").glob("eda-*/summary.json")
        summary = json.loads(output.read_text(encoding="utf-8"))
        self.assertEqual(summary["label_counts"], {"No": 18, "Yes": 6})
        self.assertEqual(summary["missing_counts"], {"TotalCharges": 1})

    def test_eda_handles_missing_contract(self) -> None:
        frame = read_csv(self.data_path)
        frame.loc[0, "Contract"] = " "
        summary = summarize(frame)
        json.dumps(summary, allow_nan=False)
        missing = [group for group in summary["churn_by_contract"] if group["contract"] is None]
        self.assertEqual(missing, [{"contract": None, "customers": 1, "churned": 1, "churn_rate": 1}])

    def test_training_and_prediction_use_the_saved_pipeline(self) -> None:
        execution = self.run_cli("train")
        self.assertEqual(execution.returncode, 0, execution.stderr)
        run, = (self.root / "runs").glob("train-*")
        experiment = json.loads((run / "experiment.json").read_text(encoding="utf-8"))
        metrics = json.loads((run / "metrics.json").read_text(encoding="utf-8"))
        test_results = pd.read_csv(run / "test_predictions.csv", dtype={"customerID": str})
        self.assertEqual(experiment["configuration"]["random_seed"], 42)
        self.assertEqual(experiment["data"]["sha256"], hashlib.sha256(self.data_path.read_bytes()).hexdigest())
        self.assertEqual(metrics["test_count"], 6)
        self.assertEqual(len(test_results), 6)
        self.assertTrue(test_results["churn_probability"].between(0, 1).all())
        self.assertEqual(sum(sum(row) for row in metrics["confusion_matrix"]), 6)

        model_path = run / "model.joblib"
        model = joblib.load(model_path)
        preprocess = model.named_steps["preprocess"]
        holdout = test_results["row_index"].tolist()
        raw = read_csv(self.data_path)
        training_features = clean_features(raw.drop(index=holdout))
        tenure_median = preprocess.named_transformers_["numeric"].named_steps["impute"].statistics_[0]
        self.assertEqual(tenure_median, training_features["tenure"].median())
        encoder = preprocess.named_transformers_["categorical"].named_steps["encode"]
        contract_index = CATEGORICAL_FEATURES.index("Contract")
        self.assertTrue(set(encoder.categories_[contract_index]).isdisjoint(raw.loc[holdout, "Contract"]))

        input_path = self.root / "unlabeled.csv"
        new_rows = raw.loc[holdout].drop(columns="Churn")
        new_rows.to_csv(input_path, index=False)
        execution = self.run_cli("predict", "--model", str(model_path), "--input", str(input_path))
        self.assertEqual(execution.returncode, 0, execution.stderr)
        output, = (self.root / "runs").glob("predict-*/predictions.csv")
        predictions = pd.read_csv(output, dtype={"customerID": str})
        pd.testing.assert_frame_equal(
            predictions.drop(columns="row_index"),
            test_results.drop(columns=["row_index", "actual_churn"]),
        )

        execution = self.run_cli("train")
        self.assertEqual(execution.returncode, 0, execution.stderr)
        repeat, = [path for path in (self.root / "runs").glob("train-*") if path != run]
        self.assertEqual((run / "metrics.json").read_bytes(), (repeat / "metrics.json").read_bytes())
        self.assertEqual(
            (run / "test_predictions.csv").read_bytes(),
            (repeat / "test_predictions.csv").read_bytes(),
        )

    def test_run_output_discards_failed_results(self) -> None:
        runs = self.root / "runs"
        with self.assertRaisesRegex(RuntimeError, "failed write"):
            with run_output(runs, "test") as (staging, _):
                (staging / "partial.txt").write_text("partial", encoding="utf-8")
                raise RuntimeError("failed write")
        self.assertEqual(list(runs.iterdir()), [])


if __name__ == "__main__":
    unittest.main()
