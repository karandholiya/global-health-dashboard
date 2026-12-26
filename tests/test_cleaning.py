import pandas as pd
import pytest

from src import data
from src.data import clean, latest_year_with_good_coverage, load_indicator, tidy


def test_keeps_only_countries_with_tidy_columns(raw_life):
    df = tidy(raw_life)
    assert list(df.columns) == ["country", "code", "year", "value"]
    assert "World" not in set(df["country"])
    assert "Europe (OWID)" not in set(df["country"])


def test_report_counts_every_removed_row(raw_life):
    df, report = clean(raw_life, valid_range=(0, 120))
    assert report.rows_in == 11
    assert report.regions_removed == 2
    assert report.missing_values_removed == 1  # Peru has no value
    assert report.out_of_range_removed == 1  # Mali: 300 years is impossible
    assert report.duplicates_removed == 1  # Chad 2020 appears twice
    assert report.rows_out == len(df) == 6
    assert (
        report.rows_in
        - report.regions_removed
        - report.missing_values_removed
        - report.out_of_range_removed
        - report.duplicates_removed
        == report.rows_out
    )


def test_missing_values_are_dropped_not_turned_into_zero(raw_life):
    df = tidy(raw_life)
    assert "Peru" not in set(df["country"])
    assert (df["value"] != 0).all()


def test_true_zero_is_kept():
    raw = pd.DataFrame({"Entity": ["A"], "Code": ["AAA"], "Year": [2020], "Deaths": [0.0]})
    df = tidy(raw)
    assert len(df) == 1 and df.loc[0, "value"] == 0.0


def test_non_numeric_values_are_dropped():
    raw = pd.DataFrame({"Entity": ["A", "B"], "Code": ["AAA", "BBB"], "Year": [2020, 2020], "v": ["12.5", "n/a"]})
    df = tidy(raw)
    assert list(df["country"]) == ["A"]
    assert df.loc[0, "value"] == 12.5


def test_conflicting_duplicates_keep_first_value():
    raw = pd.DataFrame({"Entity": ["A", "A"], "Code": ["AAA", "AAA"], "Year": [2020, 2020], "v": [1.0, 2.0]})
    df, report = clean(raw)
    assert len(df) == 1 and df.loc[0, "value"] == 1.0
    assert report.duplicates_removed == 1


def test_types_are_predictable(raw_life):
    df = tidy(raw_life)
    assert df["year"].dtype == int
    assert df["value"].dtype == float


def test_missing_required_column_raises_clear_error():
    raw = pd.DataFrame({"Entity": ["A"], "Year": [2020], "v": [1.0]})
    with pytest.raises(ValueError, match="Code"):
        clean(raw)


def test_no_value_column_raises_clear_error():
    raw = pd.DataFrame({"Entity": ["A"], "Code": ["AAA"], "Year": [2020]})
    with pytest.raises(ValueError, match="value column"):
        clean(raw)


def test_empty_and_all_missing_tables_give_empty_result():
    empty = pd.DataFrame({"Entity": [], "Code": [], "Year": [], "v": []})
    assert tidy(empty).empty
    all_missing = pd.DataFrame({"Entity": ["A", "B"], "Code": ["AAA", "BBB"], "Year": [2020, 2021], "v": [None, None]})
    df, report = clean(all_missing)
    assert df.empty and report.missing_values_removed == 2


def test_latest_year_with_good_coverage(raw_life):
    df = tidy(raw_life)
    assert latest_year_with_good_coverage(df, min_countries=3) == 2020
    assert latest_year_with_good_coverage(df, min_countries=50) == 2020  # falls back to latest year
    assert latest_year_with_good_coverage(df.iloc[0:0]) is None


def test_load_indicator_uses_its_slug_and_valid_range(monkeypatch, raw_life):
    seen = []

    def fake_load_raw(slug):
        seen.append(slug)
        return raw_life, "snapshot"

    monkeypatch.setattr(data, "load_raw", fake_load_raw)
    df, report, origin = load_indicator("Life expectancy")
    assert seen == ["life-expectancy"]
    assert report.out_of_range_removed == 1  # the indicator's valid range was applied
    assert origin == "snapshot"
    assert not df.empty


def test_load_indicator_passes_on_network_errors(monkeypatch):
    def broken(slug):
        raise OSError("no internet")

    monkeypatch.setattr(data, "load_raw", broken)
    with pytest.raises(OSError):
        load_indicator("Life expectancy")
