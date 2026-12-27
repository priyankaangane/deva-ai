"""One-time logging configuration (safe across Streamlit reruns)."""
import logging

_FORMAT = "%(asctime)s | %(levelname)-7s | %(name)s | %(message)s"


def setup_logging(level: str = "INFO") -> None:
    root = logging.getLogger()
    root.setLevel(level)
    # Streamlit re-executes the script on every interaction; add a handler only once.
    if not any(getattr(h, "_deva", False) for h in root.handlers):
        handler = logging.StreamHandler()
        handler.setFormatter(logging.Formatter(_FORMAT))
        handler._deva = True  # marker so we don't add duplicates
        root.addHandler(handler)

         # Third-party libraries: only show warnings and errors
        for noisy in ("LiteLLM", "litellm", "httpx", "httpcore", "openai"):
            logging.getLogger(noisy).setLevel(logging.WARNING)