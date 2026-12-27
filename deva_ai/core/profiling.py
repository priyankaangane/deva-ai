
"""Dataset profiling: builds the IngestionResult shown on the Data Ingestion view."""
from __future__ import annotations

import logging

import pandas as pd
from pandas.api import types as ptypes

from deva_ai.core.io import preview_records
from deva_ai.core.schemas import ColumnKind, ColumnProfile, IngestionResult

log = logging.getLogger(__name__)

HIGH_MISSING_PCT = 50.0


def classify_column(s: pd.Series) -> ColumnKind:
    if ptypes.is_bool_dtype(s):
        return "boolean"
    if ptypes.is_datetime64_any_dtype(s):
        return "datetime"
    if ptypes.is_numeric_dtype(s):
        return "numeric"
    if ptypes.is_object_dtype(s) or isinstance(s.dtype, pd.CategoricalDtype) or ptypes.is_string_dtype(s):
        non_null = s.dropna()
        if non_null.empty:
            return "other"
        unique = non_null.nunique()
        # Few distinct values (or mostly repeated) -> categorical; otherwise free text.
        return "categorical" if unique <= 50 or unique / len(non_null) < 0.5 else "text"
    return "other"


def _sample_values(s: pd.Series, k: int = 3) -> list[str]:
    values = s.dropna().unique()[:k]
    return [str(v)[:50] for v in values]


def profile_dataframe(
    df: pd.DataFrame, file_name: str, file_type: str, warnings: list[str] | None = None
) -> IngestionResult:
    warnings = list(warnings or [])
    rows = len(df)
    profiles: list[ColumnProfile] = []

    for col in df.columns:
        s = df[col]
        missing = int(s.isna().sum())
        missing_pct = round(missing / rows * 100, 2) if rows else 0.0
        unique = int(s.nunique(dropna=True))
        profiles.append(
            ColumnProfile(
                name=str(col),
                dtype=str(s.dtype),
                kind=classify_column(s),
                missing=missing,
                missing_pct=missing_pct,
                unique=unique,
                sample_values=_sample_values(s),
            )
        )
        if missing_pct >= HIGH_MISSING_PCT:
            warnings.append(f"Column '{col}' is {missing_pct:.0f}% empty.")
        if unique <= 1:
            warnings.append(f"Column '{col}' has a single constant value.")

    try:
        duplicate_rows = int(df.duplicated().sum())
    except TypeError:  # unhashable cell values
        duplicate_rows = 0

    result = IngestionResult(
        file_name=file_name,
        file_type=file_type,
        rows=rows,
        columns=df.shape[1],
        memory_mb=round(df.memory_usage(deep=True).sum() / 1e6, 2),
        duplicate_rows=duplicate_rows,
        total_missing=int(df.isna().sum().sum()),
        column_profiles=profiles,
        preview=preview_records(df),
        warnings=warnings,
    )
    log.info("Profiled %s: %d rows x %d cols", file_name, result.rows, result.columns)
    return result
