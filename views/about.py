"""About the data tab: indicators, methods and limits."""

from __future__ import annotations

import streamlit as st

from src.indicators import INDICATORS
from views.common import Page

DIRECTION = {True: "higher is better", False: "lower is better", None: "not ranked as better or worse"}


def render(page: Page) -> None:
    st.subheader("Indicators")
    for ind in INDICATORS.values():
        text = f"**{ind.name}** ({ind.unit}; {ind.kind}; {DIRECTION[ind.higher_is_better]}). {ind.caveat} "
        st.markdown((text + f"*Source: {ind.source}.*").replace("$", "\\$"))
    st.subheader("Methodology")
    st.markdown(
        "- **Cleaning:** only countries and territories are kept (regions like 'World' are removed). Missing values "
        "are dropped, never replaced with zero. Implausible values and duplicate rows are removed.\n"
        "- **Median across countries:** each country counts once; it is not weighted by population.\n"
        "- **Change:** value in the end year minus value in the start year, only for countries with data in both.\n"
        "- **Correlation:** Pearson's r for countries with both values in the selected year; at least 10 countries. "
        "Correlation does not show causation.\n"
        "- **Forecasts and groups:** see the explanations at the bottom of those tabs."
    )
    report = page.report
    st.markdown(
        f"**Cleaning for '{page.name}':** {report.rows_in:,} rows downloaded; removed {report.regions_removed:,} "
        f"region rows, {report.missing_values_removed:,} missing values, {report.out_of_range_removed:,} implausible "
        f"values and {report.duplicates_removed:,} duplicates; {report.rows_out:,} rows used."
    )
    st.caption(f"Data downloaded from Our World in Data on {page.downloaded}. A weekly job checks for newer data.")
