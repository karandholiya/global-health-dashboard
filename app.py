"""Global Health Explorer – an interactive dashboard of world health indicators.

Run with:  streamlit run app.py
"""

import plotly.express as px
import streamlit as st

from src.data import (
    INDICATORS,
    biggest_change,
    correlation,
    latest_year_with_good_coverage,
    load_indicator,
    merge_indicators,
    ranking,
)

st.set_page_config(page_title="Global Health Explorer", page_icon="🌍", layout="wide")


@st.cache_data(show_spinner="Downloading data from Our World in Data…", ttl=24 * 3600)
def get(name: str):
    return load_indicator(name)


st.title("🌍 Global Health Explorer")
st.caption(
    "How health differs across the world, and how it has changed. "
    "Data: Our World in Data (WHO, World Bank, UN)."
)

# ---------- Sidebar ----------
st.sidebar.header("Settings")
indicator = st.sidebar.selectbox("Indicator", list(INDICATORS))
slug, unit, higher_is_better = INDICATORS[indicator]

try:
    df = get(indicator)
except Exception as err:  # network or format problem
    st.error(f"Could not load the data ({err}). Check your internet connection and try again.")
    st.stop()

years = sorted(df["year"].unique())
default_year = latest_year_with_good_coverage(df)
year = st.sidebar.slider("Year", int(years[0]), int(years[-1]), default_year)

countries = sorted(df["country"].unique())
default_countries = [c for c in ["India", "France", "Germany", "United States", "Nigeria"] if c in countries]
selected = st.sidebar.multiselect("Compare countries", countries, default=default_countries)

# ---------- Key numbers ----------
snap = df[df["year"] == year]
c1, c2, c3 = st.columns(3)
c1.metric("Countries with data", len(snap))
if not snap.empty:
    c2.metric(f"Global median ({year})", f"{snap['value'].median():,.1f} {unit}")
    best = snap.sort_values("value", ascending=not higher_is_better).iloc[0]
    c3.metric("Best country", best["country"], f"{best['value']:,.1f} {unit}", delta_color="off")

# ---------- Map ----------
st.subheader(f"{indicator} around the world, {year}")
if snap.empty:
    st.info("No data for this year. Try another year.")
else:
    fig_map = px.choropleth(
        snap,
        locations="code",
        color="value",
        hover_name="country",
        color_continuous_scale="Viridis" if higher_is_better else "Viridis_r",
        labels={"value": unit},
    )
    fig_map.update_layout(margin=dict(l=0, r=0, t=0, b=0), height=450)
    st.plotly_chart(fig_map, use_container_width=True)

# ---------- Trend ----------
st.subheader("Trend over time")
if selected:
    trend = df[df["country"].isin(selected)]
    fig_line = px.line(trend, x="year", y="value", color="country", labels={"value": unit, "year": ""})
    fig_line.update_layout(height=400, legend_title_text="")
    st.plotly_chart(fig_line, use_container_width=True)
else:
    st.info("Pick at least one country in the sidebar.")

# ---------- Rankings ----------
if not snap.empty:
    st.subheader(f"Best and worst in {year}")
    top, bottom = ranking(df, year, higher_is_better)
    left, right = st.columns(2)
    left.markdown("**Top 10**")
    left.dataframe(top[["country", "value"]].rename(columns={"value": unit}), hide_index=True)
    right.markdown("**Bottom 10**")
    right.dataframe(bottom[["country", "value"]].rename(columns={"value": unit}), hide_index=True)

# ---------- Biggest improvers ----------
start = max(int(years[0]), year - 20)
improvers = biggest_change(df, start, year, higher_is_better)
if not improvers.empty:
    st.subheader(f"Biggest improvements, {start} → {year}")
    fig_bar = px.bar(improvers, x="change", y="country", orientation="h", labels={"change": f"change ({unit})", "country": ""})
    fig_bar.update_layout(height=300, yaxis={"categoryorder": "total ascending"})
    st.plotly_chart(fig_bar, use_container_width=True)

# ---------- Relationship between two indicators ----------
st.subheader("Does money buy health?")
st.write("Compare two indicators across countries for the selected year.")
others = [k for k in INDICATORS if k != indicator]
x_name = st.selectbox("X axis", others, index=others.index("Healthcare spending per person") if "Healthcare spending per person" in others else 0)
try:
    merged = merge_indicators(get(x_name), df, year)
except Exception:
    merged = None

if merged is None or len(merged) < 10:
    st.info("Not enough overlapping data for this year. Try an earlier year.")
else:
    log_x = INDICATORS[x_name][1] == "international $"
    r = correlation(merged, log_x=log_x)
    fig_sc = px.scatter(
        merged, x="x", y="y", hover_name="country", log_x=log_x,
        labels={"x": f"{x_name} ({INDICATORS[x_name][1]})", "y": f"{indicator} ({unit})"},
    )
    fig_sc.update_layout(height=450)
    st.plotly_chart(fig_sc, use_container_width=True)
    st.markdown(f"Correlation{' (on log scale)' if log_x else ''}: **r = {r:.2f}** across {len(merged)} countries. "
                "Correlation shows a link, not cause and effect.")

st.divider()
st.caption("Built by Karan Dholiya · AI & Data student at aivancity, Paris · Python, pandas, Plotly, Streamlit")
