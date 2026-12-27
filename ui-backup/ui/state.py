"""Session state for one browser session."""
import streamlit as st

KEYS = ("run_id", "file_key", "ingestion", "result", "error")


def init() -> None:
    for k in KEYS:
        st.session_state.setdefault(k, None)


def reset() -> None:
    for k in KEYS:
        st.session_state[k] = None