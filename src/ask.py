"""Turn a question typed in plain English into one of the dashboard's existing views.

This is a set of rules, not a language model: it looks for country names,
indicator words, years and a few intent words ("highest", "compare", "2030").
It is free, instant and predictable, and it says so when it does not understand.
"""

from __future__ import annotations

import re
import unicodedata
from dataclasses import dataclass

from src.forecast import FORECAST_INDICATORS
from src.indicators import INDICATORS

EXAMPLES = (
    "Which country has the lowest child mortality?",
    "Compare India and France on life expectancy",
    "What will life expectancy be in Japan in 2030?",
    "Does health spending relate to life expectancy?",
    "Which countries are similar to Brazil?",
)

# Patterns are tried from top to bottom, so specific ones come before general ones.
INDICATOR_PATTERNS: tuple[tuple[str, str], ...] = (
    (r"maternal|mothers?|childbirth", "Maternal mortality"),
    (
        r"(child|infant|under[ -]?(5|five))( mortality| deaths?)?|children (die|dying)|babies",
        "Child mortality (under 5)",
    ),
    (r"life ?expectanc(y|ies)|life ?spans?|longevity|live (the )?long(er|est)?|long do people live", "Life expectancy"),
    (r"(drinking |safe |clean )?water", "Safely managed drinking water"),
    (r"dtp3?|vaccin\w+|immuni[sz]\w+", "DTP3 vaccination coverage"),
    (r"physicians?|doctors?", "Physicians per 1,000 people"),
    (r"obes\w+", "Adult obesity"),
    (r"(air )?pollution|pm ?2\.?5|air quality|smog", "Air pollution (PM2.5)"),
    (r"gdp( per (capita|person))?|incomes?|rich(er|est)?|poor(er|est)?|wealth\w*", "GDP per capita"),
    (r"(health ?(care)? )?(spend(ing|s)?|expenditures?|costs?)", "Healthcare spending per person"),
)
ALIASES = {
    "usa": "United States",
    "u.s.": "United States",
    "america": "United States",
    "uk": "United Kingdom",
    "britain": "United Kingdom",
    "great britain": "United Kingdom",
    "uae": "United Arab Emirates",
    "drc": "Democratic Republic of Congo",
    "dr congo": "Democratic Republic of Congo",
    "ivory coast": "Cote d'Ivoire",
    "czech republic": "Czechia",
    "turkiye": "Turkey",
    "holland": "Netherlands",
    "the netherlands": "Netherlands",
    "burma": "Myanmar",
    "swaziland": "Eswatini",
    "cabo verde": "Cape Verde",
    "timor-leste": "East Timor",
    "macedonia": "North Macedonia",
}
FORECAST = r"forecast\w*|predict\w*|project(ed|ions?)|future|will|expected|by 20[2-9]\d"
SIMILAR = r"similar|groups?|clusters?|alike|resembl\w+"
CHANGE = r"improv\w+|progress\w*|chang\w+|fell|fall(en)?|drop\w*|r[io]sen?|increas\w+|decreas\w+|declin\w+|reduc\w+"
RANK = r"highest|lowest|best|worst|most|least|top|bottom|rank\w*|which countr(y|ies)|richest|poorest|long(er|est)"


@dataclass(frozen=True)
class Answer:
    """Which view to open, and with which settings. None means "leave as it is"."""

    view: str  # a key of views.common.TABS
    message: str  # says how the question was understood
    indicator: str | None = None
    other_indicator: str | None = None
    year: int | None = None
    countries: tuple[str, ...] = ()


def _plain(text: str) -> str:
    """Lower case, without accents or curly quotes."""
    text = unicodedata.normalize("NFKD", text.replace("’", "'"))
    return "".join(c for c in text if not unicodedata.combining(c)).lower()


def _has(pattern: str, text: str) -> bool:
    return re.search(rf"\b({pattern})\b", text) is not None


def find_countries(question: str, countries: list[str]) -> tuple[tuple[str, ...], str]:
    """Countries named in the question, in order, and the question without them.

    Longer names are matched first, so "Papua New Guinea" is not read as "Guinea".
    """
    text = _plain(re.sub(r"\bUS\b", "USA", question))  # only in capitals: "us" is also a normal word
    names = {_plain(c): c for c in countries} | {a: c for a, c in ALIASES.items() if c in countries}
    found = []
    for name in sorted(names, key=len, reverse=True):
        pattern = rf"(?<!\w){re.escape(name)}(?!\w)"
        match = re.search(pattern, text)
        if match:
            found.append((match.start(), names[name]))
            text = re.sub(pattern, lambda m: " " * len(m.group()), text)  # keep positions, avoid matching twice
    return tuple(dict.fromkeys(country for _, country in sorted(found))), text


def find_indicators(text: str) -> tuple[str, ...]:
    """Indicators mentioned, in the order they appear."""
    found = []
    for pattern, name in INDICATOR_PATTERNS:
        match = re.search(rf"\b({pattern})\b", text)
        if match:
            found.append((match.start(), name))
            text = text[: match.start()] + " " * len(match.group()) + text[match.end() :]
    return tuple(name for _, name in sorted(found))


def _join(names: tuple[str, ...]) -> str:
    return names[0] if len(names) == 1 else f"{', '.join(names[:-1])} and {names[-1]}"


def answer(question: str, countries: list[str], last_data_year: int) -> Answer | None:
    """The view that best fits the question, or None if nothing in it is recognised."""
    named, text = find_countries(question, countries)
    indicators = find_indicators(text)
    years = [int(y) for y in re.findall(r"\b(?:19|20)\d{2}\b", text)]
    year = years[-1] if years else None
    main = indicators[0] if indicators else None
    label = INDICATORS[main].short if main else ""
    where = f" for {_join(named)}" if named else ""

    beyond_data = year is not None and year > last_data_year and (main is None or main in FORECAST_INDICATORS)
    if _has(FORECAST, text) or beyond_data:
        if main and main not in FORECAST_INDICATORS:
            options = _join(tuple(INDICATORS[n].short for n in FORECAST_INDICATORS))
            return Answer("forecast", f"There is no forecast for {label}, only for {options}.", countries=named[:1])
        return Answer("forecast", f"Forecast of {label or 'life expectancy'}{where}.", main, countries=named[:1])
    if _has(SIMILAR, text):
        message = f"Countries with a health profile similar to {named[0]}." if named else "Countries grouped by health."
        return Answer("groups", message, countries=named[:1])
    if len(indicators) >= 2:
        first, second = indicators[:2]
        message = f"How {INDICATORS[first].short} and {INDICATORS[second].short} relate across countries."
        return Answer("relationships", message, second, first, year)
    if len(named) >= 2 or (named and main):
        message = f"{label.capitalize() if main else 'Comparison'}{where}."
        return Answer("compare", message, main, year=year, countries=named)
    if named:
        return Answer("profile", f"Health profile of {named[0]}.", countries=named[:1])
    if main is None:
        return None
    if _has(CHANGE, text):
        return Answer("rankings", f"Biggest changes in {label} (scroll to the second chart).", main, year=year)
    if _has(RANK, text):
        return Answer("rankings", f"Country ranking for {label}.", main, year=year)
    return Answer("overview", f"World map of {label}.", main, year=year)
