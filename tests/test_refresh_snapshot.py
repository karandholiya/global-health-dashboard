"""The refresh must never replace good data with a broken download. No internet needed."""

import pytest

from scripts.refresh_snapshot import refresh_one, rejection_reason
from src.indicators import INDICATORS
from src.snapshot import snapshot_dates, snapshot_path

LIFE = INDICATORS["Life expectancy"]


def csv(rows: int) -> bytes:
    """An OWID-style file with one country and `rows` years."""
    lines = [f"France,FRA,{1900 + k},{50 + k / 10}" for k in range(rows)]
    return "\n".join(["Entity,Code,Year,Life expectancy", *lines]).encode()


def test_good_file_is_accepted():
    assert rejection_reason(csv(100), csv(98), LIFE) is None


def test_first_file_has_nothing_to_compare_with():
    assert rejection_reason(csv(100), None, LIFE) is None


@pytest.mark.parametrize("bad", [b"", b"<html>Service unavailable</html>", b"Entity,Code,Year,Life expectancy\n"])
def test_broken_files_are_rejected(bad):
    assert rejection_reason(bad, None, LIFE) is not None


def test_file_that_lost_many_rows_is_rejected():
    assert "fell from 100 to 50" in rejection_reason(csv(50), csv(100), LIFE)


def test_refresh_saves_the_file_and_its_date(tmp_path):
    assert refresh_one(LIFE, "2026-01-05", tmp_path, fetch=lambda slug: csv(10)) == "updated"
    assert snapshot_path(LIFE.slug, tmp_path).read_bytes() == csv(10)
    assert snapshot_dates(tmp_path) == {LIFE.slug: "2026-01-05"}


def test_unchanged_data_keeps_its_old_date(tmp_path):
    refresh_one(LIFE, "2026-01-05", tmp_path, fetch=lambda slug: csv(10))
    assert refresh_one(LIFE, "2026-01-12", tmp_path, fetch=lambda slug: csv(10)) == "unchanged"
    assert snapshot_dates(tmp_path) == {LIFE.slug: "2026-01-05"}


def test_rejected_download_leaves_the_stored_file_alone(tmp_path):
    refresh_one(LIFE, "2026-01-05", tmp_path, fetch=lambda slug: csv(100))
    with pytest.raises(ValueError, match="usable rows fell"):
        refresh_one(LIFE, "2026-01-12", tmp_path, fetch=lambda slug: csv(5))
    assert snapshot_path(LIFE.slug, tmp_path).read_bytes() == csv(100)
    assert snapshot_dates(tmp_path) == {LIFE.slug: "2026-01-05"}
