"""Things every tab needs: cached data, the current settings, and shared chart styling."""

from __future__ import annotations

import html
from dataclasses import dataclass
from datetime import UTC, datetime

import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from src.data import CleaningReport, load_indicator
from src.indicators import INDICATORS, Indicator
from src.results import load_backtest, load_table
from src.snapshot import snapshot_dates

TABS = {
    "overview": "🌍 Overview",
    "rankings": "🏆 Rankings",
    "forecast": "🔮 Forecast",
    "groups": "🧩 Groups",
    "profile": "🔎 Country",
    "compare": "⚖️ Compare",
    "relationships": "🔗 Relationships",
    "about": "ℹ️ About",
}

# Colours checked for colour-blind readers on this background. Fixed order, never reshuffled.
BLUE, ORANGE, AQUA = "#338ced", "#e76624", "#00a888"
OCEAN, NO_DATA, MUTED = "#0b1d33", "#3b3f46", "#9fb0c3"

# Country shapes come from static/world_110m.json instead of Plotly's website, so maps never depend on it.
MAP_CONFIG = {"topojsonURL": "app/static/"}


@dataclass(frozen=True)
class Page:
    """The settings chosen in the sidebar, and the data they select."""

    name: str
    ind: Indicator
    df: pd.DataFrame
    report: CleaningReport
    downloaded: str  # day the data was downloaded
    year: int
    globe: bool

    @property
    def snap(self) -> pd.DataFrame:
        """Data of the selected year."""
        return self.df[self.df["year"] == self.year]

    @property
    def years(self) -> list[int]:
        return sorted(self.df["year"].unique())

    @property
    def countries(self) -> list[str]:
        return sorted(self.df["country"].unique())


@st.cache_data(show_spinner="Loading data…", ttl=24 * 3600)
def get(name: str) -> tuple[pd.DataFrame, CleaningReport, str]:
    """Load and clean one indicator. Cached for 24 hours, so changing a filter is instant."""
    df, report, origin = load_indicator(name)
    today = datetime.now(UTC).strftime("%Y-%m-%d")
    day = snapshot_dates().get(INDICATORS[name].slug, "unknown date") if origin == "snapshot" else today
    return df, report, day


def try_get(name: str) -> tuple[pd.DataFrame, CleaningReport, str] | None:
    """Load an indicator, or show a clear error and return None."""
    try:
        return get(name)
    except OSError as err:
        st.error(f"Could not download '{name}' from Our World in Data ({err}). Please try again in a few minutes.")
    except ValueError as err:
        st.error(f"The '{name}' data arrived in an unexpected format ({err}).")
    return None


@st.cache_data(ttl=24 * 3600)
def get_results(name: str) -> pd.DataFrame:
    """One table computed ahead of time by scripts/build_models.py."""
    return load_table(name)


@st.cache_data(ttl=24 * 3600)
def get_backtest() -> dict:
    return load_backtest()


def remember(defaults: dict[str, object]) -> None:
    """Keep choices when the visitor switches tabs.

    Streamlit forgets a widget that is not on screen. Writing its value back on
    every run keeps it. `defaults` are used the first time.
    """
    for key, value in defaults.items():
        st.session_state[key] = st.session_state.get(key, value)


def keep_valid(key: str, options: list) -> None:
    """Go back to the first option if the remembered choice is not offered here."""
    if st.session_state.get(key) not in options:
        st.session_state[key] = options[0]


def md_bold(text: str) -> str:
    """Turn **bold** markers into safe HTML."""
    parts = html.escape(text).split("**")
    return "".join(f"<b>{p}</b>" if k % 2 else p for k, p in enumerate(parts))


def note_box(title: str, lines: list[str]) -> None:
    """Highlighted box with a title and short paragraphs."""
    body = "".join(f"<p>{md_bold(line)}</p>" for line in lines)
    st.markdown(f'<div class="insight"><p><b>{html.escape(title)}</b></p>{body}</div>', unsafe_allow_html=True)


def csv_button(df: pd.DataFrame, label: str, file_name: str, key: str) -> None:
    """Download exactly the table shown. Missing values stay empty in the CSV, never zero."""
    st.download_button(label, df.to_csv(index=False).encode("utf-8"), file_name=file_name, mime="text/csv", key=key)


def number_column(ind: Indicator) -> st.column_config.NumberColumn:
    """Table column with the indicator's unit as title and the right number of decimals."""
    return st.column_config.NumberColumn(ind.unit, format=f"%,.{ind.decimals}f")


def hover_format(ind: Indicator) -> str:
    return f":,.{ind.decimals}f"


def colour_scale(ind: Indicator) -> str:
    """Brighter always means better, or simply more if the indicator has no direction."""
    return "Viridis" if ind.sort_descending else "Viridis_r"


def style_map(fig: go.Figure, globe: bool, height: int) -> None:
    """Shared look of every map."""
    fig.update_geos(
        showocean=True,
        oceancolor=OCEAN,
        showland=True,
        landcolor=NO_DATA,
        showlakes=False,
        showframe=False,
        showcoastlines=True,
        coastlinecolor="#7a7f87",
        coastlinewidth=0.4,
        showcountries=True,
        countrycolor="#1f2329",
        countrywidth=0.3,
        bgcolor="rgba(0,0,0,0)",
    )
    if globe:
        fig.update_geos(projection_rotation={"lon": 40, "lat": 15})
    else:
        fig.update_geos(lataxis_range=[-58, 85])  # leave out Antarctica, which has no data
    fig.update_layout(height=height, margin={"l": 0, "r": 0, "t": 0, "b": 0}, paper_bgcolor="rgba(0,0,0,0)")
