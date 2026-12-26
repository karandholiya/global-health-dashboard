"""Rankings & change tab."""

from __future__ import annotations

import pandas as pd
import plotly.express as px
import streamlit as st

from src.data import biggest_change, countries_compared, ranking
from views.common import BLUE, Page, csv_button, hover_format, number_column


def render(page: Page) -> None:
    ind, year, df = page.ind, page.year, page.df
    if page.snap.empty:
        st.info("No data for this year. Try another year in the sidebar.")
    else:
        st.subheader(f"Country ranking, {year}")
        tables = ranking(df, year, ind.higher_is_better)
        labels = (ind.top_label(), ind.bottom_label())
        for column, table, label in zip(st.columns(2), tables, labels, strict=True):
            column.markdown(f"**{label}**")
            column.dataframe(
                table[["country", "value"]],
                hide_index=True,
                width="stretch",
                column_config={"country": "Country", "value": number_column(ind)},
            )
        st.caption(f"Ranked from {len(page.snap)} countries with data for {year}. Ties are listed alphabetically.")

    start = max(page.years[0], year - 20)
    movers = biggest_change(df, start, year, ind.higher_is_better, n=10) if start < year else pd.DataFrame()
    if movers.empty:
        st.info("Not enough years of data to measure change. Try a later year.")
        return
    st.subheader(f"{ind.change_label()}, {start} → {year}")
    number = hover_format(ind)
    fig = px.bar(
        movers,
        x="change",
        y="country",
        orientation="h",
        hover_data={"change": number, "start_value": number, "end_value": number, "pct_change": ":.1f"},
        labels={
            "change": f"Change, {start} → {year} ({ind.unit})",
            "country": "",
            "start_value": str(start),
            "end_value": str(year),
            "pct_change": "% change",
        },
        color_discrete_sequence=[BLUE],
    )
    fig.update_layout(height=380, yaxis={"autorange": "reversed"})
    st.plotly_chart(fig, width="stretch")
    note = (
        f"Compared {countries_compared(df, start, year)} countries with data in both {start} and {year}. "
        f"Change = value in {year} minus value in {start}."
    )
    if ind.higher_is_better is False:
        note += f" For {ind.short}, a fall is an improvement."
    st.caption(note)
    names = {
        "start_value": f"{start} ({ind.unit})",
        "end_value": f"{year} ({ind.unit})",
        "change": f"change ({ind.unit})",
        "pct_change": "change (%)",
    }
    file_name = f"{ind.slug}_change_{start}_{year}.csv"
    csv_button(movers.rename(columns=names), "Download change table (CSV)", file_name, "dl_change")
