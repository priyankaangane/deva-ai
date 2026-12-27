"""Single LLM client for DEVA AI (replaces helper.py).

- Uses the OpenAI-compatible NVIDIA endpoint directly (already verified on this machine).
- Timeout + automatic retries (OpenAI SDK), then the fallback model.
- Reasoning 'thinking' disabled for Nemotron unless LLM_ENABLE_THINKING=true.
- Raises LLMUnavailable (no key) or LLMError (all attempts failed); never returns None.
"""
from __future__ import annotations

import logging
import re
from dataclasses import dataclass

from openai import OpenAI

from deva_ai.config.settings import Settings, settings

log = logging.getLogger(__name__)

_THINK_BLOCK = re.compile(r"<think>.*?</think>", re.DOTALL | re.IGNORECASE)


class LLMUnavailable(Exception):
    """No API key configured: AI features are disabled, the rest of the app still works."""


class LLMError(Exception):
    """All configured models failed."""


@dataclass
class LLMResponse:
    text: str
    model: str
    used_fallback: bool


def raw_model_name(model: str) -> str:
    """'nvidia_nim/meta/llama-3.3-70b-instruct' -> 'meta/llama-3.3-70b-instruct'."""
    return model.split("/", 1)[1] if model.startswith("nvidia_nim/") else model


def clean_output(text: str | None) -> str:
    return _THINK_BLOCK.sub("", text or "").strip()


class LLMClient:
    def __init__(self, cfg: Settings = settings):
        if not cfg.nvidia_api_key:
            raise LLMUnavailable("No NVIDIA_NIM_API_KEY configured; AI features are disabled.")
        self.cfg = cfg
        self._client = OpenAI(
            base_url=cfg.llm_base_url,
            api_key=cfg.nvidia_api_key,
            timeout=cfg.llm_timeout_s,
            max_retries=cfg.llm_max_retries,
        )

    def _models(self) -> list[str]:
        models = [self.cfg.model]
        fallback = getattr(self.cfg, "fallback_model", None)
        if fallback and fallback != self.cfg.model:
            models.append(fallback)
        return models

    def chat(self, system: str, user: str, max_tokens: int | None = None,
             temperature: float | None = None) -> LLMResponse:
        last_error: Exception | None = None
        for i, model in enumerate(self._models()):
            kwargs = dict(
                model=raw_model_name(model),
                messages=[{"role": "system", "content": system}, {"role": "user", "content": user}],
                temperature=self.cfg.llm_temperature if temperature is None else temperature,
                max_tokens=max_tokens or self.cfg.llm_max_tokens,
            )
            if "nemotron" in model:
                thinking = bool(getattr(self.cfg, "llm_enable_thinking", False))
                kwargs["extra_body"] = {"chat_template_kwargs": {"enable_thinking": thinking}}
            try:
                resp = self._client.chat.completions.create(**kwargs)
                text = clean_output(resp.choices[0].message.content)
                if not text:
                    raise LLMError("The model returned an empty response.")
                if i > 0:
                    log.warning("Primary model failed; answered by fallback %s", model)
                return LLMResponse(text=text, model=raw_model_name(model), used_fallback=i > 0)
            except Exception as exc:
                log.warning("LLM call failed on %s: %s", model, exc)
                last_error = exc
        raise LLMError(f"All LLM models failed. Last error: {last_error}")