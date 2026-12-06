"""Load, clean and analyse global health indicators from Our World in Data.

Each indicator is downloaded as a CSV with the columns Entity (country name),
Code (ISO3 code), Year, and one value column. Everything in this module is
plain pandas, independent of the Streamlit interface, so it can be unit-tested.

Missing data is never filled in: a country with no value for a year is simply
left out of calculations for that year, and the number of countries used is
reported alongside every result.
"""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np
import pandas as pd

from src.indicators import INDICATORS

OWID_URL = "https://ourworldindata.org/grapher/{slug}.csv?v=1&csvType=full"
REQUIRED_COLUMNS = ("Entity", "Code", "Year")
TIDY_COLUMNS = ["country", "code", "year", "value"]


@dataclass
class CleaningReport:
    """What happened to the raw rows during cleaning, so nothing is dropped silently."""

    rows_in: int = 0
    regions_removed: int = 0  # "World", "Europe", income groups, etc.
    missing_values_removed: int = 0  # blank or non-numeric values
    out_of_range_removed: int = 0  # implausible values, e.g. life expectancy of 300
    duplicates_removed: int = 0  # repeated country-year rows
    rows_out: int = 0


def clean(raw: pd.DataFrame, valid_range: tuple[float | None, float | None] = (None, None)) -> tuple[pd.DataFrame, CleaningReport]:
    """Turn a raw OWID table into tidy columns (country, code, year, value) plus a report.

    Rules:
    - Only real countries are kept (3-letter ISO code). Regions have no code or an OWID_ code.
    - Missing or non-numeric values are removed, never replaced with zero.
    - Values outside `valid_range` are removed as implausible.
    - If a country has several rows for the same year, only the first is kept.
    """
    missing = [c for c in REQUIRED_COLUMNS if c not in raw.columns]
    if missing:
        raise ValueError(f"Unexpected data format: missing column(s) {missing}")
    value_cols = [c for c in raw.columns if c not in REQUIRED_COLUMNS]
    if not value_cols:
        raise ValueError("Unexpected data format: no value column found")

    report = CleaningReport(rows_in=len(raw))
    df = raw.rename(columns={"Entity": "country", "Code": "code", "Year": "year", value_cols[0]: "value"})
    df = df[TIDY_COLUMNS].copy()

    is_country = df["code"].astype("string").str.fullmatch(r"[A-Z]{3}").fillna(False).astype(bool)
    report.regions_removed = int((~is_country).sum())
    df = df[is_country]

    df["year"] = pd.to_numeric(df["year"], errors="coerce")
    df["value"] = pd.to_numeric(df["value"], errors="coerce")
    has_value = df["value"].notna() & df["year"].notna()
    report.missing_values_removed = int((~has_value).sum())
    df = df[has_value]

    low, high = valid_range
    in_range = pd.Series(True, index=df.index)
    if low is not None:
        in_range &= df["value"] >= low
    if high is not None:
        in_range &= df["value"] <= high
    report.out_of_range_removed = int((~in_range).sum())
    df = df[in_range]

    before = len(df)
    df = df.drop_duplicates(subset=["code", "year"], keep="first")
    report.duplicates_removed = before - len(df)

    df = df.astype({"country": "string", "code": "string", "year": int, "value": float})
    df = df.sort_values(["country", "year"]).reset_index(drop=True)
    report.rows_out = len(df)
    return df, report


def tidy(raw: pd.DataFrame) -> pd.DataFrame:
    """Shortcut for `clean` when the report is not needed."""
    return clean(raw)[0]


def load_indicator(name: str) -> tuple[pd.DataFrame, CleaningReport]:
    """Download one indicator and return the clean table and its cleaning report.

    Raises OSError if the download fails and ValueError if the file has an unexpected format.
    """
    ind = INDICATORS[name]
    raw = pd.read_csv(OWID_URL.format(slug=ind.slug), storage_options={"User-Agent": "Mozilla/5.0"})
    return clean(raw, ind.valid_range)


def latest_year_with_good_coverage(df: pd.DataFrame, min_countries: int = 100) -> int | None:
    """Most recent year with data for at least `min_countries` countries.

    Falls back to the latest year with any data. Returns None for an empty table.
    """
    if df.empty:
        return None
    counts = df.groupby("year")["country"].nunique()
    good = counts[counts >= min_countries]
    return int(good.index.max()) if not good.empty else int(df["year"].max())


def _one_year(df: pd.DataFrame, year: int) -> pd.DataFrame:
    return df[df["year"] == year].drop_duplicates(subset=["country"]).dropna(subset=["value"])


def ranking(df: pd.DataFrame, year: int, higher_is_better: bool | None, n: int = 10) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Countries at each end of the ranking for one year.

    Returns (top, bottom). `top` starts with the highest value, unless lower is
    better (`higher_is_better=False`), in which case it starts with the lowest.
    `bottom` starts with the opposite extreme. The two lists never overlap, and
    ties are broken alphabetically so the result is always the same.
    """
    snap = _one_year(df, year)
    descending = higher_is_better is not False
    snap = snap.sort_values(["value", "country"], ascending=[not descending, True], kind="mergesort")
    top = snap.head(n)
    rest = snap.iloc[len(top):]
    bottom = rest.iloc[::-1].head(n)
    return top.reset_index(drop=True), bottom.reset_index(drop=True)


def biggest_change(
    df: pd.DataFrame,
    start: int,
    end: int,
    higher_is_better: bool | None,
    n: int = 5,
    largest_decline: bool = False,
) -> pd.DataFrame:
    """Countries whose value changed most between `start` and `end`.

    Only countries with a value in BOTH years are compared, so every country is
    measured over the same period. By default the biggest improvements come
    first: largest increases, or largest decreases when lower is better. For
    indicators with no "better" direction, the largest increases come first.
    Set `largest_decline=True` to get the opposite end.

    Columns: country, start_value, end_value, change (end - start) and
    pct_change (NaN when the start value is 0, where a percentage is undefined).
    """
    columns = ["country", "start_value", "end_value", "change", "pct_change"]
    a = _one_year(df, start).set_index("country")["value"].rename("start_value")
    b = _one_year(df, end).set_index("country")["value"].rename("end_value")
    both = pd.concat([a, b], axis=1, join="inner").dropna()
    if both.empty:
        return pd.DataFrame(columns=columns)

    both["change"] = both["end_value"] - both["start_value"]
    start_nonzero = both["start_value"].where(both["start_value"] != 0)
    both["pct_change"] = both["change"] / start_nonzero * 100

    increases_first = higher_is_better is not False
    if largest_decline:
        increases_first = not increases_first
    both = both.reset_index(names="country")
    both = both.sort_values(["change", "country"], ascending=[not increases_first, True], kind="mergesort")
    return both.head(n)[columns].reset_index(drop=True)


def countries_compared(df: pd.DataFrame, start: int, end: int) -> int:
    """How many countries have a value in both years (the sample behind biggest_change)."""
    a = set(_one_year(df, start)["country"])
    b = set(_one_year(df, end)["country"])
    return len(a & b)


def merge_indicators(x: pd.DataFrame, y: pd.DataFrame, year: int) -> pd.DataFrame:
    """Pair two indicators by country for one year (for a scatter plot).

    Only countries with a value for BOTH indicators that year are kept.
    Columns: country, code, x, y.
    """
    xs = _one_year(x, year)[["country", "code", "value"]].rename(columns={"value": "x"})
    ys = _one_year(y, year)[["country", "value"]].rename(columns={"value": "y"})
    return xs.merge(ys, on="country", how="inner").dropna(subset=["x", "y"]).reset_index(drop=True)


def correlation(merged: pd.DataFrame, log_x: bool = False, min_n: int = 3) -> float:
    """Pearson correlation between x and y, optionally using log10(x).

    Returns NaN when there are fewer than `min_n` pairs or when either variable
    is constant (correlation is undefined then). With log_x, rows where x <= 0
    are left out because the logarithm is undefined.
    """
    data = merged[["x", "y"]].dropna()
    if log_x:
        data = data[data["x"] > 0]
        data = data.assign(x=np.log10(data["x"]))
    if len(data) < min_n or data["x"].std() == 0 or data["y"].std() == 0:
        return float("nan")
    return float(np.corrcoef(data["x"], data["y"])[0, 1])


def correlation_strength(r: float) -> str:
    """Plain-language size of a correlation coefficient (common rule of thumb)."""
    if np.isnan(r):
        return "undefined"
    size = abs(r)
    if size < 0.3:
        return "weak"
    if size < 0.7:
        return "moderate"
    return "strong"
