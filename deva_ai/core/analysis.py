# """Analysis engine: statistics, correlations, segments, trend, feature importance.

# - Statistics/segments/trend use the CLEAN data (real units).
# - Feature importance uses the ENGINEERED data, then sums one-hot/date parts back
#   to the original column so users see 'region', not 'region_North'.
# - The model trains on a sample for large datasets.
# Pure pandas/sklearn: no Streamlit, no LLM.
# """
# from __future__ import annotations

# import logging
# import math

# import pandas as pd
# from pandas.api import types as ptypes
# from sklearn.ensemble import RandomForestClassifier, RandomForestRegressor
# from sklearn.model_selection import train_test_split

# from deva_ai.config.settings import settings
# from deva_ai.core.feature_engineering import FeatureArtifacts
# from deva_ai.core.schemas import (
#     AnalysisResult,
#     CategoryCount,
#     CategoryStat,
#     CorrelationPair,
#     FeatureImportance,
#     NumericStat,
#     SegmentStat,
#     TrendPoint,
# )

# log = logging.getLogger(__name__)

# MIN_ROWS_FOR_MODEL = 10
# MIN_ROWS_FOR_HOLDOUT = 30
# MAX_SEGMENT_COLUMNS = 5
# MAX_SEGMENT_CATEGORIES = 30


# def _f(x, nd: int = 4) -> float | None:
#     """Round to a JSON-safe float, or None for NaN/inf."""
#     try:
#         x = float(x)
#     except (TypeError, ValueError):
#         return None
#     return None if math.isnan(x) or math.isinf(x) else round(x, nd)


# def sample_rows(df: pd.DataFrame, n: int, seed: int = 42) -> pd.DataFrame:
#     return df if len(df) <= n else df.sample(n=n, random_state=seed)


# def _is_num(s: pd.Series) -> bool:
#     return ptypes.is_numeric_dtype(s) and not ptypes.is_bool_dtype(s)


# def _is_cat(s: pd.Series) -> bool:
#     return ptypes.is_bool_dtype(s) or ptypes.is_object_dtype(s) or ptypes.is_string_dtype(s) or isinstance(s.dtype, pd.CategoricalDtype)


# def infer_task(s: pd.Series) -> str:
#     return "regression" if _is_num(s) and s.nunique() > 10 else "classification"


# def _source_map(art: FeatureArtifacts, clean_df: pd.DataFrame) -> dict[str, str]:
#     m: dict[str, str] = {}
#     for src, cols in art.onehot_columns.items():
#         for c in cols:
#             m[c] = src
#     for src in art.frequency_maps:
#         m[f"{src}_freq"] = src
#     for col in clean_df.columns:
#         if ptypes.is_datetime64_any_dtype(clean_df[col]):
#             for part in ("year", "month", "dayofweek"):
#                 m[f"{col}_{part}"] = col
#     return m


# def _numeric_summary(df: pd.DataFrame) -> list[NumericStat]:
#     out = []
#     for col in df.columns:
#         s = df[col]
#         if not _is_num(s):
#             continue
#         out.append(NumericStat(column=str(col), mean=_f(s.mean()), median=_f(s.median()), std=_f(s.std()),
#                                min=_f(s.min()), max=_f(s.max()), skew=_f(s.skew()) if len(s) > 2 else None))
#     return out


# def _categorical_summary(df: pd.DataFrame, top_n: int = 5) -> list[CategoryStat]:
#     out = []
#     for col in df.columns:
#         s = df[col]
#         if not _is_cat(s):
#             continue
#         counts = s.astype(str).value_counts()
#         total = int(counts.sum()) or 1
#         top = [CategoryCount(value=str(v)[:60], count=int(c), pct=round(c / total * 100, 2)) for v, c in counts.head(top_n).items()]
#         out.append(CategoryStat(column=str(col), unique=int(s.nunique()), top=top))
#     return out


# def _correlations(df: pd.DataFrame, target: str | None, top_n: int = 10):
#     num_cols = [c for c in df.columns if _is_num(df[c])]
#     pairs, target_pairs = [], []
#     if len(num_cols) < 2:
#         return pairs, target_pairs
#     corr = df[num_cols].corr()
#     for i, a in enumerate(num_cols):
#         for b in num_cols[i + 1:]:
#             r = _f(corr.loc[a, b], 3)
#             if r is None:
#                 continue
#             if target in (a, b):
#                 other = b if a == target else a
#                 target_pairs.append(CorrelationPair(a=other, b=target, r=r))
#             else:
#                 pairs.append(CorrelationPair(a=a, b=b, r=r))
#     pairs.sort(key=lambda p: abs(p.r), reverse=True)
#     target_pairs.sort(key=lambda p: abs(p.r), reverse=True)
#     return pairs[:top_n], target_pairs


# def _segments(df: pd.DataFrame, target: str) -> list[SegmentStat]:
#     out = []
#     cat_cols = [c for c in df.columns if c != target and _is_cat(df[c]) and df[c].nunique() <= MAX_SEGMENT_CATEGORIES]
#     for col in cat_cols[:MAX_SEGMENT_COLUMNS]:
#         g = df.groupby(df[col].astype(str))[target].agg(["mean", "count"]).sort_values("mean", ascending=False)
#         for value, row in g.head(5).iterrows():
#             out.append(SegmentStat(column=str(col), value=str(value)[:60], count=int(row["count"]), target_mean=_f(row["mean"]) or 0.0))
#     return out


# def _trend(df: pd.DataFrame, target: str | None, task: str | None):
#     dt_cols = [c for c in df.columns if ptypes.is_datetime64_any_dtype(df[c]) and df[c].notna().any()]
#     if not dt_cols:
#         return None, None, []
#     col = dt_cols[0]
#     period = df[col].dt.to_period("M")
#     grp = df.groupby(period)
#     counts = grp.size()
#     if target and task == "regression":
#         values, metric = grp[target].mean(), f"average {target}"
#     else:
#         values, metric = counts, "row count"
#     points = [TrendPoint(period=str(p), value=_f(values[p]) or 0.0, count=int(counts[p])) for p in values.index.sort_values()]
#     return str(col), metric, points[-36:]


# def _feature_importance(clean_df, feat_df, art, target, task, sample_n, warnings):
#     data = sample_rows(feat_df, sample_n)
#     if len(data) < MIN_ROWS_FOR_MODEL:
#         warnings.append(f"Feature importance skipped: needs at least {MIN_ROWS_FOR_MODEL} rows.")
#         return [], None, None, len(data)
#     X = data[art.feature_columns].fillna(0)
#     y = data[target]
#     model_cls = RandomForestRegressor if task == "regression" else RandomForestClassifier
#     model = model_cls(n_estimators=100, random_state=42, n_jobs=-1)
#     metric, score = ("R²" if task == "regression" else "accuracy"), None
#     if len(data) >= MIN_ROWS_FOR_HOLDOUT:
#         X_tr, X_te, y_tr, y_te = train_test_split(X, y, test_size=0.25, random_state=42)
#         model.fit(X_tr, y_tr)
#         score = _f(model.score(X_te, y_te), 3)
#     else:
#         model.fit(X, y)
#         warnings.append(f"Model score not calculated: fewer than {MIN_ROWS_FOR_HOLDOUT} rows.")
#     src = _source_map(art, clean_df)
#     totals: dict[str, float] = {}
#     for feat, imp in zip(art.feature_columns, model.feature_importances_):
#         key = src.get(feat, feat)
#         totals[key] = totals.get(key, 0.0) + float(imp)
#     ranked = sorted(totals.items(), key=lambda kv: kv[1], reverse=True)[:15]
#     return [FeatureImportance(feature=k, importance=round(v, 4)) for k, v in ranked], metric, score, len(data)


# def analyze(
#     clean_df: pd.DataFrame,
#     feat_df: pd.DataFrame | None = None,
#     artifacts: FeatureArtifacts | None = None,
#     target: str | None = None,
#     model_sample_rows: int | None = None,
# ) -> AnalysisResult:
#     if target is not None and target not in clean_df.columns:
#         raise ValueError(f"Target column '{target}' not found in the dataset.")
#     warnings: list[str] = []
#     if target is not None and ptypes.is_datetime64_any_dtype(clean_df[target]):
#         raise ValueError(f"'{target}' is a date column. Choose a numeric or categorical column as the target.")
#     task = infer_task(clean_df[target]) if target else None
#     correlations, target_corr = _correlations(clean_df, target if task == "regression" else None)
#     trend_col, trend_metric, trend = _trend(clean_df, target, task)

#     importance, metric, score, modelled = [], None, None, 0
#     if target and feat_df is not None and artifacts is not None:
#         if clean_df[target].nunique() < 2:
#             warnings.append("Feature importance skipped: the target has only one value.")
#         else:
#             importance, metric, score, modelled = _feature_importance(
#                 clean_df, feat_df, artifacts, target, task,
#                 model_sample_rows or settings.model_sample_rows, warnings)
#     elif target:
#         warnings.append("Feature importance skipped: engineered features not provided.")

#     result = AnalysisResult(
#         target=target,
#         task_type=task,
#         rows_total=len(clean_df),
#         rows_modelled=modelled,
#         sampled=bool(modelled and modelled < len(clean_df)),
#         numeric_summary=_numeric_summary(clean_df),
#         categorical_summary=_categorical_summary(clean_df),
#         correlations=correlations,
#         target_correlations=target_corr,
#         segments=_segments(clean_df, target) if task == "regression" else [],
#         trend_column=trend_col,
#         trend_metric=trend_metric,
#         trend=trend,
#         feature_importance=importance,
#         model_metric=metric,
#         model_score=score,
#         warnings=warnings,
#     )
#     log.info("Analysis done: target=%s task=%s importance=%d", target, task, len(importance))
#     return result


"""Analysis engine: statistics, correlations, segments, trend, model evaluation, feature importance.

- Statistics/segments/trend use the CLEAN data (real units).
- The model uses the ENGINEERED data; importance is summed back to original columns.
- Every model is compared with a simple baseline on held-out rows.
Pure pandas/sklearn: no Streamlit, no LLM.
"""
from __future__ import annotations

import logging
import math

import pandas as pd
from pandas.api import types as ptypes
from sklearn.dummy import DummyClassifier, DummyRegressor
from sklearn.ensemble import RandomForestClassifier, RandomForestRegressor
from sklearn.metrics import (
    accuracy_score,
    balanced_accuracy_score,
    confusion_matrix,
    f1_score,
    mean_absolute_error,
    mean_squared_error,
    precision_score,
    r2_score,
    recall_score,
    roc_auc_score,
)
from sklearn.model_selection import train_test_split

from deva_ai.config.settings import settings
from deva_ai.core.feature_engineering import FeatureArtifacts
from deva_ai.core.schemas import (
    AnalysisResult,
    CategoryCount,
    CategoryStat,
    CorrelationPair,
    FeatureImportance,
    ModelEvaluation,
    NumericStat,
    SegmentStat,
    TrendPoint,
)

log = logging.getLogger(__name__)

MIN_ROWS_FOR_MODEL = 10
MIN_ROWS_FOR_HOLDOUT = 30
MAX_SEGMENT_COLUMNS = 5
MAX_SEGMENT_CATEGORIES = 30
IMBALANCE_THRESHOLD = 0.35     # smaller class below this share -> class weighting
MAX_CM_CLASSES = 10
LEAKAGE_IMPORTANCE = 0.5
LEAKAGE_CORR = 0.95
LEAKAGE_SCORE = 0.99
PRIMARY_LABEL = {"r2": "R²", "f1": "F1"}


def _f(x, nd: int = 4):
    """Round to a JSON-safe float, or None for NaN/inf."""
    try:
        x = float(x)
    except (TypeError, ValueError):
        return None
    return None if math.isnan(x) or math.isinf(x) else round(x, nd)


def sample_rows(df: pd.DataFrame, n: int, seed: int = 42) -> pd.DataFrame:
    return df if len(df) <= n else df.sample(n=n, random_state=seed)


def _is_num(s: pd.Series) -> bool:
    return ptypes.is_numeric_dtype(s) and not ptypes.is_bool_dtype(s)


def _is_cat(s: pd.Series) -> bool:
    return (ptypes.is_bool_dtype(s) or ptypes.is_object_dtype(s) or ptypes.is_string_dtype(s)
            or isinstance(s.dtype, pd.CategoricalDtype))


def infer_task(s: pd.Series) -> str:
    return "regression" if _is_num(s) and s.nunique() > 10 else "classification"


def _source_map(art: FeatureArtifacts, clean_df: pd.DataFrame):
    m = {}
    for src, cols in art.onehot_columns.items():
        for c in cols:
            m[c] = src
    for src in art.frequency_maps:
        m[f"{src}_freq"] = src
    for col in clean_df.columns:
        if ptypes.is_datetime64_any_dtype(clean_df[col]):
            for part in ("year", "month", "dayofweek"):
                m[f"{col}_{part}"] = col
    return m


# ---------- Descriptive statistics ----------

def _numeric_summary(df: pd.DataFrame):
    out = []
    for col in df.columns:
        s = df[col]
        if not _is_num(s):
            continue
        out.append(NumericStat(column=str(col), mean=_f(s.mean()), median=_f(s.median()), std=_f(s.std()),
                               min=_f(s.min()), max=_f(s.max()), skew=_f(s.skew()) if len(s) > 2 else None))
    return out


def _categorical_summary(df: pd.DataFrame, top_n: int = 5):
    out = []
    for col in df.columns:
        s = df[col]
        if not _is_cat(s):
            continue
        counts = s.astype(str).value_counts()
        total = int(counts.sum()) or 1
        top = list(CategoryCount(value=str(v)[:60], count=int(c), pct=round(c / total * 100, 2))
                   for v, c in counts.head(top_n).items())
        out.append(CategoryStat(column=str(col), unique=int(s.nunique()), top=top))
    return out


def _correlations(df: pd.DataFrame, target, top_n: int = 10):
    num_cols = list(c for c in df.columns if _is_num(df[c]))
    pairs, target_pairs = [], []
    if len(num_cols) < 2:
        return pairs, target_pairs
    corr = df[num_cols].corr()
    for i, a in enumerate(num_cols):
        for b in num_cols[i + 1:]:
            r = _f(corr.loc[a, b], 3)
            if r is None:
                continue
            if target in (a, b):
                other = b if a == target else a
                target_pairs.append(CorrelationPair(a=other, b=target, r=r))
            else:
                pairs.append(CorrelationPair(a=a, b=b, r=r))
    pairs.sort(key=lambda p: abs(p.r), reverse=True)
    target_pairs.sort(key=lambda p: abs(p.r), reverse=True)
    return pairs[:top_n], target_pairs


def _segments(df: pd.DataFrame, target: str):
    out = []
    cat_cols = list(c for c in df.columns
                    if c != target and _is_cat(df[c]) and df[c].nunique() <= MAX_SEGMENT_CATEGORIES)
    for col in cat_cols[:MAX_SEGMENT_COLUMNS]:
        g = df.groupby(df[col].astype(str))[target].agg(("mean", "count")).sort_values("mean", ascending=False)
        for value, row in g.head(5).iterrows():
            out.append(SegmentStat(column=str(col), value=str(value)[:60], count=int(row["count"]),
                                   target_mean=_f(row["mean"]) or 0.0))
    return out


def _trend(df: pd.DataFrame, target, task):
    dt_cols = list(c for c in df.columns if ptypes.is_datetime64_any_dtype(df[c]) and df[c].notna().any())
    if not dt_cols:
        return None, None, []
    col = dt_cols[0]
    period = df[col].dt.to_period("M")
    grp = df.groupby(period)
    counts = grp.size()
    if target and task == "regression":
        values, metric = grp[target].mean(), f"average {target}"
    else:
        values, metric = counts, "row count"
    points = list(TrendPoint(period=str(p), value=_f(values[p]) or 0.0, count=int(counts[p]))
                  for p in values.index.sort_values())
    return str(col), metric, points[-36:]


# ---------- Model evaluation ----------

def _class_balance(y: pd.Series):
    counts = y.astype(str).value_counts()
    total = int(counts.sum()) or 1
    return list(CategoryCount(value=str(v)[:60], count=int(c), pct=round(c / total * 100, 2))
                for v, c in counts.items())


def _can_stratify(y: pd.Series) -> bool:
    counts = y.value_counts()
    return len(counts) > 1 and int(counts.min()) >= 2


def _classification_metrics(y_true, y_pred, proba, classes, positive):
    binary = len(classes) == 2
    avg = "binary" if binary else "macro"
    kw = {"pos_label": positive} if binary else {}
    m = {
        "accuracy": accuracy_score(y_true, y_pred),
        "balanced_accuracy": balanced_accuracy_score(y_true, y_pred),
        "precision": precision_score(y_true, y_pred, average=avg, zero_division=0, **kw),
        "recall": recall_score(y_true, y_pred, average=avg, zero_division=0, **kw),
        "f1": f1_score(y_true, y_pred, average=avg, zero_division=0, **kw),
    }
    if proba is not None:
        try:
            if binary:
                pos_idx = list(classes).index(positive)
                m["roc_auc"] = roc_auc_score(y_true == positive, proba[:, pos_idx])
            else:
                m["roc_auc"] = roc_auc_score(y_true, proba, multi_class="ovr", average="macro", labels=list(classes))
        except ValueError:
            pass
    return {k: _f(v) for k, v in m.items() if _f(v) is not None}


def _regression_metrics(y_true, y_pred):
    m = {
        "r2": r2_score(y_true, y_pred),
        "mae": mean_absolute_error(y_true, y_pred),
        "rmse": math.sqrt(mean_squared_error(y_true, y_pred)),
    }
    return {k: _f(v) for k, v in m.items() if _f(v) is not None}


def _aggregate_importance(model, art: FeatureArtifacts, clean_df: pd.DataFrame):
    src = _source_map(art, clean_df)
    totals = {}
    for feat, imp in zip(art.feature_columns, model.feature_importances_):
        key = src.get(feat, feat)
        totals[key] = totals.get(key, 0.0) + float(imp)
    ranked = sorted(totals.items(), key=lambda kv: kv[1], reverse=True)
    return list(FeatureImportance(feature=k, importance=round(v, 4)) for k, v in ranked[:15])


def _model_and_evaluation(clean_df, feat_df, art, target, task, sample_n, warnings):
    data = sample_rows(feat_df, sample_n)
    if len(data) < MIN_ROWS_FOR_MODEL:
        warnings.append(f"Feature importance skipped: needs at least {MIN_ROWS_FOR_MODEL} rows.")
        return [], None, len(data)
    X = data[art.feature_columns].fillna(0)
    y = data[target]

    weighting = False
    if task == "regression":
        model = RandomForestRegressor(n_estimators=100, random_state=42, n_jobs=-1)
        baseline, baseline_name = DummyRegressor(strategy="mean"), "Predict the average"
    else:
        counts = y.value_counts()
        weighting = float(counts.min() / counts.sum()) < IMBALANCE_THRESHOLD
        model = RandomForestClassifier(n_estimators=100, random_state=42, n_jobs=-1,
                                       class_weight="balanced" if weighting else None)
        baseline, baseline_name = DummyClassifier(strategy="most_frequent"), "Always predict the most common class"

    if len(data) < MIN_ROWS_FOR_HOLDOUT:
        model.fit(X, y)
        warnings.append(f"Model score not calculated: fewer than {MIN_ROWS_FOR_HOLDOUT} rows.")
        return _aggregate_importance(model, art, clean_df), None, len(data)

    stratify = y if task == "classification" and _can_stratify(y) else None
    X_tr, X_te, y_tr, y_te = train_test_split(X, y, test_size=0.25, random_state=42, stratify=stratify)
    model.fit(X_tr, y_tr)
    baseline.fit(X_tr, y_tr)
    pred, base_pred = model.predict(X_te), baseline.predict(X_te)

    if task == "regression":
        primary = "r2"
        metrics, base = _regression_metrics(y_te, pred), _regression_metrics(y_te, base_pred)
        extra = {}
    else:
        primary = "f1"
        classes = model.classes_
        positive = y.value_counts().idxmin() if len(classes) == 2 else None
        metrics = _classification_metrics(y_te, pred, model.predict_proba(X_te), classes, positive)
        base = _classification_metrics(y_te, base_pred, baseline.predict_proba(X_te), baseline.classes_, positive)
        labels = list(classes) if len(classes) <= MAX_CM_CLASSES else []
        cm = confusion_matrix(y_te, pred, labels=labels).tolist() if labels else []
        extra = dict(
            positive_class=None if positive is None else str(positive),
            class_balance=_class_balance(y),
            labels=list(str(c) for c in labels),
            confusion_matrix=list(list(int(v) for v in row) for row in cm),
        )

    m_primary, b_primary = metrics.get(primary), base.get(primary)
    improvement = _f(m_primary - b_primary) if m_primary is not None and b_primary is not None else None
    evaluation = ModelEvaluation(
        task=task, model_name="Random Forest", test_rows=len(y_te), primary_metric=primary,
        metrics=metrics, baseline_name=baseline_name, baseline_metrics=base, improvement=improvement,
        beats_baseline=None if improvement is None else improvement > 0.01,
        class_weighting=weighting, **extra,
    )
    return _aggregate_importance(model, art, clean_df), evaluation, len(data)


def _leakage_suspects(importance, target_corr, evaluation, target: str, columns):
    out = []
    for fi in importance:
        if fi.importance >= LEAKAGE_IMPORTANCE:
            out.append(f"'{fi.feature}' alone accounts for {fi.importance:.0%} of the model's importance. "
                       "Check that it isn't recorded after, or derived from, the outcome.")
    for p in target_corr:
        if abs(p.r) >= LEAKAGE_CORR:
            out.append(f"'{p.a}' is almost perfectly correlated with the target (r = {p.r}). It may be a copy of it.")
    if evaluation is not None and (evaluation.metrics.get(evaluation.primary_metric) or 0) >= LEAKAGE_SCORE:
        out.append("The model's score is almost perfect, which often means a column gives away the answer.")
    t = target.lower()
    for col in columns:
        if col != target and len(t) >= 4 and t in str(col).lower():
            out.append(f"'{col}' contains the target's name. Make sure it isn't derived from the target.")
    return list(dict.fromkeys(out))


# ---------- Entry point ----------

def analyze(clean_df: pd.DataFrame, feat_df=None, artifacts=None, target=None, model_sample_rows=None) -> AnalysisResult:
    if target is not None and target not in clean_df.columns:
        raise ValueError(f"Target column '{target}' not found in the dataset.")
    if target is not None and ptypes.is_datetime64_any_dtype(clean_df[target]):
        raise ValueError(f"'{target}' is a date column. Choose a numeric or categorical column as the target.")

    warnings = []
    task = infer_task(clean_df[target]) if target else None
    correlations, target_corr = _correlations(clean_df, target if task == "regression" else None)
    trend_col, trend_metric, trend = _trend(clean_df, target, task)

    importance, evaluation, modelled = [], None, 0
    if target and feat_df is not None and artifacts is not None:
        if clean_df[target].nunique() < 2:
            warnings.append("Feature importance skipped: the target has only one value.")
        else:
            importance, evaluation, modelled = _model_and_evaluation(
                clean_df, feat_df, artifacts, target, task, model_sample_rows or settings.model_sample_rows, warnings)
    elif target:
        warnings.append("Feature importance skipped: engineered features not provided.")

    leakage = _leakage_suspects(importance, target_corr, evaluation, target, clean_df.columns) if target else []
    result = AnalysisResult(
        target=target,
        task_type=task,
        rows_total=len(clean_df),
        rows_modelled=modelled,
        sampled=bool(modelled and modelled < len(clean_df)),
        numeric_summary=_numeric_summary(clean_df),
        categorical_summary=_categorical_summary(clean_df),
        correlations=correlations,
        target_correlations=target_corr,
        segments=_segments(clean_df, target) if task == "regression" else [],
        trend_column=trend_col,
        trend_metric=trend_metric,
        trend=trend,
        feature_importance=importance,
        model_metric=PRIMARY_LABEL.get(evaluation.primary_metric) if evaluation else None,
        model_score=evaluation.metrics.get(evaluation.primary_metric) if evaluation else None,
        evaluation=evaluation,
        leakage_suspects=leakage,
        warnings=warnings,
    )
    log.info("Analysis done: target=%s task=%s score=%s", target, task, result.model_score)
    return result