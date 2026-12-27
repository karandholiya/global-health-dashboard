"""The script that computes the stored results, run on small made-up data. No internet needed."""

import numpy as np
import pandas as pd
import pytest
from conftest import make

from scripts import build_models
from src.clusters import N_GROUPS, PROFILE_INDICATORS
from src.forecast import BOOSTING, END_YEAR, FORECAST_INDICATORS, NAIVE, TREND

COUNTRIES = [f"{letter}land" for letter in "ABCDEFGHIJKLMNOPQRST"]


def fake_indicator(name: str) -> tuple[pd.DataFrame, None, str]:
    """20 countries with steady progress plus small yearly jumps, 1950-2023."""
    rng = np.random.default_rng(len(name))
    rows = []
    for number, country in enumerate(COUNTRIES):
        yearly = 0.005 + 0.0005 * number + rng.normal(0, 0.003, 74)
        rows += [(country, 1950 + i, value) for i, value in enumerate((10 + number) * np.exp(np.cumsum(yearly)))]
    return make(rows), None, "snapshot"


@pytest.fixture(autouse=True)
def small_data(monkeypatch):
    pytest.importorskip("sklearn", exc_type=ImportError)
    monkeypatch.setattr(build_models, "load_indicator", fake_indicator)


def test_build_forecasts_covers_every_indicator_method_and_year():
    tables, summary = build_models.build_forecasts()
    forecast = tables["forecast"]
    assert set(forecast["indicator"]) == set(summary) == set(FORECAST_INDICATORS)
    assert set(forecast["model"]) == {TREND, BOOSTING}
    assert (forecast["year"].min(), forecast["year"].max()) == (2024, END_YEAR)
    assert set(tables["backtest_by_country"]["model"]) == {NAIVE, TREND, BOOSTING}
    assert all(scores["countries"] == len(COUNTRIES) for scores in summary.values())


def test_build_groups_puts_every_country_in_one_group():
    tables = build_models.build_groups()
    groups = tables["groups"]
    assert groups["country"].tolist() == COUNTRIES
    assert set(groups["group"]) == set(range(1, N_GROUPS + 1))
    assert set(PROFILE_INDICATORS) <= set(groups.columns)
    assert N_GROUPS in tables["group_number_scores"]["groups"].tolist()
