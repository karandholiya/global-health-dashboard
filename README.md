# 🌍 Global Health Explorer

### 👉 [Open the live dashboard](https://global-health-explorer.streamlit.app)

[![Tests](https://github.com/karandholiya/global-health-dashboard/actions/workflows/tests.yml/badge.svg)](https://github.com/karandholiya/global-health-dashboard/actions/workflows/tests.yml)

An interactive dashboard that shows how health differs across the world, how it has changed, and where it is heading. It covers **10 indicators** for up to **241 countries and territories**, forecasts life expectancy and child mortality **to 2030**, and groups countries by health profile.

Built with **Python, pandas, scikit-learn, Plotly and Streamlit**. Free to run, no API keys.

[![Tour of the dashboard](docs/demo.gif)](https://global-health-explorer.streamlit.app)

*The free host puts the app to sleep when nobody visits for a while. If that happens, click the wake-up button and wait a moment.*

## What it does

- **3D globe or flat map** of any indicator and year, with a **time-lapse** of 30 years on one fixed colour scale
- **Forecast to 2030** with an uncertainty range, and the method's real past error shown next to it
- **Country groups**: countries with a similar health profile, described in plain language, plus the closest matches for any country
- **Ask the data**: type a question like "Compare India and France on life expectancy" and the matching chart opens (simple rules, no AI service)
- **Rankings, biggest improvements, country profiles, comparisons and correlations**, each with its year and number of countries
- **CSV download** of the data behind each view

| Forecast with uncertainty | Countries grouped by health profile |
|---|---|
| ![Forecast](docs/forecast.png) | ![Groups](docs/groups.png) |

## How good is the forecast?

Test: each method only gets data up to 2009, forecasts 2010–2019, and is compared with what really happened.

| Average error, 2010–2019 | Life expectancy (236 countries) | Child mortality (185 countries) |
|---|---|---|
| Nothing changes (baseline) | 1.74 years | 0.86 percentage points |
| 30-year trend | 1.43 years | 0.55 percentage points |
| **Gradient boosting** | **0.71 years** | **0.24 percentage points** |

**Uncertainty ranges.** The textbook 80% range of the trend contained the real value only 58% (life expectancy) and 52% (child mortality) of the time, because one bad year is usually followed by another. The app therefore sizes its ranges from the methods' real past errors. In the test, these contained the real value 83–90% of the time for the trend and gradient boosting.

*Figures from the data of December 2026. The app always shows the current ones.*

## Indicators

| Indicator | Unit | Better when | Source (via Our World in Data) |
|---|---|---|---|
| Life expectancy | years | higher | UN World Population Prospects |
| Child mortality (under 5) | % of children | lower | UN IGME |
| Maternal mortality | deaths per 100,000 live births | lower | WHO |
| DTP3 vaccination coverage | % of one-year-olds | higher | WHO/UNICEF |
| Physicians | per 1,000 people | higher | WHO, OECD, World Bank |
| Safely managed drinking water | % of population | higher | WHO/UNICEF JMP |
| Adult obesity | % of adults | lower | WHO |
| Air pollution (PM2.5) | µg/m³ | lower | SatPM, Washington University in St. Louis |
| Healthcare spending per person | international $ | not ranked (an input, not a result) | WHO |
| GDP per capita | international $ | not ranked (context) | World Bank |

All definitions, directions and caveats live in one file: `src/indicators.py`.

## How it works

```mermaid
flowchart LR
    OWID[Our World in Data] -->|every Monday| JOB[GitHub Actions job]
    JOB -->|check files| SNAP[(data/snapshot)]
    SNAP --> BUILD[scripts/build_models.py]
    BUILD -->|forecasts, backtest, groups| RES[(data/results)]
    SNAP --> APP[Streamlit app]
    RES --> APP
    OWID -.->|only if a stored file is missing or damaged| APP
```

- **Fast and independent:** the app reads files stored in this repository, so it starts quickly and keeps working if the data source is down.
- **Safe updates:** a weekly job downloads new data, rejects broken files, recomputes the results and runs all tests. If anything fails, the live app keeps its current data.
- **Models are trained ahead of time:** the app only reads the results and does not need scikit-learn.

## Methodology

- **Cleaning:** only countries and territories are kept (no regions like "World"). Missing values are dropped, never filled in or replaced with zero. Implausible values and duplicates are removed. The app reports how many rows were removed and why.
- **Trend forecast:** a least-squares line through the last 30 years, continued from the latest value. Child mortality uses its logarithm, which means a constant yearly percentage change.
- **Gradient boosting forecast:** one model for all countries. It predicts the change some years ahead from the current level and the change over the last 1, 5 and 10 years.
- **No peeking:** in the test, models and ranges only use data up to 2009. The trend length and the way ranges are sized were chosen on 2000–2009, not on the test years.
- **Groups:** k-means on 8 standardised health indicators, for 186 countries with complete data. Three groups is the largest number that stays stable when a random 20% of countries is left out (stability 0.95, against 0.75 for four groups).
- **Correlation:** Pearson's r for at least 10 countries. Spending, GDP and mortality are compared on a log scale when they are on the horizontal axis.

## Limitations

- Forecasts only continue past patterns. They cannot foresee wars, pandemics or new policies, and the test years contain no global shock like COVID-19.
- The forecast test is a little too kind: the UN has revised older figures since, so the methods saw smoother data than anyone had in 2009.
- Many values are themselves estimates, especially maternal and child mortality where deaths are not registered.
- The borders between country groups are gradual. Countries near a border could be in either group.
- Correlation is not causation, and medians count every country once, whatever its population.

## Run it locally

Needs Python 3.12 or newer. On Windows you can also double-click `run_dashboard.bat`.

```bash
git clone https://github.com/karandholiya/global-health-dashboard.git
cd global-health-dashboard
pip install -r requirements.txt
streamlit run app.py
```

## Tests and data updates

```bash
pip install -r requirements-dev.txt
python -m pytest -q                  # 164 tests, no internet needed
ruff check .                         # code style
python -m scripts.refresh_snapshot   # download the newest data
python -m scripts.build_models       # recompute forecasts and groups
```

The tests cover the cleaning, rankings, forecasts, groups, question box, stored data files, and every tab of the real app. They run on every push.

## Project structure

```
global-health-dashboard/
├── app.py              # Page layout, sidebar and question box
├── views/              # One file per tab
├── src/
│   ├── indicators.py   # Indicator definitions: unit, source, direction, caveats
│   ├── data.py         # Cleaning, rankings, changes, correlation
│   ├── snapshot.py     # Stored data first, live download as backup
│   ├── forecast.py     # Forecasts, uncertainty ranges, backtest
│   ├── clusters.py     # Country groups and similar countries
│   ├── ask.py          # Question box rules
│   └── results.py      # Reads and writes the precomputed results
├── scripts/            # Refresh the data, rebuild the results
├── data/               # Stored data and results
├── tests/              # 164 tests
└── .github/workflows/  # Tests on every push, weekly data refresh
```

## What I learned

- Cleaning real-world data (removing regions like "World", handling missing years)
- Separating analysis logic from the user interface so it can be tested
- Choosing the right chart for each question (map, line, ranking, scatter)
- Why correlation is not causation: richer countries spend more on health *and* have better living conditions overall

---

Data: [Our World in Data](https://ourworldindata.org) and the original providers listed above, whose own terms apply.

Built by **Karan Dholiya**, AI & Data student at aivancity, Paris · [LinkedIn](https://www.linkedin.com/in/karan-dholiya-8b81b1418/)
