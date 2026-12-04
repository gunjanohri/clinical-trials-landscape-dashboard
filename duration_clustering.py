"""K-means on trial length by disease area: which diseases need long trials?

Disease areas are built exactly as in disease_area_clustering.py (merged spellings,
non-disease labels dropped, COVID-19 and catch-all labels excluded). For each area with
at least MIN_TRIALS trials, two features are computed:

  phase2_median_yrs  median duration of its Phase 2 trials
  phase3_median_yrs  median duration of its Phase 3 trials

Comparing within phase keeps phase mix from driving the result (an area with many
short Phase 1 studies would otherwise look fast). Both features are in years, so the
chart axes are the clustering features themselves; they are standardized before K-means.

The chart plots Phase 3 length against growth in trial starts (2020-2025 vs 2014-2019),
with bubble size showing crowding (distinct sponsors starting trials 2020-2025), and a
second chart plots Phase 3 length against the share of trials ended early (terminated,
withdrawn or suspended). These are context only and are not clustering features.

Run:  python3 duration_clustering.py
Writes to output/:
  duration_clusters.csv          one row per disease area with durations and segment
  duration_cluster_profiles.csv  segment medians, examples and silhouette
  duration_k_selection.csv       inertia and silhouette for k = 2..6
"""

from __future__ import annotations

from pathlib import Path

import pandas as pd
from sklearn.cluster import KMeans
from sklearn.metrics import silhouette_samples, silhouette_score
from sklearn.preprocessing import StandardScaler

from disease_area_clustering import GENERIC_AREAS, OUTLIERS, to_area

BASE = Path(__file__).resolve().parent
DATA = BASE / "output" / "dashboard_trials.csv"
OUT = BASE / "output"

MIN_TRIALS = 100
MIN_PHASE_TRIALS = 15  # an area needs this many Phase 2 and Phase 3 trials for stable medians
MAX_DURATION_YRS = 20  # drops date errors
RANDOM_STATE = 42
K_RANGE = range(2, 7)
# k = 2 only splits cancer from everything else; k = 3 adds the middle group of
# chronic progressive diseases with long outcome-driven trials. See duration_k_selection.csv.
MIN_K = 3
ENDED_EARLY = {"TERMINATED", "WITHDRAWN", "SUSPENDED"}
EARLY_WINDOW = (2014, 2019)
RECENT_WINDOW = (2020, 2025)  # 2026 is a partial year
FEATURES = ["phase2_median_yrs", "phase3_median_yrs"]


def main() -> None:
    columns = ["Normalized_Conditions", "Phases", "Duration (years)", "Start Year", "Sponsor", "Study Status"]
    trials = pd.read_csv(DATA, usecols=columns)

    rows = []
    for conditions, phase, duration, year, sponsor, status in trials[columns].itertuples(index=False):
        for area in {to_area(c) for c in str(conditions).split("|")}:
            if area and area not in OUTLIERS and area not in GENERIC_AREAS:
                rows.append((area, phase, duration, year, sponsor, status in ENDED_EARLY))
    every = pd.DataFrame(rows, columns=["area", "phase", "duration", "year", "sponsor", "ended_early"])
    ended_early = every.groupby("area")["ended_early"].mean()
    # Growth in trial starts uses every trial (same definition as the disease-area map);
    # duration statistics use trials with a plausible duration.
    early = every[every["year"].between(*EARLY_WINDOW)]["area"].value_counts()
    recent = every[every["year"].between(*RECENT_WINDOW)]["area"].value_counts()
    recent_sponsors = every[every["year"].between(*RECENT_WINDOW)].groupby("area")["sponsor"].nunique()
    long = every[every["duration"].between(0, MAX_DURATION_YRS)]
    counts = long["area"].value_counts()
    long = long[long["area"].isin(counts[counts >= MIN_TRIALS].index)]

    grouped = long.groupby("area")["duration"]
    areas = pd.DataFrame(
        {
            "n_trials": grouped.size(),
            "median_duration_yrs": grouped.median(),
            "share_over_3_yrs": grouped.apply(lambda s: (s > 3).mean()),
        }
    )
    for phase, column in [("PHASE2", "phase2_median_yrs"), ("PHASE3", "phase3_median_yrs")]:
        phase_durations = long[long["phase"] == phase].groupby("area")["duration"]
        medians = phase_durations.median()
        areas[column] = medians.where(phase_durations.size() >= MIN_PHASE_TRIALS)
    areas = areas.dropna(subset=FEATURES)
    areas["starts_2014_2019"] = early.reindex(areas.index).fillna(0).astype(int)
    areas["starts_2020_2025"] = recent.reindex(areas.index).fillna(0).astype(int)
    areas["share_ended_early"] = ended_early.reindex(areas.index)
    areas["recent_sponsors"] = recent_sponsors.reindex(areas.index).fillna(0).astype(int)
    areas["growth_pct"] = ((areas["starts_2020_2025"] + 1) / (areas["starts_2014_2019"] + 1) - 1) * 100

    X = StandardScaler().fit_transform(areas[FEATURES])
    rows = []
    for k in K_RANGE:
        model = KMeans(n_clusters=k, n_init=30, random_state=RANDOM_STATE).fit(X)
        rows.append({"k": k, "inertia": model.inertia_, "silhouette": silhouette_score(X, model.labels_)})
    selection = pd.DataFrame(rows)
    selection.to_csv(OUT / "duration_k_selection.csv", index=False)
    eligible = selection[selection["k"] >= MIN_K]
    k = int(eligible.loc[eligible["silhouette"].idxmax(), "k"])

    model = KMeans(n_clusters=k, n_init=30, random_state=RANDOM_STATE).fit(X)
    areas["cluster"] = model.labels_
    areas["silhouette"] = silhouette_samples(X, model.labels_)

    # Name clusters by speed: rank by the cluster's median Phase 3 duration.
    order = areas.groupby("cluster")["phase3_median_yrs"].median().sort_values().index.tolist()
    names = {3: ["Short trials", "Medium-length trials", "Long trials"]}.get(
        k, [f"Speed group {i + 1} (fastest = 1)" for i in range(k)]
    )
    areas["segment"] = areas["cluster"].map({c: names[i] for i, c in enumerate(order)})
    areas.index.name = "disease_area"
    areas.drop(columns="cluster").sort_values(["segment", "n_trials"], ascending=[True, False]).to_csv(
        OUT / "duration_clusters.csv"
    )

    profiles = []
    for name in names:
        members = areas[areas["segment"] == name].sort_values("n_trials", ascending=False)
        profiles.append(
            {
                "segment": name,
                "areas": len(members),
                "phase2_median_yrs": members["phase2_median_yrs"].median(),
                "phase3_median_yrs": members["phase3_median_yrs"].median(),
                "share_over_3_yrs": members["share_over_3_yrs"].mean(),
                "recent_sponsors": members["recent_sponsors"].median(),
                "share_ended_early": members["share_ended_early"].mean(),
                "growth_pct": (members["starts_2020_2025"].sum() + 1) / (members["starts_2014_2019"].sum() + 1) * 100 - 100,
                "examples": "; ".join(members.index[:8]),
                "silhouette": members["silhouette"].mean(),
            }
        )
    profiles = pd.DataFrame(profiles)
    profiles.to_csv(OUT / "duration_cluster_profiles.csv", index=False)

    print(f"{len(areas)} disease areas, k = {k}, silhouette {silhouette_score(X, model.labels_):.3f}")
    print(profiles.round(2).to_string(index=False))


if __name__ == "__main__":
    main()
