# """Orchestrator: the only entry point the UI uses.

# start_run(bytes, name)            -> RunContext (file saved + profiled)
# process_run(run_id, target, ...)  -> PipelineResult (agents first, direct fallback per stage)
# """
# from __future__ import annotations

# import logging
# import time

# from deva_ai.config.settings import settings
# from deva_ai.core.io import DataLoadError
# from deva_ai.core.schemas import AgentActivity, InsightReport, PipelineResult
# from deva_ai.llm.client import LLMClient, LLMError, LLMUnavailable, clean_output, raw_model_name
# from deva_ai.llm.prompts import build_insight_prompt
# from deva_ai.pipeline.context import RunContext, StageError, get_run, new_run
# from deva_ai.pipeline.stages import run_analysis, run_cleaning, run_features, run_ingestion

# log = logging.getLogger(__name__)

# AGENT_NAMES = {
#     "ingestion": "Data Ingestion Agent",
#     "cleaning": "Data Preprocessing Agent",
#     "features": "Feature Engineering Agent",
#     "analysis": "Analysis Engine",
#     "insights": "Insight Analyst Agent",
# }


# def start_run(data: bytes, file_name: str) -> RunContext:
#     try:
#         ctx = new_run(data, file_name)
#         run_ingestion(ctx)
#     except DataLoadError as exc:
#         raise StageError("ingestion", str(exc)) from exc
#     return ctx


# def _direct(stage: str, fn, ctx: RunContext) -> AgentActivity:
#     t = time.time()
#     try:
#         fn(ctx)
#     except StageError:
#         raise
#     except (ValueError, DataLoadError) as exc:
#         raise StageError(stage, str(exc)) from exc
#     except Exception as exc:
#         log.exception("Stage %s failed", stage)
#         raise StageError(stage, f"Unexpected error during {stage}: {exc}") from exc
#     return AgentActivity(stage=stage, agent=AGENT_NAMES[stage], status="done", mode="direct",
#                          seconds=round(time.time() - t, 2))


# def _insights_direct(ctx: RunContext) -> tuple[InsightReport, AgentActivity]:
#     t = time.time()
#     try:
#         system, user = build_insight_prompt(ctx)
#         r = LLMClient().chat(system, user)
#         report = InsightReport(available=True, text=r.text, model=r.model,
#                                used_fallback=r.used_fallback, generated_by="LLM (direct)")
#         status, msg = "done", ""
#     except LLMUnavailable as exc:
#         report, status, msg = InsightReport(available=False, message=str(exc)), "skipped", str(exc)
#     except LLMError as exc:
#         msg = f"AI insights could not be generated: {exc}"[:400]
#         report, status = InsightReport(available=False, message=msg), "failed"
#     return report, AgentActivity(stage="insights", agent=AGENT_NAMES["insights"], status=status,
#                                  mode="direct", seconds=round(time.time() - t, 2), message=msg)


# def _run_with_agents(ctx: RunContext, include_insights: bool) -> list[AgentActivity]:
#     from deva_ai.agents.crew import build_crew  # lazy: if CrewAI fails to import, we fall back

#     crew, finished, stages = build_crew(include_insights)
#     t0 = time.time()
#     output = crew.kickoff(inputs={"run_id": ctx.run_id})

#     if include_insights and ctx.analysis is not None:
#         text = clean_output(getattr(output, "raw", "") or "")
#         if text and not text.startswith("ERROR") and len(text) > 100:
#             ctx.insights = InsightReport(available=True, text=text, model=raw_model_name(settings.model),
#                                          generated_by="Insight Analyst agent")

#     produced = {"ingestion": ctx.ingestion, "cleaning": ctx.cleaning,
#                 "features": ctx.features, "insights": ctx.insights}
#     activity, prev = [], t0
#     for i, stage in enumerate(stages):
#         secs = (finished[i] - prev) if i < len(finished) else 0.0
#         if i < len(finished):
#             prev = finished[i]
#         ok = produced[stage] is not None
#         activity.append(AgentActivity(
#             stage=stage, agent=AGENT_NAMES[stage], status="done" if ok else "failed", mode="agent",
#             seconds=round(secs, 2), message="" if ok else "Agent did not complete; running directly."))
#     return activity


# def process_run(run_id: str, target: str | None = None, use_agents: bool | None = None,
#                 generate_insights: bool = True) -> PipelineResult:
#     ctx = get_run(run_id)
#     if ctx.ingestion is None:
#         raise StageError("ingestion", "The dataset was not loaded. Please upload it again.")
#     if target is not None and target not in [c.name for c in ctx.ingestion.column_profiles]:
#         raise StageError("cleaning", f"Target column '{target}' not found in the dataset.")
#     ctx.reset_downstream(target)

#     want_agents = settings.has_llm if use_agents is None else (use_agents and settings.has_llm)
#     activity: list[AgentActivity] = []
#     mode = "direct"
#     if want_agents:
#         try:
#             activity += _run_with_agents(ctx, generate_insights)
#             mode = "agents"
#         except Exception as exc:
#             log.exception("Agent run failed; switching to direct mode")
#             activity.append(AgentActivity(stage="agents", agent="CrewAI", status="failed", mode="agent",
#                                           seconds=0.0, message=f"Agents unavailable; continued in direct mode. ({str(exc)[:200]})"))

#     for stage, fn in (("cleaning", run_cleaning), ("features", run_features), ("analysis", run_analysis)):
#         if getattr(ctx, stage) is None:
#             activity.append(_direct(stage, fn, ctx))

#     if generate_insights and ctx.insights is None:
#         ctx.insights, act = _insights_direct(ctx)
#         activity.append(act)

#     return PipelineResult(run_id=ctx.run_id, mode=mode, target=target, ingestion=ctx.ingestion,
#                           cleaning=ctx.cleaning, features=ctx.features, analysis=ctx.analysis,
#                           insights=ctx.insights, activity=activity)


"""Orchestrator: the only entry point the UI uses.

start_run(bytes, name)                       -> RunContext (file saved + profiled)
process_run(run_id, target, ..., outliers)   -> PipelineResult (agents first, direct fallback per stage)
"""
from __future__ import annotations

import logging
import time

from deva_ai.config.settings import settings
from deva_ai.core.io import DataLoadError
from deva_ai.core.schemas import AgentActivity, InsightReport, PipelineResult
from deva_ai.llm.client import LLMClient, LLMError, LLMUnavailable, clean_output, raw_model_name
from deva_ai.llm.prompts import build_insight_prompt
from deva_ai.pipeline.context import RunContext, StageError, get_run, new_run
from deva_ai.pipeline.stages import run_analysis, run_cleaning, run_features, run_ingestion

log = logging.getLogger(__name__)

AGENT_NAMES = {
    "ingestion": "Data Ingestion Agent",
    "cleaning": "Data Preprocessing Agent",
    "features": "Feature Engineering Agent",
    "analysis": "Analysis Engine",
    "insights": "Insight Analyst Agent",
}
OUTLIER_POLICIES = ("keep", "clip")


def start_run(data: bytes, file_name: str) -> RunContext:
    try:
        ctx = new_run(data, file_name)
        run_ingestion(ctx)
    except DataLoadError as exc:
        raise StageError("ingestion", str(exc)) from exc
    return ctx


def _direct(stage: str, fn, ctx: RunContext) -> AgentActivity:
    t = time.time()
    try:
        fn(ctx)
    except StageError:
        raise
    except (ValueError, DataLoadError) as exc:
        raise StageError(stage, str(exc)) from exc
    except Exception as exc:
        log.exception("Stage %s failed", stage)
        raise StageError(stage, f"Unexpected error during {stage}: {exc}") from exc
    return AgentActivity(stage=stage, agent=AGENT_NAMES[stage], status="done", mode="direct",
                         seconds=round(time.time() - t, 2))


def _insights_direct(ctx: RunContext):
    t = time.time()
    try:
        system, user = build_insight_prompt(ctx)
        r = LLMClient().chat(system, user)
        report = InsightReport(available=True, text=r.text, model=r.model,
                               used_fallback=r.used_fallback, generated_by="LLM (direct)")
        status, msg = "done", ""
    except LLMUnavailable as exc:
        report, status, msg = InsightReport(available=False, message=str(exc)), "skipped", str(exc)
    except LLMError as exc:
        msg = f"AI insights could not be generated: {exc}"[:400]
        report, status = InsightReport(available=False, message=msg), "failed"
    return report, AgentActivity(stage="insights", agent=AGENT_NAMES["insights"], status=status,
                                 mode="direct", seconds=round(time.time() - t, 2), message=msg)


def _run_with_agents(ctx: RunContext, include_insights: bool):
    from deva_ai.agents.crew import build_crew  # lazy: if CrewAI fails to import, we fall back

    crew, finished, stages = build_crew(include_insights)
    t0 = time.time()
    output = crew.kickoff(inputs={"run_id": ctx.run_id})

    if include_insights and ctx.analysis is not None:
        text = clean_output(getattr(output, "raw", "") or "")
        if text and not text.startswith("ERROR") and len(text) > 100:
            ctx.insights = InsightReport(available=True, text=text, model=raw_model_name(settings.model),
                                         generated_by="Insight Analyst agent")

    produced = {"ingestion": ctx.ingestion, "cleaning": ctx.cleaning,
                "features": ctx.features, "insights": ctx.insights}
    activity, prev = [], t0
    for i, stage in enumerate(stages):
        secs = (finished[i] - prev) if i < len(finished) else 0.0
        if i < len(finished):
            prev = finished[i]
        ok = produced[stage] is not None
        activity.append(AgentActivity(
            stage=stage, agent=AGENT_NAMES[stage], status="done" if ok else "failed", mode="agent",
            seconds=round(secs, 2), message="" if ok else "Agent did not complete; running directly."))
    return activity


def process_run(run_id: str, target: str | None = None, use_agents: bool | None = None,
                generate_insights: bool = True, outlier_policy: str = "keep") -> PipelineResult:
    ctx = get_run(run_id)
    if ctx.ingestion is None:
        raise StageError("ingestion", "The dataset was not loaded. Please upload it again.")
    if target is not None and target not in list(c.name for c in ctx.ingestion.column_profiles):
        raise StageError("cleaning", f"Target column '{target}' not found in the dataset.")
    if outlier_policy not in OUTLIER_POLICIES:
        raise StageError("cleaning", f"Unknown outlier policy '{outlier_policy}'.")
    ctx.reset_downstream(target, outlier_policy)

    want_agents = settings.has_llm if use_agents is None else (use_agents and settings.has_llm)
    activity = []
    mode = "direct"
    if want_agents:
        try:
            activity += _run_with_agents(ctx, generate_insights)
            mode = "agents"
        except Exception as exc:
            log.exception("Agent run failed; switching to direct mode")
            activity.append(AgentActivity(stage="agents", agent="CrewAI", status="failed", mode="agent", seconds=0.0,
                                          message=f"Agents unavailable; continued in direct mode. ({str(exc)[:200]})"))

    for stage, fn in (("cleaning", run_cleaning), ("features", run_features), ("analysis", run_analysis)):
        if getattr(ctx, stage) is None:
            activity.append(_direct(stage, fn, ctx))

    if generate_insights and ctx.insights is None:
        ctx.insights, act = _insights_direct(ctx)
        activity.append(act)

    return PipelineResult(run_id=ctx.run_id, mode=mode, target=target, ingestion=ctx.ingestion,
                          cleaning=ctx.cleaning, features=ctx.features, analysis=ctx.analysis,
                          insights=ctx.insights, activity=activity)