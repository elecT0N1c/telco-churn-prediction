import tomllib
from dataclasses import dataclass
from pathlib import Path
from typing import Any

PROJECT_ROOT = Path(__file__).resolve().parents[1]
DEFAULT_CONFIG = PROJECT_ROOT / "config.toml"


@dataclass(frozen=True)
class Settings:
    data_path: Path
    log_dir: Path
    run_dir: Path
    random_seed: int
    test_size: float
    model_params: dict[str, Any]
    log_level: str


def load_settings(config_path: Path = DEFAULT_CONFIG) -> Settings:
    config_path = config_path.resolve()
    with config_path.open("rb") as source:
        config = tomllib.load(source)

    paths = config["paths"]
    training = config["training"]
    test_size = training["test_size"]
    seed = training["random_seed"]
    if not 0 < test_size < 1:
        raise ValueError("training.test_size must be between 0 and 1.")
    if type(seed) is not int or not 0 <= seed < 2**32:
        raise ValueError("training.random_seed must be an integer from 0 to 2**32 - 1.")
    model_params = dict(config["model"])
    if "random_state" in model_params:
        raise ValueError("Set the model's random seed in training.random_seed.")

    return Settings(
        data_path=(config_path.parent / paths["dataset"]).resolve(),
        log_dir=(config_path.parent / paths["logs"]).resolve(),
        run_dir=(config_path.parent / paths["runs"]).resolve(),
        random_seed=seed,
        test_size=test_size,
        model_params=model_params,
        log_level=config["logging"]["level"].upper(),
    )
