"""Global Health Explorer: an interactive dashboard of world health indicators.

Run with:  streamlit run app.py
"""

import html
from datetime import datetime, timezone

import numpy as np
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st

from src.data import (
    biggest_change,
    compare_countries,
    correlation,
    correlation_strength,
    countries_compared,
    country_profile,
    insights,
    latest_year_with_good_coverage,
    load_indicator,
    merge_indicators,
    ranking,
    timelapse_years,
)
from src.indicators import INDICATORS
from src.snapshot import snapshot_dates

MIN_PAIRS = 10  # fewer countries than this is too small a sample to describe a relationship
MAX_COMPARE = 8  # more lines than this become unreadable
OCEAN = "#0b1d33"
NO_DATA = "#3b3f46"

st.set_page_config(page_title="Global Health Explorer", page_icon="🌍", layout="wide")
st.markdown(
    """
    <style>
    [data-testid="stMetric"] {background: #111a2e; border: 1px solid #1e2a44; border-radius: 14px; padding: 14px 18px;}
    [data-testid="stMetricValue"] {font-size: 2rem;}
    .insight {background: linear-gradient(135deg, #10263a, #111a2e); border-left: 4px solid #2dd4bf;
              border-radius: 10px; padding: 14px 18px; margin: 6px 0 18px 0;}
    .insight p {margin: 4px 0;}
    .hero-sub {color: #9fb0c3; font-size: 1.05rem; margin-top: -10px;}
    </style>
    """,
    unsafe_allow_html=True,
)


# ---------- Data loading ----------
@st.cache_data(show_spinner="Loading data…", ttl=24 * 3600)
def get(name: str):
    """Load and clean one indicator. Cached for 24 hours, so changing a filter is instant."""
    df, report, origin = load_indicator(name)
    today = datetime.now(timezone.utc).strftime("%Y-%m-%d")
    day = snapshot_dates().get(INDICATORS[name].slug, "unknown date") if origin == "snapshot" else today
    return df, report, day


def try_get(name: str):
    """Load an indicator, or show a clear error and return None."""
    try:
        return get(name)
    except OSError as err:
        st.error(f"Could not download '{name}' from Our World in Data ({err}). Please try again in a few minutes.")
    except ValueError as err:
        st.error(f"The '{name}' data arrived in an unexpected format ({err}).")
    return None


def md_bold(text: str) -> str:
    """Turn **bold** markers into HTML for the insight box."""
    parts = html.escape(text).split("**")
    return "".join(f"<b>{p}</b>" if k % 2 else p for k, p in enumerate(parts))


def csv_button(df: pd.DataFrame, label: str, file_name: str, key: str):
    """Download exactly the table shown. Missing values stay empty in the CSV, never zero."""
    st.download_button(label, df.to_csv(index=False).encode("utf-8"), file_name=file_name, mime="text/csv", key=key)


def style_geo(fig: go.Figure, globe: bool) -> None:
    fig.update_geos(
        showocean=True, oceancolor=OCEAN,
        showland=True, landcolor=NO_DATA,
        showlakes=False, showframe=False,
        showcoastlines=True, coastlinecolor="#7a7f87", coastlinewidth=0.4,
        showcountries=True, countrycolor="#1f2329", countrywidth=0.3,
        bgcolor="rgba(0,0,0,0)",
    )
    if globe:
        fig.update_geos(projection_rotation=dict(lon=40, lat=15))
    else:
        fig.update_geos(lataxis_range=[-58, 85])  # leave out Antarctica, which has no data


def timelapse_map(df: pd.DataFrame, ind, globe: bool, frame_years: list[int]) -> go.Figure:
    """Animated map. One fixed colour scale for every frame, so colours mean the same in every year."""
    data = df[df["year"].isin(frame_years)].sort_values("year")
    low, high = data["value"].quantile([0.02, 0.98])
    fig = px.choropleth(
        data,
        locations="code",
        color="value",
        hover_name="country",
        hover_data={"code": False, "year": True, "value": ":,.1f"},
        animation_frame="year",
        range_color=(low, high),
        color_continuous_scale="Viridis" if ind.higher_is_better is not False else "Viridis_r",
        labels={"value": ind.unit, "year": "Year"},
        projection="orthographic" if globe else "natural earth",
    )
    style_geo(fig, globe)
    fig.update_layout(
        height=600 if globe else 520,
        margin=dict(l=0, r=0, t=0, b=0),
        paper_bgcolor="rgba(0,0,0,0)",
        coloraxis_colorbar=dict(title=ind.unit, thickness=12, len=0.7),
    )
    for menu in fig.layout.updatemenus:
        for button in menu.buttons:
            if button.args and button.args[0] is None:  # the play button
                button.args = [None, {"frame": {"duration": 700, "redraw": True}, "fromcurrent": True,
                                      "transition": {"duration": 300}, "mode": "immediate"}]
    return fig


def world_map(snap: pd.DataFrame, ind, globe: bool) -> go.Figure:
    fig = px.choropleth(
        snap,
        locations="code",
        color="value",
        hover_name="country",
        hover_data={"code": False, "value": ":,.1f"},
        color_continuous_scale="Viridis" if ind.higher_is_better is not False else "Viridis_r",
        labels={"value": ind.unit},
        projection="orthographic" if globe else "natural earth",
    )
    style_geo(fig, globe)
    fig.update_traces(marker_line_color="#1f2329", marker_line_width=0.3)
    fig.update_layout(
        height=560 if globe else 480,
        margin=dict(l=0, r=0, t=0, b=0),
        paper_bgcolor="rgba(0,0,0,0)",
        coloraxis_colorbar=dict(title=ind.unit, thickness=12, len=0.7),
    )
    return fig


# ---------- Sidebar ----------
st.sidebar.header("Settings")
name = st.sidebar.selectbox("Indicator", list(INDICATORS))
ind = INDICATORS[name]
loaded = try_get(name)
if loaded is None:
    st.stop()
df, report, loaded_at = loaded
if df.empty:
    st.warning("No usable data for this indicator.")
    st.stop()

years = sorted(df["year"].unique())
year = st.sidebar.slider("Year", int(years[0]), int(years[-1]), latest_year_with_good_coverage(df))
globe = st.sidebar.radio("Map style", ["3D globe", "Flat map"], horizontal=True) == "3D globe"
st.sidebar.caption(f"Unit: {ind.unit}")
st.sidebar.caption(f"Data from {loaded_at}, checked weekly for updates.")

countries = sorted(df["country"].unique())
snap = df[df["year"] == year]

# ---------- Header ----------
st.title("🌍 Global Health Explorer")
st.markdown(
    '<p class="hero-sub">How health differs across the world, and how it has changed. '
    "Data: Our World in Data (UN, WHO, UNICEF).</p>",
    unsafe_allow_html=True,
)

tab_overview, tab_rank, tab_profile, tab_compare, tab_rel, tab_about = st.tabs(
    ["🌍 Overview", "🏆 Rankings & change", "🔎 Country profile", "⚖️ Compare countries", "🔗 Relationships", "ℹ️ About the data"]
)

# ---------- Overview ----------
with tab_overview:
    c1, c2, c3 = st.columns(3)
    c1.metric(f"Countries with data ({year})", len(snap))
    if not snap.empty:
        c2.metric(f"Median across countries ({year})", f"{snap['value'].median():,.1f}")
        c2.caption(f"{ind.unit} · each country counts once, not weighted by population")
        top, _ = ranking(df, year, ind.higher_is_better, n=1)
        c3.metric(f"{ind.top_label()} ({year})", top.loc[0, "country"])
        c3.caption(f"{top.loc[0, 'value']:,.1f} {ind.unit}")
    if not ind.has_direction:
        st.info(ind.caveat)

    start = max(int(years[0]), year - 20)
    notes = insights(df, ind, year, start)
    if notes:
        st.markdown(
            '<div class="insight"><p><b>💡 What stands out</b></p>'
            + "".join(f"<p>{md_bold(n)}</p>" for n in notes)
            + "</div>",
            unsafe_allow_html=True,
        )

    view = st.radio("View", ["Selected year", "▶ Time-lapse"], horizontal=True, label_visibility="collapsed")
    if view == "Selected year":
        st.subheader(f"{name} around the world, {year}")
        if snap.empty:
            st.info("No data for this year. Try another year in the sidebar.")
        else:
            st.plotly_chart(world_map(snap, ind, globe), width="stretch")
            tip = "Drag the globe to spin it, scroll to zoom. " if globe else ""
            st.caption(f"{tip}Grey countries have no data for {year}. Source: {ind.source}.")
    else:
        frames = timelapse_years(years, year)
        if len(frames) < 2:
            st.info("Not enough years of data for a time-lapse. Try a later year.")
        else:
            st.subheader(f"{name}, {frames[0]} → {frames[-1]}")
            st.plotly_chart(timelapse_map(df, ind, globe, frames), width="stretch")
            st.caption(
                f"Press ▶ to play {len(frames)} snapshots. The colour scale is fixed across all years, so colours "
                f"can be compared between frames. Grey = no data that year. Source: {ind.source}."
            )
    if not snap.empty:
        csv_button(
            snap[["country", "code", "year", "value"]].rename(columns={"value": ind.unit}),
            f"Download {year} data (CSV)", f"{ind.slug}_{year}.csv", "dl_year",
        )

# ---------- Rankings & change ----------
with tab_rank:
    if snap.empty:
        st.info("No data for this year. Try another year in the sidebar.")
    else:
        st.subheader(f"Country ranking, {year}")
        top, bottom = ranking(df, year, ind.higher_is_better)
        left, right = st.columns(2)
        left.markdown(f"**{ind.top_label()}**")
        left.dataframe(top[["country", "value"]].rename(columns={"value": ind.unit}), hide_index=True, width="stretch")
        right.markdown(f"**{ind.bottom_label()}**")
        right.dataframe(bottom[["country", "value"]].rename(columns={"value": ind.unit}), hide_index=True, width="stretch")
        st.caption(f"Ranked from {len(snap)} countries with data for {year}. Ties are listed alphabetically.")

    start = max(int(years[0]), year - 20)
    movers = biggest_change(df, start, year, ind.higher_is_better, n=10) if start < year else pd.DataFrame()
    if movers.empty:
        st.info("Not enough years of data to measure change. Try a later year.")
    else:
        st.subheader(f"{ind.change_label()}, {start} → {year}")
        fig_bar = px.bar(
            movers, x="change", y="country", orientation="h",
            hover_data={"start_value": ":,.1f", "end_value": ":,.1f", "pct_change": ":.1f"},
            labels={"change": f"Change, {start} → {year} ({ind.unit})", "country": "",
                    "start_value": str(start), "end_value": str(year), "pct_change": "% change"},
        )
        fig_bar.update_layout(height=380, yaxis={"autorange": "reversed"})
        st.plotly_chart(fig_bar, width="stretch")
        note = f"Compared {countries_compared(df, start, year)} countries with data in both {start} and {year}. Change = value in {year} minus value in {start}."
        if ind.higher_is_better is False:
            note += f" For {ind.short}, a fall is an improvement."
        st.caption(note)
        csv_button(
            movers.rename(columns={"start_value": f"{start} ({ind.unit})", "end_value": f"{year} ({ind.unit})",
                                   "change": f"change ({ind.unit})", "pct_change": "change (%)"}),
            "Download change table (CSV)", f"{ind.slug}_change_{start}_{year}.csv", "dl_change",
        )

# ---------- Country profile ----------
with tab_profile:
    default = countries.index("India") if "India" in countries else 0
    country = st.selectbox("Country", countries, index=default, key="profile_country")
    tables = {}
    for other in INDICATORS:
        got = try_get(other)
        if got is not None:
            tables[other] = got[0]
    prof = country_profile(tables, country)

    st.subheader(f"{country}: latest available values")
    cols = st.columns(len(prof))
    for col, row in zip(cols, prof.itertuples()):
        i = INDICATORS[row.indicator]
        if pd.isna(row.latest_value):
            col.metric(row.indicator, "No data")
        else:
            col.metric(f"{row.indicator} ({row.year})", f"{row.latest_value:,.1f}")
            col.caption(f"{i.unit} · median of {row.countries_that_year} countries that year: {row.median_all_countries:,.1f}")
    st.caption("Each value comes from the latest year with data for this country, so years can differ between indicators.")

    chart_cols = st.columns(2)
    for k, (iname, t) in enumerate(tables.items()):
        own = t[t["country"] == country]
        with chart_cols[k % 2]:
            st.markdown(f"**{iname}**")
            if own.empty:
                st.info(f"No {INDICATORS[iname].short} data for {country}.")
                continue
            med = t.groupby("year", as_index=False)["value"].median().assign(series="Median of all countries")
            line = pd.concat([own[["year", "value"]].assign(series=country), med])
            line = line[line["year"].between(own["year"].min(), own["year"].max())]
            fig = px.line(line, x="year", y="value", color="series", labels={"value": INDICATORS[iname].unit, "year": "Year", "series": ""})
            fig.update_traces(selector=dict(name="Median of all countries"), line=dict(dash="dot"))
            fig.update_layout(height=280, margin=dict(l=0, r=0, t=10, b=0), legend=dict(orientation="h", y=-0.25))
            st.plotly_chart(fig, width="stretch")

    csv_button(
        prof.rename(columns={"latest_value": "latest value", "median_all_countries": "median of all countries (same year)",
                             "countries_that_year": "countries in median"}),
        f"Download {country} profile (CSV)", f"profile_{country.replace(' ', '_')}.csv", "dl_profile",
    )

# ---------- Compare countries ----------
with tab_compare:
    defaults = [c for c in ["India", "France", "Germany", "United States", "Nigeria"] if c in countries]
    selected = st.multiselect(f"Countries (up to {MAX_COMPARE})", countries, default=defaults, max_selections=MAX_COMPARE)
    if not selected:
        st.info("Pick at least one country.")
    else:
        st.subheader(f"{name}, {year}")
        shown, missing = compare_countries(df, selected, year)
        if shown.empty:
            st.info(f"None of these countries has data for {year}.")
        else:
            fig_cmp = px.bar(shown, x="value", y="country", orientation="h", text_auto=".1f",
                             labels={"value": ind.unit, "country": ""})
            fig_cmp.update_layout(height=60 + 40 * len(shown), yaxis={"autorange": "reversed"})
            st.plotly_chart(fig_cmp, width="stretch")
        if missing:
            st.caption(f"No {year} data for: {', '.join(missing)}.")

        st.subheader(f"{name} over time")
        trend = df[df["country"].isin(selected)]
        fig_line = px.line(trend, x="year", y="value", color="country", labels={"value": ind.unit, "year": "Year", "country": ""})
        fig_line.add_vline(x=year, line_dash="dot", opacity=0.5)
        fig_line.update_layout(height=420)
        st.plotly_chart(fig_line, width="stretch")
        st.caption(f"Same unit ({ind.unit}) for every country. The dotted line marks {year}.")
        csv_button(
            trend[["country", "code", "year", "value"]].rename(columns={"value": ind.unit}),
            "Download comparison data (CSV)", f"{ind.slug}_comparison.csv", "dl_compare",
        )

# ---------- Relationships ----------
with tab_rel:
    st.subheader("How do two indicators relate?")
    others = [k for k in INDICATORS if k != name]
    default_x = others.index("Healthcare spending per person") if "Healthcare spending per person" in others else 0
    x_name = st.selectbox("Compare with", others, index=default_x)
    x_ind = INDICATORS[x_name]
    x_loaded = try_get(x_name)
    merged = merge_indicators(x_loaded[0], df, year) if x_loaded else pd.DataFrame()
    n = len(merged)

    if n < MIN_PAIRS:
        st.info(f"Only {n} countries have both indicators for {year}, too few to describe a relationship. Try another year.")
    else:
        log_x = x_ind.unit.startswith("international $")
        r = correlation(merged, log_x=log_x)
        fig_sc = px.scatter(
            merged, x="x", y="y", hover_name="country", log_x=log_x,
            labels={"x": f"{x_name} ({x_ind.unit})", "y": f"{name} ({ind.unit})"},
        )
        if not np.isnan(r):
            fit_x = np.log10(merged["x"][merged["x"] > 0]) if log_x else merged["x"]
            slope, intercept = np.polyfit(fit_x, merged.loc[fit_x.index, "y"], 1)
            line_x = np.linspace(fit_x.min(), fit_x.max(), 50)
            fig_sc.add_trace(go.Scatter(
                x=10 ** line_x if log_x else line_x, y=slope * line_x + intercept,
                mode="lines", name="Linear trend", line=dict(dash="dash"),
            ))
        fig_sc.update_layout(height=480)
        st.plotly_chart(fig_sc, width="stretch")

        strength = correlation_strength(r)
        scale = " (spending on a log scale)" if log_x else ""
        st.markdown(f"Pearson correlation{scale}: **r = {r:.2f}** ({strength}), from **{n} countries** with both values in {year}.")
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
            merged.rename(columns={"x": f"{x_name} ({x_ind.unit})", "y": f"{name} ({ind.unit})"}),
            "Download paired data (CSV)", f"relationship_{year}.csv", "dl_rel",
        )

# ---------- About the data ----------
with tab_about:
    st.subheader("Indicators")
    for i in INDICATORS.values():
        better = {True: "higher is better", False: "lower is better", None: "not ranked as better or worse"}[i.higher_is_better]
        st.markdown(f"**{i.name}** ({i.unit}; {i.kind}; {better}). {i.caveat} *Source: {i.source}.*")
    st.subheader("Methodology")
    st.markdown(
        "- **Cleaning:** only countries are kept (regions like 'World' are removed). Missing values are dropped, never "
        "replaced with zero. Implausible values and duplicate country-year rows are removed.\n"
        "- **Median across countries:** each country counts once; it is not weighted by population.\n"
        "- **Change:** value in the end year minus value in the start year, only for countries with data in both years.\n"
        "- **Correlation:** Pearson's r for countries with both values in the selected year; at least 10 countries required. "
        "Correlation does not show causation."
    )
    st.markdown(
        f"**Cleaning for '{name}':** {report.rows_in:,} rows downloaded; removed {report.regions_removed:,} regions, "
        f"{report.missing_values_removed:,} missing values, {report.out_of_range_removed:,} implausible values and "
        f"{report.duplicates_removed:,} duplicates; {report.rows_out:,} rows used."
    )
    st.caption(f"Data downloaded from Our World in Data on {loaded_at}. A weekly job checks for newer data.")

st.divider()
st.caption("Built by Karan Dholiya · AI & Data student at aivancity, Paris · Python, pandas, Plotly, Streamlit")
