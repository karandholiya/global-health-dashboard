"""Small, hand-made tables used by the tests. No test downloads anything."""

import pandas as pd
import pytest


def make(rows):
    """Build a tidy table from (country, year, value) tuples."""
    df = pd.DataFrame(rows, columns=["country", "year", "value"])
    df["code"] = df["country"].str[:3].str.upper()
    return df[["country", "code", "year", "value"]]


@pytest.fixture
def raw_life():
    """Raw OWID-style table with regions, a missing value, a duplicate and a bad value."""
    return pd.DataFrame(
        {
            "Entity": [
                "France",
                "France",
                "India",
                "India",
                "World",
                "Europe (OWID)",
                "Chad",
                "Chad",
                "Chad",
                "Peru",
                "Mali",
            ],
            "Code": ["FRA", "FRA", "IND", "IND", "OWID_WRL", None, "TCD", "TCD", "TCD", "PER", "MLI"],
            "Year": [2000, 2020, 2000, 2020, 2020, 2020, 2000, 2020, 2020, 2020, 2020],
            "Life expectancy": [79.0, 82.0, 62.0, 70.0, 72.0, 78.0, 47.0, 52.0, 52.0, None, 300.0],
        }
    )
