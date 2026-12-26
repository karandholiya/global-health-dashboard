"""Global Health Explorer: an interactive dashboard of world health indicators.

Run with:  streamlit run app.py
"""

from __future__ import annotations

import streamlit as st

from src.ask import EXAMPLES, answer
from src.data import latest_year_with_good_coverage
from src.forecast import BOOSTING, FORECAST_INDICATORS
from src.indicators import INDICATORS
from views import about, compare, forecast, groups, overview, profile, rankings, relationships
from views.common import TABS, Page, remember, try_get

STYLE = """
<style>
[data-testid="stMetric"] {background: #111a2e; border: 1px solid #1e2a44; border-radius: 14px; padding: 14px 18px;}
[data-testid="stMetricValue"] {font-size: 1.8rem;}
[data-testid="stMetricLabel"], [data-testid="stMetricLabel"] * {white-space: normal !important; height: auto;}
.insight {background: linear-gradient(135deg, #10263a, #111a2e); border-left: 4px solid #2dd4bf;
          border-radius: 10px; padding: 14px 18px; margin: 6px 0 18px 0;}
.insight p {margin: 4px 0;}
.hero-sub {color: #9fb0c3; font-size: 1.05rem; margin-top: -10px;}
</style>
"""

st.set_page_config(page_title="Global Health Explorer", page_icon="🌍", layout="wide")
st.markdown(STYLE, unsafe_allow_html=True)

remember(
    {
        "tab": TABS["overview"],
        "indicator": next(iter(INDICATORS)),
        "overview_view": "Selected year",
        "forecast_indicator": FORECAST_INDICATORS[0],
        "forecast_country": "India",
        "forecast_model": BOOSTING,
        "group_country": "India",
        "profile_country": "India",
        "compare_countries": ["India", "France", "Germany", "United States", "Nigeria"],
        "relate_to": "Healthcare spending per person",
        "ask_reply": "",
    }
)


def open_view(question: str) -> None:
    """Understand the question and set the filters and tab that answer it."""
    state = st.session_state
    life = try_get("Life expectancy")  # covers the most countries
    if not question.strip() or life is None:
        return
    found = answer(question, sorted(life[0]["country"].unique()), last_data_year=int(life[0]["year"].max()))
    if found is None:
        state["ask_reply"] = "I did not recognise an indicator or country in that question. Try one of the examples."
        return
    state["ask_reply"] = f"{found.message} Opened: {TABS[found.view]}"
    state["tab"] = TABS[found.view]
    if found.view == "forecast":
        if found.indicator:
            state["forecast_indicator"] = found.indicator
        if found.countries:
            state["forecast_country"] = found.countries[0]
        return
    if found.indicator:
        state["indicator"] = found.indicator
        state["year_of"] = None  # start again from the newest year with good coverage
    if found.year:
        state["asked_year"] = found.year
    if found.other_indicator:
        state["relate_to"] = found.other_indicator
    if found.countries:
        key = {"groups": "group_country", "profile": "profile_country"}.get(found.view)
        if key:
            state[key] = found.countries[0]
        else:
            state["compare_countries"] = list(found.countries[: compare.MAX_COMPARE])


def ask_box() -> None:
    """Question box with clickable examples."""

    def from_text() -> None:
        open_view(st.session_state["question"])

    def from_example() -> None:
        picked = st.session_state["example"]
        if picked:
            st.session_state["question"] = picked
            st.session_state["example"] = None
            open_view(picked)

    st.text_input(
        "Ask the data",
        key="question",
        on_change=from_text,
        placeholder="Ask a question, for example: which country has the lowest child mortality?",
        help="This box uses simple rules, not AI. It opens the chart that fits your question.",
    )
    st.pills("Examples", EXAMPLES, key="example", on_change=from_example, label_visibility="collapsed")
    if st.session_state["ask_reply"]:
        st.caption(f"💬 {st.session_state['ask_reply']}")


def choose_year(name: str, years: list[int], default: int) -> int:
    """Year slider. Goes back to the default year when the indicator changes."""
    state = st.session_state
    if state.get("year_of") != name or not years[0] <= state.get("year", 0) <= years[-1]:
        state["year"], state["year_of"] = default, name
    asked = state.pop("asked_year", None)
    if asked is not None:
        if years[0] <= asked <= years[-1]:
            state["year"] = asked
        else:
            st.sidebar.warning(f"There is no data for {asked}. Showing {state['year']}.")
    return st.sidebar.slider("Year", years[0], years[-1], key="year")


def sidebar() -> Page | None:
    """Settings shared by all tabs. None if the data could not be loaded."""
    st.sidebar.header("Settings")
    name = st.sidebar.selectbox("Indicator", list(INDICATORS), key="indicator")
    loaded = try_get(name)
    if loaded is None:
        return None
    df, report, downloaded = loaded
    if df.empty:
        st.warning("No usable data for this indicator.")
        return None
    years = [int(y) for y in sorted(df["year"].unique())]
    year = choose_year(name, years, latest_year_with_good_coverage(df) or years[-1])
    globe = st.sidebar.radio("Map style", ["3D globe", "Flat map"], horizontal=True) == "3D globe"
    ind = INDICATORS[name]
    st.sidebar.caption(f"Unit: {ind.unit}")
    st.sidebar.caption(f"Data from {downloaded}, checked weekly for updates.")
    return Page(name, ind, df, report, downloaded, year, globe)


st.title("🌍 Global Health Explorer")
st.markdown(
    '<p class="hero-sub">How health differs across the world, how it has changed, and where it is heading. '
    "Data: Our World in Data (UN, WHO, UNICEF, World Bank).</p>",
    unsafe_allow_html=True,
)
ask_box()
page = sidebar()
if page is None:
    st.stop()

RENDER = {
    "overview": lambda: overview.render(page),
    "rankings": lambda: rankings.render(page),
    "forecast": forecast.render,
    "groups": lambda: groups.render(page.globe),
    "profile": profile.render,
    "compare": lambda: compare.render(page),
    "relationships": lambda: relationships.render(page),
    "about": lambda: about.render(page),
}
for key, tab in zip(TABS, st.tabs(list(TABS.values()), key="tab", on_change="rerun"), strict=True):
    if tab.open:  # only draw the tab on screen, which keeps the app fast
        with tab:
            RENDER[key]()

st.divider()
st.caption("Built by Karan Dholiya · AI & Data student at aivancity, Paris · Python, pandas, Plotly, Streamlit")
