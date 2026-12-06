from src.indicators import INDICATORS


def test_every_indicator_is_fully_documented():
    for ind in INDICATORS.values():
        assert ind.slug and ind.unit and ind.source and ind.caveat
        assert ind.kind in {"outcome", "access", "input"}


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
