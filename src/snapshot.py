"""Where the raw data comes from: files stored in the repo, or Our World in Data.

The snapshot files are the untouched CSVs from Our World in Data, so the app
runs the same cleaning on them as on a live download.
"""

from __future__ import annotations

import io
import json
import urllib.request
from collections.abc import Callable
from pathlib import Path

import pandas as pd

OWID_URL = "https://ourworldindata.org/grapher/{slug}.csv?v=1&csvType=full"
SNAPSHOT_DIR = Path(__file__).resolve().parent.parent / "data" / "snapshot"
DATES_FILE = "dates.json"


def download_raw(slug: str, timeout: float = 30) -> bytes:
    """Download one indicator's CSV. Raises OSError if that fails."""
    request = urllib.request.Request(OWID_URL.format(slug=slug), headers={"User-Agent": "Mozilla/5.0"})
    with urllib.request.urlopen(request, timeout=timeout) as response:
        return response.read()


def parse(content: bytes) -> pd.DataFrame:
    """Turn downloaded CSV bytes into a table. Raises ValueError if they are not a CSV."""
    return pd.read_csv(io.BytesIO(content))


def snapshot_path(slug: str, folder: Path = SNAPSHOT_DIR) -> Path:
    """File that holds the stored copy of one indicator."""
    return folder / f"{slug}.csv"


def snapshot_dates(folder: Path = SNAPSHOT_DIR) -> dict[str, str]:
    """For each stored indicator, the day (YYYY-MM-DD) its current data was downloaded."""
    path = folder / DATES_FILE
    return json.loads(path.read_text(encoding="utf-8")) if path.exists() else {}


def load_raw(
    slug: str,
    folder: Path = SNAPSHOT_DIR,
    fetch: Callable[[str], bytes] = download_raw,
) -> tuple[pd.DataFrame, str]:
    """Raw table for one indicator, and where it came from: "snapshot" or "live".

    Use the stored file if it is there and readable. Otherwise download the data.
    If the download fails too, its OSError reaches the caller, which shows the error.
    """
    try:
        return pd.read_csv(snapshot_path(slug, folder)), "snapshot"
    except (OSError, ValueError):  # file missing, or damaged so pandas cannot read it
        return parse(fetch(slug)), "live"
