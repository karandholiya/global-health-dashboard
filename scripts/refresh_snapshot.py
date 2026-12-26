"""Refresh the data files stored in data/snapshot from Our World in Data.

Run with:  python -m scripts.refresh_snapshot

A new file replaces the old one only if it passes the checks in
`rejection_reason`, so a broken download can never damage the live app.
"""

from __future__ import annotations

import json
import sys
from collections.abc import Callable
from datetime import UTC, datetime
from pathlib import Path

from src.data import clean
from src.indicators import INDICATORS, Indicator
from src.snapshot import DATES_FILE, SNAPSHOT_DIR, download_raw, parse, snapshot_dates, snapshot_path

MIN_SHARE_OF_OLD_ROWS = 0.95  # a new file with fewer usable rows than this is suspicious


def usable_rows(content: bytes, ind: Indicator) -> int:
    """How many rows survive cleaning. Raises ValueError if the file has an unexpected format."""
    return clean(parse(content), ind.valid_range)[1].rows_out


def rejection_reason(new: bytes, old: bytes | None, ind: Indicator) -> str | None:
    """Why a new download should not replace the stored file, or None if it is fine."""
    try:
        new_rows = usable_rows(new, ind)
    except ValueError as err:
        return f"unreadable ({err})"
    if new_rows == 0:
        return "no usable rows"
    if old is not None:
        old_rows = usable_rows(old, ind)
        if new_rows < MIN_SHARE_OF_OLD_ROWS * old_rows:
            return f"usable rows fell from {old_rows} to {new_rows}"
    return None


def refresh_one(
    ind: Indicator,
    today: str,
    folder: Path = SNAPSHOT_DIR,
    fetch: Callable[[str], bytes] = download_raw,
) -> str:
    """Update one stored file and its date. Returns "updated" or "unchanged".

    Raises OSError if the download fails and ValueError if the new file is rejected.
    In both cases the stored file is left as it was.
    """
    path = snapshot_path(ind.slug, folder)
    old = path.read_bytes() if path.exists() else None
    new = fetch(ind.slug)
    if new == old:
        return "unchanged"
    reason = rejection_reason(new, old, ind)
    if reason:
        raise ValueError(reason)

    folder.mkdir(parents=True, exist_ok=True)
    path.write_bytes(new)
    dates = snapshot_dates(folder) | {ind.slug: today}
    (folder / DATES_FILE).write_text(json.dumps(dates, indent=2, sort_keys=True) + "\n", encoding="utf-8", newline="\n")
    return "updated"


def main() -> int:
    """Refresh every indicator. Returns 1 if any of them failed, so the weekly job is marked as failed."""
    today = datetime.now(UTC).strftime("%Y-%m-%d")
    failed = False
    for ind in INDICATORS.values():
        try:
            print(f"{ind.slug}: {refresh_one(ind, today)}")
        except (OSError, ValueError) as err:
            failed = True
            print(f"{ind.slug}: kept the old file ({err})")
    return int(failed)


if __name__ == "__main__":
    sys.exit(main())
