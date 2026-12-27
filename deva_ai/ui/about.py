"""DEVA AI About page.

Presentation only. Does not invoke agents or modify pipeline state.
"""
from __future__ import annotations

import streamlit as st

from deva_ai.ui.theme import (
    badge,
    callout,
    chips,
    feature_cards,
    hero,
    section,
)


STAGES = [
    {
        "name": "Upload",
        "module": "streamlit_app.py",
        "input": "A CSV or XLSX file",
        "action": "Checks the file and creates an isolated analysis session.",
        "output": "Saved dataset and run ID",
        "next": "Ingestion",
    },
    {
        "name": "Ingestion",
        "module": "pipeline/stages.py → run_ingestion()",
        "input": "Uploaded dataset",
        "action": "Loads the data, identifies columns and calculates missing values and duplicates.",
        "output": "IngestionResult and raw dataframe",
        "next": "Cleaning",
    },
    {
        "name": "Cleaning",
        "module": "pipeline/stages.py → run_cleaning()",
        "input": "Raw dataframe and selected target",
        "action": "Processes missing values, duplicates, data types and the selected outlier policy.",
        "output": "CleaningReport and cleaned dataframe",
        "next": "Feature engineering",
    },
    {
        "name": "Feature engineering",
        "module": "pipeline/stages.py → run_features()",
        "input": "Cleaned dataframe",
        "action": "Encodes categorical values, scales numerical features and prepares model inputs.",
        "output": "FeatureReport, engineered dataframe and fitted artifacts",
        "next": "Analysis",
    },
    {
        "name": "Analysis",
        "module": "core/analysis.py",
        "input": "Cleaned data, engineered features and target",
        "action": "Calculates statistics, trends, correlations, model evaluation and feature importance.",
        "output": "AnalysisResult",
        "next": "Insight Analyst",
    },
    {
        "name": "Insight Analyst",
        "module": "agents/crew.py + llm/prompts.py",
        "input": "Calculated analysis and cleaning metadata",
        "action": "Uses NVIDIA Nemotron to explain the computed findings.",
        "output": "InsightReport",
        "next": "Results",
    },
    {
        "name": "Results",
        "module": "ui/views.py, charts.py and report.py",
        "input": "PipelineResult",
        "action": "Displays charts, model metrics, cleaning results, agent activity and downloads.",
        "output": "Interactive dashboard and downloadable results",
        "next": "Complete",
    },
]


AGENTS = [
    {
        "name": "Data Ingestion Agent",
        "analogy": "The person checking a spreadsheet before a meeting.",
        "input": "Run ID pointing to the uploaded dataset.",
        "work": "Uses the Dataset Inspection Tool to retrieve the dataset profile.",
        "output": "Dataset dimensions, missing-value count and duplicate count.",
        "why": "Ensures the application understands the input before processing it.",
        "module": "agents/tools.py → IngestionTool",
    },
    {
        "name": "Data Preprocessing Agent",
        "analogy": "The person organizing and correcting a messy spreadsheet.",
        "input": "Run ID and existing ingestion results.",
        "work": "Invokes deterministic cleaning logic using the selected outlier policy.",
        "output": "Cleaned data and a CleaningReport.",
        "why": "Prepares consistent data for feature engineering and analysis.",
        "module": "agents/tools.py → CleaningTool",
    },
    {
        "name": "Feature Engineering Agent",
        "analogy": "The person translating spreadsheet columns into a format a model understands.",
        "input": "Run ID and cleaned dataset.",
        "work": "Invokes scaling, categorical encoding and date-feature generation.",
        "output": "Model-ready features and transformation artifacts.",
        "why": "Makes structured data usable by the machine-learning model.",
        "module": "agents/tools.py → FeatureTool",
    },
    {
        "name": "Insight Analyst Agent",
        "analogy": "The analyst explaining a technical report to a business manager.",
        "input": "Calculated statistics, model results and cleaning metadata.",
        "work": "Uses NVIDIA Nemotron to produce a Markdown interpretation.",
        "output": "AI-generated analytical report.",
        "why": "Makes calculated results easier to understand and act upon.",
        "module": "agents/tools.py → AnalysisSummaryTool",
    },
]


def overview():
    hero(
        "ABOUT THE PLATFORM",
        "Meet DEVA AI",
        "A data analysis application that helps turn spreadsheets "
        "into understandable information, interactive charts and analytical reports.",
    )

    section("What problem does it solve?")

    st.write(
        "Imagine receiving a spreadsheet containing thousands of customer records. "
        "Before making decisions, you need to understand what the data contains, "
        "whether it has problems, and what patterns it reveals."
    )

    st.write(
        "DEVA AI brings these activities into one workflow. "
        "You upload a dataset, choose what you want to investigate, "
        "and explore the resulting analysis."
    )

    feature_cards((
        ("01", "Understand", "Discover what information your dataset contains."),
        ("02", "Prepare", "Identify and address common data-quality problems."),
        ("03", "Explore", "Investigate relationships, patterns and model results."),
        ("04", "Explain", "Read findings in a structured analytical report."),
    ))

    callout(
        "DEVA AI currently focuses on structured CSV and Excel datasets. "
        "It does not automatically establish causation or guarantee accurate predictions.",
        "info",
        "Important distinction",
    )


def workflow():
    section(
        "How DEVA AI works",
        "Follow a dataset from upload to final report.",
    )

    for index, stage in enumerate(STAGES, start=1):
        with st.expander(f"{index:02d}  {stage['name']}", expanded=index == 1):
            st.write(stage["action"])
            st.caption(f"Input: {stage['input']}")
            st.caption(f"Output: {stage['output']}")


def agents():
    section(
        "Meet the four agents",
        "Each agent has a specific responsibility.",
    )

    st.info(
        "An AI agent does not perform every calculation itself. "
        "The first three agents call Python tools. "
        "The Insight Analyst uses a language model to explain calculated results."
    )

    for agent in AGENTS:
        with st.expander(agent["name"]):
            st.markdown(f"**Think of it as:** {agent['analogy']}")
            st.write(agent["why"])

            with st.container(border=True):
                st.markdown("**Technical details**")
                st.write(f"**Input:** {agent['input']}")
                st.write(f"**Processing:** {agent['work']}")
                st.write(f"**Output:** {agent['output']}")
                st.caption(f"Implementation: {agent['module']}")


def architecture():
    section(
        "Inside DEVA AI",
        "Explore how your data moves through the application.",
    )

    names = [stage["name"] for stage in STAGES]

    if "architecture_selected" not in st.session_state:
        st.session_state.architecture_selected = names[0]

    simple, technical = st.tabs(["Simple explanation", "Technical details"])

    with simple:
        left, right = st.columns([1, 2], gap="large")

        with left:
            st.markdown("#### Processing journey")

            for index, stage in enumerate(STAGES):
                selected = (
                    st.session_state.architecture_selected
                    == stage["name"]
                )

                label = f"{index + 1:02d}  {stage['name']}"

                if st.button(
                    label,
                    key=f"architecture_step_{index}",
                    use_container_width=True,
                    type="primary" if selected else "secondary",
                ):
                    st.session_state.architecture_selected = stage["name"]
                    st.rerun()

        with right:
            current = next(
                stage for stage in STAGES
                if stage["name"] == st.session_state.architecture_selected
            )

            st.caption("SELECTED STAGE")
            st.title(current["name"])

            st.write(current["action"])

            with st.container(border=True):
                st.markdown("**What comes in**")
                st.write(current["input"])

                st.markdown("**What happens**")
                st.write(current["action"])

                st.markdown("**What comes out**")
                st.write(current["output"])

                st.markdown("**What happens next**")
                st.write(current["next"])

    with technical:
        current = next(
            stage for stage in STAGES
            if stage["name"] == st.session_state.architecture_selected
        )

        st.markdown(f"### {current['name']}")
        st.code(current["module"], language="text")

        st.write(f"**Input:** {current['input']}")
        st.write(f"**Operation:** {current['action']}")
        st.write(f"**Output:** {current['output']}")
        st.write(f"**Next:** {current['next']}")

        with st.expander("How components communicate"):
            st.markdown(
                """
- Streamlit calls `start_run()` and `process_run()`.
- RunContext stores dataset paths and stage results.
- CrewAI invokes tools using the `run_id`.
- Python services perform calculations.
- Pydantic models store structured results.
- NVIDIA Nemotron generates report interpretations.
- Streamlit displays results and downloads.
"""
            )


def status():
    section(
        "System status & roadmap",
        "What the current implementation supports and where limitations remain.",
    )

    working, limited, planned = st.tabs(
        ["Implemented", "Limitations", "Future improvements"]
    )

    with working:
        st.success("Implemented in the supplied codebase")

        st.markdown(
            """
- CSV and XLSX ingestion and profiling
- Cleaning and feature engineering
- Regression and classification analysis
- Model evaluation and baseline comparisons
- Interactive Plotly charts
- Four CrewAI agents
- Direct-processing fallback
- NVIDIA Nemotron report generation
- CSV, Markdown and JSON downloads
"""
        )

        st.caption(
            "These capabilities are visible in the supplied implementation. "
            "This section does not represent a fresh deployment or security test."
        )

    with limited:
        st.warning("Known limitations and validation requirements")

        st.markdown(
            """
- Model preprocessing is not fully isolated inside a training-only pipeline.
- Automatic task detection may misclassify some numerical targets.
- Small datasets may not support reliable model evaluation.
- Agent-generated reports depend on an external NVIDIA endpoint.
- Large datasets are constrained by available memory.
- Local run storage is not persistent cloud storage.
- AI interpretations require human review.
"""
        )

    with planned:
        st.markdown(
            """
**Short-term**
- Broader regression and classification testing
- Improved model validation and leakage prevention
- Better accessibility and responsive testing
- Deployment verification

**Long-term**
- Conversational analytics
- Additional model comparisons
- Persistent storage
- Authentication and access controls
- Background processing
- Advanced explainability
"""
        )


def render_about():
    overview()

    tabs = st.tabs([
        "How it works",
        "AI agents",
        "Architecture",
        "System status",
    ])

    with tabs[0]:
        workflow()

    with tabs[1]:
        agents()

    with tabs[2]:
        architecture()

    with tabs[3]:
        status()