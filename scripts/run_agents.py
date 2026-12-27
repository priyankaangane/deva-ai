"""Live end-to-end run with the 4 CrewAI agents (uses your API key).

Usage: python scripts/run_agents.py [file] [target]
"""
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from deva_ai.pipeline.context import StageError  # noqa: E402
from deva_ai.pipeline.orchestrator import process_run, start_run  # noqa: E402
from deva_ai.utils.logging_setup import setup_logging  # noqa: E402

setup_logging("WARNING")
src = Path(sys.argv[1] if len(sys.argv) > 1 else "tests/data/sample_sales.csv")
target = sys.argv[2] if len(sys.argv) > 2 else "price"

t = time.time()
try:
    ctx = start_run(src.read_bytes(), src.name)
    res = process_run(ctx.run_id, target)
except StageError as exc:
    print(f"FAILED at {exc.stage}: {exc.message}")
    sys.exit(1)

print(f"\nMode: {res.mode}   Total time: {time.time() - t:.1f}s")
print("\nAgent activity:")
for a in res.activity:
    print(f"  - {a.agent:<26} {a.status:<7} {a.mode:<6} {a.seconds:>6}s  {a.message}")
ins = res.insights
print(f"\nInsights: available={ins.available}  by={ins.generated_by}  model={ins.model}")
print("-" * 70)
print(ins.text[:2500] if ins.available else ins.message)