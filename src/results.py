"""Read and write the forecasts and country groups that are computed ahead of time.

`scripts/build_models.py` computes them whenever the data changes. The app only
reads the files, so it starts fast and does not need scikit-learn.
"""

from __future__ import annotations

import json
from pathlib import Path

import pandas as pd

RESULTS_DIR = Path(__file__).resolve().parent.parent / "data" / "results"


def save(tables: dict[str, pd.DataFrame], backtest: dict, folder: Path = RESULTS_DIR) -> None:
    """Write one CSV per table, and the backtest summary as JSON."""
    folder.mkdir(parents=True, exist_ok=True)
    for name, table in tables.items():
        table.to_csv(folder / f"{name}.csv", index=False, float_format="%.4g", lineterminator="\n", encoding="utf-8")
    text = json.dumps(backtest, indent=2) + "\n"
    (folder / "backtest.json").write_text(text, encoding="utf-8", newline="\n")


def load_table(name: str, folder: Path = RESULTS_DIR) -> pd.DataFrame:
    """One saved table: "forecast", "backtest_by_country", "groups" or "group_number_scores"."""
    return pd.read_csv(folder / f"{name}.csv")


def load_backtest(folder: Path = RESULTS_DIR) -> dict:
    """Backtest summary, by indicator name."""
    return json.loads((folder / "backtest.json").read_text(encoding="utf-8"))
