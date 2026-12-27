"""Builds the DEVA AI crew: 4 visible agents, sequential process."""
from __future__ import annotations

import os

os.environ.setdefault("CREWAI_DISABLE_TELEMETRY", "true")
os.environ.setdefault("OTEL_SDK_DISABLED", "true")

import time  # noqa: E402
from pathlib import Path  # noqa: E402

import yaml  # noqa: E402
from crewai import LLM, Agent, Crew, Process, Task  # noqa: E402

from deva_ai.agents.tools import (  # noqa: E402
    AnalysisSummaryTool,
    CleaningTool,
    FeatureTool,
    IngestionTool,
)
from deva_ai.config.settings import settings  # noqa: E402

CONFIG_DIR = Path(__file__).resolve().parents[1] / "config"


def _load(name: str) -> dict:
    return yaml.safe_load((CONFIG_DIR / name).read_text(encoding="utf-8"))


def build_llm() -> LLM:
    kwargs = dict(
        model=settings.model,
        api_key=settings.nvidia_api_key,
        temperature=settings.llm_temperature,
        max_tokens=settings.llm_max_tokens,
        timeout=settings.llm_timeout_s,
    )
    if "nemotron" in settings.model:
        kwargs["extra_body"] = {"chat_template_kwargs": {"enable_thinking": bool(getattr(settings, "llm_enable_thinking", False))}}
    return LLM(**kwargs)


def build_crew(include_insights: bool = True) -> tuple[Crew, list[float], list[str]]:
    """Returns (crew, task-finish timestamps list, stage names in order)."""
    agents_cfg, tasks_cfg = _load("agents.yaml"), _load("tasks.yaml")
    llm = build_llm()
    finished: list[float] = []

    specs = [
        ("ingestion", "DataIngestionAgent", "IngestionTask", IngestionTool(result_as_answer=True), 3),
        ("cleaning", "DataPreprocessingAgent", "PreprocessingTask", CleaningTool(result_as_answer=True), 3),
        ("features", "FeatureEngineeringAgent", "FeatureEngineeringTask", FeatureTool(result_as_answer=True), 3),
    ]
    if include_insights:
        specs.append(("insights", "InsightAnalystAgent", "InsightTask", AnalysisSummaryTool(), 5))

    agents, tasks = [], []
    for _, agent_key, task_key, tool, max_iter in specs:
        a = agents_cfg[agent_key]
        agent = Agent(role=a["role"].strip(), goal=a["goal"].strip(), backstory=a["backstory"].strip(),
                      tools=[tool], llm=llm, verbose=False, allow_delegation=False, max_iter=max_iter)
        t = tasks_cfg[task_key]
        tasks.append(Task(description=t["description"], expected_output=t["expected_output"], agent=agent))
        agents.append(agent)

    crew = Crew(agents=agents, tasks=tasks, process=Process.sequential, verbose=False,
                task_callback=lambda _out: finished.append(time.time()))
    return crew, finished, [s[0] for s in specs]