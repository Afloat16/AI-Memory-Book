"""
app.py
======
PrecisionMemBench leaderboard — Gradio Spaces app.

Requirements:
    gradio==6.9.0
    pandas
"""

import gradio as gr
import pandas as pd

DATA_URL = "https://huggingface.co/datasets/tenurehq/precisionmembench/resolve/main/leaderboard.csv"


CORE_COLS = [
    "provider",
    "active_passed",
    "total_passed",
    "total_cases",
    "mean_retrieval_precision",
    "mean_retrieval_recall",
    "retrieval_p50_latency_ms",
    "ingestion_total_ms",
]

PASS_TYPE_COLS = [
    "provider",
    "active_passed",
    "structural_passed",
    "structural_cases",
    "trivial_passed",
    "trivial_cases",
]

SESSION_COLS = [
    "provider",
    "session_total_passed",
    "session_turn_count",
    "session_pass_rate",
    "session_mean_drift_score",
    "session_noise_isolation_pass_rate",
    "session_mean_precision",
    "session_mean_recall",
    "session_p50_latency_ms",
]

LATENCY_COLS = [
    "provider",
    "retrieval_p50_latency_ms",
    "retrieval_p95_latency_ms",
    "retrieval_mean_latency_ms",
    "ingestion_total_ms",
    "ingestion_mean_per_belief_ms",
    "session_p50_latency_ms",
    "session_p95_latency_ms",
]

FRIENDLY_COLS = {
    "provider": "Provider",
    "active_passed": "Active passed",
    "total_passed": "Total passed",
    "total_cases": "Total cases",
    "structural_passed": "Structural passed",
    "structural_cases": "Structural cases",
    "trivial_passed": "Trivial passed",
    "trivial_cases": "Trivial cases",
    "mean_retrieval_precision": "Mean precision",
    "mean_retrieval_recall": "Mean recall",
    "retrieval_p50_latency_ms": "p50 (ms)",
    "retrieval_p95_latency_ms": "p95 (ms)",
    "retrieval_mean_latency_ms": "Mean latency (ms)",
    "ingestion_total_ms": "Ingestion total (ms)",
    "ingestion_mean_per_belief_ms": "Ingestion / belief (ms)",
    "ingestion_belief_count": "Beliefs seeded",
    "session_total_passed": "Turns passed",
    "session_turn_count": "Total turns",
    "session_pass_rate": "Pass rate",
    "session_mean_drift_score": "Mean drift",
    "session_noise_isolation_pass_rate": "Noise isolation",
    "session_mean_precision": "Session precision",
    "session_mean_recall": "Session recall",
    "session_p50_latency_ms": "Session p50 (ms)",
    "session_p95_latency_ms": "Session p95 (ms)",
}

SORT_OPTIONS = {
    "Active passes": "active_passed",
    "Mean precision": "mean_retrieval_precision",
    "Mean recall": "mean_retrieval_recall",
    "Retrieval p50 ↑ (fastest first)": "retrieval_p50_latency_ms",
    "Session drift ↑ (lowest first)": "session_mean_drift_score",
    "Noise isolation": "session_noise_isolation_pass_rate",
}


def load_data() -> pd.DataFrame:
    try:
        df = pd.read_csv(DATA_URL)
        return df
    except Exception:
        return pd.DataFrame(columns=list(FRIENDLY_COLS.keys()))


def _filter_and_sort(
    df: pd.DataFrame,
    search: str,
    sort_by: str,
    cols: list[str],
) -> pd.DataFrame:
    if df.empty:
        return pd.DataFrame({"Status": ["No data available — check leaderboard.csv"]})

    available_cols = [c for c in cols if c in df.columns]
    df = df[available_cols].copy()

    sort_col = SORT_OPTIONS.get(sort_by, "active_passed")
    ascending = "↑" in sort_by
    if sort_col in df.columns:
        df = df.sort_values(by=sort_col, ascending=ascending, na_position="last")

    df.insert(0, "#", range(1, len(df) + 1))

    if search and "provider" in df.columns:
        df = df[df["provider"].str.contains(search, case=False, na=False)]

    df = df.rename(columns=FRIENDLY_COLS)

    float_cols = df.select_dtypes(include="float").columns
    df[float_cols] = df[float_cols].round(4)

    return df.reset_index(drop=True)


def _compute_header_stats(df: pd.DataFrame) -> tuple:
    if df.empty:
        return 0, "—", "—", "—", "—"

    n = len(df)

    ACTIVE_TOTAL = 43

    if "active_passed" in df.columns:
        best_idx = int(df["active_passed"].fillna(0).idxmax())
        best_active = int(df["active_passed"].iloc[best_idx].item())
        best_provider = (
            str(df["provider"].iloc[best_idx]) if "provider" in df.columns else "—"
        )
        best_active_str = f"{best_active}/{ACTIVE_TOTAL}"
    else:
        best_provider, best_active_str = "—", "—"

    if "mean_retrieval_precision" in df.columns:
        best_precision = df["mean_retrieval_precision"].max()
        best_precision_str = (
            f"{best_precision:.4f}" if pd.notna(best_precision) else "—"
        )
    else:
        best_precision_str = "—"

    if "retrieval_p50_latency_ms" in df.columns:
        non_null = df["retrieval_p50_latency_ms"].dropna()
        if not non_null.empty:
            best_p50 = non_null.min()
            best_p50_str = f"{best_p50:.1f} ms"
        else:
            best_p50_str = "—"
    else:
        best_p50_str = "—"

    return n, best_provider, best_active_str, best_precision_str, best_p50_str


def make_stats_html(df: pd.DataFrame) -> str:
    n, best_provider, best_active_str, best_precision_str, best_p50_str = (
        _compute_header_stats(df)
    )
    return f"""
<div class="metric-strip">
    <div class="metric-card">
        <div class="metric-value">{n}</div>
        <div class="metric-label">Providers</div>
    </div>
    <div class="metric-card">
        <div class="metric-value green">{best_active_str}</div>
        <div class="metric-label">Best active passes</div>
    </div>
    <div class="metric-card">
        <div class="metric-value amber">{best_precision_str}</div>
        <div class="metric-label">Best mean precision</div>
    </div>
    <div class="metric-card">
        <div class="metric-value">{best_p50_str}</div>
        <div class="metric-label">Fastest retrieval p50</div>
    </div>
</div>
"""


CSS = """
@import url('https://fonts.googleapis.com/css2?family=IBM+Plex+Mono:wght@400;500;600&family=IBM+Plex+Sans:wght@300;400;500&display=swap');

:root {
    --bg:       #0a0c0f;
    --surface:  #111318;
    --border:   #1e2330;
    --accent:   #3b82f6;
    --muted:    #4a5568;
    --text:     #c9d1d9;
    --text-dim: #6e7681;
    --green:    #39d353;
    --amber:    #f0a500;
}

body, .gradio-container {
    background: var(--bg) !important;
    font-family: 'IBM Plex Mono', monospace !important;
    color: var(--text) !important;
}

.pmb-header {
    border-bottom: 1px solid var(--border);
    padding: 2rem 0 1.5rem 0;
    margin-bottom: 1.5rem;
}

.pmb-title {
    font-family: 'IBM Plex Mono', monospace;
    font-size: 1.5rem;
    font-weight: 600;
    letter-spacing: -0.02em;
    color: #fff;
    margin: 0;
}

.pmb-title span { color: var(--accent); }

.pmb-subtitle {
    font-family: 'IBM Plex Sans', sans-serif;
    font-size: 0.78rem;
    color: var(--text-dim);
    margin: 0.4rem 0 0 0;
    letter-spacing: 0.06em;
    text-transform: uppercase;
}

.pmb-tag {
    display: inline-block;
    font-size: 0.62rem;
    font-weight: 600;
    letter-spacing: 0.12em;
    text-transform: uppercase;
    padding: 0.15rem 0.5rem;
    border: 1px solid var(--accent);
    color: var(--accent);
    border-radius: 2px;
    margin-right: 0.4rem;
}

.pmb-links {
    display: flex;
    gap: 1.5rem;
    margin-top: 0.8rem;
}

.pmb-links a {
    font-family: 'IBM Plex Mono', monospace;
    font-size: 0.68rem;
    font-weight: 500;
    letter-spacing: 0.08em;
    text-transform: uppercase;
    color: var(--text-dim);
    text-decoration: none;
    transition: color 0.15s;
}

.pmb-links a:hover {
    color: var(--accent);
}

.pmb-links .link-sep {
    color: var(--border);
    user-select: none;
}

.metric-strip {
    display: grid;
    grid-template-columns: repeat(4, 1fr);
    gap: 1px;
    background: var(--border);
    border: 1px solid var(--border);
    margin-bottom: 1.5rem;
}

.metric-card {
    background: var(--surface);
    padding: 1rem 1.2rem;
    text-align: center;
}

.metric-value {
    font-family: 'IBM Plex Mono', monospace;
    font-size: 1.5rem;
    font-weight: 600;
    color: #fff;
    line-height: 1;
}

.metric-value.green  { color: var(--green); }
.metric-value.amber  { color: var(--amber); }
.metric-value.accent { color: var(--accent); }

.metric-label {
    font-size: 0.62rem;
    color: var(--text-dim);
    letter-spacing: 0.1em;
    text-transform: uppercase;
    margin-top: 0.3rem;
}

.gr-box, .gr-form, .gr-panel,
input, select, textarea,
.gr-input, .gr-dropdown {
    background: var(--surface) !important;
    border-color: var(--border) !important;
    color: var(--text) !important;
    font-family: 'IBM Plex Mono', monospace !important;
    font-size: 0.8rem !important;
}

label, .gr-label, span.svelte-1gfkn6j {
    color: var(--text-dim) !important;
    font-size: 0.68rem !important;
    letter-spacing: 0.08em !important;
    text-transform: uppercase !important;
    font-family: 'IBM Plex Mono', monospace !important;
}

.gr-dataframe table {
    font-family: 'IBM Plex Mono', monospace !important;
    font-size: 0.74rem !important;
    border-collapse: collapse !important;
}

.gr-dataframe thead th {
    background: var(--surface) !important;
    color: var(--text-dim) !important;
    font-size: 0.63rem !important;
    letter-spacing: 0.1em !important;
    text-transform: uppercase !important;
    border-bottom: 1px solid var(--accent) !important;
    padding: 0.6rem 0.8rem !important;
    white-space: nowrap !important;
}

.gr-dataframe tbody tr {
    border-bottom: 1px solid var(--border) !important;
    transition: background 0.1s;
}

.gr-dataframe tbody tr:first-child td {
    background: rgba(59, 130, 246, 0.06) !important;
}

.gr-dataframe tbody tr:hover td {
    background: rgba(255,255,255,0.02) !important;
}

.gr-dataframe tbody td {
    background: var(--bg) !important;
    color: var(--text) !important;
    padding: 0.5rem 0.8rem !important;
    border-right: 1px solid var(--border) !important;
}

.gr-tab-nav {
    border-bottom: 1px solid var(--border) !important;
    background: transparent !important;
}

.gr-tab-nav button {
    font-family: 'IBM Plex Mono', monospace !important;
    font-size: 0.70rem !important;
    letter-spacing: 0.08em !important;
    text-transform: uppercase !important;
    color: var(--text-dim) !important;
    background: transparent !important;
    border: none !important;
    padding: 0.6rem 1rem !important;
}

.gr-tab-nav button.selected {
    color: var(--accent) !important;
    border-bottom: 2px solid var(--accent) !important;
}

.legend {
    display: flex;
    gap: 1.5rem;
    flex-wrap: wrap;
    margin-top: 1.2rem;
    padding-top: 1rem;
    border-top: 1px solid var(--border);
    font-size: 0.66rem;
    color: var(--text-dim);
    letter-spacing: 0.04em;
}

.legend-item b { color: var(--text); }

::-webkit-scrollbar { width: 4px; height: 4px; }
::-webkit-scrollbar-track { background: var(--bg); }
::-webkit-scrollbar-thumb { background: var(--muted); border-radius: 2px; }
"""

HEADER_HTML = """
<div class="pmb-header">
    <div style="display:flex; align-items:baseline; gap:1rem; flex-wrap:wrap;">
        <p class="pmb-title">▣ <span>PrecisionMem</span>Bench</p>
        <span class="pmb-tag">Memory Retrieval</span>
        <span class="pmb-tag">Precision-Aware</span>
    </div>
    <p class="pmb-subtitle">
        The first retrieval-precision benchmark for LLM memory systems ·
        89 cases · alias resolution · scope disambiguation · supersession · session drift
    </p>
    <div class="pmb-links">
        <a href="https://github.com/tenurehq/precisionmembench" target="_blank">GitHub</a>
        <span class="link-sep">·</span>
        <a href="https://arxiv.org/abs/2605.11325" target="_blank">Paper</a>
    </div>
</div>
"""

LEGEND_HTML = """
<div class="legend">
    <span class="legend-item"><b>Active passes</b> - cases where the test expected at least one belief and the provider returned exactly the right ones</span>
    <span class="legend-item"><b>Structural</b> - scope/supersession/routing assertions; no precision constraint</span>
    <span class="legend-item"><b>Trivial</b> - empty relevantBeliefs expected; any system passes by construction</span>
    <span class="legend-item"><b>Mean drift</b> - 1 - session precision; lower is better</span>
    <span class="legend-item"><b>Noise isolation</b> - fraction of noiseCheck turns where no forbidden belief surfaced</span>
</div>
"""


df_global = load_data()

with gr.Blocks(title="PrecisionMemBench Leaderboard") as demo:
    gr.HTML(HEADER_HTML)
    stats_box = gr.HTML(make_stats_html(df_global))

    with gr.Row():
        search_bar = gr.Textbox(
            placeholder="mem0, zep, vector, hindsight …",
            label="Filter by provider name",
            scale=3,
        )
        sort_by = gr.Dropdown(
            choices=list(SORT_OPTIONS.keys()),
            value="Mean precision",
            label="Sort by",
            scale=1,
        )

    with gr.Tabs():
        with gr.Tab("📊 Overview"):
            out_overview = gr.Dataframe(
                value=_filter_and_sort(df_global, "", "Mean precision", CORE_COLS),
                interactive=False,
                max_height=560,
                wrap=False,
            )

        with gr.Tab("🏷 Pass Types"):
            out_pass_types = gr.Dataframe(
                value=_filter_and_sort(df_global, "", "Mean precision", PASS_TYPE_COLS),
                interactive=False,
                max_height=560,
                wrap=False,
            )

        with gr.Tab("🔄 Session"):
            out_session = gr.Dataframe(
                value=_filter_and_sort(
                    df_global, "", "Session drift ↑ (lowest first)", SESSION_COLS
                ),
                interactive=False,
                max_height=560,
                wrap=False,
            )

        with gr.Tab("⏱ Latency"):
            out_latency = gr.Dataframe(
                value=_filter_and_sort(
                    df_global, "", "Retrieval p50 ↑ (fastest first)", LATENCY_COLS
                ),
                interactive=False,
                max_height=560,
                wrap=False,
            )

    gr.HTML(LEGEND_HTML)

    def refresh(search: str, sort: str) -> tuple:
        df = load_data()
        return (
            make_stats_html(df),
            _filter_and_sort(df, search, sort, CORE_COLS),
            _filter_and_sort(df, search, sort, PASS_TYPE_COLS),
            _filter_and_sort(
                df, search, "Session drift ↑ (lowest first)", SESSION_COLS
            ),
            _filter_and_sort(
                df, search, "Retrieval p50 ↑ (fastest first)", LATENCY_COLS
            ),
        )

    controls = [search_bar, sort_by]
    outputs = [stats_box, out_overview, out_pass_types, out_session, out_latency]

    for ctrl in controls:
        ctrl.change(fn=refresh, inputs=controls, outputs=outputs)


demo.launch(css=CSS)
