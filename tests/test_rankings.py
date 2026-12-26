import numpy as np
from conftest import make

from src.data import biggest_change, countries_compared, ranking

LIFE = make([("France", 2020, 82.0), ("India", 2020, 70.0), ("Chad", 2020, 52.0), ("Japan", 2020, 84.0)])
MORTALITY = make(
    [
        ("Chad", 2000, 18.0),
        ("Chad", 2020, 11.0),
        ("India", 2000, 9.0),
        ("India", 2020, 3.0),
        ("France", 2000, 0.5),
        ("France", 2020, 0.4),
        ("Peru", 2020, 1.4),  # no 2000 value
    ]
)


def test_higher_is_better_puts_largest_first():
    top, bottom = ranking(LIFE, 2020, higher_is_better=True, n=2)
    assert list(top["country"]) == ["Japan", "France"]
    assert list(bottom["country"]) == ["Chad", "India"]


def test_lower_is_better_puts_smallest_first():
    top, bottom = ranking(MORTALITY, 2020, higher_is_better=False, n=1)
    assert top.loc[0, "country"] == "France"  # lowest child mortality
    assert bottom.loc[0, "country"] == "Chad"  # highest child mortality


def test_no_direction_ranks_largest_first():
    spending = make([("A", 2020, 100.0), ("B", 2020, 5000.0)])
    top, _ = ranking(spending, 2020, higher_is_better=None, n=1)
    assert top.loc[0, "country"] == "B"


def test_ties_are_broken_alphabetically():
    tied = make([("Zambia", 2020, 70.0), ("Austria", 2020, 70.0), ("Benin", 2020, 70.0)])
    top, _ = ranking(tied, 2020, higher_is_better=True, n=3)
    assert list(top["country"]) == ["Austria", "Benin", "Zambia"]


def test_top_and_bottom_never_overlap_with_few_countries():
    top, bottom = ranking(LIFE, 2020, higher_is_better=True, n=10)
    assert len(top) == 4 and bottom.empty


def test_missing_values_and_other_years_are_ignored():
    df = make([("A", 2020, 1.0), ("B", 2020, np.nan), ("C", 2019, 9.0)])
    top, _ = ranking(df, 2020, higher_is_better=True)
    assert list(top["country"]) == ["A"]


def test_empty_input_gives_empty_rankings():
    top, bottom = ranking(LIFE.iloc[0:0], 2020, higher_is_better=True)
    assert top.empty and bottom.empty


def test_biggest_improvement_when_higher_is_better():
    life = make([("India", 2000, 62.0), ("India", 2020, 70.0), ("France", 2000, 79.0), ("France", 2020, 82.0)])
    out = biggest_change(life, 2000, 2020, higher_is_better=True, n=1)
    assert out.loc[0, "country"] == "India"
    assert out.loc[0, "change"] == 8.0
    assert round(out.loc[0, "pct_change"], 2) == 12.90


def test_biggest_improvement_when_lower_is_better_is_largest_fall():
    out = biggest_change(MORTALITY, 2000, 2020, higher_is_better=False)
    assert list(out["country"]) == ["Chad", "India", "France"]
    assert out.loc[0, "change"] == -7.0


def test_largest_decline_flips_the_order():
    out = biggest_change(MORTALITY, 2000, 2020, higher_is_better=False, n=1, largest_decline=True)
    assert out.loc[0, "country"] == "France"  # smallest fall = least improvement


def test_only_countries_with_both_years_are_compared():
    out = biggest_change(MORTALITY, 2000, 2020, higher_is_better=False)
    assert "Peru" not in set(out["country"])
    assert countries_compared(MORTALITY, 2000, 2020) == 3


def test_percentage_change_is_undefined_from_zero():
    df = make([("A", 2000, 0.0), ("A", 2020, 5.0)])
    out = biggest_change(df, 2000, 2020, higher_is_better=True)
    assert out.loc[0, "change"] == 5.0
    assert np.isnan(out.loc[0, "pct_change"])


def test_no_valid_comparisons_gives_empty_table_with_columns():
    out = biggest_change(MORTALITY, 1990, 2020, higher_is_better=False)
    assert out.empty
    assert list(out.columns) == ["country", "start_value", "end_value", "change", "pct_change"]
