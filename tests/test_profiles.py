import math

from conftest import make

from src.data import compare_countries, country_profile

LIFE = make([("India", 2019, 70.0), ("India", 2021, 67.0), ("France", 2021, 82.0), ("Chad", 2021, 52.0)])
WATER = make([("India", 2017, 40.0), ("France", 2017, 98.0), ("France", 2022, 99.0)])
SPEND = make([("France", 2021, 6000.0)])  # no data for India


def test_profile_uses_latest_year_per_indicator():
    prof = country_profile({"Life": LIFE, "Water": WATER}, "India").set_index("indicator")
    assert prof.loc["Life", "latest_value"] == 67.0 and prof.loc["Life", "year"] == 2021
    assert prof.loc["Water", "latest_value"] == 40.0 and prof.loc["Water", "year"] == 2017


def test_profile_reference_median_uses_same_year():
    prof = country_profile({"Life": LIFE, "Water": WATER}, "India").set_index("indicator")
    assert prof.loc["Life", "median_all_countries"] == 67.0  # median of 67, 82, 52 in 2021
    assert prof.loc["Life", "countries_that_year"] == 3
    assert prof.loc["Water", "median_all_countries"] == 69.0  # 2017 only: 40 and 98
    assert prof.loc["Water", "countries_that_year"] == 2


def test_profile_missing_indicator_is_empty_not_zero():
    prof = country_profile({"Spend": SPEND}, "India").iloc[0]
    assert math.isnan(prof["latest_value"])
    assert prof["countries_that_year"] == 0
    assert prof["year"] is None or str(prof["year"]) == "<NA>"


def test_compare_orders_values_and_reports_missing():
    shown, missing = compare_countries(LIFE, ["India", "France", "Peru"], 2021)
    assert list(shown["country"]) == ["France", "India"]
    assert missing == ["Peru"]


def test_compare_with_no_data_for_year():
    shown, missing = compare_countries(LIFE, ["India"], 1990)
    assert shown.empty and missing == ["India"]
