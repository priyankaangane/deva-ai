"""Safe file handling: validate uploads, load CSV/XLSX, save/load frames between stages.

Replaces the old FileHandlingTool and utils.save_uploaded_file.
No Streamlit and no LLM code here, so everything is unit-testable.
"""

from __future__ import annotations

import csv
import datetime as dt
import logging
import re
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd

from deva_ai.config.settings import settings

log = logging.getLogger(__name__)

SUPPORTED_EXTENSIONS = {".csv": "csv", ".xlsx": "xlsx"}
# utf-8-sig first: it reads normal UTF-8 and also strips an Excel BOM from the first header.
CSV_ENCODINGS = ("utf-8-sig", "cp1252", "latin-1")


class DataLoadError(Exception):
    """Raised with a user-friendly message when a file cannot be accepted or read."""


# ---------- Upload handling ----------

def file_type_of(name: str) -> str:
    ext = Path(name).suffix.lower()
    if ext not in SUPPORTED_EXTENSIONS:
        raise DataLoadError(
            f"Unsupported file type '{ext or 'none'}'. Please upload a .csv or .xlsx file."
        )
    return SUPPORTED_EXTENSIONS[ext]


def safe_filename(name: str) -> str:
    """Strip path parts and unsafe characters from an uploaded file name."""
    p = Path(name)
    stem = re.sub(r"[^A-Za-z0-9_-]+", "_", p.stem).strip("_") or "dataset"
    return f"{stem[:80]}{p.suffix.lower()}"


def save_upload(data: bytes, original_name: str, dest_dir: Path) -> Path:
    """Validate an uploaded file and write it to dest_dir. Returns the saved path."""
    file_type_of(original_name)  # validate type BEFORE writing anything
    if not data:
        raise DataLoadError("The uploaded file is empty.")
    size_mb = len(data) / (1024 * 1024)
    if size_mb > settings.max_upload_mb:
        raise DataLoadError(
            f"File is {size_mb:.1f} MB; the limit is {settings.max_upload_mb} MB."
        )
    dest_dir.mkdir(parents=True, exist_ok=True)
    path = dest_dir / safe_filename(original_name)
    path.write_bytes(data)
    log.info("Saved upload %s (%.2f MB)", path.name, size_mb)
    return path


# ---------- Reading ----------

def _detect_delimiter(sample: str) -> str:
    try:
        return csv.Sniffer().sniff(sample, delimiters=",;\t|").delimiter
    except csv.Error:
        return ","


def _read_csv(path: Path) -> pd.DataFrame:
    head = path.read_bytes()[:65536]
    for enc in CSV_ENCODINGS:
        sep = _detect_delimiter(head.decode(enc, errors="ignore"))
        try:
            df = pd.read_csv(path, sep=sep, encoding=enc, low_memory=False)
            log.info("Read CSV with encoding=%s sep=%r", enc, sep)
            return df
        except UnicodeDecodeError:
            continue
        except pd.errors.EmptyDataError as exc:
            raise DataLoadError("The CSV file has no data.") from exc
        except pd.errors.ParserError as exc:
            raise DataLoadError(f"The CSV file could not be parsed: {exc}") from exc
    raise DataLoadError(
        "Could not detect the file's text encoding. Save it as 'CSV UTF-8' and try again."
    )


def _read_excel(path: Path) -> tuple[pd.DataFrame, list[str]]:
    warnings: list[str] = []
    try:
        with pd.ExcelFile(path, engine="openpyxl") as xls:
            sheets = xls.sheet_names
            if not sheets:
                raise DataLoadError("The Excel file has no sheets.")
            if len(sheets) > 1:
                warnings.append(
                    f"The workbook has {len(sheets)} sheets; only the first ('{sheets[0]}') was loaded."
                )
            df = xls.parse(sheets[0])
    except DataLoadError:
        raise
    except Exception as exc:
        raise DataLoadError(f"The Excel file could not be read: {exc}") from exc
    return df, warnings


def _clean_column_names(df: pd.DataFrame) -> tuple[pd.DataFrame, list[str]]:
    """Make column names non-empty, trimmed strings and unique."""
    new_names: list[str] = []
    seen: set[str] = set()
    for i, col in enumerate(df.columns):
        name = str(col).strip()
        if not name or name.lower().startswith("unnamed:"):
            name = f"column_{i + 1}"
        base, k = name, 1
        while name in seen:
            k += 1
            name = f"{base}_{k}"
        seen.add(name)
        new_names.append(name)
    changed = sum(1 for old, new in zip(df.columns, new_names) if str(old) != new)
    df = df.copy()
    df.columns = new_names
    warnings = [f"{changed} column name(s) were blank, duplicated or padded and were renamed."] if changed else []
    return df, warnings


def load_dataframe(path: Path) -> tuple[pd.DataFrame, list[str]]:
    """Load a CSV/XLSX file. Returns (dataframe, warnings). Raises DataLoadError."""
    path = Path(path)
    if not path.exists():
        raise DataLoadError(f"File not found: {path.name}")

    warnings: list[str] = []
    if file_type_of(path.name) == "csv":
        df = _read_csv(path)
    else:
        df, sheet_warnings = _read_excel(path)
        warnings += sheet_warnings

    # Drop rows/columns that are completely empty (common in Excel exports).
    before_rows, before_cols = df.shape
    df = df.dropna(how="all").dropna(axis=1, how="all")
    dropped_rows, dropped_cols = before_rows - df.shape[0], before_cols - df.shape[1]
    if dropped_rows or dropped_cols:
        warnings.append(f"Removed {dropped_rows} empty row(s) and {dropped_cols} empty column(s).")

    if df.empty or df.shape[1] == 0:
        raise DataLoadError("The file contains no data rows.")

    df, name_warnings = _clean_column_names(df)
    warnings += name_warnings
    df = df.reset_index(drop=True)

    if len(df) > settings.max_rows_full:
        warnings.append(
            f"Large dataset ({len(df):,} rows). Charts and models will use a sample for speed."
        )
    return df, warnings


# ---------- Saving between stages ----------

def save_frame(df: pd.DataFrame, path_without_suffix: Path) -> Path:
    """Save with dtypes preserved: Parquet, or pickle if Parquet can't store a column."""
    path_without_suffix = Path(path_without_suffix)
    path_without_suffix.parent.mkdir(parents=True, exist_ok=True)
    pq_path = path_without_suffix.with_suffix(".parquet")
    try:
        df.to_parquet(pq_path, index=False)
        return pq_path
    except Exception as exc:  # e.g. a column mixing numbers and text
        log.warning("Parquet save failed (%s); using pickle instead.", exc)
        if pq_path.exists():
            pq_path.unlink()
        pkl_path = path_without_suffix.with_suffix(".pkl")
        df.to_pickle(pkl_path)
        return pkl_path


def load_frame(path: Path) -> pd.DataFrame:
    """Load a frame written by save_frame (our own files only; never user-supplied pickles)."""
    path = Path(path)
    if path.suffix == ".parquet":
        return pd.read_parquet(path)
    if path.suffix == ".pkl":
        return pd.read_pickle(path)
    raise ValueError(f"Unknown frame format: {path.suffix}")


# ---------- JSON safety ----------

def to_json_safe(value: Any) -> Any:
    """Convert pandas/NumPy values (Timestamp, NaN, int64...) into JSON-safe Python values."""
    if isinstance(value, dict):
        return {str(k): to_json_safe(v) for k, v in value.items()}
    if isinstance(value, (list, tuple)):
        return [to_json_safe(v) for v in value]
    if value is None or value is pd.NaT:
        return None
    if isinstance(value, (dt.datetime, dt.date)):  # includes pd.Timestamp
        return value.isoformat()
    if isinstance(value, pd.Timedelta):
        return str(value)
    if isinstance(value, np.bool_):
        return bool(value)
    if isinstance(value, np.integer):
        return int(value)
    if isinstance(value, np.floating):
        value = float(value)
    if isinstance(value, float):
        return None if (np.isnan(value) or np.isinf(value)) else value
    try:
        if pd.isna(value):
            return None
    except (TypeError, ValueError):
        pass
    if isinstance(value, (str, int, bool)):
        return value
    return str(value)


def preview_records(df: pd.DataFrame, n: int = 5) -> list[dict[str, Any]]:
    return [to_json_safe(row) for row in df.head(n).to_dict("records")]