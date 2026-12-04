"""K-means map of disease areas: where is development crowded, growing, mature or thin?

Groups disease areas with at least MIN_TRIALS industry-sponsored trials in the
cleaned ClinicalTrials.gov set (output/dashboard_trials.csv) into segments
based on six features:

  log_trials          size of the area (log10 of trial count)
  growth              log2 change in trial starts, 2020-2025 vs 2014-2019
  share_late_phase    share of trials in Phase 3 or Phase 2/3
  share_biologic      share of biological or genetic interventions
  log_recent_sponsors crowding: log10 of distinct sponsors starting trials 2020-2025
  median_duration_yrs median trial duration

Condition labels are merged into disease areas (for example the four spellings
of non-small cell lung cancer), and labels that are not diseases ("Solid Tumor",
"Pharmacokinetics", "Safety") are dropped. A trial listing several conditions
counts once in each disease area it mentions.

Run:  python3 disease_area_clustering.py
Writes to output/:
  disease_area_clusters.csv          one row per disease area with features and segment
  disease_area_cluster_profiles.csv  segment averages, largest and fastest-growing areas
  disease_area_k_selection.csv       inertia and silhouette for k = 3..8
  disease_area_map.png               growth vs crowding chart of the segments
"""

from __future__ import annotations

import re
from pathlib import Path

import matplotlib
import matplotlib.ticker

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from sklearn.cluster import KMeans
from sklearn.metrics import silhouette_score
from sklearn.preprocessing import StandardScaler

BASE = Path(__file__).resolve().parent
DATA = BASE / "output" / "dashboard_trials.csv"
OUT = BASE / "output"

MIN_TRIALS = 100
RANDOM_STATE = 42
K_RANGE = range(3, 9)
# k = 3 tends to score slightly higher on silhouette but only separates oncology,
# non-oncology and vaccines. k = 5 adds the growing-but-less-crowded segment, the one a
# strategy team acts on, at a small cost in separation. See disease_area_k_selection.csv.
K = 5
EARLY_WINDOW = (2014, 2019)
RECENT_WINDOW = (2020, 2025)  # 2026 is a partial year, so it is left out of growth
# Pandemic-driven areas grow by orders of magnitude and would form a cluster of one.
OUTLIERS = {"COVID-19"}
# Catch-all labels that mix several diseases blur the segments, so they are left out.
GENERIC_AREAS = {"Lymphoma", "Leukemia", "Lung cancer (unspecified)", "Diabetes (unspecified)"}

FEATURES = [
    "log_trials",
    "growth",
    "share_late_phase",
    "share_biologic",
    "log_recent_sponsors",
    "median_duration_yrs",
]

# Labels that describe a setting or study purpose rather than a disease.
NOT_A_DISEASE = re.compile(
    r"^(advanced |metastatic |advanced or metastatic )?(solid tumou?rs?|cancer|cancers|neoplasms?|tumou?rs?|"
    r"malignancies|advanced malignancies|carcinoma|solid tumor, adult|neoplasm metastasis)$|"
    r"^(pharmacokinetics|bioequivalence|safety|healthy|healthy volunteers?|hepatic impairment|renal impairment|"
    r"inflammation|hematologic malignancies|drug interaction|relative bioavailability)$"
)

# Ordered rules: the first pattern that matches a lower-cased label names its disease area.
AREA_RULES: list[tuple[str, str]] = [
    (r"^(extensive[- ]stage |limited[- ]stage )?small[- ]cell lung|^sclc", "Small cell lung cancer"),
    (r"non[- ]?small[- ]?cell lung|^nsclc|carcinoma, non-small-cell lung", "Non-small cell lung cancer"),
    (r"^lung (cancer|neoplasms)", "Lung cancer (unspecified)"),
    (r"breast (cancer|neoplasm|carcinoma)|neoplasms, breast|^tnbc", "Breast cancer"),
    (r"prostat(e|ic) (cancer|neoplasm|carcinoma|adenocarcinoma)|castration-resistant", "Prostate cancer"),
    (r"colorectal|colon cancer|rectal cancer", "Colorectal cancer"),
    (r"ovarian|fallopian tube|primary peritoneal", "Ovarian cancer"),
    (r"pancrea.*(cancer|adenocarcinoma|neoplasm|carcinoma)", "Pancreatic cancer"),
    (r"gastric|stomach (cancer|neoplasm)|gastroesophageal junction", "Gastric cancer"),
    (r"hepatocellular|liver cancer", "Liver cancer (HCC)"),
    (r"renal cell|kidney cancer", "Kidney cancer"),
    (r"melanoma", "Melanoma"),
    (r"head and neck|squamous cell carcinoma of head", "Head and neck cancer"),
    (r"urothelial|bladder cancer", "Bladder cancer"),
    (r"glioblastoma|glioma", "Glioma"),
    (r"multiple myeloma", "Multiple myeloma"),
    (r"acute myeloid|acute myelogenous|leukemia, myeloid, acute", "Acute myeloid leukemia"),
    (r"chronic lymphocytic|small lymphocytic", "CLL"),
    (r"acute lymphoblastic", "Acute lymphoblastic leukemia"),
    (r"myelodysplastic", "Myelodysplastic syndromes"),
    (r"diffuse large b", "Diffuse large B-cell lymphoma"),
    (r"non-hodgkin|lymphoma, non-hodgkin", "Non-Hodgkin lymphoma"),
    (r"type 2 diabetes|diabetes mellitus,? type 2|^t2dm", "Type 2 diabetes"),
    (r"type 1 diabetes|diabetes mellitus,? type 1", "Type 1 diabetes"),
    (r"^diabetes( mellitus)?$", "Diabetes (unspecified)"),
    (r"obesity|overweight", "Obesity"),
    (r"chronic obstructive|^copd", "COPD"),
    (r"asthma", "Asthma"),
    (r"allergic rhinitis|rhinitis, allergic", "Allergic rhinitis"),
    (r"alzheimer", "Alzheimer's disease"),
    (r"parkinson", "Parkinson's disease"),
    (r"multiple sclerosis", "Multiple sclerosis"),
    (r"major depressive|depressive disorder|^depression$", "Depression"),
    (r"schizophren|schizoaffective", "Schizophrenia"),
    (r"bipolar", "Bipolar disorder"),
    (r"attention deficit|^adhd", "ADHD"),
    (r"hiv|human immunodeficiency", "HIV"),
    (r"hepatitis c", "Hepatitis C"),
    (r"hepatitis b", "Hepatitis B"),
    (r"influenza(?!e type b)", "Influenza"),
    (r"covid|sars-cov-2", "COVID-19"),
    (r"respiratory syncytial", "RSV"),
    (r"rheumatoid", "Rheumatoid arthritis"),
    (r"psoriatic arthritis", "Psoriatic arthritis"),
    (r"psoriasis", "Psoriasis"),
    (r"atopic dermatitis|dermatitis, atopic", "Atopic dermatitis"),
    (r"ulcerative colitis|colitis, ulcerative", "Ulcerative colitis"),
    (r"crohn", "Crohn's disease"),
    (r"lupus", "Lupus"),
    (r"osteoarthritis", "Osteoarthritis"),
    (r"hypertension(?!, pulmonary)", "Hypertension"),
    (r"pulmonary arterial hypertension|pulmonary hypertension", "Pulmonary hypertension"),
    (r"hypercholesterol|dyslipid|hyperlipid", "High cholesterol"),
    (r"heart failure", "Heart failure"),
    (r"chronic kidney|end stage renal|renal insufficiency", "Chronic kidney disease"),
    (r"macular degeneration|macular edema", "Macular disease"),
    (r"glaucoma|ocular hypertension", "Glaucoma"),
    (r"dry eye", "Dry eye"),
    (r"migraine", "Migraine"),
    (r"epilep|seizure", "Epilepsy"),
    (r"pain", "Pain"),
    (r"hemophilia|haemophilia a|haemophilia b", "Hemophilia"),
    (r"stroke", "Stroke"),
]
COMPILED_RULES = [(re.compile(p), area) for p, area in AREA_RULES]


def to_area(label: str) -> str | None:
    low = label.strip().lower()
    if not low or NOT_A_DISEASE.search(low):
        return None
    for pattern, area in COMPILED_RULES:
        if pattern.search(low):
            return area
    return label.strip()[:1].upper() + label.strip()[1:]


def build_area_features(df: pd.DataFrame) -> pd.DataFrame:
    ex = df.assign(Label=df["Normalized_Conditions"].fillna("").str.split("|", regex=False)).explode("Label")
    ex["Area"] = ex["Label"].map(lambda s: to_area(s) if isinstance(s, str) else None)
    ex = ex.dropna(subset=["Area"]).drop_duplicates(subset=["NCT Number", "Area"])

    phases = ex["Phases"].fillna("")
    ex["late_phase"] = phases.isin(["PHASE3", "PHASE2|PHASE3"])
    ex["biologic"] = ex["Intervention_Type"].isin(["BIOLOGICAL", "GENETIC"])
    year = ex["Start Year"]
    ex["early_window"] = year.between(*EARLY_WINDOW)
    ex["recent_window"] = year.between(*RECENT_WINDOW)

    g = ex.groupby("Area")
    feats = pd.DataFrame(
        {
            "n_trials": g.size(),
            "starts_2014_2019": g["early_window"].sum(),
            "starts_2020_2025": g["recent_window"].sum(),
            "share_late_phase": g["late_phase"].mean(),
            "share_biologic": g["biologic"].mean(),
            "median_duration_yrs": g["Duration (years)"].median(),
            "recent_sponsors": ex[ex["recent_window"]].groupby("Area")["Sponsor"].nunique(),
        }
    )
    feats["recent_sponsors"] = feats["recent_sponsors"].fillna(0)
    feats = feats[(feats["n_trials"] >= MIN_TRIALS) & ~feats.index.isin(OUTLIERS | GENERIC_AREAS)].copy()
    feats["log_trials"] = np.log10(feats["n_trials"])
    feats["growth"] = np.log2((feats["starts_2020_2025"] + 1) / (feats["starts_2014_2019"] + 1))
    feats["log_recent_sponsors"] = np.log10(feats["recent_sponsors"] + 1)
    feats[FEATURES] = feats[FEATURES].fillna(feats[FEATURES].median())
    return feats


def name_segment(row: pd.Series) -> str:
    """Name a segment from its average profile."""
    if row["share_biologic"] > 0.5:
        return "Vaccines and biologics"
    if row["growth"] > 0.25 and row["log_recent_sponsors"] >= 2.0:
        return "Crowded and hot"
    if row["growth"] > 0.25:
        return "Less crowded, growing (white-space candidates)"
    if row["growth"] < -0.5:
        return "Fading"
    return "Large and mature"


def main() -> None:
    df = pd.read_csv(DATA, low_memory=False)
    feats = build_area_features(df)
    X = StandardScaler().fit_transform(feats[FEATURES])

    rows = []
    for k in K_RANGE:
        km = KMeans(n_clusters=k, n_init=20, random_state=RANDOM_STATE).fit(X)
        rows.append({"k": k, "inertia": km.inertia_, "silhouette": silhouette_score(X, km.labels_)})
    selection = pd.DataFrame(rows)
    selection.to_csv(OUT / "disease_area_k_selection.csv", index=False)
    k = K

    km = KMeans(n_clusters=k, n_init=50, random_state=RANDOM_STATE).fit(X)
    feats["cluster"] = km.labels_
    profiles = feats.groupby("cluster")[FEATURES + ["n_trials", "recent_sponsors", "starts_2014_2019", "starts_2020_2025"]].mean()
    profiles["areas"] = feats.groupby("cluster").size()
    names = {c: name_segment(profiles.loc[c]) for c in profiles.index}
    seen: dict[str, int] = {}
    for c, n in names.items():
        seen[n] = seen.get(n, 0) + 1
        if seen[n] > 1:
            names[c] = f"{n} ({seen[n]})"
    feats["segment"] = feats["cluster"].map(names)
    profiles.insert(0, "segment", profiles.index.map(names))
    profiles["growth_pct"] = (2 ** profiles["growth"] - 1) * 100
    profiles["largest_areas"] = (
        feats.sort_values("n_trials", ascending=False).groupby("cluster").head(6).groupby("cluster")
        .apply(lambda d: "; ".join(d.index), include_groups=False)
    )
    profiles["fastest_growing"] = (
        feats.sort_values("growth", ascending=False).groupby("cluster").head(4).groupby("cluster")
        .apply(lambda d: "; ".join(f"{a} ({(2 ** g - 1) * 100:+.0f}%)" for a, g in zip(d.index, d["growth"])),
               include_groups=False)
    )
    profiles.round(3).to_csv(OUT / "disease_area_cluster_profiles.csv")
    feats.sort_values(["cluster", "n_trials"], ascending=[True, False]).round(3).to_csv(
        OUT / "disease_area_clusters.csv", index_label="Disease area"
    )

    # Chart: growth vs crowding, the two axes a strategist reads first.
    colors = {
        "Crowded and hot": "#c2410c",
        "Less crowded, growing (white-space candidates)": "#0f766e",
        "Large and mature": "#1d4ed8",
        "Fading": "#64748b",
        "Vaccines and biologics": "#7c3aed",
    }
    fig, ax = plt.subplots(figsize=(11, 7.6))
    order = sorted(set(names.values()), key=lambda n: list(colors).index(n) if n in colors else 99)
    for n in order:
        d = feats[feats["segment"] == n]
        ax.scatter(d["recent_sponsors"], (2 ** d["growth"] - 1) * 100, s=np.sqrt(d["n_trials"]) * 6,
                   alpha=0.55, color=colors.get(n, "#475569"), edgecolor="white", linewidth=0.5)
        cx, cy = 10 ** d["log_recent_sponsors"].mean(), (2 ** d["growth"].mean() - 1) * 100
        ax.scatter(cx, cy, marker="X", s=260, color=colors.get(n, "#475569"), edgecolor="black", linewidth=1.1, zorder=5)
    label_offsets = {
        "Non-small cell lung cancer": (-40, 12), "Breast cancer": (6, -14), "Type 2 diabetes": (8, 8),
        "Hypertension": (8, -12), "Asthma": (-10, -16), "Hepatitis C": (8, 4), "Endometrial Cancer": (8, 8),
        "Cervical Cancer": (8, -10), "Esophageal Cancer": (-110, 6), "Sickle Cell Disease": (-40, 10),
        "Idiopathic Pulmonary Fibrosis": (8, -4), "Influenza": (-20, -22), "Obesity": (8, 0),
        "Alzheimer's disease": (8, 6), "CLL": (-30, 14),
    }
    for area, (dx, dy) in label_offsets.items():
        if area in feats.index:
            r = feats.loc[area]
            ax.annotate(area, (r["recent_sponsors"], (2 ** r["growth"] - 1) * 100), xytext=(dx, dy),
                        textcoords="offset points", fontsize=8.5,
                        arrowprops=dict(arrowstyle="-", lw=0.5, color="#555"))
    ax.axhline(0, color="#64748b", linewidth=0.8)
    ax.set_xscale("log")
    ax.set_xticks([5, 10, 20, 50, 100, 200, 400])
    ax.get_xaxis().set_major_formatter(matplotlib.ticker.ScalarFormatter())
    ax.yaxis.set_major_formatter(matplotlib.ticker.FuncFormatter(lambda v, _: f"{v:+.0f}%"))
    ax.set_xlabel("Crowding: distinct sponsors starting trials 2020-2025 (log scale)")
    ax.set_ylabel("Growth in trial starts, 2020-2025 vs 2014-2019")
    ax.set_title(f"Disease-area map from K-means: {len(feats)} areas, k = {k}\n"
                 "X = segment center; bubble size = trial count; COVID-19 excluded as a pandemic outlier", fontsize=11)
    from matplotlib.lines import Line2D
    handles = [Line2D([], [], marker="o", ls="", ms=9, color=colors.get(n, "#475569"),
                      label=f"{n} ({(feats['segment'] == n).sum()} areas)") for n in order]
    ax.legend(handles=handles, loc="upper center", bbox_to_anchor=(0.5, -0.1), ncol=3, fontsize=9, frameon=False)
    ax.grid(alpha=0.2)
    fig.tight_layout()
    fig.savefig(OUT / "disease_area_map.png", dpi=150)
    plt.close(fig)

    print(f"Disease areas clustered: {len(feats)} (min {MIN_TRIALS} trials)")
    print(selection.round(3).to_string(index=False))
    print(f"Selected k = {k}")
    with pd.option_context("display.width", 250, "display.max_columns", 30, "display.max_colwidth", 120):
        print(profiles.drop(columns="largest_areas").round(2).to_string())
        print(profiles[["segment", "largest_areas", "fastest_growing"]].to_string())


if __name__ == "__main__":
    main()
