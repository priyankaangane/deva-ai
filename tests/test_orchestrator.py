"""Orchestrator tests in direct mode (no network, no agents)."""
from pathlib import Path

import pytest

from deva_ai.llm.prompts import build_insight_prompt
from deva_ai.pipeline.context import StageError, get_run
from deva_ai.pipeline.orchestrator import process_run, start_run

SAMPLE = Path(__file__).parent / "data" / "sample_sales.csv"


def _start():
    return start_run(SAMPLE.read_bytes(), "sample_sales.csv")


def test_start_and_process_direct():
    ctx = _start()
    assert ctx.ingestion.rows == 12
    res = process_run(ctx.run_id, "price", use_agents=False, generate_insights=False)
    assert res.mode == "direct" and res.analysis.task_type == "regression"
    assert [a.stage for a in res.activity] == ["cleaning", "features", "analysis"]
    assert all(a.status == "done" for a in res.activity)


def test_rerun_with_new_target_resets():
    ctx = _start()
    process_run(ctx.run_id, "price", use_agents=False, generate_insights=False)
    res = process_run(ctx.run_id, None, use_agents=False, generate_insights=False)
    assert res.analysis.target is None and res.analysis.feature_importance == []


def test_unknown_target():
    ctx = _start()
    with pytest.raises(StageError) as err:
        process_run(ctx.run_id, "nope", use_agents=False, generate_insights=False)
    assert err.value.stage == "cleaning"


def test_bad_file_type():
    with pytest.raises(StageError) as err:
        start_run(b"hello", "notes.txt")
    assert err.value.stage == "ingestion"


def test_unknown_run():
    with pytest.raises(StageError):
        get_run("does-not-exist")


def test_insight_prompt_is_grounded():
    ctx = _start()
    process_run(ctx.run_id, "price", use_agents=False, generate_insights=False)
    _, user = build_insight_prompt(ctx)
    assert "ONLY numbers" in user and "Executive summary" in user and "9999" in user