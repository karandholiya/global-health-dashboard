"""Single source of truth for every indicator shown in the dashboard.

Each indicator records where it comes from, its unit, what kind of measure it
is, and which direction (if any) counts as "better". The app and the analysis
functions read from here, so labels and ranking rules stay consistent.
"""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class Indicator:
    name: str  # label shown in the dashboard
    short: str  # lower-case name used inside sentences, e.g. "child mortality"
    slug: str  # Our World in Data chart id
    unit: str
    higher_is_better: bool | None  # None = no "better" direction (inputs, context)
    kind: str  # "outcome", "access" or "input"
    source: str
    caveat: str
    valid_range: tuple[float | None, float | None]  # plausible min and max values
    unit_short: str = ""  # compact unit for sentences, e.g. "%" or "years"

    @property
    def has_direction(self) -> bool:
        """True if one direction is defensibly 'better' (e.g. lower child mortality)."""
        return self.higher_is_better is not None

    @property
    def sort_descending(self) -> bool:
        """Order used for rankings: largest first, unless lower is better."""
        return self.higher_is_better is not False

    def top_label(self) -> str:
        """Neutral label for the first country in a ranking, e.g. 'Lowest child mortality'."""
        return f"{'Highest' if self.sort_descending else 'Lowest'} {self.short}"

    def bottom_label(self) -> str:
        return f"{'Lowest' if self.sort_descending else 'Highest'} {self.short}"

    def change_label(self) -> str:
        """How to describe the biggest movers over a period."""
        if self.higher_is_better is True:
            return f"Biggest improvements in {self.short} (largest increases)"
        if self.higher_is_better is False:
            return f"Biggest improvements in {self.short} (largest decreases)"
        return f"Largest increases in {self.short}"


INDICATORS: dict[str, Indicator] = {
    ind.name: ind
    for ind in [
        Indicator(
            name="Life expectancy",
            short="life expectancy",
            slug="life-expectancy",
            unit="years",
            higher_is_better=True,
            kind="outcome",
            source="UN World Population Prospects, via Our World in Data",
            caveat="Period life expectancy at birth: the average lifespan if today's death "
            "rates stayed the same for a whole life. It is not a forecast.",
            valid_range=(0, 120),
            unit_short="years",
        ),
        Indicator(
            name="Child mortality (under 5)",
            short="child mortality",
            slug="child-mortality",
            unit="% of children dying before age 5",
            higher_is_better=False,
            kind="outcome",
            source="UN Inter-agency Group for Child Mortality Estimation, via Our World in Data",
            caveat="For countries with weak death registration these are modelled estimates, "
            "so small differences between countries should not be over-read.",
            valid_range=(0, 100),
            unit_short="%",
        ),
        Indicator(
            name="Healthcare spending per person",
            short="healthcare spending",
            slug="annual-healthcare-expenditure-per-capita",
            unit="international $ (PPP)",
            higher_is_better=None,
            kind="input",
            source="WHO Global Health Expenditure Database, via Our World in Data",
            caveat="Spending is an input, not a measure of health or care quality. "
            "Higher spending is not automatically better, so it is never ranked as 'best'.",
            valid_range=(0, None),
            unit_short="int-$",
        ),
        Indicator(
            name="Safely managed drinking water",
            short="access to safely managed drinking water",
            slug="proportion-using-safely-managed-drinking-water",
            unit="% of population",
            higher_is_better=True,
            kind="access",
            source="WHO/UNICEF Joint Monitoring Programme, via Our World in Data",
            caveat="'Safely managed' is a strict standard (on premises, available when needed, "
            "free from contamination). Many countries have no estimate for it.",
            valid_range=(0, 100),
            unit_short="%",
        ),
    ]
}
