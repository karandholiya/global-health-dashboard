"""Forecast tab: life expectancy and child mortality to 2030, with honest error figures."""

from __future__ import annotations

import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st

from src.forecast import BOOSTING, COVERAGE, END_YEAR, FORECAST_INDICATORS, NAIVE, TREND, TREND_YEARS
from src.indicators import INDICATORS, Indicator
from views.common import AQUA, BLUE, MUTED, ORANGE, csv_button, get_backtest, get_results, keep_valid, try_get

COLOURS = {TREND: ORANGE, BOOSTING: AQUA, NAIVE: MUTED}
METHODS = {
    BOOSTING: "learns from the past of all countries how the level and recent speed of change relate to what came next.",
    TREND: f"continues each country's own straight-line trend of the last {TREND_YEARS} years.",
}


def forecast_chart(history: pd.DataFrame, future: pd.DataFrame, model: str, ind: Indicator) -> go.Figure:
    """History, both forecasts, and the uncertainty range of the chosen one."""
    number = f"%{{y:,.{ind.decimals}f}}"
    last = history.iloc[-1]
    chosen = future[future["model"] == model]
    fig = go.Figure()
    fig.add_scatter(
        x=[*chosen["year"], *chosen["year"][::-1]],
        y=[*chosen["high"], *chosen["low"][::-1]],
        mode="lines",
        fill="toself",
        fillcolor=f"rgba{(*bytes.fromhex(COLOURS[model][1:]), 0.22)}",
        line={"width": 0},
        hoverinfo="skip",
        name=f"{COVERAGE:.0%} range ({model.lower()})",
    )
    fig.add_scatter(
        x=history["year"],
        y=history["value"],
        mode="lines",
        line={"color": BLUE, "width": 2},
        name="Data",
        hovertemplate=number,
    )
    for name in (TREND, BOOSTING):
        path = future[future["model"] == name]
        fig.add_scatter(
            x=[last["year"], *path["year"]],
            y=[last["value"], *path["value"]],
            mode="lines",
            line={"color": COLOURS[name], "width": 2.5 if name == model else 1.5, "dash": "dash"},
            opacity=1 if name == model else 0.6,
            name=name,
            hovertemplate=number,
        )
    fig.update_layout(
        height=440,
        hovermode="x unified",
        yaxis_title=ind.unit,
        xaxis_range=[history["year"].min(), END_YEAR + 0.5],
        legend={"orientation": "h", "y": -0.15},
        margin={"l": 0, "r": 0, "t": 10, "b": 0},
    )
    return fig


def error_section(name: str, ind: Indicator) -> None:
    """How wrong the methods were when tested on years they had not seen."""
    test = get_backtest()[name]
    span = f"{test['first_year']}–{test['last_year']}"
    st.subheader("How wrong has this been in the past?")
    st.markdown(
        f"Test: each method only gets data up to {test['first_year'] - 1}, forecasts {span}, and is then compared with "
        f"what really happened in {test['countries']} countries and territories."
    )
    left, right = st.columns(2)
    unit = "percentage points" if ind.unit_short == "%" else ind.unit_short
    rows = [
        {"Method": method, f"Average error ({unit})": result["mae"], "Real value inside range": result["coverage"]}
        for method, result in test["models"].items()
    ]
    left.dataframe(
        pd.DataFrame(rows),
        hide_index=True,
        width="stretch",
        column_config={
            f"Average error ({unit})": st.column_config.NumberColumn(format="%.2f"),
            "Real value inside range": st.column_config.NumberColumn(format="percent"),
        },
    )
    left.caption(
        f"'{NAIVE}' assumes nothing changes, so a useful method must beat it. The range is meant to contain the real "
        f"value {COVERAGE:.0%} of the time. The standard textbook range did so only {test['textbook_coverage']:.0%} "
        "of the time here, so the ranges on this page are sized from the methods' real past errors instead."
    )
    errors = pd.DataFrame({m: r["mae_by_years_ahead"] for m, r in test["models"].items()})
    errors.index = pd.RangeIndex(1, len(errors) + 1, name="Years ahead")
    long = errors.reset_index().melt("Years ahead", var_name="Method", value_name="Error")
    fig = px.line(
        long,
        x="Years ahead",
        y="Error",
        color="Method",
        color_discrete_map=COLOURS,
        labels={"Error": f"Average error ({unit})", "Method": ""},
    )
    fig.update_traces(hovertemplate="%{y:.2f}")
    fig.update_layout(
        height=300,
        hovermode="x unified",
        margin={"l": 0, "r": 0, "t": 10, "b": 0},
        legend={"orientation": "h", "y": -0.25},
        yaxis_rangemode="tozero",
        xaxis_dtick=1,
    )
    right.plotly_chart(fig, width="stretch")
    st.info(
        "**Limits.** These methods only continue past patterns: they cannot foresee wars, pandemics or new policies. "
        "The test is also a little too kind, because the UN has revised its older figures since then, so the methods "
        "saw smoother data than anyone had at the time. The test years include no global shock like COVID-19."
    )


def render() -> None:
    picks = st.columns([2, 2, 3])
    keep_valid("forecast_indicator", list(FORECAST_INDICATORS))
    name = picks[0].selectbox("Forecast of", FORECAST_INDICATORS, key="forecast_indicator")
    ind = INDICATORS[name]
    loaded = try_get(name)
    if loaded is None:
        return
    df = loaded[0]
    table = get_results("forecast")
    table = table[table["indicator"] == name]
    names = df[df["code"].isin(table["code"])].drop_duplicates("country").set_index("country")["code"].sort_index()
    keep_valid("forecast_country", ["India", *names.index])
    country = picks[1].selectbox("Country", list(names.index), key="forecast_country")
    model = picks[2].radio("Method", list(METHODS), horizontal=True, key="forecast_model")

    history = df[(df["country"] == country) & (df["year"] >= 1990)]
    future = table[table["code"] == names[country]]
    end = future[(future["year"] == END_YEAR) & (future["model"] == model)].iloc[0]
    last = history.iloc[-1]
    errors = get_results("backtest_by_country")
    own = errors[(errors["indicator"] == name) & (errors["code"] == names[country]) & (errors["model"] == model)]

    c1, c2, c3 = st.columns(3)
    c1.metric(f"Latest value ({last['year']})", ind.fmt(last["value"]))
    change = end["value"] - last["value"]
    c2.metric(
        f"Forecast for {END_YEAR}",
        ind.fmt(end["value"]),
        delta=f"{change:+.1f} {'pp' if ind.unit_short == '%' else ind.unit_short} since {last['year']}",
        delta_color="normal" if ind.higher_is_better else "inverse",
    )
    c2.caption(f"{COVERAGE:.0%} range: {ind.fmt(end['low'])} to {ind.fmt(end['high'])}")
    if own.empty:
        c3.metric(f"Past error for {country}", "Not tested")
    else:
        c3.metric(f"Past error for {country}", ind.fmt_gap(round(float(own["mae"].iloc[0]), 2)))
        c3.caption("Average distance from the real value when tested on 2010–2019")

    st.plotly_chart(forecast_chart(history, future, model, ind), width="stretch")
    st.caption(f"**{model}** {METHODS[model]} The shaded range should contain the real value about 4 times out of 5.")
    csv_button(
        future[["year", "model", "value", "low", "high"]].assign(country=country, unit=ind.unit),
        "Download this forecast (CSV)",
        f"forecast_{ind.slug}_{names[country]}.csv",
        "dl_forecast",
    )
    error_section(name, ind)
