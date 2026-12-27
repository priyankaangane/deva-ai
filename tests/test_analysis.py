"""Tests for deva_ai.core.analysis and deva_ai.llm.client (no network calls)."""
import dataclasses
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from deva_ai.config.settings import settings
from deva_ai.core.analysis import analyze, sample_rows
from deva_ai.core.feature_engineering import FeatureConfig, engineer_features
from deva_ai.core.io import load_dataframe
from deva_ai.core.preprocessing import CleaningConfig, clean_dataframe
from deva_ai.llm.client import LLMClient, LLMUnavailable, clean_output, raw_model_name

SAMPLE = Path(__file__).parent / "data" / "sample_sales.csv"


def run_all(df, target):
    clean, _ = clean_dataframe(df, CleaningConfig(target=target))
    feat, _, art = engineer_features(clean, FeatureConfig(target=target))
    return clean, analyze(clean, feat, art, target)


def synthetic(n=300):
    rng = np.random.default_rng(0)
    x1, x2 = rng.normal(size=n), rng.normal(size=n)
    return pd.DataFrame({"x1": x1, "x2": x2, "cat": rng.choice(["a", "b", "c"], n),
                         "y": 5 * x1 + 0.1 * rng.normal(size=n),
                         "label": np.where(x1 > 0, "yes", "no")})


def test_sample_regression_uses_real_units():
    raw, _ = load_dataframe(SAMPLE)
    clean, res = run_all(raw, "price")
    assert res.task_type == "regression"
    price = next(s for s in res.numeric_summary if s.column == "price")
    assert price.max == 9999.0                                  # real units, not scaled values
    assert {f.feature for f in res.feature_importance} <= set(clean.columns) - {"price"}   # no region_North
    assert res.trend_column == "order_date" and len(res.trend) == 5
    assert any(s.column == "region" for s in res.segments)
    assert res.model_score is None                              # only 11 rows -> no holdout score


def test_strong_signal_ranks_first_regression():
    _, res = run_all(synthetic().drop(columns="label"), "y")
    assert res.feature_importance[0].feature == "x1"
    assert res.model_metric == "R²" and res.model_score > 0.8


def test_classification_target():
    _, res = run_all(synthetic().drop(columns="y"), "label")
    assert res.task_type == "classification"
    assert res.model_metric == "F1" and res.model_score > 0.8
    assert res.feature_importance[0].feature == "x1"


def test_no_target_gives_stats_only():
    raw, _ = load_dataframe(SAMPLE)
    clean, _ = clean_dataframe(raw)
    res = analyze(clean)
    assert res.feature_importance == [] and res.task_type is None
    assert res.numeric_summary and res.categorical_summary


def test_sample_rows_limits_size():
    df = pd.DataFrame({"a": range(1000)})
    assert len(sample_rows(df, 100)) == 100 and len(sample_rows(df, 5000)) == 1000


def test_llm_helpers_and_missing_key():
    assert clean_output("<think>internal</think>  Final answer ") == "Final answer"
    assert raw_model_name("nvidia_nim/meta/llama-3.3-70b-instruct") == "meta/llama-3.3-70b-instruct"
    with pytest.raises(LLMUnavailable):
        LLMClient(dataclasses.replace(settings, nvidia_api_key=None))