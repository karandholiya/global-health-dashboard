from conftest import make

from src.data import insights, timelapse_years
from src.indicators import INDICATORS

MORT = make(
    [
        ("Chad", 2000, 18.0),
        ("Chad", 2020, 11.0),
        ("India", 2000, 9.0),
        ("India", 2020, 3.0),
        ("France", 2000, 0.5),
        ("France", 2020, 0.6),
    ]
)
SPEND = make([("A", 2000, 100.0), ("A", 2020, 300.0), ("B", 2000, 900.0), ("B", 2020, 800.0)])


def test_insights_for_lower_is_better():
    text = insights(MORT, INDICATORS["Child mortality (under 5)"], 2020, 2000)
    assert "percentage points" in text[0]
    assert "Lowest child mortality" in text[0] and "France" in text[0] and "3 countries" in text[0]
    assert "Chad" in text[1] and "18.0%" in text[1] and "11.0%" in text[1]
    assert "2 of 3 countries (67%) saw child mortality fall" in text[2]


def test_insights_never_say_best_or_cause():
    for ind, df in [
        (INDICATORS["Healthcare spending per person"], SPEND),
        (INDICATORS["Child mortality (under 5)"], MORT),
    ]:
        joined = " ".join(insights(df, ind, 2020, 2000)).lower()
        assert "best" not in joined and "cause" not in joined


def test_spending_insights_are_neutral():
    text = insights(SPEND, INDICATORS["Healthcare spending per person"], 2020, 2000)
    assert "Biggest increase" in text[1]
    assert "1 of 2 countries (50%) increased" in text[2]


def test_no_data_gives_no_insights():
    assert insights(MORT, INDICATORS["Child mortality (under 5)"], 1990, 1980) == []


def test_only_one_year_skips_change_insights():
    assert len(insights(MORT, INDICATORS["Child mortality (under 5)"], 2020, 2020)) == 1


def test_timelapse_years_end_on_selected_year_and_are_capped():
    years = list(range(1950, 2024))
    picked = timelapse_years(years, 2023, span=30, max_frames=16)
    assert picked[-1] == 2023 and picked[0] >= 1993 and len(picked) <= 16
    assert timelapse_years([2001, 2005], 1990) == []
