"""Run the pipeline stages from the command line (no UI).

Usage:
  python scripts/run_pipeline.py tests/data/sample_sales.csv
  python scripts/run_pipeline.py tests/data/sample_sales.csv --target price
"""
import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))  # make 'deva_ai' importable

from deva_ai.config.settings import settings  # noqa: E402
from deva_ai.core.io import DataLoadError, load_dataframe, load_frame, save_frame, save_upload  # noqa: E402
from deva_ai.core.preprocessing import CleaningConfig, clean_dataframe  # noqa: E402
from deva_ai.core.feature_engineering import FeatureConfig, engineer_features, save_artifacts  # noqa: E402
from deva_ai.core.analysis import analyze  # noqa: E402
from deva_ai.core.profiling import profile_dataframe  # noqa: E402
from deva_ai.utils.logging_setup import setup_logging  # noqa: E402


def main(src: str, target: str | None) -> None:
    setup_logging(settings.log_level)
    src_path = Path(src)
    run_dir = settings.workspace_dir / "dev_run"

    # ---- Stage 1: Ingestion ----
    try:
        saved = save_upload(src_path.read_bytes(), src_path.name, run_dir / "raw")
        raw_df, warnings = load_dataframe(saved)
    except DataLoadError as exc:
        print(f"\nLOAD FAILED: {exc}")
        return
    ing = profile_dataframe(raw_df, saved.name, saved.suffix.lstrip("."), warnings)
    print("\n=== Stage 1: Ingestion ===")
    print(f"Shape: {ing.rows} x {ing.columns}   Duplicates: {ing.duplicate_rows}   Missing: {ing.total_missing}")
    save_frame(raw_df, run_dir / "raw_frame")

    # ---- Stage 2: Cleaning ----
    try:
        clean_df, rep = clean_dataframe(raw_df, CleaningConfig(target=target))
    except ValueError as exc:
        print(f"\nCLEANING FAILED: {exc}")
        return
    print("\n=== Stage 2: Cleaning ===")
    print(f"Target: {rep.target}   Shape: {rep.original_shape} -> {rep.final_shape}")
    print(f"Missing: {rep.missing_before} -> {rep.missing_after}")
    print("Steps:", *rep.steps or ["none"], sep="\n  - ")
    print("Type changes:", *[f"{t.column}: {t.from_type} -> {t.to_type} ({t.reason})" for t in rep.type_changes] or ["none"], sep="\n  - ")
    print("Dropped:", *[f"{d.column}: {d.reason}" for d in rep.columns_dropped] or ["none"], sep="\n  - ")
    print("Filled:", *[f"{f.column}: {f.count} by {f.strategy} = {f.value}" for f in rep.missing_filled] or ["none"], sep="\n  - ")
    print("Clipped:", *[f"{c.column}: {c.count} value(s) to [{c.lower}, {c.upper}]" for c in rep.outliers_clipped] or ["none"], sep="\n  - ")
    print("Warnings:", *rep.warnings or ["none"], sep="\n  - ")
    print("\nFinal dtypes:", rep.column_dtypes)

    path = save_frame(clean_df, run_dir / "clean_frame")
    same = list(load_frame(path).dtypes.astype(str)) == list(clean_df.dtypes.astype(str))
    print(f"\nSaved {path.name}   dtypes preserved on reload: {same}")
    
    # ---- Stage 3: Feature engineering ----
    try:
        feat_df, frep, art = engineer_features(clean_df, FeatureConfig(target=target))
    except ValueError as exc:
        print(f"\nFEATURE ENGINEERING FAILED: {exc}")
        return
    print("\n=== Stage 3: Feature engineering ===")
    print(f"Shape: {frep.original_shape} -> {frep.final_shape}   Features: {len(frep.feature_columns)}")
    print("Steps:", *frep.steps, sep="\n  - ")
    print("Scaling:", *[f"{c}: {m}" for c, m in frep.scaling_applied.items()] or ["none"], sep="\n  - ")
    print("Encoding:", *[f"{c}: {m}" for c, m in frep.encoding_applied.items()] or ["none"], sep="\n  - ")
    print("Dropped:", *[f"{d.column}: {d.reason}" for d in frep.columns_dropped] or ["none"], sep="\n  - ")
    print("Warnings:", *frep.warnings or ["none"], sep="\n  - ")
    fpath = save_frame(feat_df, run_dir / "features_frame")
    apath = save_artifacts(art, run_dir / "feature_artifacts.joblib")
    print(f"\nSaved {fpath.name} and {apath.name}")
    
    # ---- Stage 4: Analysis ----
    res = analyze(clean_df, feat_df, art, target)
    print("\n=== Stage 4: Analysis ===")
    print(f"Target: {res.target}   Task: {res.task_type}   Rows modelled: {res.rows_modelled}   Sampled: {res.sampled}")
    print("Numeric (real units):", *[f"{s.column}: mean={s.mean} min={s.min} max={s.max}" for s in res.numeric_summary], sep="\n  - ")
    print("Top correlations:", *[f"{p.a} ~ {p.b}: r={p.r}" for p in res.correlations[:5]] or ["none"], sep="\n  - ")
    print("Segments:", *[f"{s.column}={s.value}: n={s.count}, avg target={s.target_mean}" for s in res.segments[:5]] or ["none"], sep="\n  - ")
    print(f"Trend ({res.trend_column}, {res.trend_metric}):", *[f"{t.period}: {t.value} (n={t.count})" for t in res.trend] or ["none"], sep="\n  - ")
    print("Feature importance:", *[f"{f.feature}: {f.importance}" for f in res.feature_importance] or ["none"], sep="\n  - ")
    print(f"Model {res.model_metric}: {res.model_score}")
    print("Warnings:", *res.warnings or ["none"], sep="\n  - ")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("file", nargs="?", default="tests/data/sample_sales.csv")
    ap.add_argument("--target", default=None)
    args = ap.parse_args()
    main(args.file, args.target)