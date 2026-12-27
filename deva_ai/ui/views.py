"""Stage views: ingestion, cleaning, features, agent activity. Render typed results only."""
from __future__ import annotations

import pandas as pd
import streamlit as st

from deva_ai.core.schemas import CleaningReport, FeatureReport, IngestionResult, PipelineResult
from deva_ai.ui.theme import (
    _html,
    badge,
    callout,
    chips,
    esc,
    kpi,
    kpis,
    muted_note,
    section,
    subhead,
)

KIND_TONE = {"numeric": "primary", "categorical": "accent", "datetime": "warn",
             "boolean": "success", "text": "muted", "other": "muted"}
STAGE_ICON = {"ingestion": "📥", "cleaning": "🧹", "features": "🛠️", "analysis": "📐",
              "insights": "🧠", "agents": "🤖"}
STATUS_TONE = {"done": "success", "failed": "danger", "skipped": "warn"}


def _table(rows, empty: str, column_config=None) -> None:
    if rows:
        st.dataframe(pd.DataFrame(rows), width="stretch", hide_index=True, column_config=column_config)
    else:
        muted_note(empty)


def _warnings(warnings) -> None:
    for w in warnings:
        callout(w, tone="warn")


def _timeline(steps) -> None:
    items = "".join(f'<div class="dv-steps-item">{esc(s)}</div>' for s in steps)
    _html(f'<div class="dv-steps">{items}</div>')


# ---------- Ingestion ----------

def render_ingestion(ing: IngestionResult) -> None:
    section("Dataset overview", f"{ing.file_name} · profiled on upload", "📥")
    kpis([
        kpi("Rows", f"{ing.rows:,}", tone="primary"),
        kpi("Columns", ing.columns, tone="accent"),
        kpi("Missing values", f"{ing.total_missing:,}", "across all cells", "warn" if ing.total_missing else "success"),
        kpi("Duplicate rows", f"{ing.duplicate_rows:,}", tone="warn" if ing.duplicate_rows else "success"),
        kpi("Memory", f"{ing.memory_mb} MB"),
    ])
    _warnings(ing.warnings)

    counts = {}
    for c in ing.column_profiles:
        counts[c.kind] = counts.get(c.kind, 0) + 1
    chips(badge(f"{n} {k}", KIND_TONE.get(k, "muted")) for k, n in sorted(counts.items()))

    subhead("Preview · first 5 rows")
    st.dataframe(pd.DataFrame(ing.preview), width="stretch", hide_index=True)

    subhead("Column profile")
    rows = list({"Column": c.name, "Type": c.kind, "Complete": round(100 - c.missing_pct, 1),
                 "Missing": c.missing, "Unique": c.unique, "Examples": ", ".join(c.sample_values)}
                for c in ing.column_profiles)
    _table(rows, "No columns.", column_config={
        "Complete": st.column_config.ProgressColumn("Complete %", min_value=0, max_value=100, format="%.0f%%"),
    })


# # ---------- Cleaning ----------

# def render_cleaning(rep: CleaningReport) -> None:
#     section("Data cleaning", "Automatic fixes applied before analysis", "🧹")
#     if rep.target:
#         callout(f"The target column “{rep.target}” was never clipped, dropped or filled.", "info", "Target protected")
#     kpis([
#         kpi("Rows", f"{rep.original_shape[0]:,} → {rep.final_shape[0]:,}", tone="primary"),
#         kpi("Columns", f"{rep.original_shape[1]} → {rep.final_shape[1]}", tone="accent"),
#         kpi("Missing values", f"{rep.missing_before:,} → {rep.missing_after:,}",
#             tone="success" if rep.missing_after == 0 else "warn"),
#         kpi("Duplicates removed", rep.duplicates_removed),
#         kpi("Outliers clipped", sum(o.count for o in rep.outliers_clipped)),
#     ])
#     _warnings(rep.warnings)

#     subhead("What was done")
#     _timeline(rep.steps or ["No changes were needed: the data was already clean."])

#     left, right = st.columns(2, gap="large")
#     with left:
#         subhead("Type conversions")
#         _table(list({"Column": t.column, "From": t.from_type, "To": t.to_type, "Why": t.reason}
#                     for t in rep.type_changes), "No conversions needed.")
#         subhead("Columns dropped")
#         _table(list({"Column": d.column, "Reason": d.reason} for d in rep.columns_dropped), "No columns dropped.")
#     with right:
#         subhead("Missing values filled")
#         _table(list({"Column": f.column, "Count": f.count, "Method": f.strategy, "Value": f.value}
#                     for f in rep.missing_filled), "Nothing to fill.")
#         subhead("Outliers clipped (IQR rule)")
#         _table(list({"Column": o.column, "Values": o.count, "Lower": o.lower, "Upper": o.upper}
#                     for o in rep.outliers_clipped), "No outliers clipped.")

#     with st.expander("Preview cleaned data"):
#         st.dataframe(pd.DataFrame(rep.preview), width="stretch", hide_index=True)


# # ---------- Features ----------

# def render_features(rep: FeatureReport) -> None:
#     section("Feature engineering", "Model-ready features, used only for feature importance", "🛠️")
#     callout("Charts and the AI report use the cleaned data in real units. Scaled values are only used by the model.", "info")
#     scaled = sum(1 for m in rep.scaling_applied.values() if not m.startswith("not"))
#     kpis([
#         kpi("Features", len(rep.feature_columns), tone="primary"),
#         kpi("Scaled", scaled, "numeric columns", "accent"),
#         kpi("Encoded", len(rep.encoding_applied), "categorical / date"),
#         kpi("Shape", f"{rep.final_shape[0]:,} × {rep.final_shape[1]}"),
#     ])
#     _warnings(rep.warnings)
#     _timeline(rep.steps)

#     left, right = st.columns(2, gap="large")
#     with left:
#         subhead("Scaling")
#         _table(list({"Column": k, "Method": v} for k, v in rep.scaling_applied.items()), "No numeric columns.")
#     with right:
#         subhead("Encoding")
#         _table(list({"Column": k, "Method": v} for k, v in rep.encoding_applied.items()), "No columns encoded.")
#     if rep.columns_dropped:
#         subhead("Not used as features")
#         _table(list({"Column": d.column, "Reason": d.reason} for d in rep.columns_dropped), "")
#     with st.expander("Preview engineered features"):
#         st.dataframe(pd.DataFrame(rep.preview), width="stretch", hide_index=True)
def render_cleaning(rep: CleaningReport) -> None:
    section("Data cleaning", "Automatic fixes applied before analysis", "🧹")
    if rep.target:
        callout(f"The target column “{rep.target}” was never clipped, dropped or filled.", "info", "Target protected")
    clip = rep.outlier_policy == "clip"
    n_out = sum(o.count for o in rep.outliers_clipped)
    kpis([
        kpi("Rows", f"{rep.original_shape[0]:,} → {rep.final_shape[0]:,}", tone="primary"),
        kpi("Columns", f"{rep.original_shape[1]} → {rep.final_shape[1]}", tone="accent"),
        kpi("Missing values", f"{rep.missing_before:,} → {rep.missing_after:,}",
            tone="success" if rep.missing_after == 0 else "warn"),
        kpi("Duplicates removed", rep.duplicates_removed),
        kpi("Outlier values", f"{n_out:,}", "clipped to IQR range" if clip else "kept as real values",
            "warn" if (n_out and clip) else "default"),
    ])
    _warnings(rep.warnings)

    subhead("What was done")
    _timeline(rep.steps or ["No changes were needed: the data was already clean."])

    left, right = st.columns(2, gap="large")
    with left:
        subhead("Type conversions")
        _table(list({"Column": t.column, "From": t.from_type, "To": t.to_type, "Why": t.reason}
                    for t in rep.type_changes), "No conversions needed.")
        subhead("Columns dropped")
        _table(list({"Column": d.column, "Reason": d.reason} for d in rep.columns_dropped), "No columns dropped.")
    with right:
        subhead("Missing values filled")
        _table(list({"Column": f.column, "Count": f.count, "Method": f.strategy, "Value": f.value}
                    for f in rep.missing_filled), "Nothing to fill.")
        subhead("Outliers (IQR rule)")
        _table(list({"Column": o.column, "Values": o.count, "Lower": o.lower, "Upper": o.upper, "Action": o.action}
                    for o in rep.outliers_clipped), "No outliers detected.")

    with st.expander("Preview cleaned data"):
        st.dataframe(pd.DataFrame(rep.preview), width="stretch", hide_index=True)


# ---------- Features ----------

def render_features(rep: FeatureReport) -> None:
    section("Feature engineering", "Model-ready features, used only for feature importance", "🛠️")
    callout("Charts and the AI report use the cleaned data in real units. Scaled values are only used by the model.", "info")
    scaled = sum(1 for m in rep.scaling_applied.values() if not m.startswith("not"))
    inputs = rep.original_shape[1] - (1 if rep.target else 0)
    kpis([
        kpi("Input columns", inputs, "before encoding", "accent"),
        kpi("Model features", len(rep.feature_columns), "after encoding", "primary"),
        kpi("Scaled", scaled, "numeric columns"),
        kpi("Encoded", len(rep.encoding_applied), "categorical / date"),
        kpi("Target", rep.target or "none", "kept unchanged" if rep.target else ""),
    ])
    _warnings(rep.warnings)
    _timeline(rep.steps)

    left, right = st.columns(2, gap="large")
    with left:
        subhead("Scaling")
        _table(list({"Column": k, "Method": v} for k, v in rep.scaling_applied.items()), "No numeric columns.")
    with right:
        subhead("Encoding")
        _table(list({"Column": k, "Method": v} for k, v in rep.encoding_applied.items()), "No columns encoded.")
    if rep.columns_dropped:
        subhead("Not used as features")
        _table(list({"Column": d.column, "Reason": d.reason} for d in rep.columns_dropped), "")
    with st.expander("Preview engineered features"):
        st.dataframe(pd.DataFrame(rep.preview), width="stretch", hide_index=True)

# ---------- Agent activity ----------

def render_activity(res: PipelineResult) -> None:
    section("Agent activity", "Who did what, and how long it took", "🤖")
    total = sum(a.seconds for a in res.activity)
    fallbacks = sum(1 for a in res.activity if a.status != "done" or (res.mode == "agents" and a.mode == "direct"))
    kpis([
        kpi("Mode", "AI agents" if res.mode == "agents" else "Direct", tone="primary"),
        kpi("Stages", len(res.activity), tone="accent"),
        kpi("Total time", f"{total:.1f} s"),
        kpi("Fallbacks", fallbacks, "stages run directly", "warn" if fallbacks else "success"),
    ])
    if not res.activity:
        muted_note("No activity recorded.")
        return
    longest = max(a.seconds for a in res.activity) or 1.0
    cards = []
    for a in res.activity:
        width = max(4, round(a.seconds / longest * 100))
        msg = f'<div class="dv-agent-msg">{esc(a.message)}</div>' if a.message else ""
        cards.append(
            f'<div class="dv-agent"><div class="dv-agent-icon">{STAGE_ICON.get(a.stage, "⚙️")}</div>'
            f'<div class="dv-agent-body"><div class="dv-agent-top"><span class="dv-agent-name">{esc(a.agent)}</span>'
            f'{badge(a.status, STATUS_TONE.get(a.status, "muted"))}{badge(a.mode, "primary" if a.mode == "agent" else "muted")}'
            f'<span class="dv-agent-time">{a.seconds:.2f} s</span></div>'
            f'<div class="dv-bar"><span style="width:{width}%"></span></div>{msg}</div></div>'
        )
    _html("".join(cards))
    callout("If an agent can't finish, DEVA AI runs that stage directly so the analysis always completes.", "info")