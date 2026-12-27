
"""Tests for deva_ai.core.io and deva_ai.core.profiling."""
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from deva_ai.core.io import (
    DataLoadError,
    load_dataframe,
    load_frame,
    safe_filename,
    save_frame,
    save_upload,
    to_json_safe,
)
from deva_ai.core.profiling import profile_dataframe

SAMPLE = Path(__file__).parent / "data" / "sample_sales.csv"


def test_unsupported_extension_rejected(tmp_path):
    with pytest.raises(DataLoadError, match="Unsupported"):
        save_upload(b"a,b\n1,2\n", "data.txt", tmp_path)


def test_empty_upload_rejected(tmp_path):
    with pytest.raises(DataLoadError, match="empty"):
        save_upload(b"", "data.csv", tmp_path)


def test_safe_filename_strips_paths_and_symbols():
    assert safe_filename("../../evil name!!.CSV") == "evil_name.csv"


def test_semicolon_latin1_csv(tmp_path):
    p = tmp_path / "eu.csv"
    rows = "name;city;amount\n" + "\n".join(f"José{i};Málaga;{i}" for i in range(10)) + "\n"
    p.write_bytes(rows.encode("latin-1"))
    df, _ = load_dataframe(p)
    assert list(df.columns) == ["name", "city", "amount"]
    assert df.loc[0, "city"] == "Málaga"


def test_bom_header_is_clean(tmp_path):
    p = tmp_path / "bom.csv"
    p.write_bytes("\ufeffid,value\n1,2\n".encode("utf-8"))
    df, _ = load_dataframe(p)
    assert list(df.columns) == ["id", "value"]


def test_blank_and_duplicate_headers_renamed(tmp_path):
    p = tmp_path / "dup.csv"
    p.write_text(",sales,sales\n1,2,3\n")
    df, warnings = load_dataframe(p)
    assert len(set(df.columns)) == 3
    assert any("renamed" in w for w in warnings)


def test_header_only_csv_rejected(tmp_path):
    p = tmp_path / "header.csv"
    p.write_text("a,b\n")
    with pytest.raises(DataLoadError, match="no data"):
        load_dataframe(p)


def test_excel_with_dates_loads_and_previews(tmp_path):
    p = tmp_path / "book.xlsx"
    pd.DataFrame({"d": pd.to_datetime(["2024-01-01", "2024-02-01"]), "v": [1.5, np.nan]}).to_excel(p, index=False)
    df, _ = load_dataframe(p)
    result = profile_dataframe(df, "book.xlsx", "xlsx")
    assert result.preview[0]["d"].startswith("2024-01-01")   # the old json.dumps crash
    assert result.preview[1]["v"] is None


def test_parquet_round_trip_keeps_datetime(tmp_path):
    df = pd.DataFrame({"d": pd.to_datetime(["2024-01-01", "2024-01-02"]), "n": [1, 2]})
    path = save_frame(df, tmp_path / "frame")
    assert path.suffix == ".parquet"
    assert pd.api.types.is_datetime64_any_dtype(load_frame(path)["d"])


def test_mixed_type_column_falls_back_to_pickle(tmp_path):
    df = pd.DataFrame({"mixed": [1, "a", 2.5]})
    path = save_frame(df, tmp_path / "frame")
    assert path.suffix == ".pkl"
    assert load_frame(path)["mixed"].tolist() == [1, "a", 2.5]


def test_to_json_safe_handles_pandas_types():
    out = to_json_safe({"t": pd.Timestamp("2024-01-01"), "n": np.int64(3), "f": np.nan, "x": pd.NaT})
    assert out == {"t": "2024-01-01T00:00:00", "n": 3, "f": None, "x": None}


def test_profile_sample_dataset():
    df, _ = load_dataframe(SAMPLE)
    result = profile_dataframe(df, SAMPLE.name, "csv")
    assert (result.rows, result.columns) == (12, 8)
    assert result.duplicate_rows == 1
    kinds = {c.name: c.kind for c in result.column_profiles}
    assert kinds["units"] == "numeric"
    assert kinds["price"] in ("categorical", "text")   # "$1,200.50" is text until Step 3 cleans it
