"""PlanIT – Goal-Based AI Personal Study Planner (Streamlit Entrypoint)."""

from __future__ import annotations

import html
from pathlib import Path

import streamlit as st

from agent import GoalBasedStudyAgent
from database import DatabaseManager
from utils.ui import inject_global_styles


LOGO_PATH = Path(__file__).resolve().parent / "assets" / "logo.png"

NAV_ITEMS = [
    ("Dashboard", "🏠"),
    ("My Subjects", "📚"),
    ("AI Study Planner", "✨"),
    ("My Progress", "📈"),
    ("Exam Countdown", "⏳"),
    ("Reschedule Tasks", "🔄"),
    ("Settings", "⚙️"),
]


def _get_backend() -> tuple[DatabaseManager, GoalBasedStudyAgent]:
    """Initialize SQLite DatabaseManager and GoalBasedStudyAgent."""
    db = DatabaseManager()
    agent = GoalBasedStudyAgent(db)
    return db, agent


def main() -> None:
    """Configure Streamlit app shell, sidebar navigation, and active page routing."""
    st.set_page_config(
        page_title="PlanIT – AI Personal Study Planner",
        page_icon=str(LOGO_PATH) if LOGO_PATH.exists() else "📚",
        layout="wide",
        initial_sidebar_state="expanded",
    )

    # Suppress Streamlit's legacy pages/ auto-menu so our custom branded sidebar is used exclusively
    inject_global_styles()

    db, agent = _get_backend()
    profile = db.get_profile()
    summary = agent.get_analytics_summary()

    if "active_page" not in st.session_state:
        st.session_state["active_page"] = "Dashboard"

    # Hide Streamlit default multipage nav if present in sidebar
    st.markdown(
        """
        <style>
            [data-testid="stSidebarNav"] { display: none; }
        </style>
        """,
        unsafe_allow_html=True,
    )

    with st.sidebar:
        brand_c1, brand_c2 = st.columns([0.9, 2.4])
        with brand_c1:
            if LOGO_PATH.exists():
                st.image(str(LOGO_PATH), width=52)
        with brand_c2:
            st.markdown(
                """
                <div style="padding-top:0.15rem;">
                    <div style="font-size:1.3rem;font-weight:800;background:linear-gradient(135deg,#2563EB,#7C3AED);-webkit-background-clip:text;-webkit-text-fill-color:transparent;">
                        PlanIT
                    </div>
                    <div style="font-size:0.72rem;color:#64748B;line-height:1.25;">
                        Plan Smart. Study Better. Achieve More.
                    </div>
                </div>
                """,
                unsafe_allow_html=True,
            )

        st.markdown("---")
        for page_name, icon in NAV_ITEMS:
            is_active = st.session_state["active_page"] == page_name
            badge_suffix = ""
            if page_name == "Reschedule Tasks" and summary["unprocessed_missed_count"] > 0:
                badge_suffix = f" ({summary['unprocessed_missed_count']})"
            if st.button(
                f"{icon}  {page_name}{badge_suffix}",
                key=f"nav_{page_name}",
                type="primary" if is_active else "secondary",
                use_container_width=True,
            ):
                st.session_state["active_page"] = page_name
                st.rerun()

        st.markdown("---")
        st.markdown(
            f"""
            <div style="background:#EEF2FF;border:1px solid #C7D2FE;border-radius:12px;padding:0.85rem;">
                <div style="font-size:0.72rem;font-weight:700;text-transform:uppercase;color:#4F46E5;">Active Student</div>
                <div style="font-size:0.98rem;font-weight:700;color:#0F172A;margin-top:0.15rem;">{html.escape(profile['name'])}</div>
                <div style="font-size:0.78rem;color:#475569;margin-top:0.2rem;">
                    ⏱️ {profile['daily_hours']:.1f}h/day • ✅ {summary['completion_pct']:.0f}% done
                </div>
            </div>
            """,
            unsafe_allow_html=True,
        )

    active = st.session_state["active_page"]
    if active == "My Subjects":
        from pages.subjects import render_subjects
        render_subjects(db, agent)
    elif active == "AI Study Planner":
        from pages.planner import render_planner
        render_planner(db, agent)
    elif active == "My Progress":
        from pages.progress import render_progress
        render_progress(db, agent)
    elif active == "Exam Countdown":
        from pages.countdown import render_countdown
        render_countdown(db, agent)
    elif active == "Reschedule Tasks":
        from pages.reschedule import render_reschedule
        render_reschedule(db, agent)
    elif active == "Settings":
        from pages.settings import render_settings
        render_settings(db, agent)
    else:
        from pages.dashboard import render_dashboard
        render_dashboard(db, agent)


if __name__ == "__main__":
    main()
