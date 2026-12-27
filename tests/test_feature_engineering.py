"""Tests for deva_ai.core.feature_engineering."""
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from deva_ai.core.feature_engineering import (
    FeatureConfig,
    engineer_features,
    load_artifacts,
    save_artifacts,
)
from deva_ai.core.io import load_dataframe
from deva_ai.core.preprocessing import CleaningConfig, clean_dataframe

SAMPLE = Path(__file__).parent / "data" / "sample_sales.csv"


@pytest.fixture
def clean_sample():
    raw, _ = load_dataframe(SAMPLE)
    clean, _ = clean_dataframe(raw, CleaningConfig(target="price"))
    return clean


def test_sample_features_and_target_untouched(clean_sample):
    out, report, _ = engineer_features(clean_sample, FeatureConfig(target="price"))
    assert out["price"].tolist() == clean_sample["price"].tolist()     # target unchanged
    assert "price" not in report.feature_columns
    assert {"order_date_year", "order_date_month", "order_date_dayofweek"} <= set(out.columns)
    assert any(c.startswith("region_") for c in out.columns)           # one-hot, not label codes
    assert len(report.feature_columns) == 15                           # 5 region + 4 product + 3 date + 3 numeric
    assert report.final_shape == [11, 16]
    assert not out.isna().any().any()


def test_scalers_are_reversible(clean_sample, tmp_path):
    out, _, art = engineer_features(clean_sample, FeatureConfig(target="price"))
    path = save_artifacts(art, tmp_path / "fe.joblib")
    restored = load_artifacts(path).scalers["units"].inverse_transform(out[["units"]]).ravel()
    assert np.allclose(restored, clean_sample["units"])


def test_minmax_scaling_range(clean_sample):
    out, report, _ = engineer_features(clean_sample, FeatureConfig(target="price", scaling="minmax"))
    assert out["discount"].between(0, 1).all()
    assert report.scaling_applied["discount"] == "minmax"


def test_binary_numeric_not_scaled():
    df = pd.DataFrame({"flag": [0, 1] * 10, "v": range(20)})
    out, report, _ = engineer_features(df)
    assert report.scaling_applied["flag"] == "not scaled (binary)"
    assert set(out["flag"]) == {0, 1}


def test_high_cardinality_and_free_text():
    df = pd.DataFrame({
        "city": [f"c{i % 40}" for i in range(100)],     # 40 categories -> frequency
        "note": [f"note {i}" for i in range(100)],      # unique text -> dropped
        "v": range(100),
    })
    out, report, _ = engineer_features(df)
    assert "city_freq" in out.columns
    assert "note" in [d.column for d in report.columns_dropped]


def test_categorical_target_kept_raw():
    df = pd.DataFrame({"segment": ["A", "B"] * 10, "v": range(20)})
    out, _, _ = engineer_features(df, FeatureConfig(target="segment"))
    assert out["segment"].tolist() == df["segment"].tolist()