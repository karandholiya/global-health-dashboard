"""Snapshot first, live download only as a backup. No internet needed."""

import io
import urllib.request

import pytest

from src.snapshot import download_raw, load_raw, parse, snapshot_path

STORED = b"Entity,Code,Year,Value\nFrance,FRA,2020,1\n"
LIVE = b"Entity,Code,Year,Value\nFrance,FRA,2020,2\n"


def fetch_live(slug):
    return LIVE


def fetch_offline(slug):
    raise OSError("no internet")


def test_uses_the_snapshot_without_downloading(tmp_path):
    snapshot_path("demo", tmp_path).write_bytes(STORED)
    df, origin = load_raw("demo", tmp_path, fetch=fetch_offline)  # would fail if it tried to download
    assert origin == "snapshot"
    assert df["Value"].tolist() == [1]


def test_downloads_when_there_is_no_snapshot(tmp_path):
    df, origin = load_raw("demo", tmp_path, fetch=fetch_live)
    assert origin == "live"
    assert df["Value"].tolist() == [2]


def test_downloads_when_the_snapshot_is_damaged(tmp_path):
    snapshot_path("demo", tmp_path).write_bytes(b"")  # an empty file cannot be read as a CSV
    df, origin = load_raw("demo", tmp_path, fetch=fetch_live)
    assert origin == "live"
    assert df["Value"].tolist() == [2]


def test_error_reaches_the_caller_when_both_fail(tmp_path):
    with pytest.raises(OSError, match="no internet"):
        load_raw("demo", tmp_path, fetch=fetch_offline)


def test_download_asks_for_the_right_indicator(monkeypatch):
    asked = []

    def fake_urlopen(request, timeout):
        asked.append(request.full_url)
        return io.BytesIO(LIVE)

    monkeypatch.setattr(urllib.request, "urlopen", fake_urlopen)
    assert download_raw("life-expectancy") == LIVE
    assert asked[0].startswith("https://ourworldindata.org/grapher/life-expectancy.csv")


def test_parse_reads_a_csv_and_rejects_an_empty_file():
    assert parse(LIVE)["Value"].tolist() == [2]
    with pytest.raises(ValueError):
        parse(b"")
