import pandas as pd

from src.data import (
    biggest_change,
    correlation,
    latest_year_with_good_coverage,
    merge_indicators,
    ranking,
    tidy,
)


def sample_raw():
    return pd.DataFrame(
        {
            "Entity": ["France", "France", "India", "India", "World", "Europe (OWID)", "Chad", "Chad"],
            "Code": ["FRA", "FRA", "IND", "IND", "OWID_WRL", None, "TCD", "TCD"],
            "Year": [2000, 2020, 2000, 2020, 2020, 2020, 2000, 2020],
            "Life expectancy": [79.0, 82.0, 62.0, 70.0, 72.0, 78.0, 47.0, 52.0],
        }
    )


def test_tidy_keeps_only_countries():
    df = tidy(sample_raw())
    assert list(df.columns) == ["country", "code", "year", "value"]
    assert set(df["country"]) == {"France", "India", "Chad"}


def test_ranking_higher_is_better():
    df = tidy(sample_raw())
    top, bottom = ranking(df, 2020, higher_is_better=True, n=1)
    assert top.iloc[0]["country"] == "France"
    assert bottom.iloc[0]["country"] == "Chad"


def test_biggest_change():
    df = tidy(sample_raw())
    out = biggest_change(df, 2000, 2020, higher_is_better=True, n=1)
    assert out.iloc[0]["country"] == "India"
    assert out.iloc[0]["change"] == 8.0


def test_latest_year_with_good_coverage():
    df = tidy(sample_raw())
    assert latest_year_with_good_coverage(df, min_countries=3) == 2020


def test_merge_and_correlation():
    df = tidy(sample_raw())
    merged = merge_indicators(df, df, 2020)
    assert len(merged) == 3
    assert round(correlation(merged), 5) == 1.0
