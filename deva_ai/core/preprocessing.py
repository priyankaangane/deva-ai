# """Data cleaning stage. Replaces the old DataPreprocessingTool.

# Fixed step order (each step depends on the previous one):
#   1. tidy text + turn placeholders (N/A, null, -) into real missing values
#   2. remove duplicate rows
#   3. parse numbers stored as text ($1,200.50 / 15% / 1,000)
#   4. detect date columns (BEFORE any character handling, unlike the old code)
#   5. drop identifier, mostly-empty and constant columns (never the target)
#   6. drop rows where the target is missing
#   7. fill remaining missing values
#   8. clip outliers with the IQR rule (never the target)
# """
# from __future__ import annotations

# import logging
# import re
# from dataclasses import dataclass

# import numpy as np
# import pandas as pd
# from pandas.api import types as ptypes

# from deva_ai.core.io import preview_records
# from deva_ai.core.schemas import (
#     CleaningReport,
#     ColumnDrop,
#     MissingFill,
#     OutlierClip,
#     TypeChange,
# )

# log = logging.getLogger(__name__)

# NULL_TOKENS = {"", "na", "n/a", "nan", "null", "none", "-", "--", "?", "missing"}
# _NUMBER_NOISE = re.compile(r"[\s$€£₹,]")
# _DATE_HINT = re.compile(r"\d{1,4}[-/.]\d{1,2}[-/.]\d{1,4}|[A-Za-z]{3,9}\.?\s+\d{1,2}")
# # Whole-word ID names: id, ID, order_id, customer id, uuid, guid. NOT paid, width, valid.
# _ID_NAME = re.compile(r"(^|[_\s-])(id|uuid|guid)$|^(id|uuid|guid)([_\s-]|$)", re.IGNORECASE)


# @dataclass(frozen=True)
# class CleaningConfig:
#     target: str | None = None
#     numeric_parse_threshold: float = 0.9   # share of values that must parse as numbers
#     date_parse_threshold: float = 0.9      # share of values that must parse as dates
#     drop_missing_pct: float = 60.0         # drop columns at least this % empty
#     id_unique_ratio: float = 0.95
#     outlier_policy: str = "keep"          # "keep" = report only, "clip" = cap to the IQR range
#     iqr_k: float = 1.5
#     min_unique_for_outliers: int = 10      # skip codes/ratings with few distinct values


# def _is_text(s: pd.Series) -> bool:
#     return ptypes.is_object_dtype(s) or ptypes.is_string_dtype(s)


# # ---------- Step 1 ----------
# def _normalize_text(df: pd.DataFrame) -> int:
#     replaced = 0
#     for col in df.columns:
#         s = df[col]
#         if not _is_text(s):
#             continue
#         mask = s.notna()
#         tidy = s[mask].astype(str).str.strip().str.replace(r"\s+", " ", regex=True)
#         is_null = tidy.str.lower().isin(NULL_TOKENS)
#         replaced += int(is_null.sum())
#         tidy = tidy.where(~is_null, np.nan)
#         df.loc[mask, col] = tidy
#     return replaced


# # ---------- Step 3 ----------
# def _try_numeric(s: pd.Series, threshold: float) -> tuple[pd.Series, bool] | None:
#     non_null = s.dropna().astype(str)
#     if non_null.empty:
#         return None
#     cleaned = non_null.str.replace(_NUMBER_NOISE, "", regex=True)
#     is_pct = cleaned.str.endswith("%")
#     nums = pd.to_numeric(cleaned.str.rstrip("%"), errors="coerce")
#     if nums.notna().mean() < threshold:
#         return None
#     return nums.reindex(s.index).astype("float64"), bool(is_pct.mean() > 0.5)


# # ---------- Step 4 ----------
# def _try_datetime(s: pd.Series, threshold: float) -> pd.Series | None:
#     non_null = s.dropna().astype(str)
#     if non_null.empty or non_null.head(200).str.contains(_DATE_HINT).mean() < 0.8:
#         return None
#     try:
#         parsed = pd.to_datetime(non_null, errors="coerce", format="mixed")
#     except (ValueError, TypeError):
#         return None
#     if parsed.notna().mean() < threshold or getattr(parsed.dt, "tz", None) is not None:
#         return None
#     return parsed.reindex(s.index)


# def clean_dataframe(df: pd.DataFrame, config: CleaningConfig | None = None) -> tuple[pd.DataFrame, CleaningReport]:
#     cfg = config or CleaningConfig()
#     target = cfg.target
#     if target is not None and target not in df.columns:
#         raise ValueError(f"Target column '{target}' not found in the dataset.")

#     df = df.copy()
#     original_shape = [int(df.shape[0]), int(df.shape[1])]
#     steps: list[str] = []
#     warnings: list[str] = []
#     drops: list[ColumnDrop] = []
#     type_changes: list[TypeChange] = []
#     fills: list[MissingFill] = []
#     clips: list[OutlierClip] = []

#     # 1. Tidy text
#     null_tokens = _normalize_text(df)
#     missing_before = int(df.isna().sum().sum())
#     if null_tokens:
#         steps.append(f"Converted {null_tokens} placeholder value(s) such as 'N/A' to missing.")

#     # 2. Duplicates
#     before = len(df)
#     df = df.drop_duplicates().reset_index(drop=True)
#     duplicates = before - len(df)
#     if duplicates:
#         steps.append(f"Removed {duplicates} duplicate row(s).")

#     # 3 + 4. Numbers stored as text, then dates
#     for col in df.columns:
#         s = df[col]
#         if not _is_text(s):
#             continue
#         numeric = _try_numeric(s, cfg.numeric_parse_threshold)
#         if numeric is not None:
#             values, is_pct = numeric
#             lost = int(values.isna().sum() - s.isna().sum())
#             df[col] = values
#             reason = "percentage text to number" if is_pct else "numeric text (currency/separators) to number"
#             type_changes.append(TypeChange(column=col, from_type=str(s.dtype), to_type="float64", reason=reason))
#             if lost:
#                 warnings.append(f"'{col}': {lost} value(s) could not be read as numbers and were set to missing.")
#             continue
#         dates = _try_datetime(s, cfg.date_parse_threshold)
#         if dates is not None:
#             df[col] = dates
#             type_changes.append(TypeChange(column=col, from_type=str(s.dtype), to_type=str(dates.dtype), reason="date text to datetime"))
#     if type_changes:
#         steps.append(f"Converted {len(type_changes)} column(s) to proper numeric/date types.")

#     # 5. Drop ID / mostly-empty / constant columns (never the target)
#     rows = len(df)
#     for col in list(df.columns):
#         if col == target:
#             continue
#         s = df[col]
#         n = int(s.notna().sum())
#         missing_pct = (1 - n / rows) * 100 if rows else 0.0
#         unique = int(s.nunique(dropna=True))
#         reason = None
#         if missing_pct >= cfg.drop_missing_pct:
#             reason = f"{missing_pct:.0f}% of values missing"
#         elif unique <= 1:
#             reason = "single constant value"
#         elif n and unique / n >= cfg.id_unique_ratio and _ID_NAME.search(str(col)) and (ptypes.is_integer_dtype(s) or _is_text(s)):
#             reason = "identifier column (unique per row)"
#         elif n >= 50 and _is_text(s) and unique == n:
#             reason = "unique text in every row (identifier or free text)"
#         if reason:
#             df = df.drop(columns=col)
#             drops.append(ColumnDrop(column=col, reason=reason))
#     if drops:
#         steps.append(f"Dropped {len(drops)} column(s): " + ", ".join(d.column for d in drops) + ".")

#     # 6. Rows with missing target
#     target_rows_dropped = 0
#     if target is not None:
#         before = len(df)
#         df = df[df[target].notna()].reset_index(drop=True)
#         target_rows_dropped = before - len(df)
#         if target_rows_dropped:
#             steps.append(f"Removed {target_rows_dropped} row(s) with no value for target '{target}'.")

#     # 7. Fill missing values
#     for col in df.columns:
#         s = df[col]
#         count = int(s.isna().sum())
#         if count == 0:
#             continue
#         if ptypes.is_bool_dtype(s) or (not ptypes.is_numeric_dtype(s) and not ptypes.is_datetime64_any_dtype(s) and not _is_text(s)):
#             value, strategy = s.mode(dropna=True).iloc[0], "most frequent value"
#         elif ptypes.is_numeric_dtype(s):
#             non_null = s.dropna()
#             whole = bool((non_null % 1 == 0).all())
#             value = non_null.median()
#             if whole:
#                 value = round(value)
#             strategy = "median"
#         elif ptypes.is_datetime64_any_dtype(s):
#             value, strategy = s.median(), "median date"
#         else:
#             value, strategy = "Unknown", "constant 'Unknown'"
#         df[col] = s.fillna(value)
#         fills.append(MissingFill(column=col, count=count, strategy=strategy, value=str(value)))
#     if fills:
#         steps.append(f"Filled missing values in {len(fills)} column(s).")

#     # Keep whole-number float columns as integers (e.g. units 2.0 -> 2)
#     for col in df.columns:
#         s = df[col]
#         if ptypes.is_float_dtype(s) and s.notna().all() and len(s) and (s % 1 == 0).all():
#             df[col] = s.astype("int64")

#     # # 8. Outliers (IQR), never the target
#     # if cfg.clip_outliers:
#     #     for col in df.columns:
#     #         s = df[col]
#     #         if col == target or ptypes.is_bool_dtype(s) or not ptypes.is_numeric_dtype(s):
#     #             continue
#     #         if s.nunique() < cfg.min_unique_for_outliers:
#     #             continue
#     #         q1, q3 = s.quantile([0.25, 0.75])
#     #         iqr = q3 - q1
#     #         if iqr == 0:
#     #             continue
#     #         lower, upper = q1 - cfg.iqr_k * iqr, q3 + cfg.iqr_k * iqr
#     #         n_out = int(((s < lower) | (s > upper)).sum())
#     #         if n_out:
#     #             df[col] = s.clip(lower, upper)
#     #             clips.append(OutlierClip(column=col, count=n_out, lower=round(float(lower), 4), upper=round(float(upper), 4)))
#     #     if clips:
#     #         steps.append(f"Clipped {sum(c.count for c in clips)} outlier value(s) in {len(clips)} column(s) using the IQR rule.")



#     # 8. Outliers (IQR), never the target. "keep" reports them; "clip" caps them.
#     clip = cfg.outlier_policy == "clip"
#     for col in df.columns:
#         s = df[col]
#         if col == target or ptypes.is_bool_dtype(s) or not ptypes.is_numeric_dtype(s):
#             continue
#         if s.nunique() < cfg.min_unique_for_outliers:
#             continue
#         q1, q3 = s.quantile((0.25, 0.75))
#         iqr = q3 - q1
#         if iqr == 0:
#             continue
#         lower, upper = q1 - cfg.iqr_k * iqr, q3 + cfg.iqr_k * iqr
#         n_out = int(((s < lower) | (s > upper)).sum())
#         if n_out:
#             if clip:
#                 df[col] = s.clip(lower, upper)
#             clips.append(OutlierClip(column=col, count=n_out, lower=round(float(lower), 4),
#                                      upper=round(float(upper), 4), action="clipped" if clip else "kept"))
#     if clips:
#         total = sum(c.count for c in clips)
#         if clip:
#             steps.append(f"Clipped {total} outlier value(s) in {len(clips)} column(s) using the IQR rule.")
#         else:
#             steps.append(f"Detected {total} outlier value(s) in {len(clips)} column(s) using the IQR rule; kept as real values.")

#     report = CleaningReport(
#         target=target,
#         original_shape=original_shape,
#         final_shape=[int(df.shape[0]), int(df.shape[1])],
#         null_tokens_replaced=null_tokens,
#         duplicates_removed=duplicates,
#         rows_dropped_missing_target=target_rows_dropped,
#         missing_before=missing_before,
#         missing_after=int(df.isna().sum().sum()),
#         columns_dropped=drops,
#         type_changes=type_changes,
#         missing_filled=fills,
#         outliers_clipped=clips,
#         outlier_policy=cfg.outlier_policy,
#         column_dtypes={str(c): str(t) for c, t in df.dtypes.items()},
#         preview=preview_records(df),
#         steps=steps,
#         warnings=warnings,
#     )
#     log.info("Cleaned: %s -> %s", original_shape, report.final_shape)
#     return df, report

#     if df.empty:
#         raise ValueError("No rows remain after cleaning.")



"""Data cleaning stage. Replaces the old DataPreprocessingTool.

Fixed step order (each step depends on the previous one):
  1. tidy text + turn placeholders (N/A, null, -) into real missing values
  2. remove duplicate rows
  3. parse numbers stored as text ($1,200.50 / 15% / 1,000)
  4. detect date columns (BEFORE any character handling, unlike the old code)
  5. drop identifier, mostly-empty and constant columns (never the target)
  6. drop rows where the target is missing
  7. fill remaining missing values
  8. outliers with the IQR rule (never the target): "keep" reports them, "clip" caps them
"""
from __future__ import annotations

import logging
import re
from dataclasses import dataclass

import numpy as np
import pandas as pd
from pandas.api import types as ptypes

from deva_ai.core.io import preview_records
from deva_ai.core.schemas import (
    CleaningReport,
    ColumnDrop,
    MissingFill,
    OutlierClip,
    TypeChange,
)

log = logging.getLogger(__name__)

NULL_TOKENS = {"", "na", "n/a", "nan", "null", "none", "-", "--", "?", "missing"}
_NUMBER_NOISE = re.compile(r"[\s$€£₹,]")
_DATE_HINT = re.compile(r"\d{1,4}[-/.]\d{1,2}[-/.]\d{1,4}|[A-Za-z]{3,9}\.?\s+\d{1,2}")
# Whole-word ID names: id, ID, order_id, customer id, uuid, guid. NOT paid, width, valid.
_ID_NAME = re.compile(r"(^|[_\s-])(id|uuid|guid)$|^(id|uuid|guid)([_\s-]|$)", re.IGNORECASE)


@dataclass(frozen=True)
class CleaningConfig:
    target: str | None = None
    numeric_parse_threshold: float = 0.9   # share of values that must parse as numbers
    date_parse_threshold: float = 0.9      # share of values that must parse as dates
    drop_missing_pct: float = 60.0         # drop columns at least this % empty
    id_unique_ratio: float = 0.95
    outlier_policy: str = "keep"           # "keep" = report only, "clip" = cap to the IQR range
    iqr_k: float = 1.5
    min_unique_for_outliers: int = 10      # skip codes/ratings with few distinct values


def _is_text(s: pd.Series) -> bool:
    return ptypes.is_object_dtype(s) or ptypes.is_string_dtype(s)


# ---------- Step 1 ----------
def _normalize_text(df: pd.DataFrame) -> int:
    replaced = 0
    for col in df.columns:
        s = df[col]
        if not _is_text(s):
            continue
        mask = s.notna()
        tidy = s[mask].astype(str).str.strip().str.replace(r"\s+", " ", regex=True)
        is_null = tidy.str.lower().isin(NULL_TOKENS)
        replaced += int(is_null.sum())
        tidy = tidy.where(~is_null, np.nan)
        df.loc[mask, col] = tidy
    return replaced


# ---------- Step 3 ----------
def _try_numeric(s: pd.Series, threshold: float):
    non_null = s.dropna().astype(str)
    if non_null.empty:
        return None
    cleaned = non_null.str.replace(_NUMBER_NOISE, "", regex=True)
    is_pct = cleaned.str.endswith("%")
    nums = pd.to_numeric(cleaned.str.rstrip("%"), errors="coerce")
    if nums.notna().mean() < threshold:
        return None
    return nums.reindex(s.index).astype("float64"), bool(is_pct.mean() > 0.5)


# ---------- Step 4 ----------
def _try_datetime(s: pd.Series, threshold: float):
    non_null = s.dropna().astype(str)
    if non_null.empty or non_null.head(200).str.contains(_DATE_HINT).mean() < 0.8:
        return None
    try:
        parsed = pd.to_datetime(non_null, errors="coerce", format="mixed")
    except (ValueError, TypeError):
        return None
    if parsed.notna().mean() < threshold or getattr(parsed.dt, "tz", None) is not None:
        return None
    return parsed.reindex(s.index)


def clean_dataframe(df: pd.DataFrame, config: CleaningConfig | None = None):
    """Returns (cleaned dataframe, CleaningReport)."""
    cfg = config or CleaningConfig()
    target = cfg.target
    if target is not None and target not in df.columns:
        raise ValueError(f"Target column '{target}' not found in the dataset.")
    if cfg.outlier_policy not in ("keep", "clip"):
        raise ValueError(f"Unknown outlier policy '{cfg.outlier_policy}'. Use 'keep' or 'clip'.")

    df = df.copy()
    original_shape = [int(df.shape[0]), int(df.shape[1])]
    steps = []
    warnings = []
    drops = []
    type_changes = []
    fills = []
    clips = []

    # 1. Tidy text
    null_tokens = _normalize_text(df)
    missing_before = int(df.isna().sum().sum())
    if null_tokens:
        steps.append(f"Converted {null_tokens} placeholder value(s) such as 'N/A' to missing.")

    # 2. Duplicates
    before = len(df)
    df = df.drop_duplicates().reset_index(drop=True)
    duplicates = before - len(df)
    if duplicates:
        steps.append(f"Removed {duplicates} duplicate row(s).")

    # 3 + 4. Numbers stored as text, then dates
    for col in df.columns:
        s = df[col]
        if not _is_text(s):
            continue
        numeric = _try_numeric(s, cfg.numeric_parse_threshold)
        if numeric is not None:
            values, is_pct = numeric
            lost = int(values.isna().sum() - s.isna().sum())
            df[col] = values
            reason = "percentage text to number" if is_pct else "numeric text (currency/separators) to number"
            type_changes.append(TypeChange(column=col, from_type=str(s.dtype), to_type="float64", reason=reason))
            if lost:
                warnings.append(f"'{col}': {lost} value(s) could not be read as numbers and were set to missing.")
            continue
        dates = _try_datetime(s, cfg.date_parse_threshold)
        if dates is not None:
            df[col] = dates
            type_changes.append(TypeChange(column=col, from_type=str(s.dtype), to_type=str(dates.dtype),
                                           reason="date text to datetime"))
    if type_changes:
        steps.append(f"Converted {len(type_changes)} column(s) to proper numeric/date types.")

    # 5. Drop ID / mostly-empty / constant columns (never the target)
    rows = len(df)
    for col in list(df.columns):
        if col == target:
            continue
        s = df[col]
        n = int(s.notna().sum())
        missing_pct = (1 - n / rows) * 100 if rows else 0.0
        unique = int(s.nunique(dropna=True))
        reason = None
        if missing_pct >= cfg.drop_missing_pct:
            reason = f"{missing_pct:.0f}% of values missing"
        elif unique <= 1:
            reason = "single constant value"
        elif (n and unique / n >= cfg.id_unique_ratio and _ID_NAME.search(str(col))
              and (ptypes.is_integer_dtype(s) or _is_text(s))):
            reason = "identifier column (unique per row)"
        elif n >= 50 and _is_text(s) and unique == n:
            reason = "unique text in every row (identifier or free text)"
        if reason:
            df = df.drop(columns=col)
            drops.append(ColumnDrop(column=col, reason=reason))
    if drops:
        steps.append(f"Dropped {len(drops)} column(s): " + ", ".join(d.column for d in drops) + ".")

    # 6. Rows with missing target
    target_rows_dropped = 0
    if target is not None:
        before = len(df)
        df = df[df[target].notna()].reset_index(drop=True)
        target_rows_dropped = before - len(df)
        if target_rows_dropped:
            steps.append(f"Removed {target_rows_dropped} row(s) with no value for target '{target}'.")

    # 7. Fill missing values
    for col in df.columns:
        s = df[col]
        count = int(s.isna().sum())
        if count == 0:
            continue
        if ptypes.is_bool_dtype(s) or (not ptypes.is_numeric_dtype(s)
                                       and not ptypes.is_datetime64_any_dtype(s) and not _is_text(s)):
            value, strategy = s.mode(dropna=True).iloc[0], "most frequent value"
        elif ptypes.is_numeric_dtype(s):
            non_null = s.dropna()
            whole = bool((non_null % 1 == 0).all())
            value = non_null.median()
            if whole:
                value = round(value)
            strategy = "median"
        elif ptypes.is_datetime64_any_dtype(s):
            value, strategy = s.median(), "median date"
        else:
            value, strategy = "Unknown", "constant 'Unknown'"
        df[col] = s.fillna(value)
        fills.append(MissingFill(column=col, count=count, strategy=strategy, value=str(value)))
    if fills:
        steps.append(f"Filled missing values in {len(fills)} column(s).")

    # Keep whole-number float columns as integers (e.g. units 2.0 -> 2)
    for col in df.columns:
        s = df[col]
        if ptypes.is_float_dtype(s) and s.notna().all() and len(s) and (s % 1 == 0).all():
            df[col] = s.astype("int64")

    # 8. Outliers (IQR), never the target. "keep" reports them; "clip" caps them.
    clip = cfg.outlier_policy == "clip"
    for col in df.columns:
        s = df[col]
        if col == target or ptypes.is_bool_dtype(s) or not ptypes.is_numeric_dtype(s):
            continue
        if s.nunique() < cfg.min_unique_for_outliers:
            continue
        q1, q3 = s.quantile((0.25, 0.75))
        iqr = q3 - q1
        if iqr == 0:
            continue
        lower, upper = q1 - cfg.iqr_k * iqr, q3 + cfg.iqr_k * iqr
        n_out = int(((s < lower) | (s > upper)).sum())
        if n_out:
            if clip:
                df[col] = s.clip(lower, upper)
            clips.append(OutlierClip(column=col, count=n_out, lower=round(float(lower), 4),
                                     upper=round(float(upper), 4), action="clipped" if clip else "kept"))
    if clips:
        total = sum(c.count for c in clips)
        if clip:
            steps.append(f"Clipped {total} outlier value(s) in {len(clips)} column(s) using the IQR rule.")
        else:
            steps.append(f"Detected {total} outlier value(s) in {len(clips)} column(s) "
                         "using the IQR rule; kept as real values.")

    if df.empty:
        raise ValueError("No rows remain after cleaning.")

    report = CleaningReport(
        target=target,
        outlier_policy=cfg.outlier_policy,
        original_shape=original_shape,
        final_shape=[int(df.shape[0]), int(df.shape[1])],
        null_tokens_replaced=null_tokens,
        duplicates_removed=duplicates,
        rows_dropped_missing_target=target_rows_dropped,
        missing_before=missing_before,
        missing_after=int(df.isna().sum().sum()),
        columns_dropped=drops,
        type_changes=type_changes,
        missing_filled=fills,
        outliers_clipped=clips,
        column_dtypes={str(c): str(t) for c, t in df.dtypes.items()},
        preview=preview_records(df),
        steps=steps,
        warnings=warnings,
    )
    log.info("Cleaned: %s -> %s", original_shape, report.final_shape)
    return df, report