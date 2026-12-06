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


def country_profile(tables: dict[str, pd.DataFrame], country: str) -> pd.DataFrame:
    """One country's most recent value for each indicator, with the year it comes from.

    Latest values can come from different years for different indicators, so the
    year is always returned next to the value. As a reference, the median across
    all countries for that SAME year is included, with how many countries it uses.
    Indicators with no data for the country get an empty row rather than a zero.
    """
    rows = []
    for name, df in tables.items():
        own = df[(df["country"] == country)].dropna(subset=["value"])
        if own.empty:
            rows.append({"indicator": name, "latest_value": np.nan, "year": None,
                         "median_all_countries": np.nan, "countries_that_year": 0})
            continue
        latest = own.loc[own["year"].idxmax()]
        year = int(latest["year"])
        same_year = _one_year(df, year)
        rows.append({
            "indicator": name,
            "latest_value": float(latest["value"]),
            "year": year,
            "median_all_countries": float(same_year["value"].median()),
            "countries_that_year": len(same_year),
        })
    out = pd.DataFrame(rows, columns=["indicator", "latest_value", "year", "median_all_countries", "countries_that_year"])
    return out.astype({"year": "Int64"})


def compare_countries(df: pd.DataFrame, countries: list[str], year: int) -> tuple[pd.DataFrame, list[str]]:
    """Values of the chosen countries in one year, largest first.

    Also returns the chosen countries that were left out because they have no
    value for that year, so the app can say so instead of hiding them.
    """
    snap = _one_year(df, year)
    shown = snap[snap["country"].isin(countries)][["country", "value"]]
    missing = sorted(set(countries) - set(shown["country"]))
    shown = shown.sort_values(["value", "country"], ascending=[False, True], kind="mergesort")
    return shown.reset_index(drop=True), missing


def _fmt(value: float, unit: str) -> str:
    if unit == "%":
        return f"{value:,.1f}%"
    if unit == "int-$":
        return f"${value:,.0f}"
    return f"{value:,.1f} {unit}".strip()


def _gap(value: float, unit: str) -> str:
    """Differences between percentages are percentage points, not percent."""
    return f"{value:,.1f} percentage points" if unit == "%" else _fmt(value, unit)


def insights(df: pd.DataFrame, ind, year: int, start: int) -> list[str]:
    """Short, factual observations about the selected indicator and years.

    Every sentence states its year(s) and how many countries it is based on,
    makes no causal claim, and never calls a country 'best overall'. Returns an
    empty list when there is no data for the year.
    """
    snap = _one_year(df, year)
    if snap.empty:
        return []
    u = ind.unit_short or ind.unit
    out = []

    top, bottom = ranking(df, year, ind.higher_is_better, n=1)
    first = f"**{ind.top_label()}** in {year}: {top.loc[0, 'country']} ({_fmt(top.loc[0, 'value'], u)})"
    if not bottom.empty:
        gap = abs(top.loc[0, "value"] - bottom.loc[0, "value"])
        first += (
            f"; {ind.bottom_label().lower()}: {bottom.loc[0, 'country']} ({_fmt(bottom.loc[0, 'value'], u)}). "
            f"A gap of {_gap(gap, u)} across {len(snap)} countries."
        )
    out.append(first)

    if start < year:
        a = _one_year(df, start).set_index("country")["value"]
        b = _one_year(df, year).set_index("country")["value"]
        both = pd.concat([a.rename("a"), b.rename("b")], axis=1, join="inner").dropna()
        m = len(both)
        if m:
            movers = biggest_change(df, start, year, ind.higher_is_better, n=1)
            row = movers.iloc[0]
            word = "improvement" if ind.has_direction else "increase"
            out.append(
                f"**Biggest {word} since {start}:** {row['country']}, from {_fmt(row['start_value'], u)} "
                f"to {_fmt(row['end_value'], u)}, out of {m} countries with data in both years."
            )
            diff = both["b"] - both["a"]
            if ind.higher_is_better is True:
                k, what = int((diff > 0).sum()), "improved"
            elif ind.higher_is_better is False:
                k, what = int((diff < 0).sum()), f"saw {ind.short} fall"
            else:
                k, what = int((diff > 0).sum()), "increased"
            out.append(
                f"**{k} of {m} countries ({k / m:.0%}) {what}** between {start} and {year}. "
                f"Their median went from {_fmt(both['a'].median(), u)} to {_fmt(both['b'].median(), u)}."
            )
    return out


def timelapse_years(years: list[int], end: int, span: int = 30, max_frames: int = 16) -> list[int]:
    """Evenly spaced years for an animation, always ending on `end`."""
    available = sorted(y for y in set(years) if end - span <= y <= end)
    if not available:
        return []
    step = max(1, -(-len(available) // max_frames))  # ceiling division
    picked = available[::-1][::step][::-1]
    return picked
