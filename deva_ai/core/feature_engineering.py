"""Feature engineering stage. Replaces the old FeatureEngineeringTool.

Output is used ONLY for model-based analysis (feature importance).
Charts and AI insights use the cleaned data so users see real values.

Rules:
  - the target column is never scaled or encoded
  - numeric: scaled (auto = robust for skewed/outlier-heavy, else standard); binary 0/1 left as is
  - categorical: one-hot (<= 15 categories) or frequency encoding (more); free text dropped
  - datetime: split into year, month, day of week
  - fitted scalers/encoders are returned so results can be reversed or reused
"""
from __future__ import annotations

import logging
from dataclasses import dataclass, field
from pathlib import Path
from typing import Literal

import joblib
import pandas as pd
from pandas.api import types as ptypes
from sklearn.preprocessing import MinMaxScaler, RobustScaler, StandardScaler

from deva_ai.core.io import preview_records
from deva_ai.core.schemas import ColumnDrop, FeatureReport

log = logging.getLogger(__name__)

ScalingMethod = Literal["auto", "standard", "minmax", "robust"]
_SCALERS = {"standard": StandardScaler, "minmax": MinMaxScaler, "robust": RobustScaler}


@dataclass(frozen=True)
class FeatureConfig:
    target: str | None = None
    scaling: ScalingMethod = "auto"
    max_onehot_categories: int = 15
    max_category_ratio: float = 0.5        # above this share of unique values -> free text
    skew_threshold: float = 1.0
    outlier_share_threshold: float = 0.05


@dataclass
class FeatureArtifacts:
    scalers: dict = field(default_factory=dict)                       # column -> fitted scaler
    onehot_columns: dict[str, list[str]] = field(default_factory=dict)
    frequency_maps: dict[str, dict] = field(default_factory=dict)
    feature_columns: list[str] = field(default_factory=list)


def save_artifacts(artifacts: FeatureArtifacts, path: Path) -> Path:
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    joblib.dump(artifacts, path)
    return path


def load_artifacts(path: Path) -> FeatureArtifacts:
    return joblib.load(Path(path))  # our own files only


def _choose_scaler(s: pd.Series, cfg: FeatureConfig) -> str:
    skew = float(s.skew()) if len(s) > 2 else 0.0
    q1, q3 = s.quantile([0.25, 0.75])
    iqr = q3 - q1
    share = float(((s < q1 - 1.5 * iqr) | (s > q3 + 1.5 * iqr)).mean()) if iqr > 0 else 0.0
    if abs(skew) > cfg.skew_threshold or share > cfg.outlier_share_threshold:
        return "robust"
    return "standard"


def engineer_features(
    df: pd.DataFrame, config: FeatureConfig | None = None
) -> tuple[pd.DataFrame, FeatureReport, FeatureArtifacts]:
    cfg = config or FeatureConfig()
    target = cfg.target
    if target is not None and target not in df.columns:
        raise ValueError(f"Target column '{target}' not found in the dataset.")

    rows = len(df)
    cols: dict[str, pd.Series] = {}
    numeric, categorical, dates = [], [], []
    scaling, encoding = {}, {}
    generated: list[str] = []
    drops: list[ColumnDrop] = []
    warnings: list[str] = []
    art = FeatureArtifacts()

    for col in df.columns:
        if col == target:
            continue
        s = df[col]
        if ptypes.is_bool_dtype(s):
            cols[col] = s.astype("int64")
            categorical.append(col)
            encoding[col] = "boolean to 0/1"
        elif ptypes.is_datetime64_any_dtype(s):
            dates.append(col)
            for part in ("year", "month", "dayofweek"):
                name = f"{col}_{part}"
                cols[name] = getattr(s.dt, part).astype("float64")
                generated.append(name)
            encoding[col] = "split into year, month, day of week"
        elif ptypes.is_numeric_dtype(s):
            numeric.append(col)
            cols[col] = s.astype("float64")
        else:
            text = s.astype(str)
            n_unique = int(text.nunique())
            if n_unique <= cfg.max_onehot_categories:
                dummies = pd.get_dummies(text, prefix=col, prefix_sep="_", dtype="int64")
                for c in dummies.columns:
                    cols[c] = dummies[c]
                art.onehot_columns[col] = list(dummies.columns)
                generated += list(dummies.columns)
                encoding[col] = f"one-hot ({len(dummies.columns)} columns)"
                categorical.append(col)
            elif n_unique / max(rows, 1) <= cfg.max_category_ratio:
                freq = text.value_counts(normalize=True)
                name = f"{col}_freq"
                cols[name] = text.map(freq).astype("float64")
                art.frequency_maps[col] = freq.to_dict()
                generated.append(name)
                encoding[col] = "frequency encoding (too many categories for one-hot)"
                categorical.append(col)
            else:
                drops.append(ColumnDrop(column=col, reason=f"free text ({n_unique} distinct values) can't be used as a feature"))

    for col in numeric:
        s = cols[col]
        if s.nunique(dropna=True) <= 2:
            scaling[col] = "not scaled (binary)"
            continue
        method = cfg.scaling if cfg.scaling != "auto" else _choose_scaler(s, cfg)
        scaler = _SCALERS[method]()
        cols[col] = pd.Series(scaler.fit_transform(s.to_frame()).ravel(), index=s.index)
        art.scalers[col] = scaler
        scaling[col] = method

    out = pd.DataFrame(cols, index=df.index)
    if target is not None:
        out[target] = df[target]  # unchanged
    art.feature_columns = [c for c in out.columns if c != target]

    if not art.feature_columns:
        raise ValueError("No usable feature columns remain after feature engineering.")
    if out[art.feature_columns].isna().any().any():
        warnings.append("Some feature values are missing; run cleaning first for best results.")

    steps = [f"Scaled {sum(1 for m in scaling.values() if not m.startswith('not'))} numeric column(s)."]
    if encoding:
        steps.append(f"Encoded {len(encoding)} categorical/date column(s), creating {len(generated)} new column(s).")
    if drops:
        steps.append(f"Dropped {len(drops)} free-text column(s): " + ", ".join(d.column for d in drops) + ".")
    if target:
        steps.append(f"Target '{target}' kept unchanged.")

    report = FeatureReport(
        target=target,
        original_shape=[int(df.shape[0]), int(df.shape[1])],
        final_shape=[int(out.shape[0]), int(out.shape[1])],
        numerical_features=numeric,
        categorical_features=categorical,
        datetime_features=dates,
        scaling_applied=scaling,
        encoding_applied=encoding,
        generated_columns=generated,
        columns_dropped=drops,
        feature_columns=art.feature_columns,
        preview=preview_records(out),
        steps=steps,
        warnings=warnings,
    )
    log.info("Features: %s -> %s", report.original_shape, report.final_shape)
    return out, report, art