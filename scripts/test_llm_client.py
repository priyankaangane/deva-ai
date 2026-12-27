"""Live check of deva_ai.llm.client (uses your API key)."""
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from deva_ai.llm.client import LLMClient  # noqa: E402

start = time.time()
resp = LLMClient().chat("You are a concise assistant.", "Reply with exactly: client works", max_tokens=20)
print(f"Text: {resp.text!r}\nModel: {resp.model}\nUsed fallback: {resp.used_fallback}\nTime: {time.time() - start:.1f}s")