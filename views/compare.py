"""Compare countries tab."""

from __future__ import annotations

import plotly.express as px
import streamlit as st

from src.data import compare_countries
from views.common import BLUE, Page, csv_button, hover_format

MAX_COMPARE = 8  # more lines than this become unreadable


def render(page: Page) -> None:
    ind, year, df = page.ind, page.year, page.df
    st.session_state["compare_countries"] = [c for c in st.session_state["compare_countries"] if c in page.countries]
    selected = st.multiselect(
        f"Countries (up to {MAX_COMPARE})", page.countries, max_selections=MAX_COMPARE, key="compare_countries"
    )
    if not selected:
        st.info("Pick at least one country.")
        return
    st.subheader(f"{page.name}, {year}")
    shown, missing = compare_countries(df, selected, year)
    if shown.empty:
        st.info(f"None of these countries has data for {year}.")
    else:
        fig = px.bar(
            shown,
            x="value",
            y="country",
            orientation="h",
            text_auto=f",.{ind.decimals}f",
            labels={"value": ind.unit, "country": ""},
            color_discrete_sequence=[BLUE],
        )
        fig.update_layout(height=90 + 40 * len(shown), yaxis={"autorange": "reversed"})
        st.plotly_chart(fig, width="stretch")
    if missing:
        st.caption(f"No {year} data for: {', '.join(missing)}.")

    st.subheader(f"{page.name} over time")
    trend = df[df["country"].isin(selected)]
    fig = px.line(
        trend[trend["year"] >= 1950],
        x="year",
        y="value",
        color="country",
        category_orders={"country": selected},
        labels={"value": ind.unit, "year": "Year", "country": ""},
        hover_data={"value": hover_format(ind)},
    )
    fig.add_vline(x=year, line_dash="dot", opacity=0.5)
    fig.update_layout(height=420)
    st.plotly_chart(fig, width="stretch")
    st.caption(f"Same unit ({ind.unit}) for every country. The dotted line marks {year}. The chart starts in 1950.")
    table = trend[["country", "code", "year", "value"]].rename(columns={"value": ind.unit})
    csv_button(table, "Download comparison data (CSV)", f"{ind.slug}_comparison.csv", "dl_compare")
