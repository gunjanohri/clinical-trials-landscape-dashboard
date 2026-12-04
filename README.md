# Industry-Sponsored Clinical Trials Landscape

**Live dashboard:** https://clinical-trials-landscape-dashboard.onrender.com/

An interactive Dash dashboard that turns the full ClinicalTrials.gov registry (614,613 records, data as of December 3, 2026) into a clean, filterable view of industry-sponsored drug development from 2000 to 2026: where trials run, which diseases draw the most activity, how the phase and intervention mix shifts over time and how long trials take. Three K-means analyses group disease areas by trial length, map disease areas by growth and crowding and profile the role each country plays; a fourth view tracks how the largest sponsors are shifting into or out of oncology.

## Headline numbers

| Metric | Value |
| --- | --- |
| Records in the registry | 614,613 |
| Trials in the cleaned comparison set | 63,163 |
| Inactive trials (available through a toggle) | 10,057 |
| Share of records retained | 10.3% |
| Median trial duration | 1.8 years |
| Top country by trial count | United States (29,702), then China (8,391) |
| Most common condition | Type 2 diabetes mellitus (1,680 trials) |

## Scope

Included: industry-funded interventional studies with disclosed phases, testing drug, biological, genetic or combination-product interventions, with start years from 2000 through 2026.

Excluded: device, behavioral, procedural, dietary supplement, diagnostic test and radiation-led studies; healthy-volunteer-only conditions; rows missing core fields. Terminated, withdrawn, suspended and unavailable studies are hidden by default and can be added back with a toggle.

## What the dashboard shows

- Filters for start year, country, phase, intervention type and condition keyword
- KPI cards for total trials, top country, leading phase, median duration and leading intervention type
- Charts for trial starts over time, phase mix, country concentration, condition concentration and duration by phase
- K-means views of trial length by disease, the disease-area map and country development profiles, plus the oncology shift among the largest sponsors (below)
- A searchable trial table with direct links to each ClinicalTrials.gov record

## Trial length by disease (K-means clustering)

`duration_clustering.py` groups the 79 disease areas with 100 or more trials (and at least 15 Phase 2 and 15 Phase 3 trials) by how long their trials run. Disease areas are built the same way as for the disease-area map below.

**Features (2, standardized):** median Phase 2 trial length and median Phase 3 trial length. Comparing within phase keeps phase mix from driving the result.

**Choosing k:** the k with the highest silhouette score from 3 to 6 is used: k = 3 (0.54; `output/duration_k_selection.csv`). k = 2 scores higher but only splits cancer from everything else.

| Segment | Areas | Median Phase 2 | Median Phase 3 | Growth in starts | Median sponsors since 2020 | Ended early | Examples |
| --- | --- | --- | --- | --- | --- | --- | --- |
| Short trials | 42 | 1.1 years | 1.8 years | -10% | 44 | 10% | Type 2 diabetes, hypertension, asthma, COPD, psoriasis |
| Medium-length trials | 19 | 2.2 years | 3.4 years | +36% | 56 | 18% | Colorectal, prostate and pancreatic cancer; HIV; Alzheimer's disease; multiple sclerosis |
| Long trials | 18 | 3.2 years | 4.8 years | +37% | 130 | 22% | Non-small cell lung, breast and ovarian cancer; multiple myeloma; melanoma |

**Reading it:** long trials are mostly cancers, where trials run until enough patients progress or die; short trials are chronic conditions measured on quick markers such as blood sugar or blood pressure. The dashboard plots each area's Phase 3 length against growth in trial starts, with bubble size showing crowding, and against the share of trials ended early (terminated, withdrawn or suspended). Growth, crowding and early endings are context, not clustering features. The longest-trial areas are the most crowded and still growing, and they end early about twice as often as short-trial areas (correlation 0.8 between Phase 3 length and share ended early). Part of that link is mechanical: a longer trial has more time in which to be stopped. Obesity is the outlier: short trials and the fastest growth (+369%).

## Disease-area map (K-means clustering)

`disease_area_clustering.py` groups the 83 disease areas with 100 or more trials into five segments that show where development is crowded, growing, mature or fading: a white-space view for strategy work.

**Preparing the areas:** spelling variants are merged (for example four spellings of non-small cell lung cancer become one area). Labels that are not diseases ("Solid Tumor", "Pharmacokinetics", "Safety") and catch-all labels ("Lymphoma", "Leukemia", "Lung cancer (unspecified)", "Diabetes (unspecified)") are dropped. A trial that lists several conditions counts once in each area. COVID-19 is excluded as a pandemic outlier: its trial starts grew by orders of magnitude and it would form a cluster of one.

**Features (6, standardized):** size (log trial count), growth in trial starts (2020-2025 vs 2014-2019, log scale), late-phase share, biologic share, crowding (log of distinct sponsors starting trials since 2020) and median trial duration.

**Choosing k:** k = 5 is fixed because it separates the growing-but-less-crowded segment that a strategy team acts on; it also scores the highest silhouette in this snapshot (0.36; `output/disease_area_k_selection.csv`). Separation is moderate: disease areas sit on a continuum, so the segments are a map and conclusions rest on each area's own numbers.

| Segment | Areas | Avg growth | Avg sponsors since 2020 | Notable areas |
| --- | --- | --- | --- | --- |
| Crowded and hot | 21 | +41% | 176 | Small cell lung cancer (+122%), lupus (+112%), pancreatic cancer (+88%), colorectal cancer (+71%) |
| Less crowded, growing (white-space candidates) | 13 | +58% | 43 | Endometrial cancer (+181%), cervical cancer (+158%), esophageal cancer (+138%), IPF (+114%) |
| Large and mature | 31 | -3% | 76 | Obesity (+369%), atopic dermatitis (+51%), dry eye (+30%), macular disease (+29%) |
| Fading | 13 | -52% | 13 | Hepatitis C (-94%), anemia (-69%), acne vulgaris (-68%), ADHD (-65%) |
| Vaccines and biologics | 5 | -22% | 19 | Herpes zoster (+18%), influenza (-10%), tetanus, poliomyelitis |

**Reading it:** segments describe each group's average, so individual areas can differ. Obesity grew 369% but clusters with large, mature metabolic areas because its trials look like theirs (short, late stage); it is a breakout inside a mature segment. In the white-space segment, the candidates are the members that are actually growing, not every member.

## Country development profiles (K-means clustering)

`country_clustering.py` groups the 27 countries with 150 or more trials (by first listed location) by the role they play in drug development.

**Features (4, standardized):** growth in trial starts (2020-2025 vs 2014-2019), early-phase share (Phase 1 or 1/2), late-phase share (Phase 3 or 2/3) and the share of trials run by home sponsors (sponsors that run at least half of all their trials in that country).

**Choosing k:** the k with the highest silhouette score from 3 to 6 is used: k = 4 (0.34; `output/country_k_selection.csv`). Separation is moderate; the early-phase hub group is the loosest.

| Segment | Countries | Avg growth | Early phase | Late phase | Run by home sponsors | Members |
| --- | --- | --- | --- | --- | --- | --- |
| Growing home-grown markets | 7 | +43% | 37% | 26% | 66% | United States, China, South Korea, India, Taiwan, Spain, Mexico |
| Mature hubs losing share | 12 | -32% | 28% | 28% | 20% | Japan, Germany, Belgium, France, Canada, Austria, Italy, Denmark, Bulgaria, Czechia, Finland, Switzerland |
| Early-phase hubs | 5 | -8% | 55% | 10% | 32% | Australia, United Kingdom, Netherlands, Israel, Sweden |
| Late-stage trial sites | 3 | +1% | 13% | 55% | 38% | Brazil, Russia, Argentina |

Because country is the first listed location, multinational trials count once; treat the segments as directional.

## Oncology shift among the largest sponsors

`portfolio_clustering.py` maps each trial's primary condition to one of ten therapeutic areas and tracks the share of trial starts in oncology for the 20 largest sponsors with 30 or more trials in both 2010-2015 and 2020-2025. Merck moved furthest into oncology (16% to 51%); Genentech, Eli Lilly and Sanofi moved furthest away. The script also writes a K-means grouping of sponsors by therapeutic-area mix (`output/portfolio_clusters.csv`).

## Other outputs

`sponsor_clustering.py` still writes the earlier sponsor segments (`output/sponsor_clusters.csv`, 278 sponsors in 8 behavior-based segments, silhouette 0.20). They are no longer shown on the dashboard because the groups overlap heavily.

## Method notes

- Intervention type is parsed from labeled prefixes in the `Interventions` field (for example `DRUG:` and `BIOLOGICAL:`).
- Country comes from the first listed location, so multinational trials are counted once. Treat country counts as directional.
- Obvious condition synonyms are merged (for example the two spellings of type 2 diabetes).
- Duration uses parsed start and completion dates, including partial dates. When a start date is missing, the first-posted date is used as a proxy.

## Caveats

- This is a registry-based landscape, not a full commercial pipeline database.
- Results are only as clean as the source labels in ClinicalTrials.gov.

## Refreshing the data

The **Refresh ClinicalTrials.gov data** workflow (`.github/workflows/refresh-data.yml`) rebuilds everything from the live registry. Start it from the repository's **Actions** tab with **Run workflow**. It:

1. downloads the full registry through the official ClinicalTrials.gov API v2 (`fetch_ctgov.py`, CSV format, same columns as the website export),
2. checks the download is complete,
3. reruns `build_clinical_trials_landscape.py` and the analysis scripts (`duration_clustering.py`, `disease_area_clustering.py`, `country_clustering.py`, `portfolio_clustering.py` and `sponsor_clustering.py`),
4. commits the refreshed files in `output/`. Render then redeploys the dashboard.

The registry's data date is saved in `output/data_snapshot.json` and shown on the dashboard. The numbers in this README describe the December 3, 2026 snapshot.

## Run it locally

1. Download the registry: `python3 fetch_ctgov.py` (writes `raw/ctg-studies.csv`, about 420 MB, not committed).
2. Install dependencies: `pip install -r requirements.txt`
3. Build the cleaned tables and charts: `python3 build_clinical_trials_landscape.py`
4. Build the analyses: `python3 duration_clustering.py`, `python3 disease_area_clustering.py`, `python3 country_clustering.py`, `python3 portfolio_clustering.py` and `python3 sponsor_clustering.py`
5. Launch the dashboard: `python3 dashboard.py`

Outputs are written to `output/`, including the cleaned trial table, summary tables by year, country, condition, phase and intervention, `summary.json` and the clustering results.

## Tools

Python (pandas, scikit-learn, Plotly, Dash), GitHub Actions and Render. Built with AI-assisted coding (OpenAI Codex and Claude) under the direction of Gunjan Ohri.
