"""Country groups, on small made-up tables. No internet needed."""

import numpy as np
import pandas as pd
import pytest
from conftest import make

from src.clusters import (
    assign_groups,
    describe_group,
    group_medians,
    group_name,
    group_number_scores,
    latest_values,
    similar_countries,
    standardise,
)

LIFE, SPEND, OBESITY = "Life expectancy", "Healthcare spending per person", "Adult obesity"


@pytest.fixture
def values():
    """Six countries in three obvious pairs."""
    return pd.DataFrame(
        {
            "code": ["AAA", "BBB", "CCC", "DDD", "EEE", "FFF"],
            LIFE: [83.0, 82.0, 72.0, 71.0, 56.0, 55.0],
            SPEND: [6000.0, 5500.0, 900.0, 850.0, 60.0, 55.0],
            OBESITY: [20.0, 21.0, 30.0, 31.0, 8.0, 9.0],
        },
        index=["A", "B", "C", "D", "E", "F"],
    )


def test_latest_values_takes_the_newest_year_and_drops_incomplete_countries():
    life = make([("France", 2018, 82.0), ("France", 2022, 83.0), ("India", 2022, 71.0), ("Peru", 2005, 70.0)])
    obesity = make([("France", 2020, 10.0), ("Peru", 2020, 25.0)])
    out = latest_values({LIFE: life, OBESITY: obesity})
    assert list(out.index) == ["France"]  # India has no obesity value, Peru's life expectancy is too old
    assert out.loc["France", LIFE] == 83.0
    assert out.loc["France", "code"] == "FRA"


def test_standardised_indicators_have_mean_0_and_sd_1(values):
    scores = standardise(values)
    assert scores.mean().tolist() == pytest.approx([0, 0, 0])
    assert scores.std(ddof=0).tolist() == pytest.approx([1, 1, 1])


def test_spending_is_compared_on_a_log_scale():
    values = pd.DataFrame({SPEND: [10.0, 100.0, 1000.0]}, index=["A", "B", "C"])
    assert standardise(values).loc["B", SPEND] == pytest.approx(0)  # 100 is halfway between 10 and 1000 in ratios


def test_medians_include_all_countries(values):
    medians = group_medians(values, pd.Series([1, 1, 2, 2, 3, 3], index=values.index))
    assert medians.loc[LIFE, 1] == 82.5
    assert medians.loc[LIFE, "all"] == 71.5


def test_description_states_direction_and_numbers(values):
    lines = describe_group(3, values, pd.Series([1, 1, 2, 2, 3, 3], index=values.index))
    assert "Lower **life expectancy**: 55.5 years (all: 71.5 years)" in lines
    assert all(line.startswith("Lower") for line in lines)  # this group is lowest on all three


def test_group_names_are_neutral():
    assert [group_name(g, 3) for g in (1, 2, 3)] == [
        "Group 1: longest lives",
        "Group 2: in between",
        "Group 3: shortest lives",
    ]


def test_most_similar_country_is_the_twin(values):
    assert similar_countries(values, "A", n=1) == ["B"]
    assert "A" not in similar_countries(values, "A", n=5)


# These need scikit-learn, see the note in test_forecast.py.


def test_groups_are_numbered_by_life_expectancy(values):
    pytest.importorskip("sklearn.cluster", exc_type=ImportError)
    assert assign_groups(standardise(values)).tolist() == [1, 1, 2, 2, 3, 3]


def test_clear_groups_score_as_stable():
    pytest.importorskip("sklearn.cluster", exc_type=ImportError)
    rng = np.random.default_rng(0)
    centres = np.repeat([[0, 0], [10, 0], [0, 10]], 20, axis=0)
    scores = pd.DataFrame(centres + rng.normal(0, 0.5, centres.shape))
    table = group_number_scores(scores, range(2, 5), repeats=5).set_index("groups")
    assert table["silhouette"].idxmax() == 3
    assert table.loc[3, "stability"] == 1
