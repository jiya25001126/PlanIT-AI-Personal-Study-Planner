"""My Progress tracking page for PlanIT."""

from __future__ import annotations

import html
from datetime import date

import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st

from agent import GoalBasedStudyAgent
from database import DatabaseManager
from utils.ui import badge_html, render_kpi_card, render_page_header


def render_progress(db: DatabaseManager, agent: GoalBasedStudyAgent) -> None:
    """Render syllabus progress metrics, interactive charts, and chapter completion checklist."""
    render_page_header(
        "My Progress",
        "Track syllabus completion, subject-wise study hours, and check off mastered chapters.",
    )

    today = date.today()
    summary = agent.get_analytics_summary(reference_date=today)
    topics = db.list_topics()
    subjects = db.list_subjects()

    if not subjects:
        st.info("No subjects or chapters added yet. Visit **My Subjects** to set up your syllabus.")
        return

    # KPI Row
    k1, k2, k3, k4 = st.columns(4)
    with k1:
        render_kpi_card("Overall Completion", f"{summary['completion_pct']:.1f}%", "By study hours", "#4F46E5")
    with k2:
        render_kpi_card("Completed Hours", f"{summary['total_completed_hours']:.1f}h", f"of {summary['total_estimated_hours']:.1f}h total", "#10B981")
    with k3:
        render_kpi_card("Pending Hours", f"{summary['total_pending_hours']:.1f}h", f"{summary['pending_topics']} chapters left", "#F59E0B")
    with k4:
        render_kpi_card("Chapters Mastered", f"{summary['completed_topics']} / {summary['total_topics']}", f"{summary['topic_completion_pct']:.0f}% chapters done", "#7C3AED")

    st.markdown("<div style='height:0.65rem;'></div>", unsafe_allow_html=True)

    # Overall Syllabus Progress Bar
    st.markdown('<div class="surface-card">', unsafe_allow_html=True)
    st.markdown(f"**Overall Syllabus Progress — {summary['completion_pct']:.1f}%**")
    st.progress(min(1.0, max(0.0, summary["completion_pct"] / 100.0)))
    st.markdown("</div>", unsafe_allow_html=True)

    # Charts Row
    chart_l, chart_r = st.columns([1.35, 1.0], gap="large")
    with chart_l:
        st.markdown('<div class="surface-card">', unsafe_allow_html=True)
        st.markdown('<div class="section-title">📊 Subject-wise Completion (%)</div>', unsafe_allow_html=True)
        df_subj = pd.DataFrame(summary["subject_stats"])
        if not df_subj.empty:
            fig_bar = px.bar(
                df_subj,
                x="completion_pct",
                y="name",
                orientation="h",
                color="name",
                color_discrete_sequence=[s["color"] for s in summary["subject_stats"]],
                text="completion_pct",
                labels={"completion_pct": "Completion (%)", "name": "Subject"},
            )
            fig_bar.update_traces(texttemplate="%{text:.1f}%", textposition="outside")
            fig_bar.update_layout(
                xaxis=dict(range=[0, 112]),
                showlegend=False,
                height=300,
                margin=dict(l=10, r=20, t=10, b=10),
                paper_bgcolor="rgba(0,0,0,0)",
                plot_bgcolor="rgba(0,0,0,0)",
            )
            st.plotly_chart(fig_bar, use_container_width=True)
        st.markdown("</div>", unsafe_allow_html=True)

    with chart_r:
        st.markdown('<div class="surface-card">', unsafe_allow_html=True)
        st.markdown('<div class="section-title">⏱️ Completed vs Pending Hours</div>', unsafe_allow_html=True)
        fig_pie = go.Figure(
            data=[
                go.Pie(
                    labels=["Completed Hours", "Pending Hours"],
                    values=[
                        max(0.0, summary["total_completed_hours"]),
                        max(0.0, summary["total_pending_hours"]),
                    ],
                    hole=0.58,
                    marker=dict(colors=["#10B981", "#4F46E5"]),
                    textinfo="label+percent",
                )
            ]
        )
        fig_pie.update_layout(
            height=300,
            margin=dict(l=10, r=10, t=10, b=10),
            paper_bgcolor="rgba(0,0,0,0)",
            showlegend=True,
            legend=dict(orientation="h", yanchor="bottom", y=-0.08, xanchor="center", x=0.5),
        )
        st.plotly_chart(fig_pie, use_container_width=True)
        st.markdown("</div>", unsafe_allow_html=True)

    # Subject-wise progress cards
    st.markdown("### 📚 Subject Progress Breakdown")
    for subj in summary["subject_stats"]:
        st.markdown(
            f"""
            <div style="background:#FFFFFF;border:1px solid #E2E8F0;border-left:5px solid {html.escape(subj['color'])};border-radius:12px;padding:0.85rem 1.1rem;margin-bottom:0.55rem;">
                <div style="display:flex;justify-content:space-between;align-items:center;flex-wrap:wrap;gap:0.4rem;">
                    <strong style="font-size:1rem;color:#0F172A;">{html.escape(subj['name'])}</strong>
                    <span style="font-weight:700;color:{html.escape(subj['color'])};">{subj['completion_pct']:.1f}% ({subj['completed_hours']:.1f}h / {subj['estimated_hours']:.1f}h)</span>
                </div>
                <div style="font-size:0.82rem;color:#64748B;margin-top:0.2rem;">
                    {subj['completed_topics']} of {subj['total_topics']} chapters completed • {subj['pending_hours']:.1f}h remaining
                </div>
            </div>
            """,
            unsafe_allow_html=True,
        )
        st.progress(min(1.0, max(0.0, subj["completion_pct"] / 100.0)))

    # Interactive Chapter Checklist
    st.markdown("### ✅ Interactive Chapter Checklist")
    f1, f2, f3 = st.columns(3)
    with f1:
        subj_filter = st.selectbox(
            "Filter by Subject",
            options=["All"] + [s["name"] for s in subjects],
        )
    with f2:
        diff_filter = st.selectbox("Filter by Difficulty", options=["All", "Hard", "Medium", "Easy"])
    with f3:
        status_filter = st.selectbox("Filter by Status", options=["All", "Pending", "In Progress", "Completed"])

    filtered = [
        t
        for t in topics
        if (subj_filter == "All" or t["subject_name"] == subj_filter)
        and (diff_filter == "All" or t["difficulty"] == diff_filter)
        and (status_filter == "All" or t["status"] == status_filter)
    ]

    if not filtered:
        st.caption("No chapters match the selected filters.")
        return

    for t in filtered:
        tid = int(t["id"])
        is_done = t["status"] == "Completed"
        c_chk, c_meta = st.columns([0.45, 4.5])
        with c_chk:
            checked = st.checkbox(
                "Done",
                value=is_done,
                key=f"prog_chk_{tid}",
                label_visibility="collapsed",
            )
            if checked != is_done:
                db.set_topic_completion(tid, checked)
                st.rerun()
        with c_meta:
            diff_b = badge_html(t["difficulty"], t["difficulty"])
            stat_var = "done" if is_done else "study"
            stat_b = badge_html(t["status"], stat_var)
            st.markdown(
                f"""
                <div style="padding:0.45rem 0.75rem;border:1px solid #E2E8F0;border-radius:10px;background:{'#F0FDF4' if is_done else '#FFFFFF'};margin-bottom:0.35rem;display:flex;justify-content:space-between;align-items:center;flex-wrap:wrap;gap:0.4rem;">
                    <div>
                        <span style="font-weight:600;color:#0F172A;{'text-decoration:line-through;opacity:0.75;' if is_done else ''}">{html.escape(t['subject_name'])}: {html.escape(t['title'])}</span>
                        <span style="font-size:0.8rem;color:#64748B;"> &nbsp;•&nbsp; {t['completed_hours']:.1f}h / {t['estimated_hours']:.1f}h</span>
                    </div>
                    <div>{diff_b} {stat_b}</div>
                </div>
                """,
                unsafe_allow_html=True,
            )
