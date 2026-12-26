"""Forecast an indicator to 2030 and measure how wrong the method was in the past.

Three methods are compared on the same countries and years:

- "Last value": nothing changes. Any useful model has to beat this.
- "Trend": a straight line through the last 30 years, continued from the last value.
  For child mortality the line is fitted to the logarithm (a constant yearly % change).
- "Gradient boosting": learns from all countries' past how the level and the recent
  speed of change relate to what happened next.

Tables of history and forecasts have one row per year and one column per country code.
Logs are taken before (`to_matrix`) and undone after (`undo_log`), so every method
works on the same scale.
"""

from __future__ import annotations

from collections.abc import Callable, Iterable

import numpy as np
import pandas as pd

NAIVE, TREND, BOOSTING = "Last value", "Trend", "Gradient boosting"
FORECAST_INDICATORS = ("Life expectancy", "Child mortality (under 5)")
END_YEAR = 2030
TREND_YEARS = 30  # chosen on 2000-2009, before looking at the 2010-2019 test years
FIRST_TRAINING_YEAR = 1970
COVERAGE = 0.80  # share of real values the uncertainty range should contain
T_VALUE = 1.313  # Student's t for an 80% interval with 28 degrees of freedom (30 years - 2)

Forecaster = Callable[[pd.DataFrame, int, int], pd.DataFrame]


def to_matrix(df: pd.DataFrame, log: bool) -> pd.DataFrame:
    """Tidy table to a year x country table from 1950 on, in logs if `log`."""
    recent = df[df["year"] >= 1950]
    if log:
        recent = recent[recent["value"] > 0]  # the logarithm of 0 is undefined
        recent = recent.assign(value=np.log(recent["value"]))
    return recent.pivot(index="year", columns="code", values="value").sort_index()


def undo_log(table: pd.DataFrame, log: bool) -> pd.DataFrame:
    """Back to the indicator's own unit."""
    return np.exp(table) if log else table


def _future(origin: int, horizon: int) -> pd.Index:
    return pd.RangeIndex(origin + 1, origin + horizon + 1, name="year")


def _trend_window(history: pd.DataFrame, origin: int) -> pd.DataFrame:
    """The last TREND_YEARS years, for countries with a value in every one of them."""
    window = history.reindex(range(origin - TREND_YEARS + 1, origin + 1))
    return window.dropna(axis="columns")


def _fit_line(window: pd.DataFrame) -> tuple[pd.Series, pd.Series]:
    """Least-squares slope and residual standard deviation, for every country at once."""
    x = window.index.to_numpy(dtype=float)
    x = x - x.mean()
    centred = window - window.mean()
    slope = centred.mul(x, axis=0).sum() / (x**2).sum()
    residuals = centred - np.outer(x, slope)
    spread = np.sqrt((residuals**2).sum() / (len(x) - 2))
    return slope, spread


def naive_forecast(history: pd.DataFrame, origin: int, horizon: int) -> pd.DataFrame:
    """Repeat the last known value."""
    last = history.loc[origin].dropna()
    return pd.DataFrame([last] * horizon, index=_future(origin, horizon))


def trend_forecast(history: pd.DataFrame, origin: int, horizon: int) -> pd.DataFrame:
    """Continue the 30-year linear trend from the last known value."""
    window = _trend_window(history, origin)
    slope, _ = _fit_line(window)
    steps = np.arange(1, horizon + 1)
    values = window.loc[origin].to_numpy() + np.outer(steps, slope)
    return pd.DataFrame(values, index=_future(origin, horizon), columns=window.columns)


def textbook_half_width(history: pd.DataFrame, origin: int, horizon: int) -> pd.DataFrame:
    """Half-width of the standard 80% prediction interval of a fitted line.

    It assumes that each year's deviation from the line is independent. In real
    health data one bad year is followed by another, so this range is too narrow.
    It is kept to show that, not used for the forecasts.
    """
    window = _trend_window(history, origin)
    _, spread = _fit_line(window)
    x = window.index.to_numpy(dtype=float)
    distance = (_future(origin, horizon).to_numpy() - x.mean()) ** 2 / ((x - x.mean()) ** 2).sum()
    factor = T_VALUE * np.sqrt(1 + 1 / len(x) + distance)
    return pd.DataFrame(np.outer(factor, spread), index=_future(origin, horizon), columns=window.columns)


def _features(history: pd.DataFrame, origin: int) -> pd.DataFrame:
    """What the boosting model knows about each country in the year `origin`."""
    now = history.loc[origin]
    return pd.DataFrame(
        {
            "level": now,
            "change_1y": now - history.loc[origin - 1],
            "change_5y": now - history.loc[origin - 5],
            "change_10y": now - history.loc[origin - 10],
        }
    ).dropna()


def training_pairs(history: pd.DataFrame, origin: int, horizon: int) -> pd.DataFrame:
    """Past examples: a country in some year, and how much it changed `ahead` years later.

    No value after `origin` is used, so a backtest never sees the future.
    """
    parts = []
    for start in range(max(FIRST_TRAINING_YEAR, history.index.min() + 10), origin):
        known = _features(history, start)
        for ahead in range(1, min(horizon, origin - start) + 1):
            change = (history.loc[start + ahead] - history.loc[start]).reindex(known.index)
            parts.append(known.assign(ahead=ahead, target_year=start + ahead, change=change))
    return pd.concat(parts).dropna()


def boosting_forecast(history: pd.DataFrame, origin: int, horizon: int) -> pd.DataFrame:
    """One gradient boosting model for all countries, predicting the change `ahead` years on."""
    from sklearn.ensemble import HistGradientBoostingRegressor  # only needed when building the forecasts

    columns = ["level", "change_1y", "change_5y", "change_10y", "ahead"]
    pairs = training_pairs(history, origin, horizon)
    model = HistGradientBoostingRegressor(
        max_iter=200, learning_rate=0.05, min_samples_leaf=50, early_stopping=False, random_state=0
    )
    model.fit(pairs[columns], pairs["change"])
    known = _features(history, origin)
    rows = [known["level"] + model.predict(known.assign(ahead=ahead)[columns]) for ahead in range(1, horizon + 1)]
    return pd.DataFrame(rows, index=_future(origin, horizon))


FORECASTERS: dict[str, Forecaster] = {
    NAIVE: naive_forecast,
    TREND: trend_forecast,
    BOOSTING: boosting_forecast,
}


def volatility(history: pd.DataFrame, origin: int) -> pd.Series:
    """How much each country's yearly change typically differs from its usual change (last 30 years).

    Kept between a quarter and three times the middle country. Otherwise one war or
    earthquake would make a country's range absurdly wide, and a very smooth series
    would make it almost zero. Chosen on 2000-2009, before looking at the test years.
    """
    changes = history.loc[origin - TREND_YEARS + 1 : origin].diff()
    typical = (changes - changes.median()).abs().mean()
    return typical.clip(0.25 * typical.median(), 3 * typical.median())


def error_multipliers(
    history: pd.DataFrame, forecaster: Forecaster, origins: Iterable[int], horizon: int
) -> np.ndarray:
    """For each number of years ahead: how many 'typical jumps' wide the 80% range must be.

    The method is run from several past years. The multiplier is the size that
    contained 80% of its real errors, measured in units of each country's volatility.
    """
    scores = []
    for origin in origins:
        predicted = forecaster(history, origin, horizon)
        errors = (history.reindex(predicted.index)[predicted.columns] - predicted).abs()
        scores.append((errors / volatility(history, origin)[predicted.columns]).to_numpy())
    quantiles = np.nanquantile(np.hstack(scores), COVERAGE, axis=1)
    return np.maximum.accumulate(quantiles)  # uncertainty never shrinks further into the future


def half_width(history: pd.DataFrame, origin: int, multipliers: np.ndarray) -> pd.DataFrame:
    """Half-width of the uncertainty range for every country and year ahead."""
    scale = volatility(history, origin)
    return pd.DataFrame(np.outer(multipliers, scale), index=_future(origin, len(multipliers)), columns=scale.index)


def backtest(history: pd.DataFrame, log: bool, origin: int = 2009, horizon: int = 10) -> dict:
    """Pretend it is `origin`, forecast the next `horizon` years, and compare with what happened.

    Models and ranges only use data up to `origin`. All methods are scored on the same countries.
    """
    future = _future(origin, horizon)
    predictions = {name: forecast(history, origin, horizon) for name, forecast in FORECASTERS.items()}
    actual = history.reindex(future).dropna(axis="columns")
    codes = actual.columns
    for table in predictions.values():
        codes = codes.intersection(table.dropna(axis="columns").columns)
    actual = actual[codes]

    result: dict = {"first_year": origin + 1, "last_year": origin + horizon, "countries": len(codes), "models": {}}
    past_origins = range(origin - horizon, origin - horizon - 13, -3)
    by_country = {}
    for name, table in predictions.items():
        error = (undo_log(table[codes], log) - undo_log(actual, log)).abs()
        width = half_width(history, origin, error_multipliers(history, FORECASTERS[name], past_origins, horizon))
        inside = (table[codes] - actual).abs() <= width[codes]
        result["models"][name] = {
            "mae": round(float(error.to_numpy().mean()), 3),
            "mae_by_years_ahead": [round(float(v), 3) for v in error.mean(axis="columns")],
            "coverage": round(float(inside.to_numpy().mean()), 3),
        }
        by_country[name] = error.mean()
    textbook = textbook_half_width(history, origin, horizon)[codes]
    inside = (predictions[TREND][codes] - actual).abs() <= textbook
    result["textbook_coverage"] = round(float(inside.to_numpy().mean()), 3)
    result["mae_by_country"] = pd.DataFrame(by_country)
    return result


def forecast_table(history: pd.DataFrame, log: bool, end: int = END_YEAR) -> pd.DataFrame:
    """Forecasts of the trend and boosting models up to `end`, with calibrated 80% ranges.

    Columns: code, year, model, value, low, high (in the indicator's own unit).
    """
    origin = int(history.index.max())
    horizon = end - origin
    parts = []
    for name in (TREND, BOOSTING):
        predicted = FORECASTERS[name](history, origin, horizon)
        past_origins = range(origin - horizon, 1998, -3)
        width = half_width(history, origin, error_multipliers(history, FORECASTERS[name], past_origins, horizon))
        width = width[predicted.columns]
        columns = {"value": predicted, "low": predicted - width, "high": predicted + width}
        long = pd.concat({key: undo_log(table, log).stack() for key, table in columns.items()}, axis=1)
        parts.append(long.rename_axis(["year", "code"]).reset_index().assign(model=name))
    return pd.concat(parts, ignore_index=True)[["code", "year", "model", "value", "low", "high"]]
