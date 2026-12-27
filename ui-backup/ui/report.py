"""AI report tab + downloads."""
from __future__ import annotations

from pathlib import Path

import streamlit as st

from deva_ai.core.io import load_frame
from deva_ai.core.schemas import PipelineResult
from deva_ai.ui.theme import badge, callout, chips, empty_state, section, subhead


@st.cache_data(max_entries=2, show_spinner=False)
def clean_csv_bytes(path: str) -> bytes:
    return load_frame(Path(path)).to_csv(index=False).encode("utf-8")


def render_report(res: PipelineResult, clean_path: Path) -> None:
    section("AI insight report", "Written from the calculated statistics only", "🧠")
    ins = res.insights
    if ins is None or not ins.available:
        empty_state("🧠", "No AI report for this run",
                    ins.message if ins and ins.message else "The AI report was not generated for this run.")
    else:
        meta = list((badge(ins.generated_by, "primary"), badge(ins.model or "model", "muted")))
        if ins.used_fallback:
            meta.append(badge("fallback model", "warn"))
        chips(meta)
        with st.container(key="dv_report"):
            st.markdown(ins.text)  # Markdown only; raw HTML is not rendered
        callout("AI-generated from the computed statistics. Check important figures before acting on them.", "warn")

    subhead("Downloads")
    stem = Path(res.ingestion.file_name).stem
    has_report = bool(ins and ins.available)
    c1, c2, c3 = st.columns(3)
    with c1:
        st.download_button("⬇️  Cleaned data · CSV", clean_csv_bytes(str(clean_path)),
                           file_name=f"{stem}_cleaned.csv", mime="text/csv", width="stretch")
    with c2:
        st.download_button("⬇️  AI report · Markdown", ins.text if has_report else "No report generated.",
                           file_name=f"{stem}_report.md", mime="text/markdown",
                           disabled=not has_report, width="stretch")
    with c3:
        st.download_button("⬇️  Full results · JSON", res.model_dump_json(indent=2),
                           file_name=f"{stem}_results.json", mime="application/json", width="stretch")