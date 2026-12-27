"""DEVA AI: Streamlit entry point."""
from deva_ai.utils.sqlite_patch import apply_sqlite_patch

apply_sqlite_patch()  # must run before crewai/chromadb are imported

from pathlib import Path  # noqa: E402

import streamlit as st  # noqa: E402

from deva_ai.config.settings import settings  # noqa: E402
from deva_ai.pipeline.context import StageError, get_run  # noqa: E402
from deva_ai.pipeline.orchestrator import process_run, start_run  # noqa: E402
from deva_ai.ui import state  # noqa: E402
from deva_ai.ui.about import render_about
from deva_ai.ui.charts import render_dashboard  # noqa: E402

from deva_ai.ui.report import render_report  # noqa: E402
from deva_ai.ui.theme import (  # noqa: E402
    apply_theme,
    badge,
    brand,
    callout,
    dataset_banner,
    empty_state,
    error_card,
    feature_cards,
    hero,
    kpi,
    kpis,
    kv_list,
    page_header,
    section,
    side_label,
    stepper,
)
from deva_ai.ui.views import render_activity, render_cleaning, render_features, render_ingestion  # noqa: E402
from deva_ai.utils.logging_setup import setup_logging  # noqa: E402

setup_logging(settings.log_level)
st.set_page_config(page_title="DEVA AI · Data, Explore, Visualize & Analyze", page_icon="📊",
                   layout="wide", initial_sidebar_state="expanded")
apply_theme()
state.init()
st.session_state.setdefault("use_agents", settings.has_llm)

SAMPLE_FILE = Path(__file__).resolve().parent / "tests" / "data" / "sample_sales.csv"
TARGET_KINDS = ("numeric", "categorical", "boolean")
PAGES = {
    "Analyse": "Analyse",
    "About": "About",
    "Sessions": "Sessions",
    "Settings": "Settings",
}


# ---------- Sidebar ----------

# def sidebar():
#     with st.sidebar:
#         brand()
#         page = st.radio("Navigation", tuple(PAGES), format_func=PAGES.get, label_visibility="collapsed")

#         side_label("Session")
#         ing, res = st.session_state.ingestion, st.session_state.result
#         if ing is None:
#             kv_list((("Dataset", "None yet"), ("Status", "Waiting for upload")))
#         else:
#             kv_list((
#                 ("Dataset", ing.file_name),
#                 ("Size", f"{ing.rows:,} × {ing.columns}"),
#                 ("Target", (res.target or "None") if res else "Not set"),
#                 ("Status", f"Analysed · {res.mode}" if res else "Ready to analyse"),
#             ))

#         side_label("Settings")
#         use_agents = st.toggle("Use AI agents", value=settings.has_llm, disabled=not settings.has_llm,
#                                help="Run each stage through its CrewAI agent. Turn off for faster, direct processing.")
#         if not settings.has_llm:
#             callout("No API key configured. Agents and the AI report are off; data processing still works.", "warn")

#         model = settings.model.split("/")[-1]
#         st.markdown(
#             f'<div class="dv-side-foot">{badge("Model", "muted")} {model}<br>'
#             f"CSV or XLSX · up to {settings.max_upload_mb} MB</div>",
#             unsafe_allow_html=True,
#         )
#     return page, use_agents
def sidebar():
    with st.sidebar:
        brand()

        page = st.radio(
            "Navigation",
            tuple(PAGES),
            format_func=PAGES.get,
            label_visibility="collapsed",
            key ="Navigation",
        )

        st.markdown(
            '<div class="dv-sidebar-credit">'
            'Developed by Priyanka Angane'
            '</div>',
            unsafe_allow_html=True,
        )

    return page


# ---------- Analyze page ----------

def _load(data: bytes, name: str, key: str) -> None:
    """Start a new run when a different file arrives."""
    if st.session_state.file_key == key:
        return
    state.reset()
    st.session_state.file_key = key
    with st.spinner("Loading and profiling your file..."):
        try:
            ctx = start_run(data, name)
        except StageError as exc:
            st.session_state.error = (exc.stage, exc.message)
            return
    st.session_state.run_id = ctx.run_id
    st.session_state.ingestion = ctx.ingestion
    st.rerun()


def _landing(show_sample: bool) -> bool:
    hero("AI-powered data analysis",
         "Turn any spreadsheet into insights",
         "Upload a CSV or Excel file. DEVA AI's agents clean it, engineer features, find what drives your "
         "outcome and write a plain-English report, all in under a minute.")
    stepper(1)
    up = st.file_uploader("Upload a CSV or Excel file", type=("csv", "xlsx"))
    clicked = False
    if show_sample:
        c1, _ = st.columns((1, 3))
        with c1:
            clicked = st.button("✨  Try sample dataset", width="stretch")
    feature_cards((
        ("🧹", "Automatic cleaning", "Fixes dates, currency, duplicates, missing values and outliers, while protecting your target."),
        ("🤖", "Four AI agents", "Ingestion, preprocessing, feature engineering and an Insight Analyst work as a team."),
        ("📊", "Interactive insights", "Drivers, segments, correlations and trends in real units, with fast cached charts."),
        ("🧠", "Grounded AI report", "A business-ready summary that only uses numbers calculated from your data."),
    ))
    return up, clicked


def page_analyze(use_agents: bool) -> None:
    ing = st.session_state.ingestion
    sample_ok = SAMPLE_FILE.exists()

    if ing is None:
        up, use_sample = _landing(sample_ok)
    else:
        page_header("Analysis workspace", "Configure your analysis and explore the results")
        stepper(4 if st.session_state.result else 2)
        with st.expander("📁  Change dataset", expanded=False):
            up = st.file_uploader("Upload a different CSV or Excel file", type=("csv", "xlsx"))
        use_sample = False

    if up is not None:
        _load(up.getvalue(), up.name, f"upload:{up.name}:{up.size}:{getattr(up, 'file_id', '')}")
    elif use_sample and sample_ok:
        _load(SAMPLE_FILE.read_bytes(), SAMPLE_FILE.name, "sample")
    elif ing is None and st.session_state.file_key and st.session_state.file_key != "sample":
        state.reset()  # the uploaded file was removed

    if st.session_state.error and st.session_state.ingestion is None:
        stage, message = st.session_state.error
        error_card(stage, message)
        return
    ing = st.session_state.ingestion
    if ing is None:
        return

    try:
        ctx = get_run(st.session_state.run_id)
    except StageError:  # server restarted or run expired
        state.reset()
        st.rerun()

    source = badge("Sample data", "accent") if st.session_state.file_key == "sample" else badge("Uploaded", "primary")
    dataset_banner(ing.file_name, ing.rows, ing.columns, ctx.run_id, (source, badge(ing.file_type.upper(), "muted")))

    # # ---- Configure ----
    # with st.form("run_form", border=False):
    #     section("Configure analysis", "Pick what you want to explain, then run", "⚙️")
    #     columns = list(c.name for c in ing.column_profiles if c.kind in TARGET_KINDS and c.unique > 1)
    #     left, right = st.columns((3, 2), gap="large")
    #     with left:
    #         target = st.selectbox(
    #             "Target column · what do you want to explain?", ("(none)",) + tuple(columns),
    #             help="For example sales, price or churn. Leave as (none) for a general analysis.",
    #         )
    #     with right:
    #         mode = "AI agents (≈20–90 s)" if use_agents else "Direct processing (a few seconds)"
    #         st.text_input("Processing mode", value=mode, disabled=True, help="Change this in the sidebar.")
    #     run = st.form_submit_button("🚀  Run analysis", type="primary", width="stretch")

    # if run:
    #     chosen = None if target == "(none)" else target
    #     label = "AI agents are working on your data…" if use_agents else "Processing your data…"
    #     with st.status(label, expanded=True) as status:
    #         st.write("📥 Ingestion → 🧹 Cleaning → 🛠️ Features → 📐 Analysis → 🧠 AI report")
    #         try:
    #             st.session_state.result = process_run(ctx.run_id, chosen, use_agents=use_agents)
    #             status.update(label=f"Analysis complete · {st.session_state.result.mode} mode",
    #                           state="complete", expanded=False)
    #             st.rerun()
    #         except StageError as exc:
    #             st.session_state.result = None
    #             status.update(label="Analysis failed", state="error", expanded=False)
    #             error_card(exc.stage, exc.message)

    # res = st.session_state.result
    # if res is None:
    #     empty_state("🚀", "Ready when you are",
    #                 "Choose a target (optional) and click Run analysis. Your dataset overview is below.")
    #     render_ingestion(ing)
    #     return

    # # ---- Results ----
    # a = res.analysis
    # ins_ok = bool(res.insights and res.insights.available)
    # section("Results", f"Target: {res.target or 'none'} · {res.mode} mode", "✨")
    # kpis((
    #     kpi("Rows analysed", f"{res.cleaning.final_shape[0]:,}", f"of {res.ingestion.rows:,} uploaded", "primary"),
    #     kpi("Features", len(res.features.feature_columns), tone="accent"),
    #     kpi("Top driver", a.feature_importance[0].feature if a.feature_importance else "—",
    #         "highest importance" if a.feature_importance else "select a target"),
    #     kpi(f"Model {a.model_metric or 'score'}", "n/a" if a.model_score is None else f"{a.model_score:.3f}"),
    #     kpi("AI report", "Ready" if ins_ok else "Unavailable", tone="success" if ins_ok else "warn"),
    # ))

    # t_ins, t_rep, t_over, t_clean, t_feat, t_act = st.tabs(
    #     ("📊 Insights", "🧠 AI report", "📥 Overview", "🧹 Cleaning", "🛠️ Features", "🤖 Agents")
    # )
    # with t_ins:
    #     render_dashboard(a, ctx.clean_frame)
    # with t_rep:
    #     render_report(res, ctx.clean_frame)
    # with t_over:
    #     render_ingestion(res.ingestion)
    # with t_clean:
    #     render_cleaning(res.cleaning)
    # with t_feat:
    #     render_features(res.features)
    # with t_act:
    #     render_activity(res)

    # ---- Configure ----
    policies = {"Keep real values": "keep", "Clip to IQR range": "clip"}
    prev = st.session_state.result
    with st.form("run_form", border=False):
        section("Configure analysis", "Pick what you want to explain, then run", "⚙️")
        columns = list(c.name for c in ing.column_profiles if c.kind in TARGET_KINDS and c.unique > 1)
        options = ("(none)",) + tuple(columns)
        prev_target = prev.target if prev else None
        default_index = options.index(prev_target) if prev_target in options else 0
        prev_policy = prev.cleaning.outlier_policy if prev else "keep"
        left, mid, right = st.columns((3, 2, 2), gap="large")
        with left:
            target = st.selectbox(
                "Target column · what do you want to explain?", options, index=default_index,
                help="For example sales, price or churn. Leave as (none) for a general analysis.",
            )
        with mid:
            policy_label = st.radio(
                "Outliers", tuple(policies), index=0 if prev_policy == "keep" else 1,
                help="Keep: charts show real values and outliers are only reported. Clip: extreme values are capped.",
            )
        with right:
            mode = "AI agents (≈20–90 s)" if use_agents else "Direct (a few seconds)"
            st.text_input("Processing mode", value=mode, disabled=True, help="Change this in the sidebar.")
        run = st.form_submit_button("🚀  Run analysis", type="primary", width="stretch")

    if run:
        chosen = None if target == "(none)" else target
        label = "AI agents are working on your data…" if use_agents else "Processing your data…"
        with st.status(label, expanded=True) as status:
            st.write("📥 Ingestion → 🧹 Cleaning → 🛠️ Features → 📐 Analysis → 🧠 AI report")
            try:
                st.session_state.result = process_run(ctx.run_id, chosen, use_agents=use_agents,
                                                      outlier_policy=policies.get(policy_label, "keep"))
                status.update(label=f"Analysis complete · {st.session_state.result.mode} mode",
                              state="complete", expanded=False)
                st.rerun()
            except StageError as exc:
                st.session_state.result = None
                status.update(label="Analysis failed", state="error", expanded=False)
                error_card(exc.stage, exc.message)

    res = st.session_state.result
    if res is None:
        empty_state("🚀", "Ready when you are",
                    "Choose a target (optional) and click Run analysis. Your dataset overview is below.")
        render_ingestion(ing)
        return

    # ---- Results ----
    a, ev = res.analysis, res.analysis.evaluation
    ins_ok = bool(res.insights and res.insights.available)
    base = ev.baseline_metrics.get(ev.primary_metric) if ev else None
    score_tone = "success" if (ev and ev.beats_baseline) else ("warn" if ev else "default")
    section("Results", f"Target: {res.target or 'none'} · outliers {res.cleaning.outlier_policy} · {res.mode} mode", "✨")
    kpis((
        kpi("Rows analysed", f"{res.cleaning.final_shape[0]:,}", f"of {res.ingestion.rows:,} uploaded", "primary"),
        kpi("Model features", len(res.features.feature_columns), "after encoding", "accent"),
        kpi("Top driver", a.feature_importance[0].feature if a.feature_importance else "—",
            "highest importance" if a.feature_importance else "select a target"),
        kpi(f"Model {a.model_metric or 'score'}", "n/a" if a.model_score is None else f"{a.model_score:.3f}",
            f"baseline {base:.3f}" if base is not None else "", score_tone),
        kpi("AI report", "Ready" if ins_ok else "Unavailable", tone="success" if ins_ok else "warn"),
    ))
    if a.leakage_suspects:
        callout(f"{len(a.leakage_suspects)} possible data-leakage warning(s). See Insights → Target & drivers.",
                "danger", "Check before trusting the model")

    t_ins, t_rep, t_over, t_clean, t_feat, t_act = st.tabs(
        ("📊 Insights", "🧠 AI report", "📥 Overview", "🧹 Cleaning", "🛠️ Features", "🤖 Agents")
    )
    with t_ins:
        render_dashboard(a, ctx.clean_frame)
    with t_rep:
        render_report(res, ctx.clean_frame)
    with t_over:
        render_ingestion(res.ingestion)
    with t_clean:
        render_cleaning(res.cleaning)
    with t_feat:
        render_features(res.features)
    with t_act:
        render_activity(res)


# # ---------- About page ----------

# def page_about() -> None:
#     hero("About", "DEVA AI", "Data Explore, Visualize & Analyze: a multi-agent system that turns business "
#                              "spreadsheets into clean data, interactive insights and a grounded AI report.")
#     section("How it works", "Five steps, four agents, one reliable pipeline", "🧭")
#     feature_cards((
#         ("📥", "1 · Data Ingestion Agent", "Loads CSV/XLSX safely (encodings, delimiters, bad headers) and profiles every column."),
#         ("🧹", "2 · Data Preprocessing Agent", "Fixes types, duplicates, missing values and outliers. The target is never changed."),
#         ("🛠️", "3 · Feature Engineering Agent", "Scales and encodes features for the model and keeps the target untouched."),
#         ("📐", "4 · Analysis engine", "Statistics, segments, trends, correlations and Random Forest feature importance."),
#         ("🧠", "5 · Insight Analyst Agent", "Writes the business report using only the calculated numbers."),
#         ("🛡️", "Built-in fallback", "If an agent fails, that stage runs directly, so the analysis always completes."),
#     ))
#     section("Scope", "", "🎯")
#     left, right = st.columns(2, gap="large")
#     with left:
#         callout("Single-table business data with one row per record: sales, customers, HR, finance, operations.",
#                 "success", "Best for")
#     with right:
#         callout("Free-text documents, images, multiple linked tables or time-series forecasting.", "warn", "Not designed for")
#     section("Built with", "", "🧱")
#     st.markdown(" ".join((badge("Streamlit", "primary"), badge("CrewAI", "accent"), badge("NVIDIA Nemotron", "primary"),
#                           badge("pandas", "muted"), badge("scikit-learn", "muted"), badge("Plotly", "muted"),
#                           badge("Pydantic", "muted"))), unsafe_allow_html=True)

def page_about() -> None:
    render_about()
def page_sessions() -> None:
    page_header(
        "Sessions",
        "Your current dataset and analysis session.",
    )

    ing = st.session_state.ingestion
    res = st.session_state.result

    if ing is None:
        empty_state(
            "📁",
            "No active session",
            "Upload a dataset from Analyse to begin.",
        )
        return

    kpis((
        kpi("Dataset", ing.file_name),
        kpi("Rows", f"{ing.rows:,}"),
        kpi("Columns", ing.columns),
        kpi("Target", res.target or "None" if res else "Not selected"),
    ))

    if res:
        callout(
            f"Analysis completed using {res.mode} mode.",
            "success",
            "Current session",
        )

        st.write(f"**Run ID:** `{res.run_id}`")
        st.write(f"**Outlier policy:** {res.cleaning.outlier_policy}")

        if st.button("Return to analysis"):
            st.session_state["Navigation"] = "Analyse"
            st.rerun()
    else:
        st.info("Dataset loaded. Run the analysis to see results.")


def page_settings() -> None:
    page_header(
        "Settings",
        "Configure how DEVA AI processes your datasets.",
    )

    st.toggle(
        "Use AI agents",
        key="use_agents",
        disabled=not settings.has_llm,
        help=(
            "When enabled, CrewAI agents coordinate the processing stages. "
            "When disabled, the Python pipeline runs directly."
        ),
    )

    if not settings.has_llm:
        st.warning(
            "No API key is configured. AI agents are unavailable, "
            "but direct data processing remains available."
        )

    st.divider()

    st.markdown("### Dataset settings")
    st.write(f"**Supported formats:** CSV and XLSX")
    st.write(f"**Maximum upload size:** {settings.max_upload_mb} MB")

    st.caption(
        "Target selection and outlier handling remain available "
        "in the Analyse workspace."
    )
page = sidebar()

if page == "Analyse":
    page_analyze(st.session_state.use_agents)
elif page == "About":
    page_about()
elif page == "Sessions":
    page_sessions()
elif page == "Settings":
    page_settings()