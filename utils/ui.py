"""Shared Streamlit CSS, KPI cards, and reusable UI components for PlanIT."""

from __future__ import annotations

import html
from typing import Optional

import streamlit as st


CUSTOM_CSS = """
<style>
    /* Global layout & typography */
    .stApp {
        background: linear-gradient(180deg, #F8FAFC 0%, #F1F5F9 100%);
        color: #0F172A;
    }
    .block-container {
        padding-top: 1.75rem;
        padding-bottom: 2.5rem;
        max-width: 1280px;
    }
    /* Sidebar refinement */
    [data-testid="stSidebar"] {
        background: linear-gradient(180deg, #FFFFFF 0%, #F8FAFF 100%);
        border-right: 1px solid #E2E8F0;
    }
    [data-testid="stSidebar"] .stButton > button {
        border-radius: 10px;
        justify-content: flex-start;
        font-weight: 500;
        padding: 0.55rem 0.9rem;
        transition: all 0.15s ease;
    }
    /* Hero Banner */
    .planit-hero {
        background: linear-gradient(135deg, #2563EB 0%, #4F46E5 55%, #7C3AED 100%);
        border-radius: 18px;
        padding: 1.65rem 2rem;
        color: #FFFFFF;
        box-shadow: 0 10px 30px -10px rgba(79, 70, 229, 0.35);
        margin-bottom: 1.35rem;
    }
    .planit-hero h1 {
        margin: 0;
        font-size: 1.75rem;
        font-weight: 700;
        letter-spacing: -0.02em;
        color: #FFFFFF;
    }
    .planit-hero p {
        margin: 0.35rem 0 0 0;
        font-size: 0.98rem;
        color: rgba(255, 255, 255, 0.9);
    }
    /* KPI Cards */
    .kpi-card {
        background: #FFFFFF;
        border: 1px solid #E2E8F0;
        border-radius: 16px;
        padding: 1.15rem 1.25rem;
        box-shadow: 0 2px 10px rgba(15, 23, 42, 0.04);
        transition: transform 0.15s ease, box-shadow 0.15s ease;
        height: 100%;
    }
    .kpi-card:hover {
        transform: translateY(-2px);
        box-shadow: 0 8px 20px rgba(79, 70, 229, 0.08);
    }
    .kpi-label {
        font-size: 0.78rem;
        font-weight: 600;
        text-transform: uppercase;
        letter-spacing: 0.05em;
        color: #64748B;
        margin-bottom: 0.35rem;
    }
    .kpi-value {
        font-size: 1.75rem;
        font-weight: 700;
        color: #0F172A;
        line-height: 1.2;
    }
    .kpi-sub {
        font-size: 0.82rem;
        color: #64748B;
        margin-top: 0.3rem;
    }
    /* Section & Info Cards */
    .surface-card {
        background: #FFFFFF;
        border: 1px solid #E2E8F0;
        border-radius: 16px;
        padding: 1.25rem 1.4rem;
        box-shadow: 0 2px 10px rgba(15, 23, 42, 0.04);
        margin-bottom: 1rem;
    }
    .section-title {
        font-size: 1.12rem;
        font-weight: 700;
        color: #0F172A;
        margin: 0 0 0.75rem 0;
        display: flex;
        align-items: center;
        gap: 0.45rem;
    }
    /* Badges */
    .pill-badge {
        display: inline-block;
        padding: 0.2rem 0.65rem;
        border-radius: 999px;
        font-size: 0.75rem;
        font-weight: 600;
        letter-spacing: 0.01em;
    }
    .pill-hard { background: #FEE2E2; color: #B91C1C; }
    .pill-medium { background: #FEF3C7; color: #B45309; }
    .pill-easy { background: #DCFCE7; color: #15803D; }
    .pill-study { background: #EEF2FF; color: #4338CA; }
    .pill-revision { background: #F3E8FF; color: #7E22CE; }
    .pill-done { background: #DCFCE7; color: #15803D; }
    .pill-missed { background: #FEE2E2; color: #B91C1C; }
    .pill-scheduled { background: #DBEAFE; color: #1D4ED8; }
    /* Next Topic Recommendation Card */
    .recommend-card {
        background: linear-gradient(135deg, #EEF2FF 0%, #F5F3FF 100%);
        border: 1px solid #C7D2FE;
        border-left: 5px solid #4F46E5;
        border-radius: 14px;
        padding: 1.15rem 1.35rem;
        margin-bottom: 1rem;
    }
    /* Page Header */
    .page-header {
        margin-bottom: 1.25rem;
    }
    .page-header h2 {
        margin: 0;
        font-size: 1.6rem;
        font-weight: 700;
        color: #0F172A;
        letter-spacing: -0.02em;
    }
    .page-header p {
        margin: 0.25rem 0 0 0;
        color: #64748B;
        font-size: 0.94rem;
    }
    /* Primary buttons */
    .stButton > button[kind="primary"] {
        background: linear-gradient(135deg, #2563EB 0%, #4F46E5 55%, #7C3AED 100%);
        border: none;
        border-radius: 10px;
        font-weight: 600;
    }
    .stButton > button {
        border-radius: 10px;
    }
</style>
"""


def inject_global_styles() -> None:
    """Inject PlanIT's global CSS stylesheet into the active Streamlit page."""
    st.markdown(CUSTOM_CSS, unsafe_allow_html=True)


def render_page_header(title: str, subtitle: str) -> None:
    """Render a consistent SaaS-style page title and subtitle."""
    st.markdown(
        f"""
        <div class="page-header">
            <h2>{html.escape(title)}</h2>
            <p>{html.escape(subtitle)}</p>
        </div>
        """,
        unsafe_allow_html=True,
    )


def render_kpi_card(
    label: str,
    value: str,
    subtitle: str = "",
    accent_color: str = "#4F46E5",
) -> None:
    """Render a rounded KPI metric card with subtle hover elevation."""
    st.markdown(
        f"""
        <div class="kpi-card" style="border-top: 3px solid {html.escape(accent_color)};">
            <div class="kpi-label">{html.escape(label)}</div>
            <div class="kpi-value">{html.escape(value)}</div>
            <div class="kpi-sub">{html.escape(subtitle)}</div>
        </div>
        """,
        unsafe_allow_html=True,
    )


def badge_html(text: str, variant: str = "study") -> str:
    """Return an HTML pill badge span."""
    safe_var = html.escape(variant.lower())
    return f'<span class="pill-badge pill-{safe_var}">{html.escape(text)}</span>'


def render_next_topic_card(rec: Optional[dict]) -> None:
    """Render the AI agent's Next Recommended Topic card."""
    if not rec:
        st.markdown(
            """
            <div class="recommend-card">
                <div style="font-size:0.78rem;font-weight:700;text-transform:uppercase;color:#4F46E5;letter-spacing:0.05em;">
                    AI Study Coach • Next Recommendation
                </div>
                <div style="font-size:1.08rem;font-weight:600;color:#0F172A;margin-top:0.25rem;">
                    All caught up! Add new subjects or chapters to generate fresh study recommendations.
                </div>
            </div>
            """,
            unsafe_allow_html=True,
        )
        return

    diff_pill = badge_html(rec.get("difficulty", "Medium"), rec.get("difficulty", "medium"))
    type_pill = badge_html(rec.get("session_type", "Study"), rec.get("session_type", "study"))
    st.markdown(
        f"""
        <div class="recommend-card">
            <div style="display:flex;justify-content:space-between;align-items:center;flex-wrap:wrap;gap:0.5rem;">
                <span style="font-size:0.78rem;font-weight:700;text-transform:uppercase;color:#4F46E5;letter-spacing:0.05em;">
                    AI Agent Recommendation • Study Next
                </span>
                <div>{type_pill} {diff_pill}</div>
            </div>
            <div style="font-size:1.18rem;font-weight:700;color:#0F172A;margin-top:0.35rem;">
                {html.escape(rec['subject_name'])}: {html.escape(rec['topic_title'])}
            </div>
            <div style="font-size:0.9rem;color:#334155;margin-top:0.3rem;">
                ⏱️ <strong>{rec['planned_hours']:.1f} hrs</strong> &nbsp;•&nbsp; 📅 {html.escape(rec['session_date'])} ({html.escape(rec['time_slot'])})
            </div>
            <div style="font-size:0.84rem;color:#475569;margin-top:0.3rem;">
                {html.escape(rec['reason'])}
            </div>
        </div>
        """,
        unsafe_allow_html=True,
    )
