"""Global Health Explorer: an interactive dashboard of world health indicators.

Run with:  streamlit run app.py
"""

from datetime import datetime, timezone

import numpy as np
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st

from src.data import (
    biggest_change,
    correlation,
    correlation_strength,
    countries_compared,
    latest_year_with_good_coverage,
    load_indicator,
    merge_indicators,
    ranking,
)
from src.indicators import INDICATORS

MIN_PAIRS = 10  # fewer countries than this is too small a sample to describe a relationship

st.set_page_config(page_title="Global Health Explorer", page_icon="🌍", layout="wide")


@st.cache_data(show_spinner="Downloading data from Our World in Data…", ttl=24 * 3600)
def get(name: str):
    """Download and clean one indicator. Cached for 24 hours, so filters don't re-download."""
    df, report = load_indicator(name)
    return df, report, datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")


def load_or_stop(name: str):
    try:
        return get(name)
    except OSError as err:
        st.error(f"Could not download '{name}' from Our World in Data ({err}). Check your internet connection and reload.")
    except ValueError as err:
        st.error(f"The '{name}' data arrived in an unexpected format ({err}).")
    st.stop()


st.title("🌍 Global Health Explorer")
st.caption("How health differs across the world, and how it has changed. Data: Our World in Data (UN, WHO, UNICEF).")

# ---------- Sidebar ----------
st.sidebar.header("Settings")
name = st.sidebar.selectbox("Indicator", list(INDICATORS))
ind = INDICATORS[name]
df, report, loaded_at = load_or_stop(name)

if df.empty:
    st.warning("No usable data for this indicator.")
    st.stop()

years = sorted(df["year"].unique())
default_year = latest_year_with_good_coverage(df)
year = st.sidebar.slider("Year", int(years[0]), int(years[-1]), default_year)

countries = sorted(df["country"].unique())
default_countries = [c for c in ["India", "France", "Germany", "United States", "Nigeria"] if c in countries]
selected = st.sidebar.multiselect("Compare countries", countries, default=default_countries)
st.sidebar.caption(f"Unit: {ind.unit}")

# ---------- Key numbers ----------
snap = df[df["year"] == year]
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

# ---------- Map ----------
st.subheader(f"{name} around the world, {year}")
if snap.empty:
    st.info("No data for this year. Try another year.")
else:
    fig_map = px.choropleth(
        snap,
        locations="code",
        color="value",
        hover_name="country",
        color_continuous_scale="Viridis" if ind.higher_is_better is not False else "Viridis_r",
        labels={"value": ind.unit},
    )
    fig_map.update_layout(margin=dict(l=0, r=0, t=0, b=0), height=450)
    st.plotly_chart(fig_map, use_container_width=True)
    st.caption(f"Grey countries have no data for {year}. Source: {ind.source}.")

# ---------- Trend ----------
st.subheader(f"{name} over time")
if selected:
    trend = df[df["country"].isin(selected)]
    fig_line = px.line(trend, x="year", y="value", color="country", labels={"value": ind.unit, "year": "Year"})
    fig_line.update_layout(height=400, legend_title_text="")
    st.plotly_chart(fig_line, use_container_width=True)
    no_data = sorted(set(selected) - set(trend["country"]))
    if no_data:
        st.caption(f"No data for: {', '.join(no_data)}.")
else:
    st.info("Pick at least one country in the sidebar.")

# ---------- Rankings ----------
if not snap.empty:
    st.subheader(f"Country ranking, {year}")
    top, bottom = ranking(df, year, ind.higher_is_better)
    left, right = st.columns(2)
    left.markdown(f"**{ind.top_label()}**")
    left.dataframe(top[["country", "value"]].rename(columns={"value": ind.unit}), hide_index=True)
    right.markdown(f"**{ind.bottom_label()}**")
    right.dataframe(bottom[["country", "value"]].rename(columns={"value": ind.unit}), hide_index=True)
    st.caption(f"Ranked from {len(snap)} countries with data for {year}. Ties are listed alphabetically.")

# ---------- Biggest changes ----------
start = max(int(years[0]), year - 20)
if start < year:
    movers = biggest_change(df, start, year, ind.higher_is_better)
    if not movers.empty:
        st.subheader(f"{ind.change_label()}, {start} → {year}")
        fig_bar = px.bar(
            movers, x="change", y="country", orientation="h",
            labels={"change": f"Change, {start} → {year} ({ind.unit})", "country": ""},
        )
        fig_bar.update_layout(height=300, yaxis={"autorange": "reversed"})
        st.plotly_chart(fig_bar, use_container_width=True)
        note = f"Compared {countries_compared(df, start, year)} countries with data in both {start} and {year}. Change = value in {year} minus value in {start}."
        if ind.higher_is_better is False:
            note += f" For {ind.short}, a fall is an improvement."
        st.caption(note)

# ---------- Relationship between two indicators ----------
st.subheader("How do two indicators relate?")
others = [k for k in INDICATORS if k != name]
default_x = others.index("Healthcare spending per person") if "Healthcare spending per person" in others else 0
x_name = st.selectbox("Compare with", others, index=default_x)
x_ind = INDICATORS[x_name]
x_df, _, _ = load_or_stop(x_name)
merged = merge_indicators(x_df, df, year)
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
        fit_y = merged.loc[fit_x.index, "y"]
        slope, intercept = np.polyfit(fit_x, fit_y, 1)
        line_x = np.linspace(fit_x.min(), fit_x.max(), 50)
        fig_sc.add_trace(go.Scatter(
            x=10 ** line_x if log_x else line_x, y=slope * line_x + intercept,
            mode="lines", name="Linear trend", line=dict(dash="dash"),
        ))
    fig_sc.update_layout(height=450)
    st.plotly_chart(fig_sc, use_container_width=True)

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

# ---------- About the data ----------
with st.expander("About the data"):
    for i in INDICATORS.values():
        st.markdown(f"**{i.name}** ({i.unit}). {i.caveat} *Source: {i.source}.*")
    st.markdown(
        f"**Cleaning for '{name}':** {report.rows_in:,} rows downloaded; removed {report.regions_removed:,} regions "
        f"(e.g. 'World'), {report.missing_values_removed:,} missing values, {report.out_of_range_removed:,} "
        f"implausible values and {report.duplicates_removed:,} duplicates; {report.rows_out:,} rows used. "
        "Missing values are never replaced with zero."
    )
    st.caption(f"Data downloaded {loaded_at} and cached for up to 24 hours.")

st.divider()
st.caption("Built by Karan Dholiya · AI & Data student at aivancity, Paris · Python, pandas, Plotly, Streamlit")
