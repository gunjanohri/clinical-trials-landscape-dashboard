"""K-means clustering of industry sponsors by development behavior.

Groups sponsors with at least MIN_TRIALS trials in the cleaned
ClinicalTrials.gov set (output/dashboard_trials.csv) into behavior-based
segments: how early or late stage their portfolio is, how biologic-heavy it
is, how long their trials run, how US-centric they are, how often their
trials end early and how recently they have been active.

Run:  python3 sponsor_clustering.py
Writes to output/:
  sponsor_clusters.csv        one row per sponsor with features and cluster
  sponsor_cluster_profiles.csv  cluster averages used to name each segment
  kmeans_k_selection.csv      inertia and silhouette score for k = 2..10
  kmeans_k_selection.png      elbow and silhouette chart
  sponsor_clusters_pca.png    2D PCA view of the clusters
"""

from __future__ import annotations

from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from sklearn.cluster import KMeans
from sklearn.decomposition import PCA
from sklearn.metrics import silhouette_score
from sklearn.preprocessing import StandardScaler

BASE = Path(__file__).resolve().parent
DATA = BASE / "output" / "dashboard_trials.csv"
OUT = BASE / "output"

MIN_TRIALS = 30  # sponsors with fewer trials give unstable shares
RANDOM_STATE = 42
K_RANGE = range(2, 11)
INACTIVE = {"TERMINATED", "WITHDRAWN", "SUSPENDED"}

FEATURES = [
    "log_trials",
    "share_early_phase",
    "share_phase2",
    "share_late_phase",
    "share_phase4",
    "share_biologic",
    "median_duration_yrs",
    "share_us",
    "share_ended_early",
    "share_started_2018_plus",
    "top_condition_share",
]


def build_sponsor_features(df: pd.DataFrame) -> pd.DataFrame:
    df = df.copy()
    phases = df["Phases"].fillna("")
    df["early_phase"] = phases.isin(["EARLY_PHASE1", "PHASE1", "PHASE1|PHASE2"])
    df["phase2"] = phases.eq("PHASE2")
    df["late_phase"] = phases.isin(["PHASE3", "PHASE2|PHASE3"])
    df["phase4"] = phases.eq("PHASE4")
    df["biologic"] = df["Intervention_Type"].isin(["BIOLOGICAL", "GENETIC"])
    df["ended_early"] = df["Study Status"].isin(INACTIVE)
    df["recent"] = df["Start Year"].ge(2018)
    df["us"] = df["Country"].eq("United States").where(df["Country"].notna())

    g = df.groupby("Sponsor")
    feats = pd.DataFrame(
        {
            "n_trials": g.size(),
            "share_early_phase": g["early_phase"].mean(),
            "share_phase2": g["phase2"].mean(),
            "share_late_phase": g["late_phase"].mean(),
            "share_phase4": g["phase4"].mean(),
            "share_biologic": g["biologic"].mean(),
            "median_duration_yrs": g["Duration (years)"].median(),
            "share_us": g["us"].mean(),
            "share_ended_early": g["ended_early"].mean(),
            "share_started_2018_plus": g["recent"].mean(),
            "top_condition_share": g["Primary_Condition"].agg(
                lambda s: s.value_counts(normalize=True).iloc[0] if s.notna().any() else np.nan
            ),
            "first_start_year": g["Start Year"].min(),
            "last_start_year": g["Start Year"].max(),
        }
    )
    feats = feats[feats["n_trials"] >= MIN_TRIALS].copy()
    feats["log_trials"] = np.log10(feats["n_trials"])
    # Fill the few missing values (no dated or located trials) with the median.
    feats[FEATURES] = feats[FEATURES].fillna(feats[FEATURES].median())
    return feats


def select_k(X: np.ndarray) -> pd.DataFrame:
    rows = []
    for k in K_RANGE:
        km = KMeans(n_clusters=k, n_init=20, random_state=RANDOM_STATE).fit(X)
        rows.append({"k": k, "inertia": km.inertia_, "silhouette": silhouette_score(X, km.labels_)})
    return pd.DataFrame(rows)


def name_cluster(row: pd.Series, overall: pd.Series) -> str:
    """Name a segment by the features that most separate it from the average sponsor."""
    if row["log_trials"] > overall["log_trials"] + 0.35:
        return "Large diversified pharma"
    if row["share_phase4"] > 0.5:
        return "Post-approval (Phase 4) sponsors"
    if row["share_biologic"] > 0.6:
        return "Vaccine and biologics specialists"
    if row["share_us"] < 0.3 and row["share_started_2018_plus"] > 0.6:
        return "Fast-growing ex-US developers"
    if row["share_ended_early"] > 0.2 and row["median_duration_yrs"] > 2.5:
        return "US-centric long-trial developers, high early termination"
    if row["top_condition_share"] > 0.3 and row["median_duration_yrs"] < 1.5:
        return "Focused specialists with short trials"
    if row["share_late_phase"] > 0.45:
        return "Late-stage and lifecycle sponsors"
    return "Mixed mid-size portfolios"


def main() -> None:
    df = pd.read_csv(DATA, low_memory=False)
    feats = build_sponsor_features(df)
    X = StandardScaler().fit_transform(feats[FEATURES])

    selection = select_k(X)
    selection.to_csv(OUT / "kmeans_k_selection.csv", index=False)
    best_k = int(selection.loc[selection["silhouette"].idxmax(), "k"])
    # Very small k splits only on size; require at least 4 segments for a useful read.
    k = best_k if best_k >= 4 else int(selection[selection["k"] >= 4].sort_values("silhouette", ascending=False).iloc[0]["k"])

    km = KMeans(n_clusters=k, n_init=50, random_state=RANDOM_STATE).fit(X)
    feats["cluster"] = km.labels_

    profiles = feats.groupby("cluster")[FEATURES + ["n_trials"]].mean()
    profiles["sponsors"] = feats.groupby("cluster").size()
    overall = feats[FEATURES].mean()
    names = {c: name_cluster(profiles.loc[c], overall) for c in profiles.index}
    # Keep names unique if two clusters land on the same label.
    seen: dict[str, int] = {}
    for c, n in names.items():
        seen[n] = seen.get(n, 0) + 1
        if seen[n] > 1:
            names[c] = f"{n} ({seen[n]})"
    feats["segment"] = feats["cluster"].map(names)
    profiles.insert(0, "segment", profiles.index.map(names))

    examples = (
        feats.sort_values("n_trials", ascending=False)
        .groupby("cluster")
        .head(5)
        .groupby("cluster")
        .apply(lambda d: "; ".join(d.index), include_groups=False)
    )
    profiles["largest_sponsors"] = examples
    profiles.round(3).to_csv(OUT / "sponsor_cluster_profiles.csv")
    feats.sort_values(["cluster", "n_trials"], ascending=[True, False]).round(3).to_csv(
        OUT / "sponsor_clusters.csv", index_label="Sponsor"
    )

    # Charts
    fig, ax1 = plt.subplots(figsize=(8, 4.5))
    ax1.plot(selection["k"], selection["inertia"], marker="o", color="#2f4b7c")
    ax1.set_xlabel("Number of clusters (k)")
    ax1.set_ylabel("Inertia (within-cluster sum of squares)", color="#2f4b7c")
    ax2 = ax1.twinx()
    ax2.plot(selection["k"], selection["silhouette"], marker="s", color="#d45087")
    ax2.set_ylabel("Silhouette score", color="#d45087")
    ax1.axvline(k, color="grey", linestyle="--", linewidth=1)
    ax1.set_title(f"Choosing k: elbow and silhouette (selected k = {k})")
    fig.tight_layout()
    fig.savefig(OUT / "kmeans_k_selection.png", dpi=150)
    plt.close(fig)

    pts = PCA(n_components=2, random_state=RANDOM_STATE).fit_transform(X)
    fig, ax = plt.subplots(figsize=(11, 6))
    for c in sorted(feats["cluster"].unique()):
        m = feats["cluster"].values == c
        ax.scatter(pts[m, 0], pts[m, 1], s=18, alpha=0.75, label=f"{names[c]} ({m.sum()})")
    ax.set_xlabel("Principal component 1")
    ax.set_ylabel("Principal component 2")
    ax.set_title(f"Sponsor segments from K-means (k = {k}, {len(feats)} sponsors)")
    ax.legend(fontsize=8, loc="upper left", bbox_to_anchor=(1.02, 1))
    fig.tight_layout()
    fig.savefig(OUT / "sponsor_clusters_pca.png", dpi=150)
    plt.close(fig)

    print(f"Sponsors clustered: {len(feats)} (min {MIN_TRIALS} trials)")
    print(selection.round(3).to_string(index=False))
    print(f"Selected k = {k}")
    with pd.option_context("display.width", 200, "display.max_columns", 30):
        print(profiles.drop(columns="largest_sponsors").round(2).to_string())
        print(profiles[["segment", "largest_sponsors"]].to_string())


if __name__ == "__main__":
    main()
