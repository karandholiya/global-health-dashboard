"""Relationships tab: scatter plot and correlation of two indicators."""

from __future__ import annotations

import numpy as np
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st

from src.data import correlation, correlation_strength, merge_indicators
from src.indicators import INDICATORS
from views.common import BLUE, ORANGE, Page, csv_button, keep_valid, try_get

DEFAULT_X = "Healthcare spending per person"
MIN_PAIRS = 10  # fewer countries than this is too small a sample to describe a relationship


def scatter(merged: pd.DataFrame, x_label: str, y_label: str, log_x: bool) -> go.Figure:
    """One dot per country, with the least-squares line."""
    fig = px.scatter(
        merged,
        x="x",
        y="y",
        hover_name="country",
        log_x=log_x,
        labels={"x": x_label, "y": y_label},
        color_discrete_sequence=[BLUE],
    )
    fig.update_traces(marker={"size": 8, "opacity": 0.8})
    usable = merged[merged["x"] > 0] if log_x else merged
    fit_x = np.log10(usable["x"]) if log_x else usable["x"]
    if fit_x.std() > 0:
        slope, intercept = np.polyfit(fit_x, usable["y"], 1)
        line_x = np.linspace(fit_x.min(), fit_x.max(), 50)
        fig.add_scatter(
            x=10**line_x if log_x else line_x,
            y=slope * line_x + intercept,
            mode="lines",
            name="Linear trend",
            line={"dash": "dash", "color": ORANGE},
            hoverinfo="skip",
        )
    fig.update_layout(height=480, legend={"orientation": "h", "y": 1.05})
    return fig


def render(page: Page) -> None:
    ind, year = page.ind, page.year
    st.subheader("How do two indicators relate?")
    others = [name for name in INDICATORS if name != page.name]
    keep_valid("relate_to", sorted(others, key=lambda name: name != DEFAULT_X))  # the default comes first
    x_name = st.selectbox("Compare with", others, key="relate_to")
    x_ind = INDICATORS[x_name]
    x_loaded = try_get(x_name)
    merged = merge_indicators(x_loaded[0], page.df, year) if x_loaded else pd.DataFrame()
    n = len(merged)
    if n < MIN_PAIRS:
        st.info(
            f"Only {n} countries have both indicators for {year}, too few to describe a relationship. Try another year."
        )
        return

    r = correlation(merged, log_x=x_ind.log_scale)
    x_label, y_label = f"{x_name} ({x_ind.unit})", f"{page.name} ({ind.unit})"
    st.plotly_chart(scatter(merged, x_label, y_label, x_ind.log_scale), width="stretch")

    strength = correlation_strength(r)
    scale = f" ({x_ind.short} on a log scale)" if x_ind.log_scale else ""
    st.markdown(f"Pearson correlation{scale}: **r = {r:.2f}** ({strength}), from **{n} countries** with both values.")
    if strength in ("moderate", "strong"):
        direction = "higher" if r > 0 else "lower"
        st.markdown(
            f"In {year}, countries with higher {x_ind.short} tended to have {direction} {ind.short}. "
            "This is a correlation, not evidence that one causes the other: countries differ in income, "
            "education, sanitation and much more at the same time."
        )
    else:
        st.markdown("There is no clear straight-line relationship between these two indicators in this year.")
    csv_button(
        merged.rename(columns={"x": x_label, "y": y_label}),
        "Download paired data (CSV)",
        f"relationship_{year}.csv",
        "dl_rel",
    )
