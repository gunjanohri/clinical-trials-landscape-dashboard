"""K-means on sponsor portfolio mix: which therapeutic areas does each sponsor work in?

Each trial's primary condition is mapped to one of ten therapeutic areas. For every
sponsor with at least MIN_TRIALS trials in the cleaned ClinicalTrials.gov set
(output/dashboard_trials.csv), the feature vector is the share of its trials in each
area. K-means then groups sponsors with similar portfolios: oncology specialists,
vaccine and infectious-disease houses, CNS specialists, diversified pharma and so on.

The shares already sit on the same 0-1 scale and sum to one, so they are clustered
as they are (standardizing would inflate the small areas).

A second output tracks the oncology shift: for the largest sponsors, the share of
trial starts in oncology in 2010-2015 vs 2020-2025.

Run:  python3 portfolio_clustering.py
Writes to output/:
  portfolio_clusters.csv          one row per sponsor with area shares and segment
  portfolio_cluster_profiles.csv  segment averages, top areas, examples, silhouette
  portfolio_k_selection.csv       inertia and silhouette for k = 3..10
  portfolio_oncology_shift.csv    oncology share of trial starts, early vs recent window
"""

from __future__ import annotations

import re
from pathlib import Path

import pandas as pd
from sklearn.cluster import KMeans
from sklearn.metrics import silhouette_samples, silhouette_score

BASE = Path(__file__).resolve().parent
DATA = BASE / "output" / "dashboard_trials.csv"
OUT = BASE / "output"

MIN_TRIALS = 30
RANDOM_STATE = 42
K_RANGE = range(3, 11)
# k = 8 separates every specialist group (including a small ophthalmology group)
# while keeping each cluster coherent; k = 9 scores marginally higher but splits off
# a group with near-zero silhouette. See portfolio_k_selection.csv.
K = 8
SHIFT_SPONSORS = 20
EARLY_WINDOW = (2010, 2015)
RECENT_WINDOW = (2020, 2025)
SHIFT_MIN_TRIALS = 30  # per window

# Ordered rules: the first pattern that matches the lower-cased primary condition wins.
TA_RULES: list[tuple[str, str]] = [
    ("Oncology", r"cancer|carcinoma|tumou?r|neoplas|lymphoma|leuka?emia|myeloma|melanoma|sarcoma|glioma|"
                 r"glioblastoma|myelodysplastic|malignan|blastoma|mesothelioma|nsclc|sclc|myelofibrosis|metasta"),
    ("Infectious disease and vaccines", r"hiv|hepatitis|influenza|covid|sars|vaccin|pneumococc|meningococc|infection|"
                 r"infectious|tuberculosis|malaria|herpes|zoster|rsv|respiratory syncytial|papilloma|hpv|measles|mumps|"
                 r"rubella|varicella|tetanus|diphtheria|pertussis|polio|rotavirus|bacter|fung|viral|virus|sepsis|"
                 r"pneumonia|otitis|dengue|ebola|cytomegalo|candid|haemophilus|cholera|typhoid|rabies|encephalitis"),
    ("Neurology and psychiatry", r"alzheimer|parkinson|multiple sclerosis|depress|schizo|bipolar|adhd|attention deficit|"
                 r"migraine|epilep|seizure|pain|neuropath|insomnia|sleep|anxiety|autism|huntington|dementia|amyotrophic|"
                 r"als\b|spinal muscular|stroke|neuralgia|opioid|alcohol|smoking|nicotine|dependence|restless|narcolepsy|"
                 r"cognit|psych|tourette|dystonia|myasthenia|duchenne|neuro"),
    ("Immunology and inflammation", r"rheumatoid|psoria|atopic|dermatitis|colitis|crohn|lupus|spondyl|arthritis|"
                 r"urticaria|eczema|sjogren|vasculitis|inflammatory bowel|hidradenitis|alopecia|vitiligo|"
                 r"systemic sclerosis|gout|uveitis|transplant|graft|eosinophil|celiac|acne|rosacea|pemphig"),
    ("Cardiometabolic and renal", r"diabet|obes|overweight|hypertension|cholesterol|lipid|triglycer|atheroscl|heart|cardi|"
                 r"coronary|atrial|thromb|embol|kidney|renal|nephro|metabolic|nash|steatohepatitis|fatty liver|"
                 r"anaemia|anemia|hyperkal|hyperphos|vascular|angina|myocard|weight"),
    ("Ophthalmology", r"eye|macular|glaucoma|cataract|conjunctiv|retin|ocular|keratitis|myopia|blephar"),
    ("Hematology and rare disease", r"ha?emophilia|sickle|fabry|hemoglobinuria|angioedema|gaucher|pompe|bleeding|"
                 r"thalass|von willebrand|mucopolysacchar|lysosomal|amyloid|porphyri|thrombocytop|neutropenia|hemoly"),
    ("Women's and men's health", r"contracep|endometrios|infertil|menopaus|erectile|hypogonad|prostatic hyperplasia|"
                 r"overactive bladder|osteopor|uterine|vagin|pregnan|preterm|polycystic ovary|incontinence"),
    ("Respiratory", r"asthma|copd|chronic obstructive|pulmonary|bronch|cystic fibrosis|rhinitis|cough|lung disease|"
                 r"respiratory(?! syncytial)"),
]
AREAS = [name for name, _ in TA_RULES] + ["Other"]
_COMPILED = [(name, re.compile(pattern)) for name, pattern in TA_RULES]


def therapeutic_area(condition: object) -> str:
    text = str(condition).lower()
    for name, pattern in _COMPILED:
        if pattern.search(text):
            return name
    return "Other"


def name_segment(centroid: pd.Series) -> str:
    top_area = centroid.idxmax()
    if top_area == "Other":
        return "Specialty and other areas"
    if centroid[top_area] >= 0.45:
        short = {
            "Infectious disease and vaccines": "Infectious disease and vaccine",
            "Neurology and psychiatry": "Neurology and psychiatry",
            "Immunology and inflammation": "Immunology and dermatology",
            "Cardiometabolic and renal": "Cardiometabolic",
        }.get(top_area, top_area)
        return f"{short} specialists"
    return "Diversified portfolios"


def main() -> None:
    trials = pd.read_csv(DATA, usecols=["Sponsor", "Primary_Condition", "Start Year"])
    trials["Area"] = trials["Primary_Condition"].map(therapeutic_area)

    counts = trials["Sponsor"].value_counts()
    sponsors = counts[counts >= MIN_TRIALS].index
    mix = pd.crosstab(
        trials.loc[trials["Sponsor"].isin(sponsors), "Sponsor"],
        trials.loc[trials["Sponsor"].isin(sponsors), "Area"],
        normalize="index",
    ).reindex(columns=AREAS, fill_value=0.0)

    rows = []
    for k in K_RANGE:
        model = KMeans(n_clusters=k, n_init=30, random_state=RANDOM_STATE).fit(mix)
        rows.append({"k": k, "inertia": model.inertia_, "silhouette": silhouette_score(mix, model.labels_)})
    pd.DataFrame(rows).to_csv(OUT / "portfolio_k_selection.csv", index=False)

    model = KMeans(n_clusters=K, n_init=30, random_state=RANDOM_STATE).fit(mix)
    labels = model.labels_
    sil = silhouette_samples(mix, labels)

    names = {}
    for cluster in range(K):
        base = name_segment(mix[labels == cluster].mean())
        name, n = base, 2
        while name in names.values():
            name, n = f"{base} ({n})", n + 1
        names[cluster] = name

    result = mix.copy()
    result.insert(0, "n_trials", counts.reindex(result.index).values)
    result["segment"] = [names[c] for c in labels]
    result["silhouette"] = sil
    result = result.reset_index().rename(columns={"Sponsor": "sponsor"})
    result.sort_values(["segment", "n_trials"], ascending=[True, False]).to_csv(
        OUT / "portfolio_clusters.csv", index=False
    )

    profiles = []
    for cluster in range(K):
        members = result[labels == cluster].sort_values("n_trials", ascending=False)
        centroid = members[AREAS].mean().sort_values(ascending=False)
        profiles.append(
            {
                "segment": names[cluster],
                "sponsors": len(members),
                "avg_trials": members["n_trials"].mean(),
                "top_areas": "; ".join(f"{a} {v:.0%}" for a, v in centroid.head(3).items() if v >= 0.05),
                "examples": "; ".join(members["sponsor"].head(5)),
                "silhouette": members["silhouette"].mean(),
                **{a: members[a].mean() for a in AREAS},
            }
        )
    profiles = pd.DataFrame(profiles).sort_values("sponsors", ascending=False)
    profiles.to_csv(OUT / "portfolio_cluster_profiles.csv", index=False)

    # Oncology shift among the largest sponsors.
    early = trials[trials["Start Year"].between(*EARLY_WINDOW)]
    recent = trials[trials["Start Year"].between(*RECENT_WINDOW)]
    shift = pd.DataFrame(
        {
            "early_trials": early["Sponsor"].value_counts(),
            "recent_trials": recent["Sponsor"].value_counts(),
            "early_oncology": early.groupby("Sponsor")["Area"].apply(lambda s: (s == "Oncology").mean()),
            "recent_oncology": recent.groupby("Sponsor")["Area"].apply(lambda s: (s == "Oncology").mean()),
        }
    ).dropna()
    shift = shift[(shift["early_trials"] >= SHIFT_MIN_TRIALS) & (shift["recent_trials"] >= SHIFT_MIN_TRIALS)]
    shift["total"] = shift["early_trials"] + shift["recent_trials"]
    shift = shift.sort_values("total", ascending=False).head(SHIFT_SPONSORS)
    shift["change_pts"] = (shift["recent_oncology"] - shift["early_oncology"]) * 100
    shift.index.name = "sponsor"
    shift.sort_values("change_pts").to_csv(OUT / "portfolio_oncology_shift.csv")

    print(f"{len(mix)} sponsors, k = {K}, silhouette {silhouette_score(mix, labels):.3f}")
    print(profiles[["segment", "sponsors", "top_areas", "silhouette", "examples"]].to_string(index=False))
    print(shift[["early_oncology", "recent_oncology", "change_pts"]].round(2).to_string())


if __name__ == "__main__":
    main()
