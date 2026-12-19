import json
from collections.abc import Iterator
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path
from tempfile import TemporaryDirectory
from uuid import uuid4


@contextmanager
def run_output(root: Path, name: str) -> Iterator[tuple[Path, Path]]:
    root.mkdir(parents=True, exist_ok=True)
    timestamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    destination = root / f"{name}-{timestamp}-{uuid4().hex[:8]}"
    with TemporaryDirectory(dir=root, prefix=".tmp-") as temporary:
        staging = Path(temporary) / "output"
        staging.mkdir()
        yield staging, destination
        staging.rename(destination)


def write_json(path: Path, document: dict) -> None:
    with path.open("w", encoding="utf-8") as output:
        json.dump(document, output, ensure_ascii=False, indent=2, allow_nan=False)
        output.write("\n")
