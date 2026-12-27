"""Insights dashboard. Charts read the cleaned data (sampled) and the stored AnalysisResult."""
from __future__ import annotations

from pathlib import Path

import pandas as pd
import plotly.express as px
import streamlit as st
from pandas.api import types as ptypes

from deva_ai.config.settings import settings
from deva_ai.core.analysis import sample_rows
from deva_ai.core.io import load_frame
from deva_ai.core.schemas import AnalysisResult
from deva_ai.ui.theme import DIVERGING, SEQUENTIAL, TEMPLATE, callout, empty_state, kpi, kpis, section, subhead

MAX_CATEGORIES = 15
CHART_HEIGHT = 400


@st.cache_data(max_entries=4, show_spinner=False)
def load_clean_sample(path: str, n: int) -> pd.DataFrame:
    return sample_rows(load_frame(Path(path)), n)


def _num_cols(df):
    return list(c for c in df.columns
                if ptypes.is_numeric_dtype(df[c]) and not ptypes.is_bool_dtype(df[c]))


def _cat_cols(df):
    return list(c for c in df.columns
                if ptypes.is_bool_dtype(df[c])
                or not (ptypes.is_numeric_dtype(df[c]) or ptypes.is_datetime64_any_dtype(df[c])))


def _show(fig, height: int = CHART_HEIGHT) -> None:
    fig.update_layout(template=TEMPLATE, height=height)
    st.plotly_chart(fig, width="stretch", theme=None)


def _distributions(df, a: AnalysisResult) -> None:
    num = _num_cols(df)
    if not num:
        empty_state("📈", "No numeric columns", "This dataset has no numeric columns to plot.")
        return
    col = st.selectbox("Numeric column", num, key="dist_col")
    _show(px.histogram(df, x=col, marginal="box", nbins=40, title=f"Distribution of {col}"))
    subhead("Summary statistics · all rows, real units")
    st.dataframe(pd.DataFrame(list(s.model_dump() for s in a.numeric_summary)), width="stretch", hide_index=True)


def _categories(df) -> None:
    cats = _cat_cols(df)
    if not cats:
        empty_state("🏷️", "No categorical columns", "This dataset has no text or category columns to plot.")
        return
    col = st.selectbox("Categorical column", cats, key="cat_col")
    counts = df[col].astype(str).value_counts().head(MAX_CATEGORIES).reset_index()
    counts.columns = (col, "count")
    fig = px.bar(counts, x=col, y="count", color="count", color_continuous_scale=list(SEQUENTIAL),
                 title=f"Top {len(counts)} values of {col}")
    fig.update_layout(coloraxis_showscale=False)
    _show(fig)


def _correlations(df, a: AnalysisResult) -> None:
    num = _num_cols(df)
    if len(num) < 2:
        empty_state("🔗", "Not enough numeric columns", "At least two numeric columns are needed for correlations.")
        return
    corr = df[num].corr().round(2)
    fig = px.imshow(corr, text_auto=True, color_continuous_scale=list(DIVERGING), zmin=-1, zmax=1,
                    title="Correlation between numeric columns", aspect="auto")
    _show(fig, height=max(CHART_HEIGHT, 60 * len(num)))
    if a.correlations:
        subhead("Strongest relationships")
        st.dataframe(pd.DataFrame(list(p.model_dump() for p in a.correlations)), width="stretch", hide_index=True)
    callout("Correlation shows how two columns move together. It does not prove cause.", "info")


# def _target(df, a: AnalysisResult) -> None:
#     if not a.target:
#         empty_state("🎯", "No target selected", "Choose a target column and run the analysis again to see what drives it.")
#         return
#     score = "n/a" if a.model_score is None else f"{a.model_score:.3f}"
#     kpis([
#         kpi("Target", a.target, tone="primary"),
#         kpi("Task", (a.task_type or "").title(), tone="accent"),
#         kpi(f"Model {a.model_metric or 'score'}", score, "on held-out rows" if a.model_score is not None else "",
#             "success" if (a.model_score or 0) >= 0.7 else "warn"),
#         kpi("Rows modelled", f"{a.rows_modelled:,}", "sampled" if a.sampled else ""),
#     ])
#     for w in a.warnings:
#         callout(w, "warn")

#     if a.feature_importance:
#         imp = pd.DataFrame(list(f.model_dump() for f in a.feature_importance)).sort_values("importance")
#         fig = px.bar(imp, x="importance", y="feature", orientation="h", color="importance",
#                      color_continuous_scale=list(SEQUENTIAL), title=f"What drives {a.target}")
#         fig.update_layout(coloraxis_showscale=False, yaxis_title=None)
#         _show(fig, height=max(320, 34 * len(imp) + 90))
#         st.caption("Importance shows association with the target, not cause.")

#     if a.segments:
#         seg = pd.DataFrame(list(s.model_dump() for s in a.segments))
#         seg_col = st.selectbox("Segment by", list(seg["column"].unique()), key="seg_col")
#         sub = seg[seg["column"] == seg_col]
#         fig = px.bar(sub, x="value", y="target_mean", hover_data=("count",), color="target_mean",
#                      color_continuous_scale=list(SEQUENTIAL), title=f"Average {a.target} by {seg_col}",
#                      labels={"target_mean": f"average {a.target}", "value": seg_col})
#         fig.update_layout(coloraxis_showscale=False)
#         _show(fig)

#     features = list(c for c in df.columns if c != a.target)
#     if not features:
#         return
#     subhead("Explore a column against the target")
#     f = st.selectbox("Column", features, key="driver_col", label_visibility="collapsed")
#     data = df
#     if f in _cat_cols(df):
#         top = df[f].astype(str).value_counts().head(MAX_CATEGORIES).index
#         data = df[df[f].astype(str).isin(top)].assign(**{f: lambda d: d[f].astype(str)})
#     if a.task_type == "regression":
#         if f in _cat_cols(df):
#             _show(px.box(data, x=f, y=a.target, title=f"{a.target} by {f}"))
#         else:
#             _show(px.scatter(data, x=f, y=a.target, opacity=0.65, title=f"{a.target} vs {f}"))
#     else:
#         colored = data.assign(**{a.target: data[a.target].astype(str)})
#         _show(px.histogram(colored, x=f, color=a.target, barmode="group", title=f"{f} by {a.target}"))
METRIC_LABELS = {"f1": "F1", "precision": "Precision", "recall": "Recall", "roc_auc": "ROC-AUC",
                 "accuracy": "Accuracy", "balanced_accuracy": "Balanced accuracy",
                 "r2": "R²", "mae": "MAE (lower is better)", "rmse": "RMSE (lower is better)"}


def _fmt(v) -> str:
    return "—" if v is None else f"{v:.3f}"


def _evaluation(a: AnalysisResult) -> None:
    ev = a.evaluation
    if ev is None:
        return
    subhead(f"Model performance · {ev.model_name} on {ev.test_rows:,} held-out rows")
    if ev.task == "classification":
        order = ("f1", "precision", "recall", "roc_auc", "balanced_accuracy", "accuracy")
    else:
        order = ("r2", "mae", "rmse")
    rows = list({"Metric": METRIC_LABELS.get(k, k), "Model": ev.metrics.get(k), "Baseline": ev.baseline_metrics.get(k)}
                for k in order if k in ev.metrics)
    st.dataframe(pd.DataFrame(rows), width="stretch", hide_index=True)
    label = METRIC_LABELS.get(ev.primary_metric, ev.primary_metric)
    m, b = ev.metrics.get(ev.primary_metric), ev.baseline_metrics.get(ev.primary_metric)
    if ev.beats_baseline:
        callout(f"{label}: {_fmt(m)} vs {_fmt(b)} for the baseline ({ev.baseline_name.lower()}).",
                "success", "Better than baseline")
    elif ev.beats_baseline is False:
        callout(f"{label}: {_fmt(m)} vs {_fmt(b)} for the baseline. Treat the drivers below as weak signals.",
                "warn", "Not better than a simple baseline")
    if ev.task == "classification":
        pos = f" for class “{ev.positive_class}”" if ev.positive_class else ""
        callout(f"Precision{pos}: of the rows the model flags, how many are correct. "
                f"Recall{pos}: of the real cases, how many the model catches.", "info")
        if ev.class_weighting:
            callout("The classes are imbalanced, so the model gives the smaller class more weight. "
                    "Accuracy alone would be misleading here.", "info")
        c1, c2 = st.columns(2, gap="large")
        with c1:
            if ev.class_balance:
                bal = pd.DataFrame(list(c.model_dump() for c in ev.class_balance))
                _show(px.bar(bal, x="value", y="pct", text="count", title=f"Class balance · {a.target}",
                             labels={"value": a.target, "pct": "% of rows"}), height=340)
        with c2:
            if ev.confusion_matrix:
                fig = px.imshow(ev.confusion_matrix, x=ev.labels, y=ev.labels, text_auto=True,
                                color_continuous_scale=list(SEQUENTIAL), title="Confusion matrix (test rows)",
                                labels={"x": "Predicted", "y": "Actual", "color": "Rows"})
                fig.update_layout(coloraxis_showscale=False)
                _show(fig, height=340)


def _target(df, a: AnalysisResult) -> None:
    if not a.target:
        empty_state("🎯", "No target selected", "Choose a target column and run the analysis again to see what drives it.")
        return
    ev = a.evaluation
    base = ev.baseline_metrics.get(ev.primary_metric) if ev else None
    kpis([
        kpi("Target", a.target, tone="primary"),
        kpi("Task", (a.task_type or "").title(), tone="accent"),
        kpi(f"Model {a.model_metric or 'score'}", _fmt(a.model_score),
            f"baseline {_fmt(base)}" if ev else "not enough rows to test",
            "success" if (ev and ev.beats_baseline) else ("warn" if ev else "default")),
        kpi("Rows modelled", f"{a.rows_modelled:,}", "sampled" if a.sampled else ""),
    ])
    for msg in a.leakage_suspects:
        callout(msg, "danger", "Possible data leakage")
    for w in a.warnings:
        callout(w, "warn")
    _evaluation(a)

    if a.feature_importance:
        imp = pd.DataFrame(list(f.model_dump() for f in a.feature_importance)).sort_values("importance")
        fig = px.bar(imp, x="importance", y="feature", orientation="h", color="importance",
                     color_continuous_scale=list(SEQUENTIAL), title=f"What drives {a.target}")
        fig.update_layout(coloraxis_showscale=False, yaxis_title=None)
        _show(fig, height=max(320, 34 * len(imp) + 90))
        st.caption("Importance shows which columns the model relied on. It is an association, not a cause.")

    if a.segments:
        seg = pd.DataFrame(list(s.model_dump() for s in a.segments))
        seg_col = st.selectbox("Segment by", list(seg["column"].unique()), key="seg_col")
        sub = seg[seg["column"] == seg_col]
        fig = px.bar(sub, x="value", y="target_mean", hover_data=("count",), color="target_mean",
                     color_continuous_scale=list(SEQUENTIAL), title=f"Average {a.target} by {seg_col}",
                     labels={"target_mean": f"average {a.target}", "value": seg_col})
        fig.update_layout(coloraxis_showscale=False)
        _show(fig)

    features = list(c for c in df.columns if c != a.target)
    if not features:
        return
    subhead("Explore a column against the target")
    f = st.selectbox("Column", features, key="driver_col", label_visibility="collapsed")
    data = df
    if f in _cat_cols(df):
        top = df[f].astype(str).value_counts().head(MAX_CATEGORIES).index
        data = df[df[f].astype(str).isin(top)].assign(**{f: lambda d: d[f].astype(str)})
    if a.task_type == "regression":
        if f in _cat_cols(df):
            _show(px.box(data, x=f, y=a.target, title=f"{a.target} by {f}"))
        else:
            _show(px.scatter(data, x=f, y=a.target, opacity=0.65, title=f"{a.target} vs {f}"))
    else:
        colored = data.assign(**{a.target: data[a.target].astype(str)})
        _show(px.histogram(colored, x=f, color=a.target, barmode="group", title=f"{f} by {a.target}"))

def _trend(a: AnalysisResult) -> None:
    if not a.trend:
        empty_state("🗓️", "No trend available", "No date column was found in this dataset.")
        return
    t = pd.DataFrame(list(p.model_dump() for p in a.trend))
    fig = px.area(t, x="period", y="value", markers=True, hover_data=("count",),
                  title=f"{(a.trend_metric or 'value').capitalize()} per month · {a.trend_column}")
    fig.update_traces(line=dict(width=2.5), fillcolor="rgba(124,131,255,0.15)")
    _show(fig)


def render_dashboard(a: AnalysisResult, clean_path: Path) -> None:
    section("Insights dashboard", "Interactive charts on the cleaned data", "📊")
    df = load_clean_sample(str(clean_path), settings.chart_sample_rows)
    if len(df) < a.rows_total:
        callout(f"Charts use a random sample of {len(df):,} of {a.rows_total:,} rows. Statistics use all rows.", "info")
    t_target, t_dist, t_cats, t_corr, t_trend = st.tabs(
        ("🎯 Target & drivers", "📈 Distributions", "🏷️ Categories", "🔗 Correlations", "🗓️ Trend")
    )
    with t_target:
        _target(df, a)
    with t_dist:
        _distributions(df, a)
    with t_cats:
        _categories(df)
    with t_corr:
        _correlations(df, a)
    with t_trend:
        _trend(a)