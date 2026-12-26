"""Overview tab: key numbers, short findings, and the world map or time-lapse."""

from __future__ import annotations

import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st

from src.data import insights, ranking, timelapse_years
from src.indicators import Indicator
from views.common import MAP_CONFIG, Page, colour_scale, csv_button, hover_format, note_box, style_map


def world_map(snap: pd.DataFrame, ind: Indicator, globe: bool) -> go.Figure:
    """Map of one year."""
    fig = px.choropleth(
        snap,
        locations="code",
        color="value",
        hover_name="country",
        hover_data={"code": False, "value": hover_format(ind)},
        color_continuous_scale=colour_scale(ind),
        labels={"value": ind.unit},
        projection="orthographic" if globe else "natural earth",
    )
    fig.update_traces(marker_line_color="#1f2329", marker_line_width=0.3)
    style_map(fig, globe, height=560 if globe else 480)
    fig.update_layout(coloraxis_colorbar={"title": ind.unit, "thickness": 12, "len": 0.7})
    return fig


def timelapse_map(df: pd.DataFrame, ind: Indicator, globe: bool, frame_years: list[int]) -> go.Figure:
    """Animated map. One fixed colour scale for every frame, so colours mean the same in every year."""
    data = df[df["year"].isin(frame_years)].sort_values("year")
    low, high = data["value"].quantile([0.02, 0.98])
    fig = px.choropleth(
        data,
        locations="code",
        color="value",
        hover_name="country",
        hover_data={"code": False, "year": True, "value": hover_format(ind)},
        animation_frame="year",
        range_color=(low, high),
        color_continuous_scale=colour_scale(ind),
        labels={"value": ind.unit, "year": "Year"},
        projection="orthographic" if globe else "natural earth",
    )
    style_map(fig, globe, height=600 if globe else 520)
    fig.update_layout(coloraxis_colorbar={"title": ind.unit, "thickness": 12, "len": 0.7})
    play = {
        "frame": {"duration": 700, "redraw": True},
        "fromcurrent": True,
        "transition": {"duration": 300},
        "mode": "immediate",
    }
    for menu in fig.layout.updatemenus:
        for button in menu.buttons:
            if button.args and button.args[0] is None:  # the play button
                button.args = [None, play]
    return fig


def render(page: Page) -> None:
    ind, year, snap = page.ind, page.year, page.snap
    c1, c2, c3 = st.columns(3)
    c1.metric(f"Countries & territories with data ({year})", len(snap))
    if not snap.empty:
        c2.metric(f"Median across countries ({year})", f"{snap['value'].median():,.{ind.decimals}f}")
        c2.caption(f"{ind.unit} · each country counts once, not weighted by population")
        top, _ = ranking(page.df, year, ind.higher_is_better, n=1)
        c3.metric(f"{ind.top_label()} ({year})", top.loc[0, "country"])
        c3.caption(f"{top.loc[0, 'value']:,.{ind.decimals}f} {ind.unit}")
    if not ind.has_direction:
        st.info(ind.caveat)

    notes = insights(page.df, ind, year, max(page.years[0], year - 20))
    if notes:
        note_box("💡 What stands out", notes)

    options = ["Selected year", "▶ Time-lapse"]
    view = st.radio("View", options, horizontal=True, label_visibility="collapsed", key="overview_view")
    if view == options[0]:
        st.subheader(f"{page.name} around the world, {year}")
        if snap.empty:
            st.info("No data for this year. Try another year in the sidebar.")
        else:
            st.plotly_chart(world_map(snap, ind, page.globe), width="stretch", config=MAP_CONFIG)
            tip = "Drag the globe to spin it, scroll to zoom. " if page.globe else ""
            st.caption(f"{tip}Grey countries have no data for {year}. Source: {ind.source}.")
    else:
        frames = timelapse_years(page.years, year)
        if len(frames) < 2:
            st.info("Not enough years of data for a time-lapse. Try a later year.")
        else:
            st.subheader(f"{page.name}, {frames[0]} → {frames[-1]}")
            st.plotly_chart(timelapse_map(page.df, ind, page.globe, frames), width="stretch", config=MAP_CONFIG)
            st.caption(
                f"Press ▶ to play {len(frames)} snapshots. The colour scale is fixed across all years, so colours "
                f"can be compared between frames. Grey = no data that year. Source: {ind.source}."
            )
    if not snap.empty:
        table = snap[["country", "code", "year", "value"]].rename(columns={"value": ind.unit})
        csv_button(table, f"Download {year} data (CSV)", f"{ind.slug}_{year}.csv", "dl_year")
