"""CrewAI tools. Each takes only a run_id and calls the shared stage functions.

Results are stored on the RunContext; the agent's text is never parsed.
"""
from __future__ import annotations

import logging
from typing import Type

from crewai.tools import BaseTool
from pydantic import BaseModel, Field

from deva_ai.llm.prompts import build_insight_prompt
from deva_ai.pipeline.context import get_run
from deva_ai.pipeline.stages import run_analysis, run_cleaning, run_features, run_ingestion

log = logging.getLogger(__name__)


class RunInput(BaseModel):
    run_id: str = Field(..., description="The run identifier given in the task description.")


class _StageTool(BaseTool):
    args_schema: Type[BaseModel] = RunInput

    def _stage(self, ctx) -> str:  # implemented by subclasses
        raise NotImplementedError

    def _run(self, run_id: str) -> str:
        ctx = None
        try:
            ctx = get_run(str(run_id).strip().strip('"\''))
            return self._stage(ctx)
        except Exception as exc:  # report to the agent; orchestrator falls back to direct mode
            log.exception("%s failed", self.name)
            if ctx is not None:
                ctx.errors[self.name] = str(exc)
            return f"ERROR: {exc}"


class IngestionTool(_StageTool):
    name: str = "Dataset Inspection Tool"
    description: str = "Loads and profiles the uploaded dataset for a run_id. Returns a short summary."

    def _stage(self, ctx) -> str:
        r = ctx.ingestion or run_ingestion(ctx)
        return (f"Dataset {r.file_name}: {r.rows} rows x {r.columns} columns, "
                f"{r.total_missing} missing values, {r.duplicate_rows} duplicate rows.")


class CleaningTool(_StageTool):
    name: str = "Data Cleaning Tool"
    description: str = "Cleans the dataset for a run_id (types, duplicates, missing values, outliers)."

    def _stage(self, ctx) -> str:
        r = run_cleaning(ctx)
        return f"Cleaned: {r.original_shape} -> {r.final_shape}. " + " ".join(r.steps)


class FeatureTool(_StageTool):
    name: str = "Feature Engineering Tool"
    description: str = "Scales and encodes features for a run_id, keeping the target unchanged."

    def _stage(self, ctx) -> str:
        r = run_features(ctx)
        return f"Features: {r.original_shape} -> {r.final_shape}. " + " ".join(r.steps)


class AnalysisSummaryTool(_StageTool):
    name: str = "Analysis Summary Tool"
    description: str = ("Computes statistics, segments, trends and feature importance for a run_id "
                        "and returns them as JSON with the report-writing rules.")

    def _stage(self, ctx) -> str:
        if ctx.analysis is None:
            run_analysis(ctx)
        return build_insight_prompt(ctx)[1]