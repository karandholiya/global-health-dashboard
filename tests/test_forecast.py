"""Forecast methods and their honesty checks, on small made-up histories. No internet needed."""

import numpy as np
import pandas as pd
import pytest

from src.forecast import (
    BOOSTING,
    NAIVE,
    TREND,
    backtest,
    boosting_forecast,
    error_multipliers,
    forecast_table,
    half_width,
    naive_forecast,
    textbook_half_width,
    to_matrix,
    training_pairs,
    trend_forecast,
    undo_log,
    volatility,
)


def straight_lines() -> pd.DataFrame:
    """Two countries that change by exactly +0.5 and -1 per year."""
    years = pd.RangeIndex(1960, 2021, name="year")
    steps = np.arange(len(years))
    return pd.DataFrame({"UPP": 40 + 0.5 * steps, "DWN": 90 - 1.0 * steps}, index=years)


def noisy_histories(countries: int = 40, seed: int = 0) -> pd.DataFrame:
    """Many countries with their own trend plus random yearly jumps."""
    rng = np.random.default_rng(seed)
    years = pd.RangeIndex(1950, 2020, name="year")
    slopes = rng.uniform(0.1, 0.5, countries)
    jumps = rng.normal(0, 0.3, (len(years), countries))
    values = 40 + np.cumsum(slopes + jumps, axis=0)
    return pd.DataFrame(values, index=years, columns=[f"C{k:02d}" for k in range(countries)])


def test_matrix_has_years_as_rows_and_logs_can_be_undone():
    df = pd.DataFrame({"country": ["A", "A", "A"], "code": ["AAA"] * 3, "year": [1900, 2000, 2001], "value": [9, 4, 2]})
    table = to_matrix(df, log=True)
    assert list(table.index) == [2000, 2001]  # years before 1950 are not used
    assert undo_log(table, log=True)["AAA"].tolist() == pytest.approx([4, 2])


def test_zero_is_left_out_before_taking_logs():
    df = pd.DataFrame({"country": ["A", "A"], "code": ["AAA"] * 2, "year": [2000, 2001], "value": [0.0, 2.0]})
    assert list(to_matrix(df, log=True).index) == [2001]


def test_naive_repeats_the_last_value():
    out = naive_forecast(straight_lines(), 2020, 3)
    assert list(out.index) == [2021, 2022, 2023]
    assert (out["UPP"] == 70).all()


def test_trend_continues_a_straight_line_exactly():
    out = trend_forecast(straight_lines(), 2020, 10)
    assert out.loc[2030, "UPP"] == pytest.approx(75)
    assert out.loc[2030, "DWN"] == pytest.approx(20)


def test_trend_skips_countries_with_gaps():
    history = straight_lines()
    history.loc[2005, "UPP"] = np.nan
    assert list(trend_forecast(history, 2020, 5).columns) == ["DWN"]


def test_log_trend_keeps_a_constant_percentage_fall():
    years = range(1990, 2021)
    df = pd.DataFrame({"country": "A", "code": "AAA", "year": years, "value": [10 * 0.95 ** (y - 1990) for y in years]})
    out = undo_log(trend_forecast(to_matrix(df, log=True), 2020, 10), log=True)
    assert out.loc[2030, "AAA"] == pytest.approx(10 * 0.95**40)
    assert (out > 0).all().all()


def test_textbook_range_matches_the_formula_by_hand():
    years = np.arange(1991, 2021)
    values = 50 + 0.3 * (years - 1991) + np.where(years % 2 == 0, 0.5, -0.5)
    history = pd.DataFrame({"AAA": values}, index=pd.Index(years, name="year"))
    slope, start = np.polyfit(years, values, 1)
    spread = np.sqrt(((values - (start + slope * years)) ** 2).sum() / 28)
    x0 = 2025
    expected = 1.313 * spread * np.sqrt(1 + 1 / 30 + (x0 - years.mean()) ** 2 / ((years - years.mean()) ** 2).sum())
    assert textbook_half_width(history, 2020, 5).loc[x0, "AAA"] == pytest.approx(expected)


def test_one_extreme_year_does_not_explode_the_volatility():
    history = noisy_histories()
    calm = volatility(history, 2019)
    history.loc[2010, "C00"] -= 500  # a disaster year
    shocked = volatility(history, 2019)
    assert shocked["C00"] <= 3 * shocked.median() + 1e-9
    assert shocked.drop("C00").equals(calm.drop("C00")) or shocked["C01"] == pytest.approx(calm["C01"], rel=0.05)


def test_range_never_gets_narrower_further_ahead():
    history = noisy_histories()
    multipliers = error_multipliers(history, trend_forecast, [1995, 1998, 2001], 8)
    assert (np.diff(multipliers) >= 0).all()
    assert (half_width(history, 2019, multipliers).diff().dropna() >= 0).all().all()


def test_training_never_uses_the_future():
    assert training_pairs(noisy_histories(), 2000, 10)["target_year"].max() == 2000


def test_changing_the_future_does_not_change_a_trend_forecast():
    history = noisy_histories()
    changed = history.copy()
    changed.loc[2010:] = 0
    pd.testing.assert_frame_equal(trend_forecast(history, 2009, 10), trend_forecast(changed, 2009, 10))


# The tests below need scikit-learn. They always run in GitHub Actions; they are skipped on
# computers where it is not installed or where Windows blocks it.


@pytest.fixture
def sklearn():
    return pytest.importorskip("sklearn.ensemble", exc_type=ImportError)


def test_changing_the_future_does_not_change_a_boosting_forecast(sklearn):
    history = noisy_histories()
    changed = history.copy()
    changed.loc[2010:] = 0
    pd.testing.assert_frame_equal(boosting_forecast(history, 2009, 5), boosting_forecast(changed, 2009, 5))


def test_backtest_scores_all_methods_on_the_same_countries(sklearn):
    history = noisy_histories()
    history.loc[1990, "C00"] = np.nan  # the trend cannot use this country, so no method may
    result = backtest(history, log=False)
    assert result["countries"] == 39
    assert set(result["models"]) == {NAIVE, TREND, BOOSTING}
    assert result["models"][TREND]["mae"] < result["models"][NAIVE]["mae"]  # these countries do have trends
    assert all(len(m["mae_by_years_ahead"]) == 10 for m in result["models"].values())
    assert result["mae_by_country"].shape == (39, 3)


def test_forecast_table_reaches_2030_and_keeps_values_inside_their_range(sklearn):
    table = forecast_table(noisy_histories(), log=False)
    assert table["year"].max() == 2030
    assert ((table["low"] <= table["value"]) & (table["value"] <= table["high"])).all()
