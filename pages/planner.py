"""AI Study Planner page for PlanIT."""

from __future__ import annotations

import html
from datetime import date, timedelta

import pandas as pd
import plotly.express as px
import streamlit as st

from agent import GoalBasedStudyAgent
from database import DatabaseManager
from utils.helpers import format_date_human, parse_iso_date, urgency_badge
from utils.ui import badge_html, render_next_topic_card, render_page_header


def render_planner(db: DatabaseManager, agent: GoalBasedStudyAgent) -> None:
    """Render dynamic AI timetable generation, daily/weekly views, and exam alerts."""
    render_page_header(
        "AI Study Planner",
        "Goal-Based Agent scheduling engine that prioritizes deadlines, difficulty, revision, and daily limits.",
    )

    today = date.today()
    perception = agent.perceive(reference_date=today)
    goals = agent.formulate_goals(perception)

    if not perception.subjects:
        st.info("Add subjects and chapters in **My Subjects** first so the AI agent can build your study plan.")
        return

    # Agent Perception & Goal Formulation Summary Bar
    st.markdown('<div class="surface-card">', unsafe_allow_html=True)
    col_g1, col_g2 = st.columns([2.6, 1.2])
    with col_g1:
        st.markdown('<div class="section-title">🧠 Goal-Based Agent Status</div>', unsafe_allow_html=True)
        st.write(f"**Primary Goal:** {goals.primary_goal}")
        st.caption(
            f"Pending Workload: **{goals.target_completion_hours:.1f} hrs** across "
            f"**{goals.pending_topic_count} chapter(s)**  •  Daily Cap: **{goals.daily_hour_limit:.1f} hrs/day**  •  "
            f"Preferred Slots: **{', '.join(perception.profile['preferred_timings'])}**  •  "
            f"Revision Reserve: **{int(goals.revision_reserve_ratio * 100)}%**"
        )
    with col_g2:
        st.markdown("<div style='height:0.5rem;'></div>", unsafe_allow_html=True)
        if st.button("✨ Generate AI Study Plan", type="primary", use_container_width=True):
            result = agent.generate_study_plan(reference_date=today)
            st.session_state["last_schedule_result"] = result
            st.success(
                f"Generated **{len(result.sessions)} study sessions** "
                f"({result.total_study_hours_planned:.1f}h study + {result.total_revision_hours_planned:.1f}h revision)."
            )
            st.rerun()
    st.markdown("</div>", unsafe_allow_html=True)

    # Live decision check for deadline alerts
    decision_preview = agent.decide_schedule(perception, goals)
    for alert in decision_preview.alerts:
        if alert.severity == "Impossible":
            st.error(f"🚨 {alert.message}")
        else:
            st.warning(f"⚠️ {alert.message}")

    if decision_preview.unscheduled_topics:
        with st.expander(f"⚠️ {len(decision_preview.unscheduled_topics)} Topic(s) Could Not Fit Before Exam", expanded=False):
            st.dataframe(pd.DataFrame(decision_preview.unscheduled_topics), use_container_width=True, hide_index=True)

    # Next Topic Recommendation
    next_rec = agent.recommend_next_topic(reference_date=today)
    render_next_topic_card(next_rec)

    # Exam Countdowns Strip
    st.markdown("#### 🗓️ Examination Countdowns")
    exam_cols = st.columns(min(4, max(1, len(perception.subjects))))
    for idx, subj in enumerate(perception.subjects[:4]):
        d_left = (parse_iso_date(subj["exam_date"]) - today).days
        label, color = urgency_badge(d_left)
        with exam_cols[idx % len(exam_cols)]:
            st.markdown(
                f"""
                <div class="kpi-card" style="border-top:3px solid {color};padding:0.85rem 1rem;">
                    <div style="font-weight:700;color:#0F172A;font-size:0.95rem;">{html.escape(subj['name'])}</div>
                    <div style="font-size:1.25rem;font-weight:700;color:{color};margin:0.2rem 0;">{max(0, d_left)} days</div>
                    <div style="font-size:0.78rem;color:#64748B;">{format_date_human(subj['exam_date'])} • {html.escape(label)}</div>
                </div>
                """,
                unsafe_allow_html=True,
            )

    st.markdown("<div style='height:0.85rem;'></div>", unsafe_allow_html=True)

    # Scheduled Sessions Tabs: Daily | Weekly | Full Timetable
    all_sessions = db.list_sessions(start_date=today)
    if not all_sessions:
        st.info("Click **Generate AI Study Plan** above to create your personalized daily & weekly timetable.")
        return

    tab_daily, tab_weekly, tab_all = st.tabs(["📅 Daily Schedule", "📆 Weekly Schedule", "📋 Complete Timetable & Export"])

    with tab_daily:
        available_dates = sorted({s["session_date"] for s in all_sessions})
        selected_date = st.selectbox(
            "Select Study Date",
            options=available_dates,
            format_func=lambda d: f"{format_date_human(d)} ({d})",
        )
        day_sessions = [s for s in all_sessions if s["session_date"] == selected_date]
        day_total = sum(s["planned_hours"] for s in day_sessions)
        st.caption(f"Total hours on {format_date_human(selected_date)}: **{day_total:.1f} / {goals.daily_hour_limit:.1f} hrs**")

        for sess in day_sessions:
            c1, c2 = st.columns([3.3, 1.5])
            status_var = {"Completed": "done", "Missed": "missed", "Scheduled": "scheduled"}.get(sess["status"], "scheduled")
            type_var = "revision" if sess["session_type"] == "Revision" else "study"
            with c1:
                st.markdown(
                    f"""
                    <div style="padding:0.75rem 1rem;border:1px solid #E2E8F0;border-left:5px solid {html.escape(sess['subject_color'])};border-radius:12px;background:#FFFFFF;margin-bottom:0.5rem;">
                        <div style="display:flex;justify-content:space-between;align-items:center;gap:0.5rem;flex-wrap:wrap;">
                            <strong style="font-size:1rem;color:#0F172A;">{html.escape(sess['topic_title'])}</strong>
                            <div>{badge_html(sess['session_type'], type_var)} {badge_html(sess['status'], status_var)}</div>
                        </div>
                        <div style="font-size:0.85rem;color:#475569;margin-top:0.25rem;">
                            {html.escape(sess['subject_name'])} • ⏰ {html.escape(sess['time_slot'])} ({html.escape(sess['timing_label'])}) • ⏱️ <strong>{sess['planned_hours']:.1f} hrs</strong>
                        </div>
                    </div>
                    """,
                    unsafe_allow_html=True,
                )
            with c2:
                if sess["status"] == "Scheduled":
                    b1, b2 = st.columns(2)
                    with b1:
                        if st.button("✓ Done", key=f"plan_done_{sess['id']}", use_container_width=True):
                            db.mark_session_completed(sess["id"])
                            st.rerun()
                    with b2:
                        if st.button("✕ Missed", key=f"plan_miss_{sess['id']}", use_container_width=True):
                            db.mark_session_missed(sess["id"])
                            st.rerun()
                else:
                    st.caption(f"Status: **{sess['status']}**")

    with tab_weekly:
        week_end = (today + timedelta(days=6)).isoformat()
        week_sessions = [s for s in all_sessions if today.isoformat() <= s["session_date"] <= week_end]
        if not week_sessions:
            st.info("No sessions scheduled in the upcoming 7-day window.")
        else:
            df_w = pd.DataFrame(week_sessions)
            fig = px.bar(
                df_w,
                x="session_date",
                y="planned_hours",
                color="subject_name",
                hover_data=["topic_title", "time_slot", "session_type", "status"],
                labels={"session_date": "Date", "planned_hours": "Hours", "subject_name": "Subject"},
                title="7-Day Study Distribution by Subject",
            )
            fig.add_hline(
                y=goals.daily_hour_limit,
                line_dash="dash",
                line_color="#7C3AED",
                annotation_text=f"Daily Limit ({goals.daily_hour_limit:.1f}h)",
            )
            fig.update_layout(
                height=340,
                paper_bgcolor="rgba(0,0,0,0)",
                plot_bgcolor="rgba(0,0,0,0)",
            )
            st.plotly_chart(fig, use_container_width=True)

            display_cols = ["session_date", "time_slot", "subject_name", "topic_title", "session_type", "planned_hours", "status"]
            st.dataframe(
                df_w[display_cols].rename(
                    columns={
                        "session_date": "Date",
                        "time_slot": "Time Slot",
                        "subject_name": "Subject",
                        "topic_title": "Chapter / Task",
                        "session_type": "Type",
                        "planned_hours": "Hours",
                        "status": "Status",
                    }
                ),
                use_container_width=True,
                hide_index=True,
            )

    with tab_all:
        df_all = pd.DataFrame(all_sessions)
        export_cols = ["session_date", "time_slot", "timing_label", "subject_name", "topic_title", "session_type", "planned_hours", "priority_score", "status"]
        clean_df = df_all[export_cols].rename(
            columns={
                "session_date": "Date",
                "time_slot": "Time Slot",
                "timing_label": "Window",
                "subject_name": "Subject",
                "topic_title": "Chapter / Topic",
                "session_type": "Type",
                "planned_hours": "Hours",
                "priority_score": "AI Priority",
                "status": "Status",
            }
        )
        st.dataframe(clean_df, use_container_width=True, hide_index=True)
        csv_bytes = clean_df.to_csv(index=False).encode("utf-8")
        st.download_button(
            "⬇️ Download Timetable as CSV",
            data=csv_bytes,
            file_name=f"planit_timetable_{today.isoformat()}.csv",
            mime="text/csv",
        )
