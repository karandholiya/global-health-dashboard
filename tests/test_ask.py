"""The question box: which view and settings each question opens."""

import pytest

from src.ask import EXAMPLES, answer, find_countries, find_indicators

COUNTRIES = [
    "Brazil",
    "Congo",
    "Cote d'Ivoire",
    "Democratic Republic of Congo",
    "France",
    "Guinea",
    "India",
    "Japan",
    "Niger",
    "Nigeria",
    "Oman",
    "Papua New Guinea",
    "United Kingdom",
    "United States",
]
CHILD, LIFE, SPEND = "Child mortality (under 5)", "Life expectancy", "Healthcare spending per person"


def ask(question):
    return answer(question, COUNTRIES, last_data_year=2023)


@pytest.mark.parametrize(
    ("question", "view", "indicator"),
    [
        ("Which country has the lowest child mortality?", "rankings", CHILD),
        ("Where do people live the longest?", "rankings", LIFE),
        ("Which countries improved the most in maternal mortality?", "rankings", "Maternal mortality"),
        ("show me air pollution", "overview", "Air pollution (PM2.5)"),
        ("How many doctors are there in India?", "compare", "Physicians per 1,000 people"),
        ("Compare India and France on life expectancy", "compare", LIFE),
        ("What will life expectancy be in Japan in 2030?", "forecast", LIFE),
        ("child mortality in Nigeria 2028", "forecast", CHILD),
        ("Does health spending relate to life expectancy?", "relationships", LIFE),
        ("GDP in 2025", "overview", "GDP per capita"),  # a year with data for this indicator, not a forecast
        ("How is India doing?", "profile", None),
        ("Which countries are similar to Brazil?", "groups", None),
    ],
)
def test_question_opens_the_right_view(question, view, indicator):
    found = ask(question)
    assert (found.view, found.indicator) == (view, indicator)


def test_relationship_keeps_both_indicators():
    found = ask("Does health spending relate to life expectancy?")
    assert (found.other_indicator, found.indicator) == (SPEND, LIFE)


def test_countries_and_year_are_passed_on():
    found = ask("compare France, India and the UK in 1995 for obesity")
    assert found.countries == ("France", "India", "United Kingdom")
    assert found.year == 1995


def test_says_so_when_there_is_no_forecast():
    found = ask("Forecast obesity in France")
    assert found.view == "forecast"
    assert "no forecast for adult obesity" in found.message


@pytest.mark.parametrize("question", ["", "hello", "what is the meaning of life?"])
def test_unknown_questions_return_none(question):
    assert ask(question) is None


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("Papua New Guinea", ("Papua New Guinea",)),
        ("Nigeria and Niger", ("Nigeria", "Niger")),
        ("Democratic Republic of Congo", ("Democratic Republic of Congo",)),
        ("Côte d’Ivoire", ("Cote d'Ivoire",)),
        ("the US or the usa", ("United States",)),
        ("tell us about women", ()),  # neither "United States" nor "Oman"
    ],
)
def test_country_names(text, expected):
    assert find_countries(text, COUNTRIES)[0] == expected


def test_indicators_keep_their_order():
    assert find_indicators("gdp and obesity") == ("GDP per capita", "Adult obesity")


@pytest.mark.parametrize("example", EXAMPLES)
def test_every_example_works(example):
    assert ask(example) is not None
