"""Exam Countdown page for PlanIT."""

from __future__ import annotations

import html
from datetime import date

import pandas as pd
import plotly.express as px
import streamlit as st

from agent import GoalBasedStudyAgent
from database import DatabaseManager
from utils.helpers import format_date_human, urgency_badge
from utils.ui import render_page_header


def render_countdown(db: DatabaseManager, agent: GoalBasedStudyAgent) -> None:
    """Render live examination countdown cards, required daily pace, and timeline chart."""
    render_page_header(
        "Exam Countdown",
        "Monitor days remaining until every exam, required daily study pace, and deadline risk.",
    )

    today = date.today()
    summary = agent.get_analytics_summary(reference_date=today)
    profile = summary["profile"]
    subject_stats = summary["subject_stats"]

    if not subject_stats:
        st.info("Add your subjects and exam dates in **My Subjects** to track examination countdowns.")
        return

    # Countdown Cards Grid
    cols = st.columns(2, gap="large")
    for idx, subj in enumerate(subject_stats):
        d_left = subj["days_left"]
        label, color = urgency_badge(d_left)
        required_pace = (
            round(subj["pending_hours"] / d_left, 2)
            if d_left > 0
            else subj["pending_hours"]
        )
        pace_ok = required_pace <= profile["daily_hours"] and d_left > 0

        with cols[idx % 2]:
            days_display = (
                "EXAM TODAY"
                if d_left == 0
                else (f"{d_left} Days Left" if d_left > 0 else f"Passed ({abs(d_left)}d ago)")
            )
            pace_text = (
                "Completed!"
                if subj["pending_hours"] <= 0
                else (
                    f"{required_pace:.2f} hrs/day needed"
                    if d_left > 0
                    else f"{subj['pending_hours']:.1f}h incomplete"
                )
            )
            st.markdown(
                f"""
                <div class="surface-card" style="border-top:4px solid {color};">
                    <div style="display:flex;justify-content:space-between;align-items:flex-start;gap:0.5rem;">
                        <div>
                            <div style="font-size:1.15rem;font-weight:700;color:#0F172A;">{html.escape(subj['name'])}</div>
                            <div style="font-size:0.84rem;color:#64748B;">Exam Date: {format_date_human(subj['exam_date'])}</div>
                        </div>
                        <span style="background:{color}1A;color:{color};padding:0.25rem 0.7rem;border-radius:999px;font-size:0.78rem;font-weight:700;">
                            {html.escape(label)}
                        </span>
                    </div>
                    <div style="font-size:1.95rem;font-weight:800;color:{color};margin:0.65rem 0 0.35rem 0;">
                        {days_display}
                    </div>
                    <div style="display:flex;justify-content:space-between;font-size:0.85rem;color:#334155;border-top:1px solid #F1F5F9;padding-top:0.6rem;margin-top:0.4rem;">
                        <span>Pending: <strong>{subj['pending_hours']:.1f}h</strong> ({subj['pending_topics']} chapters)</span>
                        <span>Pace: <strong style="color:{'#10B981' if pace_ok or subj['pending_hours'] == 0 else '#DC2626'};">{pace_text}</strong></span>
                    </div>
                </div>
                """,
                unsafe_allow_html=True,
            )

    # Timeline & Workload Comparison Chart
    st.markdown('<div class="surface-card">', unsafe_allow_html=True)
    st.markdown('<div class="section-title">📈 Days Remaining vs Pending Workload</div>', unsafe_allow_html=True)
    df_cd = pd.DataFrame(subject_stats)
    df_cd["days_clamped"] = df_cd["days_left"].clip(lower=0)
    fig = px.scatter(
        df_cd,
        x="days_clamped",
        y="pending_hours",
        size=df_cd["estimated_hours"].clip(lower=1.0),
        color="name",
        text="name",
        color_discrete_sequence=[s["color"] for s in subject_stats],
        labels={
            "days_clamped": "Days Until Exam",
            "pending_hours": "Pending Study Hours",
            "name": "Subject",
        },
    )
    fig.update_traces(textposition="top center")
    fig.update_layout(
        height=340,
        showlegend=False,
        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor="rgba(0,0,0,0)",
    )
    st.plotly_chart(fig, use_container_width=True)
    st.markdown("</div>", unsafe_allow_html=True)
