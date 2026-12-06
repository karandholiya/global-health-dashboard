# 🌍 Global Health Explorer

An interactive dashboard that shows how health differs across the world and how it has changed over time, built with **Python, pandas, Plotly and Streamlit**.

## What it does

- **Interactive 3D globe** (or flat map) of a chosen health indicator for any year
- **Time-lapse**: play 30 years of change on the globe, with one fixed colour scale so years can be compared
- **"What stands out"**: short findings generated from the data you select, each with its years and number of countries
- **Country profile**: latest value of every indicator, with its year, against the median of all countries
- **Compare countries**: side-by-side values for a chosen year and trends over time
- **Country rankings** for the selected year, in the right direction for each indicator (e.g. lowest child mortality first)
- **Biggest improvements** over the last 20 years, comparing only countries with data in both years
- **Relationships between indicators**: scatter plot, trend line and Pearson correlation with the number of countries used, e.g. healthcare spending vs life expectancy
- **CSV downloads** of exactly the data shown in each view

## Indicators

| Indicator | Unit | Type | Better when | Source |
|---|---|---|---|---|
| Life expectancy | years | outcome | higher | UN World Population Prospects |
| Child mortality (under 5) | % of children dying before 5 | outcome | lower | UN IGME |
| Healthcare spending per person | international $ (PPP) | input | not ranked as better or worse | WHO Global Health Expenditure Database |
| Safely managed drinking water | % of population | access | higher | WHO/UNICEF JMP |

All indicator definitions live in one place: `src/indicators.py`.

## Methodology

- **Cleaning:** only real countries are kept (regions like "World" are removed). Missing or non-numeric values are dropped, never replaced with zero. Implausible values (e.g. life expectancy above 120) and duplicate country-year rows are removed. The app shows how many rows were removed and why.
- **Rankings** follow each indicator's direction. Healthcare spending is an input, not a measure of health, so the app never calls the highest spender "best".
- **Change** = value in the end year minus value in the start year, only for countries with data in both years. A fall in child mortality counts as an improvement.
- **Correlation** is Pearson's r on the countries that have both values in the selected year (spending on a log scale). The app shows the number of countries and needs at least 10. Correlation is not causation.

Data is downloaded live from [Our World in Data](https://ourworldindata.org) and cached for 24 hours.

## Run it locally

```bash
git clone https://github.com/karandholiya/global-health-dashboard.git
cd global-health-dashboard
pip install -r requirements.txt
streamlit run app.py
```

Then open the link shown in the terminal (usually http://localhost:8501).

## Run the tests

```bash
pip install pytest
pytest -q
```

## Project structure

```
global-health-dashboard/
├── app.py            # Streamlit dashboard (UI and charts)
├── src/
│   ├── indicators.py # Indicator definitions: unit, source, direction, caveats
│   └── data.py       # Data loading, cleaning and analysis functions
├── tests/            # 50 unit tests (cleaning, rankings, changes, correlation); no internet needed
└── requirements.txt
```

## What I learned

- Cleaning real-world data (removing regions like "World", handling missing years)
- Separating analysis logic from the user interface so it can be tested
- Choosing the right chart for each question (map, line, ranking, scatter)
- Why correlation is not causation: richer countries spend more on health *and* have better living conditions overall

## Ideas for next steps

- Add more indicators (vaccination rates, maternal mortality)
- Add a simple forecast of life expectancy to 2030

---

Built by **Karan Dholiya**, AI & Data student at aivancity, Paris · [LinkedIn](https://www.linkedin.com/in/karan-dholiya-8b81b1418/)
