import argparse
import logging
from pathlib import Path

from churn.config import DEFAULT_CONFIG, load_settings
from churn.eda import run_eda
from churn.logging_utils import configure_logging
from churn.predict import run_prediction
from churn.train import run_training

LOGGER = logging.getLogger("churn")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Telco customer churn workflows")
    parser.add_argument("--config", type=Path, default=DEFAULT_CONFIG, help="TOML configuration file")
    commands = parser.add_subparsers(dest="command")
    commands.add_parser("eda", help="Describe the configured labeled dataset")
    commands.add_parser("train", help="Fit and evaluate a model on the configured dataset")
    predict = commands.add_parser("predict", help="Score an input CSV with a saved model")
    predict.add_argument("--model", type=Path, required=True, help="Model from a training run")
    predict.add_argument("--input", type=Path, required=True, help="CSV of customer features")
    args = parser.parse_args(argv)
    if args.command is None:
        parser.print_help()
        return 0

    try:
        settings = load_settings(args.config)
        log_path = configure_logging(settings.log_dir, settings.log_level)
    except (KeyError, OSError, TypeError, ValueError) as error:
        parser.exit(2, f"Configuration error: {error}\n")

    LOGGER.info("Running %s. Log file %s", args.command, log_path)
    try:
        if args.command == "eda":
            run_eda(settings.data_path, settings.run_dir)
        elif args.command == "train":
            run_training(settings)
        else:
            run_prediction(args.model, args.input, settings.run_dir)
    except (OSError, ValueError) as error:
        LOGGER.error("%s failed: %s", args.command, error)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
