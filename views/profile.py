"""Country profile tab: every indicator for one country."""

from __future__ import annotations

import pandas as pd
import plotly.express as px
import streamlit as st

from src.data import country_profile
from src.indicators import INDICATORS
from views.common import BLUE, MUTED, csv_button, hover_format, keep_valid, try_get

PER_ROW = 5
MEDIAN = "Median of all countries"


def metric_cards(profile: pd.DataFrame) -> None:
    """Latest value of every indicator, next to the median of all countries that year."""
    for start in range(0, len(profile), PER_ROW):
        for column, row in zip(st.columns(PER_ROW), profile.iloc[start : start + PER_ROW].itertuples(), strict=False):
            ind = INDICATORS[row.indicator]
            if pd.isna(row.latest_value):
                column.metric(row.indicator, "No data")
                continue
            column.metric(f"{row.indicator} ({row.year})", f"{row.latest_value:,.{ind.decimals}f}")
            median = f"{row.median_all_countries:,.{ind.decimals}f}"
            column.caption(f"{ind.unit} · median of {row.countries_that_year} countries: {median}")


def trend_chart(table: pd.DataFrame, name: str, country: str) -> None:
    """One country over time against the median of all countries."""
    ind = INDICATORS[name]
    own = table[table["country"] == country]
    st.markdown(f"**{name}**")
    if own.empty:
        st.info(f"No {ind.short} data for {country}.")
        return
    median = table.groupby("year", as_index=False)["value"].median().assign(series=MEDIAN)
    line = pd.concat([own[["year", "value"]].assign(series=country), median])
    line = line[line["year"].between(max(own["year"].min(), 1950), own["year"].max())]
    fig = px.line(
        line,
        x="year",
        y="value",
        color="series",
        labels={"value": ind.unit, "year": "Year", "series": ""},
        color_discrete_map={country: BLUE, MEDIAN: MUTED},
        hover_data={"value": hover_format(ind)},
    )
    fig.update_traces(selector={"name": MEDIAN}, line={"dash": "dot"})
    fig.update_layout(height=280, margin={"l": 0, "r": 0, "t": 10, "b": 0}, legend={"orientation": "h", "y": -0.25})
    st.plotly_chart(fig, width="stretch", key=f"profile_{ind.slug}")


def render() -> None:
    loaded = {name: try_get(name) for name in INDICATORS}
    tables = {name: got[0] for name, got in loaded.items() if got is not None}
    if not tables:
        return
    countries = sorted(set().union(*(set(t["country"]) for t in tables.values())))
    keep_valid("profile_country", ["India", *countries])
    country = st.selectbox("Country", countries, key="profile_country")
    profile = country_profile(tables, country)

    st.subheader(f"{country}: latest available values")
    metric_cards(profile)
    st.caption("Each value comes from the latest year with data for this country, so years can differ.")

    columns = st.columns(2)
    for k, (name, table) in enumerate(tables.items()):
        with columns[k % 2]:
            trend_chart(table, name, country)

    names = {
        "latest_value": "latest value",
        "median_all_countries": "median of all countries (same year)",
        "countries_that_year": "countries in median",
    }
    csv_button(
        profile.rename(columns=names),
        f"Download {country} profile (CSV)",
        f"profile_{country.replace(' ', '_')}.csv",
        "dl_profile",
    )
