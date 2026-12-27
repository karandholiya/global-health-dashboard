from src.indicators import INDICATORS


def test_every_indicator_is_fully_documented():
    for ind in INDICATORS.values():
        assert ind.slug and ind.unit and ind.source and ind.caveat
        assert ind.kind in {"outcome", "access", "risk factor", "input", "context"}


def test_spending_has_no_better_direction():
    spending = INDICATORS["Healthcare spending per person"]
    assert spending.higher_is_better is None
    assert spending.kind == "input"
    assert "best" not in spending.top_label().lower()
    assert spending.top_label() == "Highest healthcare spending"


def test_directions_of_outcome_indicators():
    assert INDICATORS["Life expectancy"].higher_is_better is True
    assert INDICATORS["Child mortality (under 5)"].higher_is_better is False
    assert INDICATORS["Safely managed drinking water"].higher_is_better is True


def test_labels_follow_direction():
    mortality = INDICATORS["Child mortality (under 5)"]
    assert mortality.top_label() == "Lowest child mortality"
    assert mortality.bottom_label() == "Highest child mortality"
    assert "decreases" in mortality.change_label()


def test_directions_of_added_indicators():
    expected = {
        "Maternal mortality": False,
        "DTP3 vaccination coverage": True,
        "Physicians per 1,000 people": True,
        "Adult obesity": False,
        "Air pollution (PM2.5)": False,
        "GDP per capita": None,
    }
    assert {name: INDICATORS[name].higher_is_better for name in expected} == expected


def test_values_are_formatted_with_unit_and_decimals():
    assert INDICATORS["GDP per capita"].fmt(12345.6) == "$12,346"
    assert INDICATORS["Child mortality (under 5)"].fmt(2.84) == "2.8%"
    assert INDICATORS["Physicians per 1,000 people"].fmt(0.727) == "0.73 per 1,000 people"


def test_gap_between_percentages_is_in_percentage_points():
    assert INDICATORS["Adult obesity"].fmt_gap(5) == "5.0 percentage points"
    assert INDICATORS["Life expectancy"].fmt_gap(5) == "5.0 years"


def test_ranking_order_follows_the_better_direction():
    life, mortality, gdp = (INDICATORS[n] for n in ("Life expectancy", "Child mortality (under 5)", "GDP per capita"))
    assert (life.has_direction, life.sort_descending) == (True, True)
    assert (mortality.has_direction, mortality.sort_descending) == (True, False)  # lowest mortality comes first
    assert (gdp.has_direction, gdp.sort_descending) == (False, True)
