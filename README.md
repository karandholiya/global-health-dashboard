# 🌍 Global Health Explorer

An interactive dashboard that shows how health differs across the world and how it has changed over time, built with **Python, pandas, Plotly and Streamlit**.

## What it does

- **World map** of a chosen health indicator for any year
- **Trends over time** for the countries you pick (e.g. India vs France)
- **Top 10 / bottom 10** countries for the selected year
- **Biggest improvers** over the last 20 years
- **"Does money buy health?"**: scatter plot and correlation between two indicators, such as healthcare spending and life expectancy

## Indicators

| Indicator | Source |
|---|---|
| Life expectancy | UN World Population Prospects (via Our World in Data) |
| Child mortality (under 5) | UN IGME (via Our World in Data) |
| Healthcare spending per person | WHO Global Health Expenditure Database (via Our World in Data) |
| Access to safely managed drinking water | WHO/UNICEF JMP (via Our World in Data) |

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
python -m pytest
```

## Project structure

```
global-health-dashboard/
├── app.py            # Streamlit dashboard (UI and charts)
├── src/
│   └── data.py       # Data loading, cleaning and analysis functions
├── tests/
│   └── test_data.py  # Unit tests for the analysis functions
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
- Let users download the filtered data as CSV

---

Built by **Karan Dholiya**, AI & Data student at aivancity, Paris · [LinkedIn](https://www.linkedin.com/in/karan-dholiya-8b81b1418/)
