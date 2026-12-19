import logging
from datetime import datetime, timezone
from pathlib import Path
from uuid import uuid4


def configure_logging(log_dir: Path, level: str) -> Path:
    if level not in logging.getLevelNamesMapping():
        raise ValueError(f"Unknown logging level: {level}")
    log_dir.mkdir(parents=True, exist_ok=True)
    timestamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    log_path = log_dir / f"{timestamp}-{uuid4().hex[:8]}.log"
    logging.basicConfig(
        level=level,
        format="%(asctime)s %(levelname)s %(name)s | %(message)s",
        handlers=[logging.StreamHandler(), logging.FileHandler(log_path, encoding="utf-8")],
        force=True,
    )
    return log_path
