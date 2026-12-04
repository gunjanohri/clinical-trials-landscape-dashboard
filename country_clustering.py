"""K-means on country development profiles: what role does each country play?

Groups countries with at least MIN_TRIALS industry-sponsored trials in the cleaned
ClinicalTrials.gov set (output/dashboard_trials.csv) on four standardized features:

  growth          log2 change in trial starts, 2020-2025 vs 2014-2019
  share_early     share of trials in Phase 1, early Phase 1 or Phase 1/2
  share_late      share of trials in Phase 3 or Phase 2/3
  share_domestic  share of trials run by "home" sponsors: sponsors that run at least
                  half of all their trials in that country

Together these describe where a country sits in the development chain (first-in-human
work or late-stage enrollment), whether its activity is growing and whether it is
driven by local companies or by global sponsors placing trials there.

Country is the first listed trial location (as in the rest of the dashboard), so a
multinational trial counts once and trials with no location are left out.

Run:  python3 country_clustering.py
Writes to output/:
  country_clusters.csv          one row per country with features and segment
  country_cluster_profiles.csv  segment averages, members and silhouette
  country_k_selection.csv       inertia and silhouette for k = 3..6
"""

from __future__ import annotations

from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.cluster import KMeans
from sklearn.metrics import silhouette_samples, silhouette_score
from sklearn.preprocessing import StandardScaler

BASE = Path(__file__).resolve().parent
DATA = BASE / "output" / "dashboard_trials.csv"
OUT = BASE / "output"

MIN_TRIALS = 150
RANDOM_STATE = 42
K_RANGE = range(3, 7)
EARLY_WINDOW = (2014, 2019)
RECENT_WINDOW = (2020, 2025)  # 2026 is a partial year
HOME_SHARE = 0.5
FEATURES = ["growth", "share_early", "share_late", "share_domestic"]
EARLY_PHASES = {"PHASE1", "EARLY_PHASE1", "PHASE1|PHASE2"}
LATE_PHASES = {"PHASE3", "PHASE2|PHASE3"}


def name_segment(profile: pd.Series) -> str:
    if profile["share_late"] >= 0.45:
        return "Late-stage trial sites"
    if profile["share_early"] >= 0.45:
        return "Early-phase hubs"
    if profile["growth"] >= 0.25:
        return "Growing home-grown markets"
    if profile["growth"] <= -0.3:
        return "Mature hubs losing share"
    return "Steady mixed markets"


def main() -> None:
    trials = pd.read_csv(DATA, usecols=["Sponsor", "Phases", "Country", "Start Year"]).dropna(subset=["Country"])

    by_sponsor = trials.groupby("Sponsor")["Country"]
    home_country = by_sponsor.agg(lambda s: s.value_counts().index[0])
    home_share = by_sponsor.agg(lambda s: s.value_counts(normalize=True).iloc[0])
    trials["domestic"] = (trials["Sponsor"].map(home_country) == trials["Country"]) & (
        trials["Sponsor"].map(home_share) >= HOME_SHARE
    )
    trials["early"] = trials["Phases"].isin(EARLY_PHASES)
    trials["late"] = trials["Phases"].isin(LATE_PHASES)

    grouped = trials.groupby("Country")
    countries = pd.DataFrame(
        {
            "n_trials": grouped.size(),
            "share_early": grouped["early"].mean(),
            "share_late": grouped["late"].mean(),
            "share_domestic": grouped["domestic"].mean(),
        }
    )
    countries = countries[countries["n_trials"] >= MIN_TRIALS]
    early = trials[trials["Start Year"].between(*EARLY_WINDOW)]["Country"].value_counts()
    recent = trials[trials["Start Year"].between(*RECENT_WINDOW)]["Country"].value_counts()
    countries["starts_2014_2019"] = early.reindex(countries.index).fillna(0).astype(int)
    countries["starts_2020_2025"] = recent.reindex(countries.index).fillna(0).astype(int)
    # +5 smooths small counts so a country with few early starts does not explode.
    countries["growth"] = np.log2((countries["starts_2020_2025"] + 5) / (countries["starts_2014_2019"] + 5))

    X = StandardScaler().fit_transform(countries[FEATURES])
    rows = []
    for k in K_RANGE:
        model = KMeans(n_clusters=k, n_init=50, random_state=RANDOM_STATE).fit(X)
        rows.append({"k": k, "inertia": model.inertia_, "silhouette": silhouette_score(X, model.labels_)})
    selection = pd.DataFrame(rows)
    selection.to_csv(OUT / "country_k_selection.csv", index=False)
    k = int(selection.loc[selection["silhouette"].idxmax(), "k"])

    model = KMeans(n_clusters=k, n_init=50, random_state=RANDOM_STATE).fit(X)
    labels = model.labels_
    countries["silhouette"] = silhouette_samples(X, labels)

    names = {}
    for cluster in range(k):
        base = name_segment(countries.loc[labels == cluster, FEATURES].mean())
        name, n = base, 2
        while name in names.values():
            name, n = f"{base} ({n})", n + 1
        names[cluster] = name
    countries["segment"] = [names[c] for c in labels]
    countries["growth_pct"] = (2 ** countries["growth"] - 1) * 100
    countries.index.name = "country"
    countries.sort_values(["segment", "n_trials"], ascending=[True, False]).to_csv(OUT / "country_clusters.csv")

    profiles = []
    for name, members in countries.groupby("segment"):
        members = members.sort_values("n_trials", ascending=False)
        profiles.append(
            {
                "segment": name,
                "countries": len(members),
                "trials": int(members["n_trials"].sum()),
                "growth_pct": (2 ** members["growth"].mean() - 1) * 100,
                "share_early": members["share_early"].mean(),
                "share_late": members["share_late"].mean(),
                "share_domestic": members["share_domestic"].mean(),
                "members": "; ".join(members.index),
                "silhouette": members["silhouette"].mean(),
            }
        )
    profiles = pd.DataFrame(profiles).sort_values("trials", ascending=False)
    profiles.to_csv(OUT / "country_cluster_profiles.csv", index=False)

    print(f"{len(countries)} countries, k = {k}, silhouette {silhouette_score(X, labels):.3f}")
    print(profiles.round(2).to_string(index=False))


if __name__ == "__main__":
    main()
