from pathlib import Path
from typing import BinaryIO

import pandas as pd


def read_csv(source: Path | BinaryIO) -> pd.DataFrame:
    frame = pd.read_csv(source, dtype="string", keep_default_na=False, encoding="utf-8-sig")
    if frame.empty:
        raise ValueError("The CSV must contain at least one customer row.")
    return frame
