"""Automatic Rescheduling & Feedback page for PlanIT."""

from __future__ import annotations

import html
from datetime import date

import pandas as pd
import streamlit as st

from agent import GoalBasedStudyAgent
from database import DatabaseManager
from utils.helpers import format_date_human
from utils.ui import badge_html, render_page_header


def render_reschedule(db: DatabaseManager, agent: GoalBasedStudyAgent) -> None:
    """Render missed-session detection, manual missed marking, and automatic rescheduling."""
    render_page_header(
        "Reschedule Tasks",
        "AI Agent Feedback Loop: detect missed study sessions, recalculate workload, and adapt your timetable automatically.",
    )

    today = date.today()
    profile = db.get_profile()

    # Check both past-due Scheduled sessions and explicitly flagged Missed sessions
    all_sessions = db.list_sessions()
    past_due_scheduled = [
        s for s in all_sessions if s["status"] == "Scheduled" and s["session_date"] < today.isoformat()
    ]
    unprocessed_missed = [
        s for s in all_sessions if s["status"] == "Missed" and s.get("was_rescheduled", 0) == 0
    ]
    pending_missed_total = len(past_due_scheduled) + len(unprocessed_missed)

    # Control Banner
    st.markdown('<div class="surface-card">', unsafe_allow_html=True)
    c1, c2 = st.columns([2.5, 1.4])
    with c1:
        st.markdown('<div class="section-title">🔄 Automatic Feedback & Rescheduling</div>', unsafe_allow_html=True)
        st.write(
            "When you miss a planned study session, the agent returns those hours to your pending workload, "
            "rechecks all examination deadlines, reprioritizes urgent & difficult topics, and builds a revised "
            f"timetable strictly within your **{profile['daily_hours']:.1f} hrs/day** limit."
        )
        if pending_missed_total > 0:
            st.warning(
                f"Detected **{len(past_due_scheduled)} past-due** and **{len(unprocessed_missed)} marked-missed** "
                "session(s) ready for rescheduling."
            )
        else:
            st.success("All study sessions are currently up to date. You can also mark an upcoming session as missed below.")
    with c2:
        st.markdown("<div style='height:0.9rem;'></div>", unsafe_allow_html=True)
        if st.button(
            "🚀 Auto-Reschedule Missed Tasks",
            type="primary",
            use_container_width=True,
        ):
            report = agent.detect_and_reschedule_missed_sessions(
                reference_date=today,
                force_regenerate=False,
            )
            st.session_state["last_reschedule_report"] = report
            st.rerun()
        if st.button(
            "♻️ Force Full Re-Optimization",
            use_container_width=True,
        ):
            report = agent.detect_and_reschedule_missed_sessions(
                reference_date=today,
                force_regenerate=True,
            )
            st.session_state["last_reschedule_report"] = report
            st.rerun()
    st.markdown("</div>", unsafe_allow_html=True)

    # Display latest reschedule report if available
    last_report = st.session_state.get("last_reschedule_report")
    if last_report is not None:
        st.markdown('<div class="surface-card">', unsafe_allow_html=True)
        st.markdown('<div class="section-title">✨ Latest Rescheduling Summary</div>', unsafe_allow_html=True)
        st.info(last_report.summary_message)
        for alert in last_report.alerts:
            if alert.severity == "Impossible":
                st.error(f"🚨 {alert.message}")
            else:
                st.warning(f"⚠️ {alert.message}")

        if last_report.rescheduled_tasks:
            st.markdown("**Rescheduled Tasks:**")
            st.dataframe(
                pd.DataFrame(last_report.rescheduled_tasks)[
                    ["subject_name", "topic_title", "original_date", "new_date", "new_time_slot", "hours_reallocated", "status"]
                ].rename(
                    columns={
                        "subject_name": "Subject",
                        "topic_title": "Chapter / Task",
                        "original_date": "Missed Date",
                        "new_date": "New Date",
                        "new_time_slot": "New Slot",
                        "hours_reallocated": "Hours",
                        "status": "Status",
                    }
                ),
                use_container_width=True,
                hide_index=True,
            )
        if last_report.unschedulable_tasks:
            st.error("Some missed tasks could not fit before their exam deadline:")
            st.dataframe(pd.DataFrame(last_report.unschedulable_tasks), use_container_width=True, hide_index=True)
        st.markdown("</div>", unsafe_allow_html=True)

    # Interactive Session Manager: mark a Scheduled session as Missed
    st.markdown("### 📋 Active & Upcoming Scheduled Sessions")
    upcoming_sched = [s for s in all_sessions if s["status"] == "Scheduled" and s["session_date"] >= today.isoformat()]
    if not upcoming_sched and not unprocessed_missed and not past_due_scheduled:
        st.caption("No scheduled sessions found. Generate a plan in **AI Study Planner** first.")
    else:
        if unprocessed_missed or past_due_scheduled:
            st.markdown("**Pending Missed Sessions Awaiting Reschedule:**")
            for m in past_due_scheduled + unprocessed_missed:
                st.markdown(
                    f"""
                    <div style="padding:0.55rem 0.85rem;border:1px solid #FECACA;border-left:4px solid #EF4444;border-radius:10px;background:#FEF2F2;margin-bottom:0.4rem;">
                        <strong>{html.escape(m['subject_name'])}: {html.escape(m['topic_title'])}</strong>
                        {badge_html('Missed', 'missed')}
                        <div style="font-size:0.82rem;color:#7F1D1D;">
                            Originally scheduled for {format_date_human(m['session_date'])} ({html.escape(m['time_slot'])}) • {m['planned_hours']:.1f} hrs
                        </div>
                    </div>
                    """,
                    unsafe_allow_html=True,
                )

        if upcoming_sched:
            st.caption("Couldn't complete a planned session? Mark it as **Missed** and click **Auto-Reschedule Missed Tasks**.")
            for sess in upcoming_sched[:15]:
                c_left, c_right = st.columns([3.5, 1.3])
                with c_left:
                    st.markdown(
                        f"""
                        <div style="padding:0.55rem 0.85rem;border:1px solid #E2E8F0;border-left:4px solid {html.escape(sess['subject_color'])};border-radius:10px;background:#FFFFFF;margin-bottom:0.4rem;">
                            <strong>{html.escape(sess['subject_name'])}: {html.escape(sess['topic_title'])}</strong>
                            <div style="font-size:0.82rem;color:#475569;">
                                📅 {format_date_human(sess['session_date'])} • ⏰ {html.escape(sess['time_slot'])} • ⏱️ {sess['planned_hours']:.1f}h ({html.escape(sess['session_type'])})
                            </div>
                        </div>
                        """,
                        unsafe_allow_html=True,
                    )
                with c_right:
                    if st.button("Mark Missed", key=f"resched_miss_{sess['id']}", use_container_width=True):
                        db.mark_session_missed(sess["id"])
                        st.rerun()

    # Persistent Reschedule History Log
    logs = db.list_reschedule_logs(limit=30)
    st.markdown("### 🕒 Rescheduling History")
    if not logs:
        st.caption("No rescheduling actions have been recorded yet.")
    else:
        df_logs = pd.DataFrame(logs)[
            ["timestamp", "subject_name", "topic_title", "original_date", "new_date", "hours_reallocated", "status", "reason"]
        ].rename(
            columns={
                "timestamp": "Timestamp",
                "subject_name": "Subject",
                "topic_title": "Task",
                "original_date": "Original Date",
                "new_date": "Rescheduled To",
                "hours_reallocated": "Hours",
                "status": "Outcome",
                "reason": "Details",
            }
        )
        st.dataframe(df_logs, use_container_width=True, hide_index=True)
