"""DEVA AI reporting interface.

Business View: presents existing report sections in an accessible format.
Analyst View: preserves the full AI report and structured evaluation details.

Presentation only. No additional LLM calls or analytical calculations.
"""
from __future__ import annotations

import re
from pathlib import Path

import pandas as pd
import streamlit as st

from deva_ai.core.io import load_frame
from deva_ai.core.schemas import PipelineResult
from deva_ai.ui.theme import badge, callout, chips, empty_state, section, subhead


@st.cache_data(max_entries=2, show_spinner=False)
def clean_csv_bytes(path: str) -> bytes:
    return load_frame(Path(path)).to_csv(index=False).encode("utf-8")


def split_report(text: str) -> dict[str, str]:
    """Split the existing Markdown report into sections without changing its text."""
    sections: dict[str, str] = {}
    current = "Introduction"
    buffer: list[str] = []

    for line in text.splitlines():
        match = re.match(r"^##\s+(.+?)\s*$", line)

        if match:
            content = "\n".join(buffer).strip()
            if content:
                sections[current] = content

            current = match.group(1).strip()
            buffer = []
        else:
            buffer.append(line)

    content = "\n".join(buffer).strip()
    if content:
        sections[current] = content

    return sections


def _find_section(sections: dict[str, str], name: str) -> str | None:
    """Find a report section without depending on exact capitalization."""
    for heading, content in sections.items():
        if heading.casefold() == name.casefold():
            return content
    return None


def _business_view(res: PipelineResult) -> None:
    ins = res.insights

    if ins is None or not ins.available:
        empty_state(
            "🧠",
            "No report available",
            ins.message if ins and ins.message else "Run an analysis to generate a report.",
        )
        return

    sections = split_report(ins.text)

    st.caption("BUSINESS OVERVIEW")
    st.markdown("### What did we discover?")

    summary = _find_section(sections, "Executive summary")
    if summary:
        with st.container(border=True):
            st.markdown(summary)
    else:
        st.info("The generated report does not contain a separate executive summary.")

    st.markdown("### Important findings")

    findings = _find_section(sections, "Key findings")
    if findings:
        st.markdown(findings)
    else:
        st.caption("No separate key findings were provided.")

    st.markdown("### What should you pay attention to?")

    performance = _find_section(sections, "Model performance")
    drivers = _find_section(sections, "What drives the target")
    quality = _find_section(sections, "Data quality notes")

    if performance:
        with st.expander("Model performance explained", expanded=True):
            st.markdown(performance)

    if drivers:
        with st.expander("Factors associated with the outcome"):
            st.markdown(drivers)
            st.caption(
                "A factor being important to a model does not prove that it causes the outcome."
            )

    if quality:
        with st.expander("Data quality and limitations"):
            st.markdown(quality)

    st.markdown("### Recommended next steps")

    recommendations = _find_section(sections, "Recommendations")
    if recommendations:
        with st.container(border=True):
            st.markdown(recommendations)
    else:
        st.info("The report does not provide separate recommendations.")

    st.divider()
    st.caption(
        "This view reorganizes the existing AI-generated report. "
        "It does not independently verify its interpretations or generate new findings."
    )


def _analyst_view(res: PipelineResult) -> None:
    ins = res.insights
    analysis = res.analysis

    st.markdown("### Complete analytical report")

    if ins and ins.available:
        with st.container(key="dv_report"):
            st.markdown(ins.text)
    else:
        st.info("No AI-generated report is available for this run.")

    st.divider()
    st.markdown("### Model evaluation")

    evaluation = analysis.evaluation

    if evaluation is None:
        st.info(
            "No held-out model evaluation is available. "
            "This can happen when no target is selected or the dataset is too small."
        )
    else:
        st.caption(
            f"{evaluation.model_name} · {evaluation.task.title()} · "
            f"{evaluation.test_rows:,} held-out rows"
        )

        metrics = [
            {
                "Metric": metric,
                "Model": value,
                "Baseline": evaluation.baseline_metrics.get(metric),
            }
            for metric, value in evaluation.metrics.items()
        ]

        if metrics:
            st.dataframe(
                pd.DataFrame(metrics),
                width="stretch",
                hide_index=True,
            )

        if evaluation.beats_baseline is True:
            callout(
                "The model performed better than the configured baseline "
                "on the primary evaluation metric.",
                "success",
            )
        elif evaluation.beats_baseline is False:
            callout(
                "The model did not outperform the configured baseline "
                "by the required margin.",
                "warn",
            )

        with st.expander("Evaluation configuration"):
            st.write(f"**Primary metric:** {evaluation.primary_metric}")
            st.write(f"**Baseline:** {evaluation.baseline_name}")
            st.write(f"**Class weighting:** {evaluation.class_weighting}")
            st.write(f"**Positive class:** {evaluation.positive_class or 'Not applicable'}")

    st.divider()
    st.markdown("### Data quality")

    cleaning = res.cleaning

    quality = {
        "Original rows": cleaning.original_shape[0],
        "Cleaned rows": cleaning.final_shape[0],
        "Original columns": cleaning.original_shape[1],
        "Cleaned columns": cleaning.final_shape[1],
        "Duplicates removed": cleaning.duplicates_removed,
        "Missing values remaining": cleaning.missing_after,
        "Outlier policy": cleaning.outlier_policy,
        "Outlier values detected": sum(
            item.count for item in cleaning.outliers_clipped
        ),
    }

    quality_df = pd.DataFrame(
        [
            {
                "Measure": str(key),
                "Value": str(value),
            }
            for key, value in quality.items()
        ]
    )

    st.dataframe(
        quality_df,
        width="stretch",
        hide_index=True,
    )

    if analysis.leakage_suspects:
        st.markdown("### Possible data leakage")

        for warning in analysis.leakage_suspects:
            callout(warning, "warn")


def _downloads(res: PipelineResult, clean_path: Path) -> None:
    subhead("Download your results")

    ins = res.insights
    has_report = bool(ins and ins.available)
    stem = Path(res.ingestion.file_name).stem

    c1, c2, c3 = st.columns(3)

    with c1:
        st.download_button(
            "Download cleaned CSV",
            clean_csv_bytes(str(clean_path)),
            file_name=f"{stem}_cleaned.csv",
            mime="text/csv",
            width="stretch",
        )

    with c2:
        st.download_button(
            "Download AI report",
            ins.text if has_report else "No report generated.",
            file_name=f"{stem}_report.md",
            mime="text/markdown",
            disabled=not has_report,
            width="stretch",
        )

    with c3:
        st.download_button(
            "Download full results",
            res.model_dump_json(indent=2),
            file_name=f"{stem}_results.json",
            mime="application/json",
            width="stretch",
        )


def render_report(res: PipelineResult, clean_path: Path) -> None:
    section(
        "AI insight report",
        "Choose the level of detail that works for you.",
        "🧠",
    )

    ins = res.insights

    if ins and ins.available:
        metadata = [
            badge(ins.generated_by, "primary"),
            badge(ins.model or "Model", "muted"),
        ]

        if ins.used_fallback:
            metadata.append(badge("Fallback model", "warn"))

        chips(metadata)

    view = st.segmented_control(
        "Report view",
        options=["Business View", "Analyst View"],
        default="Business View",
        key="deva_report_view",
    )

    if view == "Analyst View":
        _analyst_view(res)
    else:
        _business_view(res)

    st.divider()
    _downloads(res, clean_path)