# """Typed results passed between pipeline stages.

# Each stage returns one of these models. The UI only renders these objects;
# it never parses LLM text. New models are added here as stages are built.
# """
# from __future__ import annotations

# from typing import Any, Literal

# from pydantic import BaseModel, Field

# ColumnKind = Literal["numeric", "categorical", "datetime", "boolean", "text", "other"]


# class ColumnProfile(BaseModel):
#     name: str
#     dtype: str
#     kind: ColumnKind
#     missing: int
#     missing_pct: float
#     unique: int
#     sample_values: list[str] = Field(default_factory=list)


# class IngestionResult(BaseModel):
#     file_name: str
#     file_type: Literal["csv", "xlsx"]
#     rows: int
#     columns: int
#     memory_mb: float
#     duplicate_rows: int
#     total_missing: int
#     column_profiles: list[ColumnProfile]
#     preview: list[dict[str, Any]]
#     warnings: list[str] = Field(default_factory=list)


    

# class ColumnDrop(BaseModel):
#     column: str
#     reason: str


# class TypeChange(BaseModel):
#     column: str
#     from_type: str
#     to_type: str
#     reason: str


# class MissingFill(BaseModel):
#     column: str
#     count: int
#     strategy: str
#     value: str


# class OutlierClip(BaseModel):
#     column: str
#     count: int
#     lower: float
#     upper: float


# class CleaningReport(BaseModel):
#     target: str | None = None
#     original_shape: list[int]
#     final_shape: list[int]
#     null_tokens_replaced: int
#     duplicates_removed: int
#     rows_dropped_missing_target: int
#     missing_before: int
#     missing_after: int
#     columns_dropped: list[ColumnDrop] = Field(default_factory=list)
#     type_changes: list[TypeChange] = Field(default_factory=list)
#     missing_filled: list[MissingFill] = Field(default_factory=list)
#     outliers_clipped: list[OutlierClip] = Field(default_factory=list)
#     column_dtypes: dict[str, str] = Field(default_factory=dict)
#     preview: list[dict[str, Any]] = Field(default_factory=list)
#     steps: list[str] = Field(default_factory=list)
#     warnings: list[str] = Field(default_factory=list)

    

# class FeatureReport(BaseModel):
#     target: str | None = None
#     original_shape: list[int]
#     final_shape: list[int]
#     numerical_features: list[str] = Field(default_factory=list)
#     categorical_features: list[str] = Field(default_factory=list)
#     datetime_features: list[str] = Field(default_factory=list)
#     scaling_applied: dict[str, str] = Field(default_factory=dict)
#     encoding_applied: dict[str, str] = Field(default_factory=dict)
#     generated_columns: list[str] = Field(default_factory=list)
#     columns_dropped: list[ColumnDrop] = Field(default_factory=list)
#     feature_columns: list[str] = Field(default_factory=list)
#     preview: list[dict[str, Any]] = Field(default_factory=list)
#     steps: list[str] = Field(default_factory=list)
#     warnings: list[str] = Field(default_factory=list)


    

# class NumericStat(BaseModel):
#     column: str
#     mean: float | None
#     median: float | None
#     std: float | None
#     min: float | None
#     max: float | None
#     skew: float | None


# class CategoryCount(BaseModel):
#     value: str
#     count: int
#     pct: float


# class CategoryStat(BaseModel):
#     column: str
#     unique: int
#     top: list[CategoryCount] = Field(default_factory=list)


# class CorrelationPair(BaseModel):
#     a: str
#     b: str
#     r: float


# class SegmentStat(BaseModel):
#     column: str
#     value: str
#     count: int
#     target_mean: float


# class TrendPoint(BaseModel):
#     period: str
#     value: float
#     count: int


# class FeatureImportance(BaseModel):
#     feature: str
#     importance: float


# class AnalysisResult(BaseModel):
#     target: str | None = None
#     task_type: Literal["regression", "classification"] | None = None
#     rows_total: int
#     rows_modelled: int = 0
#     sampled: bool = False
#     numeric_summary: list[NumericStat] = Field(default_factory=list)
#     categorical_summary: list[CategoryStat] = Field(default_factory=list)
#     correlations: list[CorrelationPair] = Field(default_factory=list)
#     target_correlations: list[CorrelationPair] = Field(default_factory=list)
#     segments: list[SegmentStat] = Field(default_factory=list)
#     trend_column: str | None = None
#     trend_metric: str | None = None
#     trend: list[TrendPoint] = Field(default_factory=list)
#     feature_importance: list[FeatureImportance] = Field(default_factory=list)
#     model_metric: str | None = None
#     model_score: float | None = None
#     warnings: list[str] = Field(default_factory=list)

    

# class AgentActivity(BaseModel):
#     stage: str
#     agent: str
#     status: Literal["done", "failed", "skipped"]
#     mode: Literal["agent", "direct"]
#     seconds: float
#     message: str = ""


# class InsightReport(BaseModel):
#     available: bool
#     text: str = ""
#     model: str | None = None
#     used_fallback: bool = False
#     generated_by: str = "none"
#     message: str = ""


# class PipelineResult(BaseModel):
#     run_id: str
#     mode: Literal["agents", "direct"]
#     target: str | None = None
#     ingestion: IngestionResult
#     cleaning: CleaningReport
#     features: FeatureReport
#     analysis: AnalysisResult
#     insights: InsightReport | None = None
#     activity: list[AgentActivity] = Field(default_factory=list)





"""Typed results passed between pipeline stages.

Each stage returns one of these models. The UI only renders these objects;
it never parses LLM text.
"""
from __future__ import annotations

from typing import Any, Literal

from pydantic import BaseModel, Field

ColumnKind = Literal["numeric", "categorical", "datetime", "boolean", "text", "other"]


# ---------- Ingestion ----------

class ColumnProfile(BaseModel):
    name: str
    dtype: str
    kind: ColumnKind
    missing: int
    missing_pct: float
    unique: int
    sample_values: list[str] = Field(default_factory=list)


class IngestionResult(BaseModel):
    file_name: str
    file_type: Literal["csv", "xlsx"]
    rows: int
    columns: int
    memory_mb: float
    duplicate_rows: int
    total_missing: int
    column_profiles: list[ColumnProfile]
    preview: list[dict[str, Any]]
    warnings: list[str] = Field(default_factory=list)


# ---------- Cleaning ----------

class ColumnDrop(BaseModel):
    column: str
    reason: str


class TypeChange(BaseModel):
    column: str
    from_type: str
    to_type: str
    reason: str


class MissingFill(BaseModel):
    column: str
    count: int
    strategy: str
    value: str


class OutlierClip(BaseModel):
    column: str
    count: int
    lower: float
    upper: float
    action: Literal["clipped", "kept"] = "clipped"


class CleaningReport(BaseModel):
    target: str | None = None
    outlier_policy: str = "keep"
    original_shape: list[int]
    final_shape: list[int]
    null_tokens_replaced: int
    duplicates_removed: int
    rows_dropped_missing_target: int
    missing_before: int
    missing_after: int
    columns_dropped: list[ColumnDrop] = Field(default_factory=list)
    type_changes: list[TypeChange] = Field(default_factory=list)
    missing_filled: list[MissingFill] = Field(default_factory=list)
    outliers_clipped: list[OutlierClip] = Field(default_factory=list)
    column_dtypes: dict[str, str] = Field(default_factory=dict)
    preview: list[dict[str, Any]] = Field(default_factory=list)
    steps: list[str] = Field(default_factory=list)
    warnings: list[str] = Field(default_factory=list)


# ---------- Feature engineering ----------

class FeatureReport(BaseModel):
    target: str | None = None
    original_shape: list[int]
    final_shape: list[int]
    numerical_features: list[str] = Field(default_factory=list)
    categorical_features: list[str] = Field(default_factory=list)
    datetime_features: list[str] = Field(default_factory=list)
    scaling_applied: dict[str, str] = Field(default_factory=dict)
    encoding_applied: dict[str, str] = Field(default_factory=dict)
    generated_columns: list[str] = Field(default_factory=list)
    columns_dropped: list[ColumnDrop] = Field(default_factory=list)
    feature_columns: list[str] = Field(default_factory=list)
    preview: list[dict[str, Any]] = Field(default_factory=list)
    steps: list[str] = Field(default_factory=list)
    warnings: list[str] = Field(default_factory=list)


# ---------- Analysis ----------

class NumericStat(BaseModel):
    column: str
    mean: float | None
    median: float | None
    std: float | None
    min: float | None
    max: float | None
    skew: float | None


class CategoryCount(BaseModel):
    value: str
    count: int
    pct: float


class CategoryStat(BaseModel):
    column: str
    unique: int
    top: list[CategoryCount] = Field(default_factory=list)


class CorrelationPair(BaseModel):
    a: str
    b: str
    r: float


class SegmentStat(BaseModel):
    column: str
    value: str
    count: int
    target_mean: float


class TrendPoint(BaseModel):
    period: str
    value: float
    count: int


class FeatureImportance(BaseModel):
    feature: str
    importance: float


class ModelEvaluation(BaseModel):
    task: Literal["regression", "classification"]
    model_name: str
    test_rows: int
    primary_metric: str
    metrics: dict[str, float] = Field(default_factory=dict)
    baseline_name: str
    baseline_metrics: dict[str, float] = Field(default_factory=dict)
    improvement: float | None = None
    beats_baseline: bool | None = None
    class_weighting: bool = False
    positive_class: str | None = None
    class_balance: list[CategoryCount] = Field(default_factory=list)
    labels: list[str] = Field(default_factory=list)
    confusion_matrix: list[list[int]] = Field(default_factory=list)


class AnalysisResult(BaseModel):
    target: str | None = None
    task_type: Literal["regression", "classification"] | None = None
    rows_total: int
    rows_modelled: int = 0
    sampled: bool = False
    numeric_summary: list[NumericStat] = Field(default_factory=list)
    categorical_summary: list[CategoryStat] = Field(default_factory=list)
    correlations: list[CorrelationPair] = Field(default_factory=list)
    target_correlations: list[CorrelationPair] = Field(default_factory=list)
    segments: list[SegmentStat] = Field(default_factory=list)
    trend_column: str | None = None
    trend_metric: str | None = None
    trend: list[TrendPoint] = Field(default_factory=list)
    feature_importance: list[FeatureImportance] = Field(default_factory=list)
    model_metric: str | None = None
    model_score: float | None = None
    evaluation: ModelEvaluation | None = None
    leakage_suspects: list[str] = Field(default_factory=list)
    warnings: list[str] = Field(default_factory=list)


# ---------- Orchestration ----------

class AgentActivity(BaseModel):
    stage: str
    agent: str
    status: Literal["done", "failed", "skipped"]
    mode: Literal["agent", "direct"]
    seconds: float
    message: str = ""


class InsightReport(BaseModel):
    available: bool
    text: str = ""
    model: str | None = None
    used_fallback: bool = False
    generated_by: str = "none"
    message: str = ""


class PipelineResult(BaseModel):
    run_id: str
    mode: Literal["agents", "direct"]
    target: str | None = None
    ingestion: IngestionResult
    cleaning: CleaningReport
    features: FeatureReport
    analysis: AnalysisResult
    insights: InsightReport | None = None
    activity: list[AgentActivity] = Field(default_factory=list)