"""Load and analyse global health indicators from Our World in Data.

Each indicator is downloaded as a CSV with the columns:
Entity (country name), Code (ISO3 code), Year, and one value column.
"""

from __future__ import annotations

import numpy as np
import pandas as pd

OWID_URL = "https://ourworldindata.org/grapher/{slug}.csv?v=1&csvType=full"

# Each indicator: display name -> (OWID slug, unit, whether higher is better)
INDICATORS: dict[str, tuple[str, str, bool]] = {
    "Life expectancy": ("life-expectancy", "years", True),
    "Child mortality (under 5)": ("child-mortality", "% of children", False),
    "Healthcare spending per person": (
        "annual-healthcare-expenditure-per-capita",
        "international $",
        True,
    ),
    "Share of population with access to clean water": (
        "proportion-using-safely-managed-drinking-water",
        "% of population",
        True,
    ),
}


def tidy(raw: pd.DataFrame) -> pd.DataFrame:
    """Turn an OWID CSV into columns: country, code, year, value.

    Keeps real countries only (they have a 3-letter ISO code). Regions such as
    "World" or "Europe" have no code or an OWID_ code and are dropped.
    """
    value_col = [c for c in raw.columns if c not in ("Entity", "Code", "Year")][0]
    df = raw.rename(
        columns={"Entity": "country", "Code": "code", "Year": "year", value_col: "value"}
    )[["country", "code", "year", "value"]]
    df = df.dropna(subset=["code", "value"])
    df = df[df["code"].str.len() == 3]
    df["year"] = df["year"].astype(int)
    df["value"] = pd.to_numeric(df["value"], errors="coerce")
    return df.dropna(subset=["value"]).reset_index(drop=True)


def load_indicator(name: str) -> pd.DataFrame:
    """Download one indicator and return it in tidy form."""
    slug = INDICATORS[name][0]
    raw = pd.read_csv(OWID_URL.format(slug=slug), storage_options={"User-Agent": "Mozilla/5.0"})
    return tidy(raw)


def latest_year_with_good_coverage(df: pd.DataFrame, min_countries: int = 100) -> int:
    """Most recent year that has data for at least `min_countries` countries."""
    counts = df.groupby("year")["country"].nunique()
    good = counts[counts >= min_countries]
    return int(good.index.max()) if not good.empty else int(df["year"].max())


def ranking(df: pd.DataFrame, year: int, higher_is_better: bool, n: int = 10) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Best and worst `n` countries for a given year."""
    snap = df[df["year"] == year].sort_values("value", ascending=not higher_is_better)
    return snap.head(n), snap.tail(n).iloc[::-1]


def biggest_change(df: pd.DataFrame, start: int, end: int, higher_is_better: bool, n: int = 5) -> pd.DataFrame:
    """Countries that improved the most between two years."""
    a = df[df["year"] == start].set_index("country")["value"]
    b = df[df["year"] == end].set_index("country")["value"]
    change = (b - a).dropna()
    change = change.sort_values(ascending=not higher_is_better)
    out = change.head(n).reset_index()
    out.columns = ["country", "change"]
    return out


def merge_indicators(x: pd.DataFrame, y: pd.DataFrame, year: int) -> pd.DataFrame:
    """Join two indicators on country for one year (for a scatter plot)."""
    xs = x[x["year"] == year][["country", "code", "value"]].rename(columns={"value": "x"})
    ys = y[y["year"] == year][["country", "value"]].rename(columns={"value": "y"})
    return xs.merge(ys, on="country").dropna()


def correlation(merged: pd.DataFrame, log_x: bool = False) -> float:
    """Pearson correlation between x and y (optionally on log(x))."""
    if len(merged) < 3:
        return float("nan")
    x = np.log10(merged["x"].clip(lower=1e-9)) if log_x else merged["x"]
    return float(np.corrcoef(x, merged["y"])[0, 1])
