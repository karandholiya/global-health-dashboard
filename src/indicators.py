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
    kind: str  # "outcome", "access", "risk factor", "input" or "context"
    source: str
    caveat: str
    valid_range: tuple[float | None, float | None]  # plausible min and max values
    unit_short: str = ""  # compact unit for sentences, e.g. "%" or "years"
    decimals: int = 1  # digits shown after the point
    log_scale: bool = False  # True if values span orders of magnitude, so ratios matter more than gaps

    @property
    def has_direction(self) -> bool:
        """True if one direction is defensibly 'better' (e.g. lower child mortality)."""
        return self.higher_is_better is not None

    @property
    def sort_descending(self) -> bool:
        """Order used for rankings: largest first, unless lower is better."""
        return self.higher_is_better is not False

    def fmt(self, value: float) -> str:
        """Value with the right number of decimals and its compact unit, e.g. '$4,120' or '2.8%'."""
        number = f"{value:,.{self.decimals}f}"
        if self.unit_short == "%":
            return f"{number}%"
        if self.unit_short == "int-$":
            return f"${number}"
        return f"{number} {self.unit_short or self.unit}"

    def fmt_gap(self, value: float) -> str:
        """A difference between two values. Percentages differ by percentage points, not percent."""
        return f"{value:,.{self.decimals}f} percentage points" if self.unit_short == "%" else self.fmt(value)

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
            log_scale=True,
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
            decimals=0,
            log_scale=True,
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
        Indicator(
            name="Maternal mortality",
            short="maternal mortality",
            slug="maternal-mortality-ratio-who-gho",
            unit="deaths per 100,000 live births",
            higher_is_better=False,
            kind="outcome",
            source="WHO Global Health Observatory, via Our World in Data",
            caveat="Mostly modelled estimates with wide uncertainty where deaths are not registered. "
            "In very small countries a single death changes the figure a lot.",
            valid_range=(0, 10_000),
            unit_short="per 100,000 births",
            decimals=0,
            log_scale=True,
        ),
        Indicator(
            name="DTP3 vaccination coverage",
            short="DTP3 vaccination coverage",
            slug="share-of-children-immunized-dtp3",
            unit="% of one-year-olds",
            higher_is_better=True,
            kind="access",
            source="WHO/UNICEF estimates of immunization coverage, via Our World in Data",
            caveat="Share of one-year-olds who received three doses against diphtheria, tetanus and "
            "pertussis. It is often used as a sign of how well routine health services reach children.",
            valid_range=(0, 100),
            unit_short="%",
            decimals=0,
        ),
        Indicator(
            name="Physicians per 1,000 people",
            short="number of physicians",
            slug="physicians-per-1000-people",
            unit="physicians per 1,000 people",
            higher_is_better=True,
            kind="access",
            source="WHO, OECD and national data via World Bank and Our World in Data",
            caveat="Not every country reports every year, and countries count physicians differently. It says "
            "nothing about how evenly they are spread, or about nurses and other health workers.",
            valid_range=(0, 30),
            unit_short="per 1,000 people",
            decimals=2,
        ),
        Indicator(
            name="Adult obesity",
            short="adult obesity",
            slug="share-of-adults-defined-as-obese",
            unit="% of adults",
            higher_is_better=False,
            kind="risk factor",
            source="WHO Global Health Observatory, via Our World in Data",
            caveat="Share of adults with a body mass index of 30 or more (crude estimate, not adjusted for age). "
            "A low value can also reflect undernutrition, so it is not always a sign of good health.",
            valid_range=(0, 100),
            unit_short="%",
        ),
        Indicator(
            name="Air pollution (PM2.5)",
            short="air pollution",
            slug="pm25-air-pollution",
            unit="µg/m³ of PM2.5",
            higher_is_better=False,
            kind="risk factor",
            source="SatPM, Washington University in St. Louis, via Our World in Data",
            caveat="Average outdoor fine-particle pollution people are exposed to, estimated from satellites and "
            "ground monitors. It measures exposure, not deaths. The WHO guideline is 5 µg/m³ or less.",
            valid_range=(0, 500),
            unit_short="µg/m³",
        ),
        Indicator(
            name="GDP per capita",
            short="GDP per capita",
            slug="gdp-per-capita-worldbank",
            unit="international $ (PPP, 2021 prices)",
            higher_is_better=None,
            kind="context",
            source="World Bank and other sources, via Our World in Data",
            caveat="Economic context, not a health measure, so it is never ranked as better or worse. "
            "It is an average and says nothing about how income is shared.",
            valid_range=(0, None),
            unit_short="int-$",
            decimals=0,
            log_scale=True,
        ),
    ]
}
