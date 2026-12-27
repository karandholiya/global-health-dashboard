"""Checks on the stored forecasts and groups, so wrong results cannot be deployed."""

import pandas as pd
import pytest

from src.clusters import N_GROUPS, PROFILE_INDICATORS
from src.data import load_indicator
from src.forecast import BOOSTING, END_YEAR, FORECAST_INDICATORS, NAIVE, TREND
from src.results import load_backtest, load_table, save


@pytest.mark.parametrize("name", FORECAST_INDICATORS)
def test_forecasts_start_right_after_the_stored_data(name):
    table = load_table("forecast").query("indicator == @name")
    data, _, _ = load_indicator(name)
    assert table["year"].min() == data["year"].max() + 1  # fails if the data was refreshed but not the forecasts
    assert table["year"].max() == END_YEAR
    assert set(table["model"]) == {TREND, BOOSTING}


def test_forecasts_are_plausible():
    table = load_table("forecast")
    assert ((table["low"] <= table["value"]) & (table["value"] <= table["high"])).all()
    life = table.query("indicator == 'Life expectancy'")
    child = table.query("indicator == 'Child mortality (under 5)'")
    assert life["value"].between(45, 95).all()
    assert (life["high"] - life["low"]).max() < 40
    assert child["low"].min() > 0
    assert child["high"].max() < 40


@pytest.mark.parametrize("name", FORECAST_INDICATORS)
def test_models_beat_the_last_value_and_ranges_are_honest(name):
    result = load_backtest()[name]
    assert (result["first_year"], result["last_year"]) == (2010, 2019)
    for model in (TREND, BOOSTING):
        assert result["models"][model]["mae"] < result["models"][NAIVE]["mae"]
        assert result["models"][model]["coverage"] >= 0.75  # the range promises 80%


def test_every_group_has_countries_and_no_missing_values():
    groups = load_table("groups")
    assert set(groups["group"]) == set(range(1, N_GROUPS + 1))
    assert groups[list(PROFILE_INDICATORS)].notna().all().all()
    assert len(groups) >= 150


def test_saved_results_can_be_read_back(tmp_path):
    table = pd.DataFrame({"code": ["FRA", "CIV"], "country": ["France", "Côte d'Ivoire"], "value": [83.25, 61.5]})
    save({"groups": table}, {"Life expectancy": {"countries": 2}}, tmp_path / "new_folder")
    pd.testing.assert_frame_equal(load_table("groups", tmp_path / "new_folder"), table)
    assert load_backtest(tmp_path / "new_folder") == {"Life expectancy": {"countries": 2}}
