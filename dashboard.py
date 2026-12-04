from __future__ import annotations

import json
import os
from pathlib import Path

import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
from dash import Dash, Input, Output, dash_table, dcc, html

from build_clinical_trials_landscape import (
    INACTIVE_STATUSES,
    INTERVENTION_PRIORITY,
    build_clean_dataset,
    validate_columns,
)


BASE_DIR = Path(__file__).resolve().parent
RAW_DATA_PATH = BASE_DIR / "raw" / "ctg-studies.csv"
OUTPUT_DIR = BASE_DIR / "output"
DASHBOARD_DATA_PATH = OUTPUT_DIR / "dashboard_trials.csv"
CLEANED_DATA_PATH = OUTPUT_DIR / "cleaned_industry_trials.csv"
SUMMARY_PATH = OUTPUT_DIR / "summary.json"
DEFAULT_START_YEAR = 2000
DEFAULT_END_YEAR = 2026
CHART_HEIGHT = 360

PALETTE = {
    "navy_dark": "#19327a",
    "navy": "#1d4ed8",
    "navy_light": "#7ea6ff",
    "navy_pale": "#d7e5ff",
    "teal_dark": "#115e59",
    "teal": "#0f766e",
    "teal_light": "#68b8b0",
    "teal_pale": "#d8f1ee",
    "ink": "#172033",
    "muted": "#64748b",
    "paper": "#fffdf9",
    "line": "#d8d2c6",
}

PHASE_COLOR_SEQUENCE = [
    PALETTE["navy_dark"],
    PALETTE["navy"],
    PALETTE["navy_light"],
    PALETTE["teal_dark"],
    PALETTE["teal"],
    PALETTE["teal_light"],
    PALETTE["navy_pale"],
]

COUNTRY_COLOR_SEQUENCE = [
    PALETTE["navy_dark"],
    PALETTE["teal_dark"],
    PALETTE["navy"],
    PALETTE["teal"],
    PALETTE["navy_light"],
    PALETTE["teal_light"],
]

PHASE_ORDER = [
    "EARLY_PHASE1",
    "PHASE1",
    "PHASE1|PHASE2",
    "PHASE2",
    "PHASE2|PHASE3",
    "PHASE3",
    "PHASE4",
]

PHASE_LABELS = {
    "EARLY_PHASE1": "Early P1",
    "PHASE1": "Phase 1",
    "PHASE1|PHASE2": "Phase 1/2",
    "PHASE2": "Phase 2",
    "PHASE2|PHASE3": "Phase 2/3",
    "PHASE3": "Phase 3",
    "PHASE4": "Phase 4",
}


def load_project_summary() -> dict[str, object]:
    if not SUMMARY_PATH.exists():
        return {}
    return json.loads(SUMMARY_PATH.read_text(encoding="utf-8"))


def load_dashboard_dataset() -> tuple[pd.DataFrame | None, str | None]:
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

    if DASHBOARD_DATA_PATH.exists():
        df = pd.read_csv(DASHBOARD_DATA_PATH)
        return prepare_dashboard_dataset(df), None

    if CLEANED_DATA_PATH.exists():
        df = pd.read_csv(CLEANED_DATA_PATH)
        return prepare_dashboard_dataset(df), None

    if RAW_DATA_PATH.exists():
        raw_df = pd.read_csv(RAW_DATA_PATH)
        validate_columns(raw_df)
        comparable = build_clean_dataset(
            raw_df,
            start_year=DEFAULT_START_YEAR,
            end_year=DEFAULT_END_YEAR,
            include_inactive=True,
        )
        comparable.to_csv(DASHBOARD_DATA_PATH, index=False)
        return prepare_dashboard_dataset(comparable), None

    return None, (
        "No dataset found yet. Place the ClinicalTrials.gov export at "
        f"{RAW_DATA_PATH} or run the analysis script to generate "
        f"{DASHBOARD_DATA_PATH}."
    )


def prepare_dashboard_dataset(df: pd.DataFrame) -> pd.DataFrame:
    work = df.copy()

    for column in ("Start Date Parsed", "Completion Date Parsed"):
        if column in work.columns:
            work[column] = pd.to_datetime(work[column], errors="coerce")

    for column in ("Start Year", "Completion Year"):
        if column in work.columns:
            work[column] = pd.to_numeric(work[column], errors="coerce").astype("Int64")
        else:
            work[column] = pd.Series(pd.NA, index=work.index, dtype="Int64")

    for column in ("Duration (months)", "Duration (years)", "Enrollment"):
        if column in work.columns:
            work[column] = pd.to_numeric(work[column], errors="coerce")
        else:
            work[column] = pd.NA

    work["Country"] = work["Country"].fillna("Unspecified")
    work["Intervention_Type"] = work["Intervention_Type"].fillna("Unspecified")
    work["Phases"] = work["Phases"].fillna("Unspecified")
    work["Sponsor"] = work["Sponsor"].fillna("Unspecified")
    work["Normalized_Conditions"] = work["Normalized_Conditions"].fillna("")
    work["Primary_Condition"] = work["Primary_Condition"].fillna("")
    work["Condition_List"] = work["Normalized_Conditions"].str.split("|", regex=False)
    work["Primary_Condition_Label"] = work["Primary_Condition"].where(
        work["Primary_Condition"].str.strip().ne(""),
        work["Condition_List"].str[0],
    )
    work["Primary_Condition_Label"] = work["Primary_Condition_Label"].fillna("Unspecified")
    work["Study URL"] = work["NCT Number"].map(
        lambda nct: f"https://clinicaltrials.gov/study/{nct}"
    )
    work["Condition_Search_Text"] = work["Normalized_Conditions"].str.lower()
    work["Is_Inactive"] = work["Study Status"].isin(INACTIVE_STATUSES)
    work["Status_Group"] = work["Is_Inactive"].map(
        lambda value: "Inactive" if value else "Active or ongoing"
    )

    return work


def explode_conditions(df: pd.DataFrame) -> pd.DataFrame:
    exploded = df.assign(
        Condition=df["Normalized_Conditions"].fillna("").str.split("|", regex=False)
    ).explode("Condition")
    exploded["Condition"] = exploded["Condition"].fillna("").str.strip()
    exploded = exploded[exploded["Condition"].ne("")]
    return exploded


def build_empty_figure(message: str) -> go.Figure:
    fig = go.Figure()
    fig.add_annotation(
        x=0.5,
        y=0.5,
        text=message,
        xref="paper",
        yref="paper",
        showarrow=False,
        font={"size": 16, "color": PALETTE["muted"]},
    )
    fig.update_layout(
        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor="rgba(0,0,0,0)",
        margin={"l": 24, "r": 24, "t": 56, "b": 24},
        xaxis={"visible": False},
        yaxis={"visible": False},
    )
    return fig


def style_figure(fig: go.Figure, title: str) -> go.Figure:
    fig.update_layout(
        title={"text": title, "x": 0.02, "xanchor": "left"},
        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor="rgba(0,0,0,0)",
        font={"family": "Aptos, Segoe UI, Helvetica Neue, Arial, sans-serif", "color": PALETTE["ink"]},
        title_font={"size": 18},
        margin={"l": 24, "r": 24, "t": 64, "b": 28},
        legend={
            "orientation": "h",
            "yanchor": "bottom",
            "y": 1.02,
            "xanchor": "left",
            "x": 0,
            "title": {"text": ""},
        },
    )
    fig.update_xaxes(
        gridcolor="rgba(100, 116, 139, 0.12)",
        zeroline=False,
        linecolor="rgba(23, 32, 51, 0.16)",
    )
    fig.update_yaxes(
        gridcolor="rgba(100, 116, 139, 0.12)",
        zeroline=False,
        linecolor="rgba(23, 32, 51, 0.16)",
    )
    return fig


def format_stat(value: float | int | str | None, *, digits: int = 1) -> str:
    if value is None or pd.isna(value):
        return "N/A"
    if isinstance(value, str):
        return value
    if isinstance(value, int):
        return f"{value:,}"
    if float(value).is_integer():
        return f"{int(value):,}"
    return f"{value:,.{digits}f}"


def top_label(series: pd.Series, fallback: str = "N/A") -> str:
    counts = series.dropna().astype(str).value_counts()
    return counts.index[0] if not counts.empty else fallback


def ordered_phases(values: list[str]) -> list[str]:
    known = [phase for phase in PHASE_ORDER if phase in values]
    remaining = sorted(phase for phase in values if phase not in known)
    return known + remaining


def phase_label(phase: str) -> str:
    return PHASE_LABELS.get(phase, phase.replace("|", "/").title())


def filter_trials(
    df: pd.DataFrame,
    year_range: list[int] | tuple[int, int],
    countries: list[str] | None,
    phases: list[str] | None,
    intervention_types: list[str] | None,
    condition_query: str | None,
    include_inactive: bool,
) -> pd.DataFrame:
    filtered = df.copy()

    start_year, end_year = year_range
    filtered = filtered[
        filtered["Start Year"].between(start_year, end_year, inclusive="both")
    ].copy()

    if not include_inactive:
        filtered = filtered[~filtered["Is_Inactive"]].copy()

    if countries:
        filtered = filtered[filtered["Country"].isin(countries)].copy()
    if phases:
        filtered = filtered[filtered["Phases"].isin(phases)].copy()
    if intervention_types:
        filtered = filtered[
            filtered["Intervention_Type"].isin(intervention_types)
        ].copy()
    if condition_query:
        query = condition_query.strip().lower()
        if query:
            filtered = filtered[
                filtered["Condition_Search_Text"].str.contains(query, regex=False)
            ].copy()

    return filtered


def build_trial_trend_figure(filtered: pd.DataFrame) -> go.Figure:
    if filtered.empty:
        return build_empty_figure("No trials match the selected filters.")

    yearly = (
        filtered.groupby("Start Year")
        .size()
        .reset_index(name="Trial Count")
        .sort_values("Start Year")
    )
    fig = px.area(
        yearly,
        x="Start Year",
        y="Trial Count",
        markers=True,
        color_discrete_sequence=[PALETTE["navy"]],
    )
    fig.update_traces(
        line={"width": 3},
        fillcolor="rgba(29, 78, 216, 0.16)",
        hovertemplate="Start Year %{x}<br>Trials %{y}<extra></extra>",
    )
    return style_figure(fig, "Trial Starts by Year")


def build_phase_mix_figure(filtered: pd.DataFrame) -> go.Figure:
    if filtered.empty:
        return build_empty_figure("No phase mix available for the current filter set.")

    mix = (
        filtered.groupby(["Start Year", "Phases"])
        .size()
        .unstack(fill_value=0)
        .sort_index()
    )
    ordered_columns = [phase for phase in PHASE_ORDER if phase in mix.columns]
    remaining = [phase for phase in mix.columns if phase not in ordered_columns]
    mix = mix[ordered_columns + remaining]
    display_columns = [phase_label(phase) for phase in mix.columns]
    phase_mix_display = mix.copy()
    phase_mix_display.columns = display_columns

    fig = px.bar(
        phase_mix_display.reset_index(),
        x="Start Year",
        y=display_columns,
        color_discrete_sequence=PHASE_COLOR_SEQUENCE,
    )
    fig.update_layout(barmode="stack")
    fig = style_figure(fig, "Phase Mix by Start Year")
    fig.update_xaxes(tickangle=-45, automargin=True, tickfont={"size": 10})
    fig.update_layout(
        margin={"l": 24, "r": 132, "t": 64, "b": 88},
        legend={
            "orientation": "v",
            "yanchor": "top",
            "y": 1,
            "xanchor": "left",
            "x": 1.02,
            "font": {"size": 11},
            "title": {"text": "Phase"},
        },
    )
    return fig


def build_top_countries_figure(filtered: pd.DataFrame) -> go.Figure:
    if filtered.empty:
        return build_empty_figure("No country distribution available for the current filters.")

    specified = filtered.loc[filtered["Country"].ne("Unspecified")].copy()
    if specified.empty:
        return build_empty_figure("No specified country values are available for the selected rows.")

    top_countries = (
        specified["Country"]
        .value_counts()
        .head(5)
        .index
        .tolist()
    )

    country_trend = (
        specified[specified["Country"].isin(top_countries)]
        .groupby(["Start Year", "Country"])
        .size()
        .reset_index(name="Trial Count")
        .sort_values(["Start Year", "Trial Count"], ascending=[True, False])
    )
    if country_trend.empty:
        return build_empty_figure("No country trend is available for the selected rows.")

    fig = px.line(
        country_trend,
        x="Start Year",
        y="Trial Count",
        color="Country",
        markers=True,
        color_discrete_sequence=COUNTRY_COLOR_SEQUENCE,
        category_orders={"Country": top_countries},
    )
    fig.update_traces(line={"width": 3}, marker={"size": 7})
    fig.update_xaxes(dtick=1, tickmode="linear", tickangle=-45, automargin=True)
    fig.update_yaxes(title="Trial count")
    fig = style_figure(fig, "Leading Countries by Trial Starts")
    fig.update_layout(
        margin={"l": 24, "r": 150, "t": 64, "b": 88},
        legend={
            "orientation": "v",
            "yanchor": "top",
            "y": 1,
            "xanchor": "left",
            "x": 1.02,
            "font": {"size": 11},
            "title": {"text": "Country"},
        },
    )
    return fig


def build_top_conditions_figure(filtered: pd.DataFrame) -> go.Figure:
    if filtered.empty:
        return build_empty_figure("No condition distribution available for the current filters.")

    condition_counts = (
        explode_conditions(filtered)["Condition"]
        .value_counts()
        .head(10)
        .sort_values()
        .rename_axis("Condition")
        .reset_index(name="Trial Count")
    )
    if condition_counts.empty:
        return build_empty_figure("No normalized conditions are available for these rows.")

    fig = px.bar(
        condition_counts,
        x="Trial Count",
        y="Condition",
        orientation="h",
        color="Trial Count",
        color_continuous_scale=[PALETTE["navy_pale"], PALETTE["navy_dark"]],
    )
    fig.update_coloraxes(showscale=False)
    return style_figure(fig, "Most Frequent Conditions")


def build_top_sponsors_figure(filtered: pd.DataFrame) -> go.Figure:
    if filtered.empty:
        return build_empty_figure("No sponsor distribution available for the current filters.")

    sponsor_counts = (
        filtered["Sponsor"]
        .dropna()
        .astype(str)
        .str.strip()
        .loc[lambda s: s.ne("") & s.ne("Unspecified")]
        .value_counts()
        .head(10)
        .sort_values()
        .rename_axis("Sponsor")
        .reset_index(name="Trial Count")
    )
    if sponsor_counts.empty:
        return build_empty_figure("No sponsor values are available for the selected rows.")

    fig = px.bar(
        sponsor_counts,
        x="Trial Count",
        y="Sponsor",
        orientation="h",
        color="Trial Count",
        color_continuous_scale=[PALETTE["teal_pale"], PALETTE["teal_dark"]],
    )
    fig.update_coloraxes(showscale=False)
    return style_figure(fig, "Top Sponsors by Trial Count")


def build_duration_figure(filtered: pd.DataFrame) -> go.Figure:
    duration = filtered.dropna(subset=["Duration (years)"]).copy()
    duration = duration[duration["Duration (years)"].between(0, 20, inclusive="both")]
    if duration.empty:
        return build_empty_figure("No usable duration values are available for the selected rows.")

    ordered_phases = [phase for phase in PHASE_ORDER if phase in duration["Phases"].unique()]
    remaining = [phase for phase in duration["Phases"].unique() if phase not in ordered_phases]
    ordered_phase_labels = [phase_label(phase) for phase in ordered_phases + remaining]
    duration["Phase Label"] = duration["Phases"].map(phase_label)

    fig = px.box(
        duration,
        x="Phase Label",
        y="Duration (years)",
        category_orders={"Phase Label": ordered_phase_labels},
        color="Phase Label",
        color_discrete_sequence=PHASE_COLOR_SEQUENCE,
        points=False,
    )
    fig.update_yaxes(title="Duration (years)")
    fig.update_xaxes(title="")
    return style_figure(fig, "Duration by Trial Phase")


def build_table_rows(filtered: pd.DataFrame) -> list[dict[str, object]]:
    display = filtered.sort_values(
        by=["Start Year", "Study Title"],
        ascending=[False, True],
    ).head(250)

    if display.empty:
        return []

    display = display.assign(
        NCT_Link=display["NCT Number"].map(
            lambda nct: f"[{nct}](https://clinicaltrials.gov/study/{nct})"
        ),
        Duration_Years=display["Duration (years)"].round(1),
    )

    columns = [
        "NCT_Link",
        "Study Title",
        "Study Status",
        "Sponsor",
        "Primary_Condition_Label",
        "Country",
        "Phases",
        "Intervention_Type",
        "Start Year",
        "Completion Year",
        "Duration_Years",
    ]
    return display[columns].rename(
        columns={
            "NCT_Link": "NCT Number",
            "Primary_Condition_Label": "Condition",
            "Duration_Years": "Duration (years)",
        }
    ).to_dict(orient="records")


def build_year_marks(min_year: int, max_year: int) -> dict[int, str]:
    marks: dict[int, str] = {}
    for year in range(min_year, max_year + 1):
        if year == min_year or year == max_year or year % 5 == 0:
            marks[year] = str(year)
    return marks


TRIALS_DF, LOAD_ERROR = load_dashboard_dataset()
PROJECT_SUMMARY = load_project_summary()
SNAPSHOT_PATH = OUTPUT_DIR / "data_snapshot.json"
DATA_AS_OF = (
    json.loads(SNAPSHOT_PATH.read_text(encoding="utf-8")).get("data_timestamp", "")[:10]
    if SNAPSHOT_PATH.exists()
    else ""
)

if TRIALS_DF is not None and not TRIALS_DF.empty:
    YEAR_MIN = int(TRIALS_DF["Start Year"].min())
    YEAR_MAX = int(TRIALS_DF["Start Year"].max())
    COUNTRY_OPTIONS = sorted(TRIALS_DF["Country"].dropna().unique().tolist())
    PHASE_OPTIONS = ordered_phases(TRIALS_DF["Phases"].dropna().unique().tolist())
    INTERVENTION_OPTIONS = [
        value for value in INTERVENTION_PRIORITY if value in TRIALS_DF["Intervention_Type"].unique()
    ]
else:
    YEAR_MIN = DEFAULT_START_YEAR
    YEAR_MAX = DEFAULT_END_YEAR
    COUNTRY_OPTIONS = []
    PHASE_OPTIONS = []
    INTERVENTION_OPTIONS = INTERVENTION_PRIORITY[:]

RAW_TRIAL_COUNT = PROJECT_SUMMARY.get("raw_trial_count")
COMPARABLE_TRIAL_COUNT = PROJECT_SUMMARY.get("comparable_trial_count")
CLEANED_TRIAL_COUNT = PROJECT_SUMMARY.get("cleaned_trial_count")
INACTIVE_TRIAL_COUNT = PROJECT_SUMMARY.get("inactive_trial_count")
EXCLUDED_TRIAL_COUNT = PROJECT_SUMMARY.get("excluded_trial_count")
EXCLUDED_PCT = PROJECT_SUMMARY.get("excluded_pct")
FILTER_STEPS = PROJECT_SUMMARY.get("filter_steps", [])
app = Dash(__name__)
app.title = "Clinical Trials Landscape Dashboard"
server = app.server


def build_missing_data_layout(message: str) -> html.Div:
    return html.Div(
        className="dashboard-shell",
        children=[
            html.Header(
                className="hero hero-missing",
                children=[
                    html.Div(
                        className="hero-copy",
                        children=[
                            html.P("Clinical trials dashboard"),
                            html.H1("Add the dataset to unlock the dashboard"),
                            html.P(
                                message,
                                className="hero-description",
                            ),
                            html.Code(str(RAW_DATA_PATH)),
                        ],
                    )
                ],
            )
        ],
    )



SEGMENTS_PATH = OUTPUT_DIR / "sponsor_clusters.csv"
SEGMENT_PROFILES_PATH = OUTPUT_DIR / "sponsor_cluster_profiles.csv"


def load_sponsor_segments() -> tuple[pd.DataFrame | None, pd.DataFrame | None]:
    """Load K-means sponsor segments written by sponsor_clustering.py, if present."""
    if not (SEGMENTS_PATH.exists() and SEGMENT_PROFILES_PATH.exists()):
        return None, None
    return pd.read_csv(SEGMENTS_PATH), pd.read_csv(SEGMENT_PROFILES_PATH)


def build_segment_scatter(segments: pd.DataFrame) -> go.Figure:
    fig = px.scatter(
        segments,
        x="share_late_phase",
        y="share_us",
        size="n_trials",
        color="segment",
        hover_name="Sponsor",
        hover_data={
            "n_trials": True,
            "share_early_phase": ":.0%",
            "share_biologic": ":.0%",
            "median_duration_yrs": ":.1f",
            "share_ended_early": ":.0%",
            "share_late_phase": ":.0%",
            "share_us": ":.0%",
            "segment": False,
        },
        size_max=38,
        labels={
            "share_late_phase": "Share of trials in Phase 3 or 2/3",
            "share_us": "Share of trials led from the US",
            "n_trials": "Trials",
        },
    )
    fig.update_xaxes(tickformat=".0%")
    fig.update_yaxes(tickformat=".0%")
    fig = style_figure(fig, "Sponsor segments from K-means clustering (bubble size = trial count)")
    fig.update_layout(legend={"orientation": "h", "y": -0.25, "title": None})
    return fig


def build_segment_section() -> html.Section | None:
    segments, profiles = load_sponsor_segments()
    if segments is None or profiles is None:
        return None
    table = profiles[["segment", "sponsors", "share_early_phase", "share_late_phase", "share_biologic",
                      "median_duration_yrs", "share_us", "share_ended_early", "largest_sponsors"]].copy()
    for col in ["share_early_phase", "share_late_phase", "share_biologic", "share_us", "share_ended_early"]:
        table[col] = (table[col] * 100).round(0).astype(int).astype(str) + "%"
    table["median_duration_yrs"] = table["median_duration_yrs"].round(1)
    table = table.sort_values("sponsors", ascending=False)
    columns = [
        ("segment", "Segment"), ("sponsors", "Sponsors"), ("share_early_phase", "Early phase"),
        ("share_late_phase", "Late phase"), ("share_biologic", "Biologic"), ("median_duration_yrs", "Median duration (yrs)"),
        ("share_us", "US-led"), ("share_ended_early", "Ended early"), ("largest_sponsors", "Largest sponsors"),
    ]
    return html.Section(
        className="panel table-panel",
        children=[
            html.Div(
                className="panel-heading",
                children=[
                    html.H2("Sponsor segments (K-means clustering)"),
                    html.P(
                        f"{len(segments)} sponsors with 30+ trials, clustered on 11 standardized portfolio features: "
                        "size, phase mix, biologic share, median trial duration, US share, share ended early, "
                        "share started since 2018 and disease concentration. k was chosen by silhouette score "
                        "(see output/kmeans_k_selection.csv). Segments describe portfolio behavior, not quality."
                    ),
                ],
            ),
            dcc.Graph(figure=build_segment_scatter(segments), style={"height": 520}),
            dash_table.DataTable(
                columns=[{"name": label, "id": col} for col, label in columns],
                data=table.to_dict("records"),
                style_as_list_view=True,
                style_table={"overflowX": "auto"},
                style_cell={
                    "fontFamily": "Aptos, Segoe UI, Helvetica Neue, Arial, sans-serif",
                    "fontSize": "14px",
                    "padding": "10px 12px",
                    "textAlign": "left",
                    "whiteSpace": "normal",
                    "height": "auto",
                    "backgroundColor": "rgba(255, 253, 249, 0.96)",
                    "color": PALETTE["ink"],
                    "border": "none",
                },
                style_header={"backgroundColor": "#efe9dd", "fontWeight": "700", "color": PALETTE["ink"]},
            ),
        ],
    )


AREA_CLUSTERS_PATH = OUTPUT_DIR / "disease_area_clusters.csv"
AREA_PROFILES_PATH = OUTPUT_DIR / "disease_area_cluster_profiles.csv"
AREA_SEGMENT_COLORS = {
    "Crowded and hot": "#c2410c",
    "Less crowded, growing (white-space candidates)": "#0f766e",
    "Large and mature": "#1d4ed8",
    "Fading": "#64748b",
    "Vaccines and biologics": "#7c3aed",
}


def build_disease_area_section() -> html.Section | None:
    """Disease-area map from disease_area_clustering.py: growth vs crowding, colored by K-means segment."""
    if not (AREA_CLUSTERS_PATH.exists() and AREA_PROFILES_PATH.exists()):
        return None
    areas = pd.read_csv(AREA_CLUSTERS_PATH)
    profiles = pd.read_csv(AREA_PROFILES_PATH)
    areas["Growth (%)"] = ((2 ** areas["growth"]) - 1) * 100
    breakout = ""
    if "Obesity" in set(areas["Disease area"]):
        ob = areas.loc[areas["Disease area"] == "Obesity"].iloc[0]
        breakout = (
            f" (for example, obesity grew {ob['Growth (%)']:.0f}% but clusters with the "
            f"{ob['segment'].lower()} segment)"
        )
    fig = px.scatter(
        areas,
        x="recent_sponsors",
        y="Growth (%)",
        size="n_trials",
        color="segment",
        color_discrete_map=AREA_SEGMENT_COLORS,
        hover_name="Disease area",
        hover_data={
            "n_trials": True,
            "recent_sponsors": True,
            "Growth (%)": ":.0f",
            "share_late_phase": ":.0%",
            "share_biologic": ":.0%",
            "median_duration_yrs": ":.1f",
            "segment": False,
        },
        log_x=True,
        size_max=40,
        labels={
            "recent_sponsors": "Distinct sponsors starting trials 2020-2025 (log scale)",
            "n_trials": "Trials",
            "share_late_phase": "Late phase",
            "share_biologic": "Biologic",
            "median_duration_yrs": "Median duration (yrs)",
        },
    )
    fig.add_hline(y=0, line_width=1, line_color=PALETTE["muted"])
    fig.update_yaxes(ticksuffix="%", title="Growth in trial starts, 2020-2025 vs 2014-2019")
    fig.update_xaxes(tickvals=[5, 10, 20, 50, 100, 200, 400], ticktext=["5", "10", "20", "50", "100", "200", "400"])
    fig = style_figure(fig, "Disease-area map: growth vs crowding, colored by K-means segment")
    fig.update_layout(legend={"orientation": "h", "y": -0.25, "title": None})

    table = profiles[["segment", "areas", "growth_pct", "recent_sponsors", "share_late_phase",
                      "share_biologic", "median_duration_yrs", "largest_areas", "fastest_growing"]].copy()
    table["growth_pct"] = table["growth_pct"].round(0).astype(int).map(lambda v: f"{v:+d}%")
    table["recent_sponsors"] = table["recent_sponsors"].round(0).astype(int)
    for col in ["share_late_phase", "share_biologic"]:
        table[col] = (table[col] * 100).round(0).astype(int).astype(str) + "%"
    table["median_duration_yrs"] = table["median_duration_yrs"].round(1)
    columns = [
        ("segment", "Segment"), ("areas", "Disease areas"), ("growth_pct", "Avg growth"),
        ("recent_sponsors", "Avg sponsors 2020-25"), ("share_late_phase", "Late phase"),
        ("share_biologic", "Biologic"), ("median_duration_yrs", "Median duration (yrs)"),
        ("largest_areas", "Largest areas"), ("fastest_growing", "Fastest growing"),
    ]
    return html.Section(
        className="panel table-panel",
        children=[
            html.Div(
                className="panel-heading",
                children=[
                    html.H2("Disease-area map (K-means clustering)"),
                    html.P(
                        f"{len(areas)} disease areas with 100+ trials, clustered on six standardized features: size, "
                        "growth in trial starts (2020-2025 vs 2014-2019), late-phase share, biologic share, number of "
                        "sponsors active since 2020 and median trial duration. COVID-19 is excluded as a pandemic outlier. "
                        f"Segments describe each group's average; individual areas can differ{breakout}."
                    ),
                ],
            ),
            dcc.Graph(figure=fig, style={"height": 560}),
            dash_table.DataTable(
                columns=[{"name": label, "id": col} for col, label in columns],
                data=table.to_dict("records"),
                style_as_list_view=True,
                style_table={"overflowX": "auto"},
                style_cell={
                    "fontFamily": "Aptos, Segoe UI, Helvetica Neue, Arial, sans-serif",
                    "fontSize": "14px",
                    "padding": "10px 12px",
                    "textAlign": "left",
                    "whiteSpace": "normal",
                    "height": "auto",
                    "backgroundColor": "rgba(255, 253, 249, 0.96)",
                    "color": PALETTE["ink"],
                    "border": "none",
                },
                style_header={"backgroundColor": "#efe9dd", "fontWeight": "700", "color": PALETTE["ink"]},
            ),
        ],
    )


def build_kmeans_table(table: pd.DataFrame, columns: list[tuple[str, str]]) -> dash_table.DataTable:
    return dash_table.DataTable(
        columns=[{"name": label, "id": col} for col, label in columns],
        data=table.to_dict("records"),
        style_as_list_view=True,
        style_table={"overflowX": "auto"},
        style_cell={
            "fontFamily": "Aptos, Segoe UI, Helvetica Neue, Arial, sans-serif",
            "fontSize": "14px",
            "padding": "10px 12px",
            "textAlign": "left",
            "whiteSpace": "normal",
            "height": "auto",
            "backgroundColor": "rgba(255, 253, 249, 0.96)",
            "color": PALETTE["ink"],
            "border": "none",
        },
        style_header={"backgroundColor": "#efe9dd", "fontWeight": "700", "color": PALETTE["ink"]},
    )


PORTFOLIO_SHIFT_PATH = OUTPUT_DIR / "portfolio_oncology_shift.csv"


def build_oncology_shift_chart(shift: pd.DataFrame) -> go.Figure:
    shift = shift.sort_values("change_pts")
    fig = go.Figure()
    for _, row in shift.iterrows():
        color = PALETTE["teal"] if row["change_pts"] >= 0 else "#c2410c"
        fig.add_trace(
            go.Scatter(
                x=[row["early_oncology"], row["recent_oncology"]],
                y=[row["sponsor"], row["sponsor"]],
                mode="lines",
                line={"color": color, "width": 3},
                showlegend=False,
                hoverinfo="skip",
            )
        )
    fig.add_trace(
        go.Scatter(
            x=shift["early_oncology"], y=shift["sponsor"], mode="markers", name="2010-2015",
            marker={"color": PALETTE["line"], "size": 11, "line": {"color": PALETTE["muted"], "width": 1}},
            hovertemplate="%{y}<br>2010-2015: %{x:.0%} oncology<extra></extra>",
        )
    )
    fig.add_trace(
        go.Scatter(
            x=shift["recent_oncology"], y=shift["sponsor"], mode="markers", name="2020-2025",
            marker={"color": PALETTE["navy"], "size": 11},
            customdata=shift["change_pts"],
            hovertemplate="%{y}<br>2020-2025: %{x:.0%} oncology (%{customdata:+.0f} pts)<extra></extra>",
        )
    )
    fig = style_figure(fig, "Oncology shift: share of each large sponsor's trial starts in oncology")
    fig.update_xaxes(tickformat=".0%", range=[-0.02, 0.85], title="Share of trial starts in oncology")
    fig.update_yaxes(title=None)
    return fig


def build_oncology_shift_section() -> html.Section | None:
    """Oncology share of trial starts for the largest sponsors, from portfolio_clustering.py."""
    if not PORTFOLIO_SHIFT_PATH.exists():
        return None
    shift = pd.read_csv(PORTFOLIO_SHIFT_PATH)
    up = shift.sort_values("change_pts", ascending=False).iloc[0]
    down = shift.sort_values("change_pts").iloc[0]
    return html.Section(
        className="panel table-panel",
        children=[
            html.Div(
                className="panel-heading",
                children=[
                    html.H2("Oncology shift among the largest sponsors"),
                    html.P(
                        f"Share of each sponsor's trial starts in oncology, 2010-2015 vs 2020-2025, for the {len(shift)} "
                        f"largest sponsors with 30+ trials in both periods. {up['sponsor']} moved furthest into oncology "
                        f"({up['early_oncology']:.0%} to {up['recent_oncology']:.0%}); {down['sponsor']} moved furthest "
                        f"away ({down['early_oncology']:.0%} to {down['recent_oncology']:.0%}). Oncology here means the "
                        "trial's primary condition is a cancer."
                    ),
                ],
            ),
            dcc.Graph(figure=build_oncology_shift_chart(shift), style={"height": 620}),
        ],
    )


COUNTRY_CLUSTERS_PATH = OUTPUT_DIR / "country_clusters.csv"
COUNTRY_PROFILES_PATH = OUTPUT_DIR / "country_cluster_profiles.csv"
COUNTRY_SEGMENT_COLORS = {
    "Growing home-grown markets": "#0f766e",
    "Mature hubs losing share": "#64748b",
    "Early-phase hubs": "#7c3aed",
    "Late-stage trial sites": "#c2410c",
    "Steady mixed markets": "#1d4ed8",
}


def build_country_section() -> html.Section | None:
    """Country development profiles from country_clustering.py."""
    if not (COUNTRY_CLUSTERS_PATH.exists() and COUNTRY_PROFILES_PATH.exists()):
        return None
    countries = pd.read_csv(COUNTRY_CLUSTERS_PATH)
    profiles = pd.read_csv(COUNTRY_PROFILES_PATH)
    fig = px.scatter(
        countries,
        x="share_early",
        y="share_late",
        size="n_trials",
        color="segment",
        color_discrete_map=COUNTRY_SEGMENT_COLORS,
        text="country",
        hover_name="country",
        hover_data={
            "n_trials": True,
            "growth_pct": ":.0f",
            "share_domestic": ":.0%",
            "share_early": ":.0%",
            "share_late": ":.0%",
            "segment": False,
            "country": False,
        },
        size_max=45,
        labels={
            "share_early": "Share of trials in Phase 1 or 1/2",
            "share_late": "Share of trials in Phase 3 or 2/3",
            "n_trials": "Trials",
            "growth_pct": "Growth 2020-25 vs 2014-19 (%)",
            "share_domestic": "Run by home sponsors",
        },
    )
    fig.update_traces(textposition="top center", textfont={"size": 11})
    fig.update_xaxes(tickformat=".0%")
    fig.update_yaxes(tickformat=".0%")
    fig = style_figure(fig, "Country roles in drug development, colored by K-means segment")
    fig.update_layout(legend={"orientation": "h", "y": -0.2, "title": None})

    table = profiles[["segment", "countries", "trials", "growth_pct", "share_early", "share_late",
                      "share_domestic", "members"]].copy()
    table["growth_pct"] = table["growth_pct"].round(0).astype(int).map(lambda v: f"{v:+d}%")
    for col in ["share_early", "share_late", "share_domestic"]:
        table[col] = (table[col] * 100).round(0).astype(int).astype(str) + "%"
    columns = [
        ("segment", "Segment"), ("countries", "Countries"), ("trials", "Trials"), ("growth_pct", "Avg growth"),
        ("share_early", "Early phase"), ("share_late", "Late phase"), ("share_domestic", "Run by home sponsors"),
        ("members", "Countries in segment"),
    ]
    overall = countries["silhouette"].mean()
    return html.Section(
        className="panel table-panel",
        children=[
            html.Div(
                className="panel-heading",
                children=[
                    html.H2("Country development profiles (K-means clustering)"),
                    html.P(
                        f"{len(countries)} countries with 150+ trials, clustered on four standardized features: growth in "
                        "trial starts (2020-2025 vs 2014-2019), early-phase share, late-phase share and the share of trials "
                        "run by home sponsors (sponsors that run at least half their trials in that country). Country is the "
                        f"first listed trial location. k was chosen by silhouette score (overall {overall:.2f})."
                    ),
                ],
            ),
            dcc.Graph(figure=fig, style={"height": 600}),
            build_kmeans_table(table, columns),
        ],
    )


DURATION_CLUSTERS_PATH = OUTPUT_DIR / "duration_clusters.csv"
DURATION_PROFILES_PATH = OUTPUT_DIR / "duration_cluster_profiles.csv"
DURATION_SEGMENT_COLORS = {
    "Short trials": "#0f766e",
    "Medium-length trials": "#ca8a04",
    "Long trials": "#c2410c",
}


def build_duration_section() -> html.Section | None:
    """Trial length by disease area from duration_clustering.py."""
    import numpy as np

    if not (DURATION_CLUSTERS_PATH.exists() and DURATION_PROFILES_PATH.exists()):
        return None
    areas = pd.read_csv(DURATION_CLUSTERS_PATH)
    profiles = pd.read_csv(DURATION_PROFILES_PATH)
    # Growth runs from about -95% to +370%, so the axis uses the log of the start ratio
    # with tick labels in percent; equal distances mean equal multiples.
    areas["growth_axis"] = np.log2(1 + areas["growth_pct"] / 100)
    areas["label"] = ""
    top = areas.sort_values("n_trials", ascending=False).groupby("segment").head(4).index
    areas.loc[top, "label"] = areas.loc[top, "disease_area"]
    extremes = [areas["growth_axis"].idxmax(), areas["growth_axis"].idxmin()]
    areas.loc[extremes, "label"] = areas.loc[extremes, "disease_area"]
    fig = px.scatter(
        areas,
        x="growth_axis",
        y="phase3_median_yrs",
        size="recent_sponsors",
        color="segment",
        color_discrete_map=DURATION_SEGMENT_COLORS,
        category_orders={"segment": list(DURATION_SEGMENT_COLORS)},
        text="label",
        hover_name="disease_area",
        hover_data={
            "n_trials": True,
            "phase2_median_yrs": ":.1f",
            "phase3_median_yrs": ":.1f",
            "share_over_3_yrs": ":.0%",
            "growth_pct": ":.0f",
            "recent_sponsors": True,
            "share_ended_early": ":.0%",
            "growth_axis": False,
            "segment": False,
            "label": False,
        },
        size_max=45,
        labels={
            "phase2_median_yrs": "Median Phase 2 trial length (years)",
            "phase3_median_yrs": "Median Phase 3 trial length (years)",
            "share_over_3_yrs": "Trials lasting 3+ years",
            "growth_pct": "Growth in trial starts (%)",
            "growth_axis": "Growth in trial starts, 2020-2025 vs 2014-2019",
            "recent_sponsors": "Sponsors starting trials 2020-2025",
            "share_ended_early": "Ended early",
            "n_trials": "Trials",
        },
    )
    fig.add_vline(x=0, line_width=1, line_color=PALETTE["muted"])
    ticks = [-90, -75, -50, 0, 100, 200, 400]
    fig.update_xaxes(tickvals=[np.log2(1 + v / 100) for v in ticks], ticktext=[f"{v:+d}%" if v else "0%" for v in ticks])
    fig.update_traces(textposition="top center", textfont={"size": 10},
                      marker={"opacity": 0.75, "line": {"width": 0.6, "color": "white"}})
    fig = style_figure(fig, "Trial length vs growth, bubble size = crowding (sponsors starting trials since 2020)")
    fig.update_layout(legend={"orientation": "h", "y": -0.18, "title": None})

    early_fig = px.scatter(
        areas,
        x="share_ended_early",
        y="phase3_median_yrs",
        size="recent_sponsors",
        color="segment",
        color_discrete_map=DURATION_SEGMENT_COLORS,
        category_orders={"segment": list(DURATION_SEGMENT_COLORS)},
        text="label",
        hover_name="disease_area",
        hover_data={"share_ended_early": ":.0%", "phase3_median_yrs": ":.1f", "recent_sponsors": True,
                    "n_trials": True, "segment": False, "label": False},
        size_max=45,
        labels={
            "share_ended_early": "Share of trials ended early (terminated, withdrawn or suspended)",
            "phase3_median_yrs": "Median Phase 3 trial length (years)",
            "recent_sponsors": "Sponsors starting trials 2020-2025",
            "n_trials": "Trials",
        },
    )
    early_fig.update_traces(textposition="top center", textfont={"size": 10},
                            marker={"opacity": 0.75, "line": {"width": 0.6, "color": "white"}})
    early_fig.update_xaxes(tickformat=".0%")
    corr = areas["phase3_median_yrs"].corr(areas["share_ended_early"])
    early_fig = style_figure(early_fig, f"Longer trials end early more often (correlation {corr:.1f}; bubble size = crowding)")
    early_fig.update_layout(legend={"orientation": "h", "y": -0.18, "title": None})

    table = profiles[["segment", "areas", "phase2_median_yrs", "phase3_median_yrs", "share_over_3_yrs",
                      "growth_pct", "recent_sponsors", "share_ended_early", "silhouette", "examples"]].copy()
    table["share_ended_early"] = (table["share_ended_early"] * 100).round(0).astype(int).astype(str) + "%"
    table["recent_sponsors"] = table["recent_sponsors"].round(0).astype(int)
    table["growth_pct"] = table["growth_pct"].round(0).astype(int).map(lambda v: f"{v:+d}%")
    for col in ["phase2_median_yrs", "phase3_median_yrs"]:
        table[col] = table[col].round(1)
    table["share_over_3_yrs"] = (table["share_over_3_yrs"] * 100).round(0).astype(int).astype(str) + "%"
    table["silhouette"] = table["silhouette"].round(2)
    columns = [
        ("segment", "Segment"), ("areas", "Disease areas"), ("phase2_median_yrs", "Median Phase 2 (yrs)"),
        ("phase3_median_yrs", "Median Phase 3 (yrs)"), ("share_over_3_yrs", "Trials lasting 3+ years"),
        ("growth_pct", "Growth in starts"), ("recent_sponsors", "Median sponsors since 2020"),
        ("share_ended_early", "Ended early"),
        ("silhouette", "Silhouette"), ("examples", "Largest disease areas"),
    ]
    overall = areas["silhouette"].mean()
    return html.Section(
        className="panel table-panel",
        children=[
            html.Div(
                className="panel-heading",
                children=[
                    html.H2("Trial length by disease (K-means clustering)"),
                    html.P(
                        f"{len(areas)} disease areas with 100+ trials, clustered on the median length of their Phase 2 and "
                        "Phase 3 trials. Comparing within phase keeps phase mix from driving the result. Long groups are "
                        "mostly cancers, where trials run until enough patients progress or die; short groups are chronic "
                        f"conditions measured on quick markers such as blood sugar or blood pressure (overall silhouette {overall:.2f}). "
                        "The chart sets each area's Phase 3 length against growth in its trial starts (2020-2025 vs "
                        "2014-2019); bubble size shows crowding, the number of sponsors starting trials since 2020. "
                        "Growth and crowding are context, not clustering features."
                    ),
                ],
            ),
            dcc.Graph(figure=fig, style={"height": 620}),
            dcc.Graph(figure=early_fig, style={"height": 560}),
            html.P(
                "Part of this link is mechanical: a longer trial has more time in which to be stopped.",
                style={"color": PALETTE["muted"]},
            ),
            build_kmeans_table(table, columns),
        ],
    )


def build_dashboard_layout() -> html.Div:
    return html.Div(
        className="dashboard-shell",
        children=[
            html.Header(
                className="hero",
                children=[
                    html.Div(
                        className="hero-copy",
                        children=[
                            html.P("ClinicalTrials.gov landscape"),
                            html.H1("Industry-Sponsored Clinical Trials Dashboard"),
                            html.P(
                                (
                                    "Interactive view of industry-funded interventional "
                                    "drug, biologic, genetic, and combination-product "
                                    "trials from 2000-2026."
                                ),
                                className="hero-description",
                            ),
                            html.P(
                                f"Data: ClinicalTrials.gov registry as of {DATA_AS_OF}." if DATA_AS_OF
                                else "Data: ClinicalTrials.gov registry export.",
                                className="hero-description",
                            ),
                            html.P(
                                "Created with Codex under the direction of Gunjan Ohri.",
                                className="hero-description",
                            ),
                        ],
                    ),
                    html.Div(
                        className="hero-aside",
                        children=[
                            html.Div(
                                className="hero-aside-card hero-aside-card-primary",
                                children=[
                                    html.P("Scope"),
                                    html.Strong("Filtered registry landscape"),
                                    html.Span(
                                        "Excludes terminated, withdrawn, suspended, device-led, and healthy-volunteer-only trial rows."
                                    ),
                                ],
                            ),
                            html.Div(
                                className="hero-aside-card",
                                children=[
                                    html.P("Best use"),
                                    html.Strong("Publication-ready exploration"),
                                    html.Span(
                                        "Good for LinkedIn visuals, rapid market scans, and story-building before a deeper report."
                                    ),
                                ],
                            ),
                        ],
                    ),
                ],
            ),
            html.Section(
                className="panel filters-panel",
                children=[
                    html.Div(
                        className="panel-heading",
                        children=[
                            html.H2("Slice the trial set"),
                            html.P(
                                "Use a narrow condition keyword if you want the dashboard to focus on one disease pocket."
                            ),
                        ],
                    ),
                    html.Div(
                        className="filters-grid",
                        children=[
                            html.Div(
                                className="filter-field filter-field-wide",
                                children=[
                                    html.Label("Start year range", htmlFor="year-range"),
                                    dcc.RangeSlider(
                                        id="year-range",
                                        min=YEAR_MIN,
                                        max=YEAR_MAX,
                                        step=1,
                                        value=[YEAR_MIN, YEAR_MAX],
                                        marks=build_year_marks(YEAR_MIN, YEAR_MAX),
                                        allowCross=False,
                                    ),
                                ],
                            ),
                            html.Div(
                                className="filter-field",
                                children=[
                                    html.Label("Countries", htmlFor="country-dropdown"),
                                    dcc.Dropdown(
                                        id="country-dropdown",
                                        options=[{"label": item, "value": item} for item in COUNTRY_OPTIONS],
                                        value=[],
                                        multi=True,
                                        placeholder="Filter to one or more countries",
                                    ),
                                ],
                            ),
                            html.Div(
                                className="filter-field",
                                children=[
                                    html.Label("Phases", htmlFor="phase-dropdown"),
                                    dcc.Dropdown(
                                        id="phase-dropdown",
                                        options=[{"label": item, "value": item} for item in PHASE_OPTIONS],
                                        value=[],
                                        multi=True,
                                        placeholder="All phases",
                                    ),
                                ],
                            ),
                            html.Div(
                                className="filter-field",
                                children=[
                                    html.Label("Intervention types", htmlFor="intervention-dropdown"),
                                    dcc.Dropdown(
                                        id="intervention-dropdown",
                                        options=[
                                            {"label": item.replace("_", " ").title(), "value": item}
                                            for item in INTERVENTION_OPTIONS
                                        ],
                                        value=INTERVENTION_OPTIONS,
                                        multi=True,
                                        placeholder="Select intervention types",
                                    ),
                                ],
                            ),
                            html.Div(
                                className="filter-field",
                                children=[
                                    html.Label("Inactive studies", htmlFor="inactive-toggle"),
                                    dcc.Checklist(
                                        id="inactive-toggle",
                                        options=[
                                            {
                                                "label": "Include terminated, withdrawn, suspended, and unavailable trials",
                                                "value": "include_inactive",
                                            }
                                        ],
                                        value=[],
                                        className="inactive-toggle",
                                    ),
                                ],
                            ),
                            html.Div(
                                className="filter-field",
                                children=[
                                    html.Label("Condition keyword", htmlFor="condition-search"),
                                    dcc.Input(
                                        id="condition-search",
                                        type="text",
                                        debounce=True,
                                        placeholder="Examples: diabetes, asthma, breast cancer",
                                    ),
                                ],
                            ),
                        ],
                    ),
                ],
            ),
            html.Section(
                className="kpi-grid",
                children=[
                    html.Article(
                        className="kpi-card",
                        children=[html.P("Filtered trials"), html.H3(id="kpi-total-trials")],
                    ),
                    html.Article(
                        className="kpi-card",
                        children=[html.P("Top country"), html.H3(id="kpi-top-country")],
                    ),
                    html.Article(
                        className="kpi-card",
                        children=[html.P("Leading phase"), html.H3(id="kpi-top-phase")],
                    ),
                    html.Article(
                        className="kpi-card",
                        children=[html.P("Median duration"), html.H3(id="kpi-median-duration")],
                    ),
                    html.Article(
                        className="kpi-card",
                        children=[html.P("Leading intervention"), html.H3(id="kpi-top-intervention")],
                    ),
                ],
            ),
            html.Section(
                className="panel narrative-strip",
                children=[html.P(id="filter-summary")],
            ),
            html.Section(
                className="methodology-grid",
                children=[
                    html.Article(
                        className="panel methodology-card methodology-card-primary",
                        children=[
                            html.P("Methodology"),
                            html.H2("How the registry was narrowed"),
                            html.Div(
                                className="methodology-metric",
                                children=[
                                    html.Strong(
                                        (
                                            f"{RAW_TRIAL_COUNT:,} rows -> {CLEANED_TRIAL_COUNT:,} filtered trials"
                                            if RAW_TRIAL_COUNT and CLEANED_TRIAL_COUNT
                                            else "ClinicalTrials.gov -> filtered dashboard set"
                                        )
                                    ),
                                    html.Span(
                                        (
                                            f"{EXCLUDED_TRIAL_COUNT:,} rows removed ({EXCLUDED_PCT}% excluded)."
                                            if EXCLUDED_TRIAL_COUNT is not None and EXCLUDED_PCT is not None
                                            else "This dashboard shows a cleaned subset rather than the full registry."
                                        )
                                    ),
                                ],
                            ),
                            html.P(
                                (
                                    f"The default view excludes {INACTIVE_TRIAL_COUNT:,} inactive rows from a comparable base of {COMPARABLE_TRIAL_COUNT:,} rows. "
                                    "Use the toggle to add terminated, withdrawn, suspended, and unavailable studies back into the analysis."
                                    if INACTIVE_TRIAL_COUNT is not None and COMPARABLE_TRIAL_COUNT is not None
                                    else "This published build focuses on comparable industry-sponsored interventional drug-development records, not all studies on ClinicalTrials.gov."
                                )
                            ),
                        ],
                    ),
                    html.Article(
                        className="panel methodology-card",
                        children=[
                            html.P("Filter logic"),
                            html.H2("What was kept vs removed"),
                            html.Ul(
                                className="methodology-list",
                                children=[html.Li(step) for step in FILTER_STEPS] or [
                                    html.Li("See the project README for the current filter logic.")
                                ],
                            ),
                        ],
                    ),
                ],
            ),
            dcc.Loading(
                type="default",
                children=[
                    html.Section(
                        className="chart-grid",
                        children=[
                            html.Article(
                                className="panel chart-card chart-card-wide",
                                children=[dcc.Graph(id="trial-trend-graph", style={"height": CHART_HEIGHT})],
                            ),
                            html.Article(
                                className="panel chart-card",
                                children=[dcc.Graph(id="phase-mix-graph", style={"height": CHART_HEIGHT})],
                            ),
                            html.Article(
                                className="panel chart-card",
                                children=[dcc.Graph(id="top-countries-graph", style={"height": CHART_HEIGHT})],
                            ),
                            html.Article(
                                className="panel chart-card",
                                children=[dcc.Graph(id="top-conditions-graph", style={"height": CHART_HEIGHT})],
                            ),
                            html.Article(
                                className="panel chart-card",
                                children=[dcc.Graph(id="top-sponsors-graph", style={"height": CHART_HEIGHT})],
                            ),
                            html.Article(
                                className="panel chart-card chart-card-wide",
                                children=[dcc.Graph(id="duration-graph", style={"height": CHART_HEIGHT})],
                            ),
                        ],
                    )
                ],
            ),
            *([duration_section] if (duration_section := build_duration_section()) is not None else []),
            *([area_section] if (area_section := build_disease_area_section()) is not None else []),
            *([country_section] if (country_section := build_country_section()) is not None else []),
            *([shift_section] if (shift_section := build_oncology_shift_section()) is not None else []),
            html.Section(
                className="panel table-panel",
                children=[
                    html.Div(
                        className="panel-heading",
                        children=[
                            html.H2("Representative trial rows"),
                            html.P(id="table-summary"),
                        ],
                    ),
                    dash_table.DataTable(
                        id="trials-table",
                        columns=[
                            {"name": "NCT Number", "id": "NCT Number", "presentation": "markdown"},
                            {"name": "Study Title", "id": "Study Title"},
                            {"name": "Study Status", "id": "Study Status"},
                            {"name": "Sponsor", "id": "Sponsor"},
                            {"name": "Condition", "id": "Condition"},
                            {"name": "Country", "id": "Country"},
                            {"name": "Phases", "id": "Phases"},
                            {"name": "Intervention Type", "id": "Intervention_Type"},
                            {"name": "Start Year", "id": "Start Year"},
                            {"name": "Completion Year", "id": "Completion Year"},
                            {"name": "Duration (years)", "id": "Duration (years)"},
                        ],
                        data=[],
                        markdown_options={"link_target": "_blank"},
                        sort_action="native",
                        filter_action="none",
                        page_size=12,
                        style_as_list_view=True,
                        style_table={"overflowX": "auto"},
                        style_cell={
                            "fontFamily": "Aptos, Segoe UI, Helvetica Neue, Arial, sans-serif",
                            "fontSize": "14px",
                            "padding": "12px 14px",
                            "textAlign": "left",
                            "whiteSpace": "normal",
                            "height": "auto",
                            "backgroundColor": "rgba(255, 253, 249, 0.96)",
                            "color": PALETTE["ink"],
                            "border": "none",
                        },
                        style_header={
                            "backgroundColor": "#efe9dd",
                            "fontWeight": "700",
                            "color": PALETTE["ink"],
                            "borderBottom": f"1px solid {PALETTE['line']}",
                        },
                        style_data={
                            "borderBottom": "1px solid rgba(216, 210, 198, 0.45)",
                        },
                    ),
                ],
            ),
            html.Section(
                className="notes-grid",
                children=[
                    html.Article(
                        className="panel note-card",
                        children=[
                            html.H2("How to read this dashboard"),
                            html.P(
                                "Country reflects the first listed site rather than every site in a multinational trial. "
                                "Condition counts explode multi-condition rows, while the table shows a single primary label for readability."
                            ),
                        ],
                    ),
                    html.Article(
                        className="panel note-card",
                        children=[
                            html.H2("Good LinkedIn chart set"),
                            html.P(
                                "The strongest public-facing pack is usually the trial trend, top countries, top conditions, and one caveat on the filter logic."
                            ),
                        ],
                    ),
                ],
            ),
        ],
    )


app.layout = build_missing_data_layout(LOAD_ERROR) if LOAD_ERROR else build_dashboard_layout()


if TRIALS_DF is not None and not TRIALS_DF.empty:

    @app.callback(
        Output("kpi-total-trials", "children"),
        Output("kpi-top-country", "children"),
        Output("kpi-top-phase", "children"),
        Output("kpi-median-duration", "children"),
        Output("kpi-top-intervention", "children"),
        Output("filter-summary", "children"),
        Output("trial-trend-graph", "figure"),
        Output("phase-mix-graph", "figure"),
        Output("top-countries-graph", "figure"),
        Output("top-conditions-graph", "figure"),
        Output("top-sponsors-graph", "figure"),
        Output("duration-graph", "figure"),
        Output("table-summary", "children"),
        Output("trials-table", "data"),
        Input("year-range", "value"),
        Input("country-dropdown", "value"),
        Input("phase-dropdown", "value"),
        Input("intervention-dropdown", "value"),
        Input("inactive-toggle", "value"),
        Input("condition-search", "value"),
    )
    def update_dashboard(
        year_range: list[int],
        countries: list[str] | None,
        phases: list[str] | None,
        intervention_types: list[str] | None,
        inactive_toggle: list[str] | None,
        condition_query: str | None,
    ) -> tuple[str, str, str, str, str, str, go.Figure, go.Figure, go.Figure, go.Figure, go.Figure, go.Figure, str, list[dict[str, object]]]:
        include_inactive = bool(inactive_toggle and "include_inactive" in inactive_toggle)
        filtered = filter_trials(
            TRIALS_DF,
            year_range=year_range,
            countries=countries,
            phases=phases,
            intervention_types=intervention_types,
            condition_query=condition_query,
            include_inactive=include_inactive,
        )

        total_trials = len(filtered)
        specified_countries = filtered.loc[filtered["Country"].ne("Unspecified"), "Country"]
        top_country = top_label(specified_countries)
        top_phase = top_label(filtered["Phases"])
        top_intervention = top_label(filtered["Intervention_Type"])
        median_duration = filtered["Duration (years)"].dropna().median()

        country_count = specified_countries.nunique()
        condition_count = explode_conditions(filtered)["Condition"].nunique()
        query_label = condition_query.strip() if condition_query else "all conditions"
        status_scope = "including inactive studies" if include_inactive else "excluding inactive studies"
        summary = (
            f"Showing {format_stat(total_trials)} trials across {format_stat(country_count)} countries "
            f"and {format_stat(condition_count)} normalized conditions, {status_scope}. Current condition search: {query_label}."
        )

        table_rows = build_table_rows(filtered)
        table_summary = (
            f"Displaying up to 250 rows from the current filter set. Total filtered rows: {format_stat(total_trials)}."
        )

        return (
            format_stat(total_trials),
            top_country,
            top_phase.replace("|", " + "),
            f"{format_stat(median_duration)} years" if pd.notna(median_duration) else "N/A",
            top_intervention.replace("_", " ").title(),
            summary,
            build_trial_trend_figure(filtered),
            build_phase_mix_figure(filtered),
            build_top_countries_figure(filtered),
            build_top_conditions_figure(filtered),
            build_top_sponsors_figure(filtered),
            build_duration_figure(filtered),
            table_summary,
            table_rows,
        )


if __name__ == "__main__":
    host = os.getenv("HOST", "127.0.0.1")
    port = int(os.getenv("PORT", "8050"))
    app.run(debug=False, host=host, port=port)
