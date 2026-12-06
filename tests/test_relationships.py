import math

import numpy as np
import pandas as pd

from conftest import make
from src.data import correlation, correlation_strength, merge_indicators

SPEND = make([("A", 2020, 100.0), ("B", 2020, 1000.0), ("C", 2020, 10000.0), ("D", 2020, 500.0)])
LIFE = make([("A", 2020, 60.0), ("B", 2020, 70.0), ("C", 2020, 80.0), ("E", 2020, 75.0)])


def test_merge_keeps_only_countries_in_both():
    merged = merge_indicators(SPEND, LIFE, 2020)
    assert list(merged.columns) == ["country", "code", "x", "y"]
    assert set(merged["country"]) == {"A", "B", "C"}  # D has no life value, E no spending


def test_merge_ignores_other_years_and_duplicates():
    life = make([("A", 2020, 60.0), ("A", 2020, 61.0), ("B", 2019, 70.0)])
    merged = merge_indicators(SPEND, life, 2020)
    assert list(merged["country"]) == ["A"]


def test_merge_empty_input():
    assert merge_indicators(SPEND.iloc[0:0], LIFE, 2020).empty


def test_positive_and_negative_correlation():
    merged = merge_indicators(SPEND, LIFE, 2020)
    assert math.isclose(correlation(merged, log_x=True), 1.0)
    flipped = merged.assign(y=-merged["y"])
    assert correlation(flipped, log_x=True) < -0.99


def test_no_meaningful_correlation():
    merged = pd.DataFrame({"x": [1, 2, 3, 4, 5, 6], "y": [3, 1, 4, 4, 1, 3]})
    assert abs(correlation(merged)) < 0.3
    assert correlation_strength(correlation(merged)) == "weak"


def test_missing_pairs_are_excluded():
    merged = pd.DataFrame({"x": [1.0, 2.0, np.nan, 4.0], "y": [2.0, 4.0, 6.0, 8.0]})
    assert math.isclose(correlation(merged), 1.0)


def test_too_few_observations_is_undefined():
    merged = pd.DataFrame({"x": [1.0, 2.0], "y": [2.0, 4.0]})
    assert math.isnan(correlation(merged))
    assert correlation_strength(correlation(merged)) == "undefined"


def test_constant_values_are_undefined():
    merged = pd.DataFrame({"x": [5.0, 5.0, 5.0, 5.0], "y": [1.0, 2.0, 3.0, 4.0]})
    assert math.isnan(correlation(merged))


def test_log_scale_drops_non_positive_x():
    merged = pd.DataFrame({"x": [0.0, 10.0, 100.0, 1000.0], "y": [99.0, 1.0, 2.0, 3.0]})
    assert math.isclose(correlation(merged, log_x=True), 1.0)
