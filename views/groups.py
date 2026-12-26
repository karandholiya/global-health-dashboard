"""Country groups tab: countries with a similar health profile."""

from __future__ import annotations

import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st

from src.clusters import (
    N_GROUPS,
    OLDEST_YEAR,
    PROFILE_INDICATORS,
    describe_group,
    group_medians,
    group_name,
    similar_countries,
)
from src.indicators import INDICATORS
from views.common import AQUA, BLUE, MAP_CONFIG, ORANGE, csv_button, get_results, keep_valid, style_map

NAMES = {group: group_name(group) for group in range(1, N_GROUPS + 1)}
COLOURS = dict(zip(NAMES.values(), (BLUE, AQUA, ORANGE), strict=True))


def group_map(table: pd.DataFrame, globe: bool) -> go.Figure:
    """World map with one colour per group."""
    fig = px.choropleth(
        table.assign(Group=table["group"].map(NAMES)),
        locations="code",
        color="Group",
        hover_name="country",
        hover_data={"code": False},
        category_orders={"Group": list(NAMES.values())},
        color_discrete_map=COLOURS,
        projection="orthographic" if globe else "natural earth",
    )
    fig.update_traces(marker_line_color="#0b1220", marker_line_width=0.6)
    style_map(fig, globe, height=520 if globe else 480)
    fig.update_layout(legend={"orientation": "h", "y": -0.02, "title": ""})
    return fig


def render(globe: bool) -> None:
    table = get_results("groups")
    values = table.set_index("country").drop(columns="group")
    groups = table.set_index("country")["group"]

    st.subheader("Countries with a similar health profile")
    st.markdown(
        f"A clustering method (k-means) sorted {len(table)} countries into {N_GROUPS} groups using "
        f"{len(PROFILE_INDICATORS)} health indicators together. No region or income label was given to it."
    )
    st.plotly_chart(group_map(table, globe), width="stretch", config=MAP_CONFIG)
    st.caption("Grey countries miss at least one indicator, so they are left out instead of guessed.")

    for column, (group, name) in zip(st.columns(N_GROUPS), NAMES.items(), strict=True):
        members = groups[groups == group].index
        column.markdown(f"**{name}** · {len(members)} countries")
        lines = [f"- {line}" for line in describe_group(group, values, groups)]
        column.markdown("\n".join(lines).replace("$", "\\$"))
        with column.expander("See all countries"):
            st.write(", ".join(members))
    st.caption("Values are medians: of the group, and in brackets of all grouped countries.")

    st.subheader("Which countries are most like…")
    keep_valid("group_country", ["India", *values.index])
    country = st.selectbox("Country", list(values.index), key="group_country")
    alike = similar_countries(values, country, n=4)
    st.markdown(f"**{country}** is in *{NAMES[groups[country]]}*. Closest health profiles: **{', '.join(alike)}**.")
    shown = values.loc[[country, *alike], list(PROFILE_INDICATORS)].T
    text = pd.DataFrame({c: [INDICATORS[n].fmt(v) for n, v in shown[c].items()] for c in shown}, index=shown.index)
    st.dataframe(text.rename_axis("Indicator"), width="stretch", height="content")

    with st.expander("How the groups were made, and how much to trust them"):
        medians = group_medians(values, groups).rename(columns=NAMES | {"all": "All grouped countries"})
        medians = medians.apply(lambda row: row.map(INDICATORS[row.name].fmt), axis="columns")
        st.markdown("**Median of each group**")
        st.dataframe(medians.rename_axis("Indicator"), width="stretch", height="content")
        st.markdown(
            f"- Each country is described by its latest value since {OLDEST_YEAR} for every indicator.\n"
            "- All indicators are put on the same scale first, so none counts more because of its unit. Spending and "
            "death rates are compared on a log scale.\n"
            "- GDP is left out because it is not a health measure, and drinking water because over 50 countries have "
            "no estimate.\n"
            f"- **Why {N_GROUPS} groups?** It is the largest number that stays stable: if a random 20% of countries is "
            "removed, the others keep their groups (stability close to 1). With 4 or more, countries start to switch.\n"
            "- The borders between groups are gradual, not sharp (silhouette well below 1). Countries near a border "
            "could reasonably be in either group. The groups describe countries, they do not rate them."
        )
        scores = get_results("group_number_scores")
        st.dataframe(
            scores.rename(columns={"groups": "Number of groups", "silhouette": "Silhouette", "stability": "Stability"}),
            hide_index=True,
        )
    csv_button(table, "Download groups (CSV)", "country_groups.csv", "dl_groups")
