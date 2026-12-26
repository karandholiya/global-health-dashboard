"""Group countries with a similar health profile (k-means).

Every indicator is first put on the same scale (standard deviations from the
average country), so that one measured in thousands of dollars does not
outweigh one measured in percent. Indicators that span orders of magnitude are
compared on a log scale.
"""

from __future__ import annotations

import numpy as np
import pandas as pd

from src.indicators import INDICATORS

# GDP per capita is left out because it is not a health measure, and drinking
# water because over 50 countries have no estimate for it.
PROFILE_INDICATORS = tuple(n for n in INDICATORS if n not in ("GDP per capita", "Safely managed drinking water"))
OLDEST_YEAR = 2015  # values older than this do not describe a country today
N_GROUPS = 3  # the largest number of groups that stays stable, see `group_number_scores`
SEED = 0


def latest_values(tables: dict[str, pd.DataFrame], oldest_year: int = OLDEST_YEAR) -> pd.DataFrame:
    """Each country's most recent value per indicator (index: country, first column: code).

    Countries missing any indicator are left out, never filled in with a guess.
    """
    columns = {}
    codes: dict[str, str] = {}
    for name, df in tables.items():
        recent = df[df["year"] >= oldest_year].sort_values("year").drop_duplicates("country", keep="last")
        columns[name] = recent.set_index("country")["value"]
        codes |= dict(zip(recent["country"], recent["code"], strict=True))
    values = pd.DataFrame(columns).dropna().sort_index()
    values.insert(0, "code", [codes[c] for c in values.index])
    return values


def standardise(values: pd.DataFrame) -> pd.DataFrame:
    """Standard deviations above or below the average country, for each indicator."""
    numbers = values.drop(columns="code", errors="ignore").astype(float)
    for name in numbers.columns:
        if INDICATORS[name].log_scale:
            positive = numbers[name][numbers[name] > 0]
            numbers[name] = np.log(numbers[name].clip(lower=positive.min()))
    return (numbers - numbers.mean()) / numbers.std(ddof=0)


def assign_groups(scores: pd.DataFrame, k: int = N_GROUPS) -> pd.Series:
    """k-means group of each country, numbered from 1 = highest life expectancy."""
    from sklearn.cluster import KMeans  # only needed when building the groups

    labels = pd.Series(KMeans(k, n_init=20, random_state=SEED).fit_predict(scores), index=scores.index)
    order = scores["Life expectancy"].groupby(labels).mean().sort_values(ascending=False).index
    return labels.map({label: rank for rank, label in enumerate(order, start=1)}).rename("group")


def group_number_scores(scores: pd.DataFrame, choices: range = range(2, 8), repeats: int = 20) -> pd.DataFrame:
    """How good different numbers of groups are.

    - silhouette: how clearly separated the groups are (-1 to 1, higher is better).
    - stability: do countries stay together when a random 20% of them is left out?
      (adjusted Rand index: 1 = always the same groups, 0 = no better than chance)
    """
    from sklearn.cluster import KMeans
    from sklearn.metrics import adjusted_rand_score, silhouette_score

    rows = []
    for k in choices:
        full = KMeans(k, n_init=20, random_state=SEED).fit_predict(scores)
        rng = np.random.default_rng(SEED)
        agreement = []
        for _ in range(repeats):
            keep = rng.choice(len(scores), int(0.8 * len(scores)), replace=False)
            again = KMeans(k, n_init=5, random_state=SEED).fit_predict(scores.iloc[keep])
            agreement.append(adjusted_rand_score(full[keep], again))
        rows.append({"groups": k, "silhouette": silhouette_score(scores, full), "stability": np.mean(agreement)})
    return pd.DataFrame(rows).round(3)


def group_name(group: int, k: int = N_GROUPS) -> str:
    """Neutral name based only on how the groups are ordered."""
    position = {1: "longest lives", k: "shortest lives"}.get(group, "in between")
    return f"Group {group}: {position}"


def group_medians(values: pd.DataFrame, groups: pd.Series) -> pd.DataFrame:
    """Typical (median) value of each indicator in each group, plus all grouped countries."""
    numbers = values.drop(columns="code")
    medians = numbers.groupby(groups).median().T
    medians["all"] = numbers.median()
    return medians


def describe_group(group: int, values: pd.DataFrame, groups: pd.Series, threshold: float = 0.5) -> str:
    """Plain-language profile: what clearly sets this group apart from the average country.

    An indicator is mentioned if the group's average is at least `threshold`
    standard deviations away from the average country, strongest first.
    """
    average = standardise(values)[groups == group].mean()
    medians = group_medians(values, groups)
    phrases = {"higher": [], "lower": []}
    for name in average.abs().sort_values(ascending=False).index:
        if abs(average[name]) >= threshold:
            ind = INDICATORS[name]
            text = f"{ind.short} ({ind.fmt(medians.loc[name, group])} vs {ind.fmt(medians.loc[name, 'all'])})"
            phrases["higher" if average[name] > 0 else "lower"].append(text)
    parts = [f"**{word.capitalize()}** {', '.join(items)}." for word, items in phrases.items() if items]
    return " ".join(parts) or "Close to the average country on every indicator."


def similar_countries(values: pd.DataFrame, country: str, n: int = 5) -> list[str]:
    """Countries with the closest profile (smallest straight-line distance on the common scale)."""
    scores = standardise(values)
    distance = np.sqrt(((scores - scores.loc[country]) ** 2).sum(axis="columns"))
    return list(distance.drop(country).sort_values(kind="mergesort").head(n).index)
