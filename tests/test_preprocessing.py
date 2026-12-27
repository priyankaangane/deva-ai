# """Tests for deva_ai.core.preprocessing."""
# from pathlib import Path

# import pandas as pd
# import pytest
# from pandas.api import types as ptypes

# from deva_ai.core.io import load_dataframe
# from deva_ai.core.preprocessing import CleaningConfig, clean_dataframe

# SAMPLE = Path(__file__).parent / "data" / "sample_sales.csv"


# @pytest.fixture
# def sample_df():
#     df, _ = load_dataframe(SAMPLE)
#     return df


# def test_sample_end_to_end(sample_df):
#     df, report = clean_dataframe(sample_df)
#     assert report.duplicates_removed == 1
#     assert report.final_shape[0] == 11
#     assert report.missing_after == 0
#     assert "order_id" in [d.column for d in report.columns_dropped]
#     assert ptypes.is_float_dtype(df["price"])
#     assert ptypes.is_datetime64_any_dtype(df["order_date"])
#     assert df["order_date"].dt.year.min() == 2024        # old bug turned dates into 20240115
#     assert df["discount"].max() == 20                    # "20%" -> 20
#     assert ptypes.is_integer_dtype(df["units"])          # whole numbers stay whole
#     assert (df["region"] == "Unknown").sum() == 1
#     assert df["price"].max() < 9999                      # outlier clipped


# def test_target_is_never_clipped(sample_df):
#     df, report = clean_dataframe(sample_df, CleaningConfig(target="price"))
#     assert df["price"].max() == 9999
#     assert "price" not in [c.column for c in report.outliers_clipped]


# def test_rows_with_missing_target_removed(sample_df):
#     df, report = clean_dataframe(sample_df, CleaningConfig(target="customer_rating"))
#     assert report.rows_dropped_missing_target == 2
#     assert df["customer_rating"].notna().all()


# def test_unknown_target_raises(sample_df):
#     with pytest.raises(ValueError, match="not found"):
#         clean_dataframe(sample_df, CleaningConfig(target="nope"))


# def test_paid_and_width_are_not_treated_as_ids():
#     df = pd.DataFrame({"paid": range(30), "width": range(100, 130), "user_id": range(30)})
#     out, report = clean_dataframe(df)
#     dropped = [d.column for d in report.columns_dropped]
#     assert dropped == ["user_id"]
#     assert {"paid", "width"} <= set(out.columns)


# def test_placeholders_become_missing_then_filled():
#     df = pd.DataFrame({"city": ["Pune", "N/A", "Mumbai", " null ", "Pune"], "v": [1, 2, 3, 4, 5]})
#     out, report = clean_dataframe(df)
#     assert report.null_tokens_replaced == 2
#     assert (out["city"] == "Unknown").sum() == 2


# def test_constant_and_mostly_empty_columns_dropped():
#     df = pd.DataFrame({"same": ["x"] * 10, "empty": [None] * 8 + [1, 2], "v": range(10)})
#     out, report = clean_dataframe(df)
#     assert set(d.column for d in report.columns_dropped) == {"same", "empty"}


# def test_european_dates_and_text_dates():
#     df = pd.DataFrame({"d": ["15/01/2024", "20/02/2024", "03/03/2024", "28/04/2024"], "v": [1, 2, 3, 4]})
#     out, _ = clean_dataframe(df)
#     assert ptypes.is_datetime64_any_dtype(out["d"])


"""Tests for deva_ai.core.preprocessing."""
from pathlib import Path

import pandas as pd
import pytest
from pandas.api import types as ptypes

from deva_ai.core.io import load_dataframe
from deva_ai.core.preprocessing import CleaningConfig, clean_dataframe

SAMPLE = Path(__file__).parent / "data" / "sample_sales.csv"


@pytest.fixture
def sample_df():
    df, _ = load_dataframe(SAMPLE)
    return df


def test_sample_end_to_end(sample_df):
    df, report = clean_dataframe(sample_df)
    assert report.duplicates_removed == 1
    assert report.final_shape[0] == 11
    assert report.missing_after == 0
    assert "order_id" in list(d.column for d in report.columns_dropped)
    assert ptypes.is_float_dtype(df["price"])
    assert ptypes.is_datetime64_any_dtype(df["order_date"])
    assert df["order_date"].dt.year.min() == 2024        # old bug turned dates into 20240115
    assert df["discount"].max() == 20                    # "20%" -> 20
    assert ptypes.is_integer_dtype(df["units"])          # whole numbers stay whole
    assert (df["region"] == "Unknown").sum() == 1
    assert df["price"].max() == 9999                     # default policy keeps real values
    assert any(o.column == "price" and o.action == "kept" for o in report.outliers_clipped)


def test_clip_policy_caps_outliers(sample_df):
    df, report = clean_dataframe(sample_df, CleaningConfig(outlier_policy="clip"))
    assert df["price"].max() < 9999
    assert report.outlier_policy == "clip"
    assert all(o.action == "clipped" for o in report.outliers_clipped)


def test_unknown_outlier_policy_raises(sample_df):
    with pytest.raises(ValueError, match="outlier policy"):
        clean_dataframe(sample_df, CleaningConfig(outlier_policy="delete"))


def test_target_is_never_clipped(sample_df):
    df, report = clean_dataframe(sample_df, CleaningConfig(target="price", outlier_policy="clip"))
    assert df["price"].max() == 9999
    assert "price" not in list(c.column for c in report.outliers_clipped)


def test_rows_with_missing_target_removed(sample_df):
    df, report = clean_dataframe(sample_df, CleaningConfig(target="customer_rating"))
    assert report.rows_dropped_missing_target == 2
    assert df["customer_rating"].notna().all()


def test_unknown_target_raises(sample_df):
    with pytest.raises(ValueError, match="not found"):
        clean_dataframe(sample_df, CleaningConfig(target="nope"))


def test_paid_and_width_are_not_treated_as_ids():
    df = pd.DataFrame({"paid": range(30), "width": range(100, 130), "user_id": range(30)})
    out, report = clean_dataframe(df)
    assert list(d.column for d in report.columns_dropped) == ["user_id"]
    assert {"paid", "width"} <= set(out.columns)


def test_placeholders_become_missing_then_filled():
    df = pd.DataFrame({"city": ["Pune", "N/A", "Mumbai", " null ", "Pune"], "v": [1, 2, 3, 4, 5]})
    out, report = clean_dataframe(df)
    assert report.null_tokens_replaced == 2
    assert (out["city"] == "Unknown").sum() == 2


def test_constant_and_mostly_empty_columns_dropped():
    df = pd.DataFrame({"same": ["x"] * 10, "empty": [None] * 8 + [1, 2], "v": range(10)})
    out, report = clean_dataframe(df)
    assert set(d.column for d in report.columns_dropped) == {"same", "empty"}


def test_european_dates_and_text_dates():
    df = pd.DataFrame({"d": ["15/01/2024", "20/02/2024", "03/03/2024", "28/04/2024"], "v": [1, 2, 3, 4]})
    out, _ = clean_dataframe(df)
    assert ptypes.is_datetime64_any_dtype(out["d"])