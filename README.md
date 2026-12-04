# Industry-Sponsored Clinical Trials Landscape

**Live dashboard:** https://clinical-trials-landscape-dashboard.onrender.com/

An interactive Dash dashboard that turns the full ClinicalTrials.gov registry (614,613 records, data as of December 3, 2026) into a clean, filterable view of industry-sponsored drug development from 2000 to 2026: where trials run, which diseases draw the most activity, how the phase and intervention mix shifts over time and how long trials take. Two K-means analyses segment the sponsors and the disease areas.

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
- A disease-area map and sponsor segments from K-means clustering (below)
- A searchable trial table with direct links to each ClinicalTrials.gov record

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

## Sponsor segments (K-means clustering)

`sponsor_clustering.py` groups the 278 sponsors with 30 or more trials into behavior-based segments.

**Features (11, standardized):** portfolio size (log trial count), share of early-phase, Phase 2, late-phase (Phase 3 or 2/3) and Phase 4 trials, share of biologic or genetic interventions, median trial duration, share of US-led trials, share ended early (terminated, withdrawn or suspended), share started since 2018 and concentration in the sponsor's top condition.

**Choosing k:** K-means is fit for k = 2 to 10 (`n_init` = 20, fixed random seed) and the k with the highest silhouette score is used: k = 8 in this snapshot (0.20). Separation is modest, which is typical for portfolio data where sponsors sit on a continuum; segments are best read as archetypes, not hard boundaries.

| Segment | Sponsors | What sets it apart | Largest examples |
| --- | --- | --- | --- |
| Fast-growing ex-US developers | 59 | Only 7% US-led; 89% of trials started since 2018 | Jiangsu HengRui, Chia Tai Tianqing, Chong Kun Dang, Qilu, Innovent |
| Mixed mid-size portfolios | 52 | 36% Phase 2 and 40% late phase; no single standout trait | Ferring, Jazz, Alexion, AbbVie (prior sponsor Abbott), Actelion |
| Late-stage and lifecycle sponsors | 49 | 48% of trials in Phase 3 or 2/3 | Lundbeck, Kyowa Kirin, Merck KGaA, Otsuka, Hanmi |
| Large diversified pharma | 41 | About 665 trials each on average; spread across diseases | GSK, Novartis, AstraZeneca, Pfizer, Merck |
| US-centric long-trial developers, high early termination | 36 | 87% US-led; 3.2-year median duration; 29% ended early | Celgene, Incyte, Millennium, MedImmune, Astellas |
| Focused specialists with short trials | 21 | 37% of trials in one top condition; 0.9-year median duration | Novo Nordisk, Vertex, ViiV Healthcare, LEO Pharma, Chiesi |
| Vaccine and biologics specialists | 17 | 82% biologic interventions | Sanofi Pasteur, Novartis Vaccines, CSL Behring, Moderna, Baxalta |
| Post-approval (Phase 4) sponsors | 3 | 89% Phase 4 trials | China National Biotec Group, Innovative Medical, Janssen Korea |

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
3. reruns `build_clinical_trials_landscape.py`, `sponsor_clustering.py` and `disease_area_clustering.py`,
4. commits the refreshed files in `output/`. Render then redeploys the dashboard.

The registry's data date is saved in `output/data_snapshot.json` and shown on the dashboard. The numbers in this README describe the December 3, 2026 snapshot.

## Run it locally

1. Download the registry: `python3 fetch_ctgov.py` (writes `raw/ctg-studies.csv`, about 420 MB, not committed).
2. Install dependencies: `pip install -r requirements.txt`
3. Build the cleaned tables and charts: `python3 build_clinical_trials_landscape.py`
4. Build the disease-area map: `python3 disease_area_clustering.py`
5. Build the sponsor segments: `python3 sponsor_clustering.py`
6. Launch the dashboard: `python3 dashboard.py`

Outputs are written to `output/`, including the cleaned trial table, summary tables by year, country, condition, phase and intervention, `summary.json` and the clustering results.

## Tools

Python (pandas, scikit-learn, Plotly, Dash), GitHub Actions and Render. Built with AI-assisted coding (OpenAI Codex and Claude) under the direction of Gunjan Ohri.
