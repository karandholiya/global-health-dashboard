"""Small, hand-made tables used by the tests. No test downloads anything."""

import os

import pandas as pd
import pytest

# The models in the tests are tiny. Using every processor core for them is much slower than using two.
os.environ.setdefault("OMP_NUM_THREADS", "2")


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
