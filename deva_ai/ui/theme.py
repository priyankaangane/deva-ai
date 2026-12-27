"""DEVA AI design system: CSS loader, Plotly template and reusable HTML components.

Every dynamic value is HTML-escaped with esc() before it is placed in markup.
"""
from __future__ import annotations

import html
from pathlib import Path

import plotly.graph_objects as go
import plotly.io as pio
import streamlit as st

_CSS = Path(__file__).with_name("styles.css")

COLORWAY = ("#7C83FF", "#2DD4BF", "#F472B6", "#FBBF24", "#60A5FA", "#A78BFA", "#34D399", "#FB923C")
SEQUENTIAL = ("#1E2A4A", "#4F57C9", "#7C83FF", "#2DD4BF")
DIVERGING = ("#F87171", "#1A2238", "#7C83FF")
TEMPLATE = "plotly_dark+deva"


def esc(value) -> str:
    return html.escape(str(value))


def _html(markup: str) -> None:
    st.markdown(markup, unsafe_allow_html=True)


def _register_plotly_template() -> None:
    if "deva" in pio.templates:
        return
    axis = dict(gridcolor="rgba(148,163,184,0.12)", zerolinecolor="rgba(148,163,184,0.22)",
                linecolor="rgba(148,163,184,0.25)", title_font=dict(size=12, color="#9AA3B8"))
    tpl = go.layout.Template()
    tpl.layout = go.Layout(
        font=dict(family="Inter, Segoe UI, system-ui, sans-serif", color="#E7EAF3", size=13),
        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor="rgba(0,0,0,0)",
        colorway=list(COLORWAY),
        title=dict(font=dict(size=15, color="#E7EAF3"), x=0.01, xanchor="left"),
        xaxis=axis,
        yaxis=axis,
        legend=dict(bgcolor="rgba(0,0,0,0)", font=dict(color="#9AA3B8")),
        margin=dict(l=12, r=12, t=56, b=12),
        hoverlabel=dict(bgcolor="#1E2740", bordercolor="#7C83FF", font=dict(color="#E7EAF3")),
        bargap=0.25,
    )
    pio.templates["deva"] = tpl


def apply_theme() -> None:
    _register_plotly_template()
    if _CSS.exists():
        _html("<style>" + _CSS.read_text(encoding="utf-8") + "</style>")


# ---------- Layout components ----------

def brand() -> None:
    _html(
        '<div class="dv-brand">'
        '<div>'
        '<div class="dv-brand-name">DEVA AI</div>'
        '<div class="dv-brand-tag">Explore · Visualize · Analyze</div>'
        '</div>'
        '</div>'
    )



def side_label(text: str) -> None:
    _html(f'<div class="dv-side-label">{esc(text)}</div>')


def kv_list(pairs) -> None:
    rows = "".join(f'<div class="dv-kv-row"><span>{esc(k)}</span><span title="{esc(v)}">{esc(v)}</span></div>'
                   for k, v in pairs)
    _html(f'<div class="dv-kv">{rows}</div>')


def hero(eyebrow: str, title: str, subtitle: str) -> None:
    _html(f'<div class="dv-hero"><div class="dv-eyebrow">{esc(eyebrow)}</div>'
          f'<div class="dv-hero-title">{esc(title)}</div>'
          f'<div class="dv-hero-sub">{esc(subtitle)}</div></div>')


def page_header(title: str, subtitle: str = "") -> None:
    sub = f'<div class="dv-page-sub">{esc(subtitle)}</div>' if subtitle else ""
    _html(f'<div class="dv-page-header"><div class="dv-page-title">{esc(title)}</div>{sub}</div>')


def section(title: str, subtitle: str = "", icon: str = "") -> None:
    sub = f'<div class="dv-section-sub">{esc(subtitle)}</div>' if subtitle else ""
    _html(f'<div class="dv-section"><div class="dv-section-title">{icon} {esc(title)}</div>{sub}</div>')


def subhead(text: str) -> None:
    _html(f'<div class="dv-subhead">{esc(text)}</div>')


def stepper(current: int) -> None:
    names = ("Upload", "Configure", "Analyse", "Explore")
    parts = []
    for i, name in enumerate(names, start=1):
        state = "done" if i < current else ("active" if i == current else "todo")
        mark = "✓" if state == "done" else str(i)
        parts.append(f'<div class="dv-step dv-step-{state}"><span class="dv-step-num">{mark}</span>'
                     f'<span class="dv-step-name">{name}</span></div>')
    _html('<div class="dv-stepper">' + '<span class="dv-step-line"></span>'.join(parts) + "</div>")


def dataset_banner(file_name: str, rows: int, cols: int, run_id: str, extra_badges=()) -> None:
    badges = "".join(extra_badges)
    _html(f'<div class="dv-banner"><div class="dv-banner-file"><div class="dv-banner-icon">📄</div><div>'
          f'<div class="dv-banner-name" title="{esc(file_name)}">{esc(file_name)}</div>'
          f'<div class="dv-banner-meta">{rows:,} rows · {cols} columns · run {esc(run_id)}</div></div></div>'
          f'<div class="dv-chips">{badges}</div></div>')


# ---------- Data components ----------

def kpi(label: str, value, hint: str = "", tone: str = "default"):
    return (label, value, hint, tone)


def kpis(items) -> None:
    cells = []
    for label, value, hint, tone in items:
        hint_html = f'<div class="dv-kpi-hint">{esc(hint)}</div>' if hint else ""
        cells.append(f'<div class="dv-kpi dv-kpi-{tone}"><div class="dv-kpi-label">{esc(label)}</div>'
                     f'<div class="dv-kpi-value">{esc(value)}</div>{hint_html}</div>')
    _html('<div class="dv-kpi-grid">' + "".join(cells) + "</div>")


def badge(text: str, tone: str = "muted") -> str:
    return f'<span class="dv-badge dv-badge-{tone}">{esc(text)}</span>'


def chips(badges) -> None:
    _html('<div class="dv-chips">' + "".join(badges) + "</div>")


_CALLOUT_ICON = {"info": "💡", "warn": "⚠️", "danger": "⛔", "success": "✅"}


def callout(text: str, tone: str = "info", title: str = "") -> None:
    title_html = f'<div class="dv-callout-title">{esc(title)}</div>' if title else ""
    icon = _CALLOUT_ICON.get(tone, "💡")
    _html(f'<div class="dv-callout dv-callout-{tone}"><div class="dv-callout-icon">{icon}</div>'
          f'<div>{title_html}<div>{esc(text)}</div></div></div>')


def feature_cards(items) -> None:
    cards = "".join(f'<div class="dv-card"><div class="dv-feature-icon">{icon}</div>'
                    f'<div class="dv-feature-title">{esc(title)}</div>'
                    f'<div class="dv-feature-text">{esc(text)}</div></div>' for icon, title, text in items)
    _html(f'<div class="dv-feature-grid">{cards}</div>')


def empty_state(icon: str, title: str, text: str) -> None:
    _html(f'<div class="dv-empty"><div class="dv-empty-icon">{icon}</div>'
          f'<div class="dv-empty-title">{esc(title)}</div><div class="dv-empty-text">{esc(text)}</div></div>')


_ERROR_HINTS = {
    "ingestion": "Check that the file is a valid CSV or XLSX with a header row and at least one data row.",
    "cleaning": "Try a different target column, or check that the file has enough usable rows.",
    "features": "The dataset may have too few usable columns after cleaning.",
    "analysis": "Try a different target column with at least two distinct values.",
    "run": "Upload the file again to start a new session.",
}


def error_card(stage: str, message: str) -> None:
    hint = _ERROR_HINTS.get(stage, "Please try again. If it keeps happening, check the terminal logs.")
    _html(f'<div class="dv-error"><div class="dv-error-title">⛔ {esc(stage.title())} step failed</div>'
          f'<div class="dv-error-msg">{esc(message)}</div><div class="dv-error-hint">{esc(hint)}</div></div>')


def muted_note(text: str) -> None:
    _html(f'<div class="dv-muted-note">{esc(text)}</div>')