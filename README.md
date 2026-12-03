# Industry-Sponsored Clinical Trials Landscape

**Live dashboard:** https://clinical-trials-landscape-dashboard.onrender.com/

An interactive Dash dashboard that turns the full ClinicalTrials.gov export (583,272 records) into a clean, filterable view of industry-sponsored drug development from 2000 to 2026: where trials run, which diseases draw the most activity, how the phase and intervention mix shifts over time and how long trials take.

## Headline numbers

| Metric | Value |
| --- | --- |
| Raw records in the export | 583,272 |
| Trials in the cleaned comparison set | 61,940 |
| Inactive trials (available through a toggle) | 9,697 |
| Share of raw records retained | 10.6% |
| Median trial duration | 1.9 years |
| Top country by trial count | United States (29,221), then China (7,595) |
| Most common condition | Type 2 diabetes mellitus (1,659 trials) |

## Scope

Included: industry-funded interventional studies with disclosed phases, testing drug, biological, genetic or combination-product interventions, with start years from 2000 through 2026.

Excluded: device, behavioral, procedural, dietary supplement, diagnostic test and radiation-led studies; healthy-volunteer-only conditions; rows missing core fields. Terminated, withdrawn, suspended and unavailable studies are hidden by default and can be added back with a toggle.

## What the dashboard shows

- Filters for start year, country, phase, intervention type and condition keyword
- KPI cards for total trials, top country, leading phase, median duration and leading intervention type
- Charts for trial starts over time, phase mix, country concentration, condition concentration and duration by phase
- A searchable trial table with direct links to each ClinicalTrials.gov record

## Sponsor segments (K-means clustering)

`sponsor_clustering.py` groups the 264 sponsors with 30 or more trials into behavior-based segments, shown in a dedicated section of the dashboard.

**Features (11, standardized):** portfolio size (log trial count), share of early-phase, Phase 2, late-phase (Phase 3 or 2/3) and Phase 4 trials, share of biologic or genetic interventions, median trial duration, share of US-led trials, share ended early (terminated, withdrawn or suspended), share started since 2018 and concentration in the sponsor's top condition.

**Choosing k:** K-means was fit for k = 2 to 10 (`n_init` = 20, fixed random seed). The silhouette score peaked at k = 7 (0.196), so 7 segments were used. Separation is moderate, which is typical for portfolio data where sponsors sit on a continuum; segments are best read as archetypes, not hard boundaries.

| Segment | Sponsors | What sets it apart | Largest examples |
| --- | --- | --- | --- |
| Late-stage and lifecycle sponsors | 79 | 51% of trials in Phase 3 or 2/3 | Organon, Viatris (Upjohn), Otsuka, Alcon, Teva |
| Fast-growing ex-US developers | 60 | Only 10% US-led; 83% of trials started since 2018 | Jiangsu HengRui, Chia Tai Tianqing, Chong Kun Dang, Qilu, Innovent |
| US-centric long-trial developers, high early termination | 52 | 85% US-led; 2.9-year median duration; 27% ended early | Celgene, Incyte, Millennium, MedImmune, Alexion |
| Large diversified pharma | 31 | About 810 trials each on average; spread across diseases | GSK, Novartis, AstraZeneca, Pfizer, Merck |
| Focused specialists with short trials | 23 | 35% of trials in one top condition; 1.0-year median duration | Novo Nordisk, Vertex, ViiV, LEO Pharma, Chiesi |
| Vaccine and biologics specialists | 15 | 81% biologic interventions | Sanofi Pasteur, Novartis Vaccines, CSL Behring, Baxalta, Moderna |
| Post-approval (Phase 4) sponsors | 4 | 79% Phase 4 trials | Sinovac, China National Biotec Group |

Outputs in `output/`: `sponsor_clusters.csv` (each sponsor with features and segment), `sponsor_cluster_profiles.csv`, `kmeans_k_selection.csv` and `.png` (elbow and silhouette) and `sponsor_clusters_pca.png` (2D PCA view). The charts are generated when you run the script.

## Method notes

- Intervention type is parsed from labeled prefixes in the `Interventions` field (for example `DRUG:` and `BIOLOGICAL:`).
- Country comes from the first listed location, so multinational trials are counted once. Treat country counts as directional.
- Obvious condition synonyms are merged (for example the two spellings of type 2 diabetes).
- Duration uses parsed start and completion dates, including partial dates. When a start date is missing, the first-posted date is used as a proxy.

## Caveats

- This is a registry-based landscape, not a full commercial pipeline database.
- Results are only as clean as the source labels in ClinicalTrials.gov.

## Run it locally

1. Download the ClinicalTrials.gov CSV export and save it as `raw/ctg-studies.csv` (the raw file is about 421 MB and is not committed).
2. Install dependencies: `pip install -r requirements.txt`
3. Build the cleaned tables and charts: `python3 build_clinical_trials_landscape.py`
4. Build the sponsor segments: `python3 sponsor_clustering.py`
5. Launch the dashboard: `python3 dashboard.py`

Outputs are written to `output/`, including the cleaned trial table, summary tables by year, country, condition, phase and intervention, and `summary.json`.

## Tools

Python (pandas, scikit-learn, Plotly, Dash), deployed on Render. Built with AI-assisted coding (OpenAI Codex) under the direction of Gunjan Ohri.
