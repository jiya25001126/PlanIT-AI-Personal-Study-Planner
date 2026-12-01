"""Settings & Data Management page for PlanIT."""

from __future__ import annotations

from datetime import date

import streamlit as st

from agent import GoalBasedStudyAgent
from database import DatabaseManager
from utils.helpers import TIMING_OPTIONS
from utils.ui import render_page_header


def render_settings(db: DatabaseManager, agent: GoalBasedStudyAgent) -> None:
    """Render student preferences, daily study capacity, preferred timings, and backup tools."""
    render_page_header(
        "Settings",
        "Personalize your student profile, study-hour limits, preferred session timings, and persistent data.",
    )

    profile = db.get_profile()
    today = date.today()

    left_col, right_col = st.columns([1.3, 1.0], gap="large")

    with left_col:
        st.markdown('<div class="surface-card">', unsafe_allow_html=True)
        st.markdown('<div class="section-title">👤 Student Profile & Study Routine</div>', unsafe_allow_html=True)
        with st.form("settings_profile_form"):
            student_name = st.text_input("Student Name", value=profile["name"])
            daily_hours = st.number_input(
                "Available Study Hours per Day",
                min_value=0.5,
                max_value=16.0,
                value=float(profile["daily_hours"]),
                step=0.5,
                help="The AI agent will strictly never exceed this daily hour limit.",
            )
            preferred_timings = st.multiselect(
                "Preferred Study Session Timings",
                options=list(TIMING_OPTIONS),
                default=[t for t in profile["preferred_timings"] if t in TIMING_OPTIONS] or ["Morning", "Evening"],
                help="Select the time windows when you focus best.",
            )
            c1, c2 = st.columns(2)
            with c1:
                block_hours = st.selectbox(
                    "Preferred Session Block Length (hrs)",
                    options=[0.5, 1.0, 1.5, 2.0, 2.5, 3.0],
                    index=[0.5, 1.0, 1.5, 2.0, 2.5, 3.0].index(
                        min([0.5, 1.0, 1.5, 2.0, 2.5, 3.0], key=lambda x: abs(x - float(profile.get("session_block_hours", 1.5))))
                    ),
                )
            with c2:
                rev_pct = st.slider(
                    "Pre-Exam Revision Reserve (%)",
                    min_value=0,
                    max_value=40,
                    value=int(round(float(profile.get("revision_ratio", 0.2)) * 100)),
                    step=5,
                )

            submitted = st.form_submit_button("💾 Save Settings", type="primary", use_container_width=True)
            if submitted:
                try:
                    db.update_profile(
                        name=student_name,
                        daily_hours=float(daily_hours),
                        preferred_timings=preferred_timings,
                        session_block_hours=float(block_hours),
                        revision_ratio=rev_pct / 100.0,
                    )
                    st.success("Preferences saved to persistent storage!")
                    st.rerun()
                except ValueError as err:
                    st.error(str(err))
        st.markdown("</div>", unsafe_allow_html=True)

    with right_col:
        st.markdown('<div class="surface-card">', unsafe_allow_html=True)
        st.markdown('<div class="section-title">🗄️ Data & Backup Management</div>', unsafe_allow_html=True)
        st.caption(f"SQLite Database Path: `{db.db_path}`")

        json_backup = db.export_all_json()
        st.download_button(
            "⬇️ Export Study Data (JSON)",
            data=json_backup.encode("utf-8"),
            file_name=f"planit_backup_{today.isoformat()}.json",
            mime="application/json",
            use_container_width=True,
        )

        st.markdown("---")
        st.markdown("**Demo Workspace**")
        st.caption("Load a realistic 3-subject computer science study plan to explore all PlanIT features.")
        if st.button("📚 Load Sample Curriculum", use_container_width=True):
            db.load_sample_curriculum(reference_date=today)
            agent.generate_study_plan(reference_date=today)
            st.success("Sample curriculum and timetable loaded!")
            st.rerun()

        st.markdown("---")
        st.markdown("**Danger Zone**")
        confirm_reset = st.checkbox("Confirm: permanently delete all subjects, topics, and schedules")
        if st.button("🗑️ Clear All Study Data", disabled=not confirm_reset, use_container_width=True):
            db.clear_all_study_data()
            st.warning("All study data cleared.")
            st.rerun()
        st.markdown("</div>", unsafe_allow_html=True)
