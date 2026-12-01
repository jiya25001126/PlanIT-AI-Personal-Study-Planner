"""Dashboard page for PlanIT."""

from __future__ import annotations

import html
from datetime import date, timedelta

import pandas as pd
import plotly.express as px
import streamlit as st

from agent import GoalBasedStudyAgent
from database import DatabaseManager
from utils.helpers import format_date_human, urgency_badge
from utils.ui import badge_html, render_kpi_card, render_next_topic_card


def render_dashboard(db: DatabaseManager, agent: GoalBasedStudyAgent) -> None:
    """Render the main PlanIT productivity dashboard."""
    today = date.today()
    # Auto-detect past-due uncompleted sessions passively on perception check
    past_due_count = len(
        [
            s
            for s in db.list_sessions(status="Scheduled")
            if s["session_date"] < today.isoformat()
        ]
    )
    summary = agent.get_analytics_summary(reference_date=today)
    profile = summary["profile"]
    next_rec = agent.recommend_next_topic(reference_date=today)

    # Hero Welcome Banner
    st.markdown(
        f"""
        <div class="planit-hero">
            <div style="display:flex;justify-content:space-between;align-items:center;flex-wrap:wrap;gap:1rem;">
                <div>
                    <h1>Welcome back, {html.escape(profile['name'])} 👋</h1>
                    <p>Plan Smart. Study Better. Achieve More. &nbsp;•&nbsp; {format_date_human(today)} &nbsp;•&nbsp; Daily Goal: {profile['daily_hours']:.1f} hrs/day</p>
                </div>
                <div style="background:rgba(255,255,255,0.16);padding:0.65rem 1.1rem;border-radius:12px;text-align:right;">
                    <div style="font-size:0.75rem;text-transform:uppercase;letter-spacing:0.06em;opacity:0.9;">Overall Syllabus</div>
                    <div style="font-size:1.55rem;font-weight:700;">{summary['completion_pct']:.1f}%</div>
                </div>
            </div>
        </div>
        """,
        unsafe_allow_html=True,
    )

    # Alert banner if missed or past-due sessions exist
    total_missed = summary["unprocessed_missed_count"] + past_due_count
    if total_missed > 0:
        col_alert, col_btn = st.columns([4, 1.3])
        with col_alert:
            st.warning(
                f"You have **{total_missed} missed or past-due study session(s)**. "
                "Let the AI Agent automatically reprioritize and reschedule them without exceeding your daily hour limit."
            )
        with col_btn:
            if st.button("Auto-Reschedule Now", type="primary", use_container_width=True, key="dash_auto_resched"):
                report = agent.detect_and_reschedule_missed_sessions(reference_date=today)
                st.success(report.summary_message)
                st.rerun()

    # Empty-state onboarding when no subjects exist yet
    if summary["total_subjects"] == 0:
        st.markdown('<div class="surface-card">', unsafe_allow_html=True)
        st.subheader("🚀 Get Started with PlanIT")
        st.write(
            "Your study workspace is currently empty. Add your own subjects and exam dates in "
            "**My Subjects**, or load a realistic sample curriculum to explore PlanIT's AI scheduler right away."
        )
        c1, c2, _ = st.columns([1.4, 1.4, 2])
        with c1:
            if st.button("Load Sample Study Plan", type="primary", use_container_width=True):
                db.load_sample_curriculum(reference_date=today)
                agent.generate_study_plan(reference_date=today)
                st.rerun()
        with c2:
            if st.button("Add My Subjects", use_container_width=True):
                st.session_state["active_page"] = "My Subjects"
                st.rerun()
        st.markdown("</div>", unsafe_allow_html=True)
        return

    # KPI Metric Row
    k1, k2, k3, k4, k5 = st.columns(5)
    with k1:
        render_kpi_card("Total Subjects", str(summary["total_subjects"]), "Active courses", "#2563EB")
    with k2:
        render_kpi_card("Total Chapters", str(summary["total_topics"]), f"{summary['total_estimated_hours']:.1f}h total", "#4F46E5")
    with k3:
        render_kpi_card("Completed", str(summary["completed_topics"]), f"{summary['total_completed_hours']:.1f}h studied", "#10B981")
    with k4:
        render_kpi_card("Pending", str(summary["pending_topics"]), f"{summary['total_pending_hours']:.1f}h remaining", "#F59E0B")
    with k5:
        render_kpi_card("Completion", f"{summary['completion_pct']:.0f}%", f"{summary['topic_completion_pct']:.0f}% chapters", "#7C3AED")

    st.markdown("<div style='height:0.75rem;'></div>", unsafe_allow_html=True)

    # AI Next Topic Recommendation
    render_next_topic_card(next_rec)

    # Main 2-column content: Today's Study Schedule & Upcoming Exams / Weekly Chart
    left_col, right_col = st.columns([1.25, 1.0], gap="large")

    with left_col:
        st.markdown('<div class="surface-card">', unsafe_allow_html=True)
        hdr_l, hdr_r = st.columns([2.5, 1.3])
        with hdr_l:
            st.markdown('<div class="section-title">📅 Today\'s Study Schedule</div>', unsafe_allow_html=True)
        with hdr_r:
            if st.button("Refresh Plan", key="dash_regen", use_container_width=True):
                agent.generate_study_plan(reference_date=today)
                st.rerun()

        today_sessions = summary["today_sessions"]
        if not today_sessions:
            st.info(
                "No study sessions scheduled for today yet. Head to **AI Study Planner** or click **Refresh Plan** to generate your timetable."
            )
        else:
            planned_hrs_today = sum(s["planned_hours"] for s in today_sessions)
            st.caption(f"Planned today: **{planned_hrs_today:.1f} / {profile['daily_hours']:.1f} hrs**")
            for sess in today_sessions:
                s_col1, s_col2 = st.columns([3.2, 1.6])
                status_variant = {
                    "Completed": "done",
                    "Missed": "missed",
                    "Scheduled": "scheduled",
                }.get(sess["status"], "scheduled")
                with s_col1:
                    st.markdown(
                        f"""
                        <div style="padding:0.65rem 0.85rem;border:1px solid #E2E8F0;border-left:4px solid {html.escape(sess['subject_color'])};border-radius:10px;margin-bottom:0.45rem;background:#F8FAFC;">
                            <div style="display:flex;justify-content:space-between;align-items:center;gap:0.4rem;flex-wrap:wrap;">
                                <strong style="color:#0F172A;font-size:0.95rem;">{html.escape(sess['topic_title'])}</strong>
                                {badge_html(sess['status'], status_variant)}
                            </div>
                            <div style="font-size:0.82rem;color:#475569;margin-top:0.2rem;">
                                {html.escape(sess['subject_name'])} • ⏰ {html.escape(sess['time_slot'])} • ⏱️ {sess['planned_hours']:.1f}h ({html.escape(sess['session_type'])})
                            </div>
                        </div>
                        """,
                        unsafe_allow_html=True,
                    )
                with s_col2:
                    if sess["status"] == "Scheduled":
                        b1, b2 = st.columns(2)
                        with b1:
                            if st.button("✓ Done", key=f"dash_done_{sess['id']}", use_container_width=True):
                                db.mark_session_completed(sess["id"])
                                st.rerun()
                        with b2:
                            if st.button("✕ Missed", key=f"dash_miss_{sess['id']}", use_container_width=True):
                                db.mark_session_missed(sess["id"])
                                st.rerun()
                    else:
                        st.markdown(
                            f"<div style='padding-top:0.65rem;font-size:0.82rem;color:#64748B;text-align:center;'>Recorded: {html.escape(sess['status'])}</div>",
                            unsafe_allow_html=True,
                        )
        st.markdown("</div>", unsafe_allow_html=True)

    with right_col:
        st.markdown('<div class="surface-card">', unsafe_allow_html=True)
        st.markdown('<div class="section-title">⏳ Upcoming Examinations</div>', unsafe_allow_html=True)
        for subj in summary["subject_stats"][:5]:
            label, badge_color = urgency_badge(subj["days_left"])
            day_str = (
                "Today!"
                if subj["days_left"] == 0
                else (f"{subj['days_left']}d left" if subj["days_left"] > 0 else f"{abs(subj['days_left'])}d ago")
            )
            st.markdown(
                f"""
                <div style="display:flex;justify-content:space-between;align-items:center;padding:0.55rem 0.75rem;border:1px solid #E2E8F0;border-radius:10px;margin-bottom:0.45rem;background:#FFFFFF;">
                    <div>
                        <div style="font-weight:600;color:#0F172A;font-size:0.93rem;">{html.escape(subj['name'])}</div>
                        <div style="font-size:0.79rem;color:#64748B;">Exam: {format_date_human(subj['exam_date'])} • {subj['pending_hours']:.1f}h pending</div>
                    </div>
                    <div style="text-align:right;">
                        <span style="background:{badge_color}1A;color:{badge_color};padding:0.2rem 0.6rem;border-radius:999px;font-size:0.75rem;font-weight:700;">{day_str}</span>
                        <div style="font-size:0.73rem;color:#64748B;margin-top:0.15rem;">{subj['completion_pct']:.0f}% done</div>
                    </div>
                </div>
                """,
                unsafe_allow_html=True,
            )
        st.markdown("</div>", unsafe_allow_html=True)

        # Weekly Study Progress Chart
        st.markdown('<div class="surface-card">', unsafe_allow_html=True)
        st.markdown('<div class="section-title">📊 Weekly Study Schedule (Next 7 Days)</div>', unsafe_allow_html=True)
        week_sessions = summary["week_sessions"]
        if week_sessions:
            df_week = pd.DataFrame(week_sessions)
            grouped = (
                df_week.groupby(["session_date", "status"], as_index=False)["planned_hours"]
                .sum()
            )
            fig = px.bar(
                grouped,
                x="session_date",
                y="planned_hours",
                color="status",
                color_discrete_map={
                    "Completed": "#10B981",
                    "Scheduled": "#4F46E5",
                    "Missed": "#EF4444",
                },
                labels={"session_date": "Date", "planned_hours": "Hours", "status": "Status"},
            )
            fig.add_hline(
                y=profile["daily_hours"],
                line_dash="dot",
                line_color="#7C3AED",
                annotation_text=f"Daily Limit ({profile['daily_hours']:.1f}h)",
            )
            fig.update_layout(
                height=260,
                margin=dict(l=10, r=10, t=20, b=10),
                paper_bgcolor="rgba(0,0,0,0)",
                plot_bgcolor="rgba(0,0,0,0)",
                legend=dict(orientation="h", yanchor="bottom", y=1.02, xanchor="right", x=1),
            )
            st.plotly_chart(fig, use_container_width=True)
        else:
            st.caption("Generate a study plan to visualize your 7-day study allocation.")
        st.markdown("</div>", unsafe_allow_html=True)
