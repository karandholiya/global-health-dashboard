"""Checks on the real data files stored in the repo, so a bad snapshot cannot be deployed."""

import pandas as pd
import pytest

from src.data import clean
from src.indicators import INDICATORS
from src.snapshot import snapshot_dates, snapshot_path


@pytest.mark.parametrize("ind", INDICATORS.values(), ids=lambda ind: ind.slug)
def test_every_indicator_has_a_usable_snapshot(ind):
    df, _ = clean(pd.read_csv(snapshot_path(ind.slug)), ind.valid_range)
    assert df["country"].nunique() >= 100
    assert ind.slug in snapshot_dates()
