# """The four pipeline stages. Called by the agent tools AND by direct mode."""
# from __future__ import annotations

# from deva_ai.core.analysis import analyze
# from deva_ai.core.feature_engineering import (
#     FeatureConfig,
#     engineer_features,
#     load_artifacts,
#     save_artifacts,
# )
# from deva_ai.core.io import load_dataframe, load_frame, save_frame
# from deva_ai.core.preprocessing import CleaningConfig, clean_dataframe
# from deva_ai.core.profiling import profile_dataframe
# from deva_ai.pipeline.context import RunContext, StageError


# def run_ingestion(ctx: RunContext):
#     df, warnings = load_dataframe(ctx.raw_file)
#     ctx.ingestion = profile_dataframe(df, ctx.raw_file.name, ctx.file_type, warnings)
#     ctx.raw_frame = save_frame(df, ctx.dir / "raw_frame")
#     return ctx.ingestion


# def run_cleaning(ctx: RunContext):
#     if ctx.raw_frame is None:
#         raise StageError("cleaning", "The dataset has not been loaded yet.")
#     clean, report = clean_dataframe(load_frame(ctx.raw_frame), CleaningConfig(target=ctx.target))
#     ctx.clean_frame = save_frame(clean, ctx.dir / "clean_frame")
#     ctx.cleaning = report
#     return report


# def run_features(ctx: RunContext):
#     if ctx.clean_frame is None:
#         raise StageError("features", "Cleaning must run before feature engineering.")
#     feat, report, art = engineer_features(load_frame(ctx.clean_frame), FeatureConfig(target=ctx.target))
#     ctx.feature_frame = save_frame(feat, ctx.dir / "features_frame")
#     ctx.artifacts_path = save_artifacts(art, ctx.dir / "feature_artifacts.joblib")
#     ctx.features = report
#     return report


# def run_analysis(ctx: RunContext):
#     if ctx.clean_frame is None or ctx.feature_frame is None or ctx.artifacts_path is None:
#         raise StageError("analysis", "Cleaning and feature engineering must run before analysis.")
#     ctx.analysis = analyze(
#         load_frame(ctx.clean_frame),
#         load_frame(ctx.feature_frame),
#         load_artifacts(ctx.artifacts_path),
#         ctx.target,
#     )
#     return ctx.analysis


"""The four pipeline stages. Called by the agent tools AND by direct mode."""
from __future__ import annotations

from deva_ai.core.analysis import analyze
from deva_ai.core.feature_engineering import (
    FeatureConfig,
    engineer_features,
    load_artifacts,
    save_artifacts,
)
from deva_ai.core.io import load_dataframe, load_frame, save_frame
from deva_ai.core.preprocessing import CleaningConfig, clean_dataframe
from deva_ai.core.profiling import profile_dataframe
from deva_ai.pipeline.context import RunContext, StageError


def run_ingestion(ctx: RunContext):
    df, warnings = load_dataframe(ctx.raw_file)
    ctx.ingestion = profile_dataframe(df, ctx.raw_file.name, ctx.file_type, warnings)
    ctx.raw_frame = save_frame(df, ctx.dir / "raw_frame")
    return ctx.ingestion


def run_cleaning(ctx: RunContext):
    if ctx.raw_frame is None:
        raise StageError("cleaning", "The dataset has not been loaded yet.")
    config = CleaningConfig(target=ctx.target, outlier_policy=ctx.outlier_policy)
    clean, report = clean_dataframe(load_frame(ctx.raw_frame), config)
    ctx.clean_frame = save_frame(clean, ctx.dir / "clean_frame")
    ctx.cleaning = report
    return report


def run_features(ctx: RunContext):
    if ctx.clean_frame is None:
        raise StageError("features", "Cleaning must run before feature engineering.")
    feat, report, art = engineer_features(load_frame(ctx.clean_frame), FeatureConfig(target=ctx.target))
    ctx.feature_frame = save_frame(feat, ctx.dir / "features_frame")
    ctx.artifacts_path = save_artifacts(art, ctx.dir / "feature_artifacts.joblib")
    ctx.features = report
    return report


def run_analysis(ctx: RunContext):
    if ctx.clean_frame is None or ctx.feature_frame is None or ctx.artifacts_path is None:
        raise StageError("analysis", "Cleaning and feature engineering must run before analysis.")
    ctx.analysis = analyze(
        load_frame(ctx.clean_frame),
        load_frame(ctx.feature_frame),
        load_artifacts(ctx.artifacts_path),
        ctx.target,
    )
    return ctx.analysis