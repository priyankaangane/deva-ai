# """Run context: one isolated workspace + results per uploaded file."""
# from __future__ import annotations

# import logging
# import shutil
# import time
# import uuid
# from dataclasses import dataclass, field
# from pathlib import Path

# from deva_ai.config.settings import settings
# from deva_ai.core.io import file_type_of, save_upload
# from deva_ai.core.schemas import (
#     AnalysisResult,
#     CleaningReport,
#     FeatureReport,
#     IngestionResult,
#     InsightReport,
# )

# log = logging.getLogger(__name__)
# RUN_MAX_AGE_HOURS = 24


# class StageError(Exception):
#     """A pipeline stage failed. `message` is safe to show to users."""

#     def __init__(self, stage: str, message: str):
#         super().__init__(message)
#         self.stage = stage
#         self.message = message


# @dataclass
# class RunContext:
#     run_id: str
#     dir: Path
#     raw_file: Path
#     file_type: str
#     original_name: str
#     target: str | None = None
#     outlier_policy: str = "keep"
#     raw_frame: Path | None = None
#     clean_frame: Path | None = None
#     feature_frame: Path | None = None
#     artifacts_path: Path | None = None
#     ingestion: IngestionResult | None = None
#     cleaning: CleaningReport | None = None
#     features: FeatureReport | None = None
#     analysis: AnalysisResult | None = None
#     insights: InsightReport | None = None
#     errors: dict[str, str] = field(default_factory=dict)
#     created: float = field(default_factory=time.time)

#     # def reset_downstream(self, target: str | None) -> None:
#     #     """Clear everything after ingestion (used when the target changes)."""
#     #     self.target = target
#     def reset_downstream(self, target, outlier_policy: str = "keep") -> None:
#      """Clear everything after ingestion (used when the settings change)."""
#      self.target = target
#      self.outlier_policy = outlier_policy
#      self.clean_frame = self.feature_frame = self.artifacts_path = None
#      self.cleaning = self.features = self.analysis = self.insights = None
#      self.errors.clear()


# _REGISTRY: dict[str, RunContext] = {}


# def cleanup_old_runs(max_age_hours: float = RUN_MAX_AGE_HOURS) -> None:
#     cutoff = time.time() - max_age_hours * 3600
#     root = settings.workspace_dir
#     if root.exists():
#         for d in root.iterdir():
#             if d.is_dir() and d.name != "dev_run" and d.stat().st_mtime < cutoff:
#                 shutil.rmtree(d, ignore_errors=True)
#     for run_id in [r for r, c in _REGISTRY.items() if c.created < cutoff]:
#         _REGISTRY.pop(run_id, None)


# def new_run(data: bytes, original_name: str) -> RunContext:
#     """Validate + save the upload into a fresh run folder. Raises DataLoadError."""
#     file_type = file_type_of(original_name)
#     run_id = uuid.uuid4().hex[:12]
#     run_dir = settings.workspace_dir / run_id
#     raw_file = save_upload(data, original_name, run_dir / "raw")
#     ctx = RunContext(run_id=run_id, dir=run_dir, raw_file=raw_file,
#                      file_type=file_type, original_name=original_name)
#     _REGISTRY[run_id] = ctx
#     cleanup_old_runs()
#     log.info("New run %s for %s", run_id, original_name)
#     return ctx


# def get_run(run_id: str) -> RunContext:
#     ctx = _REGISTRY.get(run_id)
#     if ctx is None:
#         raise StageError("run", "This analysis session has expired. Please upload the file again.")
#     return ctx

"""Run context: one isolated workspace + results per uploaded file."""
from __future__ import annotations

import logging
import shutil
import time
import uuid
from dataclasses import dataclass, field
from pathlib import Path

from deva_ai.config.settings import settings
from deva_ai.core.io import file_type_of, save_upload
from deva_ai.core.schemas import (
    AnalysisResult,
    CleaningReport,
    FeatureReport,
    IngestionResult,
    InsightReport,
)

log = logging.getLogger(__name__)
RUN_MAX_AGE_HOURS = 24


class StageError(Exception):
    """A pipeline stage failed. `message` is safe to show to users."""

    def __init__(self, stage: str, message: str):
        super().__init__(message)
        self.stage = stage
        self.message = message


@dataclass
class RunContext:
    run_id: str
    dir: Path
    raw_file: Path
    file_type: str
    original_name: str
    target: str | None = None
    outlier_policy: str = "keep"
    raw_frame: Path | None = None
    clean_frame: Path | None = None
    feature_frame: Path | None = None
    artifacts_path: Path | None = None
    ingestion: IngestionResult | None = None
    cleaning: CleaningReport | None = None
    features: FeatureReport | None = None
    analysis: AnalysisResult | None = None
    insights: InsightReport | None = None
    errors: dict = field(default_factory=dict)
    created: float = field(default_factory=time.time)

    def reset_downstream(self, target, outlier_policy: str = "keep") -> None:
        """Clear everything after ingestion (used when the settings change)."""
        self.target = target
        self.outlier_policy = outlier_policy
        self.clean_frame = self.feature_frame = self.artifacts_path = None
        self.cleaning = self.features = self.analysis = self.insights = None
        self.errors.clear()


_REGISTRY = {}


def cleanup_old_runs(max_age_hours: float = RUN_MAX_AGE_HOURS) -> None:
    cutoff = time.time() - max_age_hours * 3600
    root = settings.workspace_dir
    if root.exists():
        for d in root.iterdir():
            if d.is_dir() and d.name != "dev_run" and d.stat().st_mtime < cutoff:
                shutil.rmtree(d, ignore_errors=True)
    for run_id in list(r for r, c in _REGISTRY.items() if c.created < cutoff):
        _REGISTRY.pop(run_id, None)


def new_run(data: bytes, original_name: str) -> RunContext:
    """Validate + save the upload into a fresh run folder. Raises DataLoadError."""
    file_type = file_type_of(original_name)
    run_id = uuid.uuid4().hex[:12]
    run_dir = settings.workspace_dir / run_id
    raw_file = save_upload(data, original_name, run_dir / "raw")
    ctx = RunContext(run_id=run_id, dir=run_dir, raw_file=raw_file,
                     file_type=file_type, original_name=original_name)
    _REGISTRY[run_id] = ctx
    cleanup_old_runs()
    log.info("New run %s for %s", run_id, original_name)
    return ctx


def get_run(run_id: str) -> RunContext:
    ctx = _REGISTRY.get(run_id)
    if ctx is None:
        raise StageError("run", "This analysis session has expired. Please upload the file again.")
    return ctx