"""Compute the forecasts, their backtest and the country groups from the stored data.

Run with:  python -m scripts.build_models   (needs requirements-dev.txt)
"""

from __future__ import annotations

import os

import pandas as pd

from src.clusters import PROFILE_INDICATORS, assign_groups, group_number_scores, latest_values, standardise
from src.data import load_indicator
from src.forecast import FORECAST_INDICATORS, backtest, forecast_table, to_matrix
from src.indicators import INDICATORS
from src.results import save

# These models are small. Sharing them between many processor threads takes far longer than using two.
# This works because scikit-learn is only loaded later, inside the functions that need it.
os.environ.setdefault("OMP_NUM_THREADS", "2")


def build_forecasts() -> tuple[dict[str, pd.DataFrame], dict]:
    """Forecast and backtest every indicator in FORECAST_INDICATORS."""
    forecasts, by_country, summary = [], [], {}
    for name in FORECAST_INDICATORS:
        log = INDICATORS[name].log_scale
        history = to_matrix(load_indicator(name)[0], log)
        scores = backtest(history, log)
        errors = scores.pop("mae_by_country").rename_axis("code").reset_index()
        summary[name] = scores
        by_country.append(errors.melt("code", var_name="model", value_name="mae").assign(indicator=name))
        forecasts.append(forecast_table(history, log).assign(indicator=name))
    tables = {
        "forecast": pd.concat(forecasts, ignore_index=True),
        "backtest_by_country": pd.concat(by_country, ignore_index=True),
    }
    return tables, summary


def build_groups() -> dict[str, pd.DataFrame]:
    """Group countries by health profile."""
    values = latest_values({name: load_indicator(name)[0] for name in PROFILE_INDICATORS})
    scores = standardise(values)
    values.insert(1, "group", assign_groups(scores))
    return {"groups": values.reset_index(names="country"), "group_number_scores": group_number_scores(scores)}


def main() -> None:
    tables, summary = build_forecasts()
    tables |= build_groups()
    save(tables, summary)
    for name, scores in summary.items():
        for model, result in scores["models"].items():
            print(f"{name}, {model}: mean error {result['mae']}, 80% range covered {result['coverage']:.0%}")
        print(f"{name}: textbook 80% range covered {scores['textbook_coverage']:.0%} ({scores['countries']} countries)")
    print(tables["group_number_scores"].to_string(index=False))


if __name__ == "__main__":
    main()
