"""My Subjects & Chapters management page for PlanIT."""

from __future__ import annotations

import html
from datetime import date, timedelta

import streamlit as st

from agent import GoalBasedStudyAgent
from database import DatabaseManager
from utils.helpers import (
    DIFFICULTY_LEVELS,
    PRIORITY_LABELS,
    SUBJECT_PALETTE,
    days_until,
    format_date_human,
    parse_iso_date,
)
from utils.ui import badge_html, render_page_header


def render_subjects(db: DatabaseManager, agent: GoalBasedStudyAgent) -> None:
    """Render interactive CRUD management for subjects and chapters/topics."""
    render_page_header(
        "My Subjects & Chapters",
        "Organize your academic subjects, examination dates, topic difficulty, and estimated study hours.",
    )

    today = date.today()
    subjects = db.list_subjects()
    topics = db.list_topics()

    add_subj_col, add_topic_col = st.columns(2, gap="large")

    # ------------------------------------------------------------------
    # Add Subject Form
    # ------------------------------------------------------------------
    with add_subj_col:
        st.markdown('<div class="surface-card">', unsafe_allow_html=True)
        st.markdown('<div class="section-title">➕ Add Academic Subject</div>', unsafe_allow_html=True)
        with st.form("add_subject_form", clear_on_submit=True):
            subj_name = st.text_input("Subject Name", placeholder="e.g., Data Structures & Algorithms")
            c1, c2 = st.columns(2)
            with c1:
                exam_date = st.date_input(
                    "Examination Date",
                    value=today + timedelta(days=14),
                    min_value=today,
                )
            with c2:
                priority_label = st.selectbox(
                    "Subject Priority",
                    options=[4, 3, 2, 1],
                    index=1,
                    format_func=lambda p: f"{p} - {PRIORITY_LABELS[p]}",
                )
            color = st.color_picker(
                "Accent Color",
                value=SUBJECT_PALETTE[len(subjects) % len(SUBJECT_PALETTE)],
            )
            submitted_subj = st.form_submit_button("Add Subject", type="primary", use_container_width=True)
            if submitted_subj:
                try:
                    db.add_subject(
                        name=subj_name,
                        exam_date=exam_date,
                        priority=int(priority_label),
                        color=color,
                        reference_date=today,
                    )
                    st.success(f"Added subject **{subj_name.strip()}**.")
                    st.rerun()
                except ValueError as err:
                    st.error(str(err))
        st.markdown("</div>", unsafe_allow_html=True)

    # ------------------------------------------------------------------
    # Add Chapter / Topic Form
    # ------------------------------------------------------------------
    with add_topic_col:
        st.markdown('<div class="surface-card">', unsafe_allow_html=True)
        st.markdown('<div class="section-title">📖 Add Chapter / Topic</div>', unsafe_allow_html=True)
        if not subjects:
            st.info("Add at least one subject on the left before creating chapters or topics.")
        else:
            with st.form("add_topic_form", clear_on_submit=True):
                subj_options = {s["id"]: f"{s['name']} (Exam: {s['exam_date']})" for s in subjects}
                selected_sid = st.selectbox(
                    "Subject",
                    options=list(subj_options.keys()),
                    format_func=lambda sid: subj_options[sid],
                )
                topic_title = st.text_input("Chapter / Topic Title", placeholder="e.g., Dynamic Programming & Memoization")
                c1, c2 = st.columns(2)
                with c1:
                    difficulty = st.selectbox("Difficulty Level", options=list(DIFFICULTY_LEVELS), index=1)
                with c2:
                    est_hours = st.number_input(
                        "Estimated Study Hours",
                        min_value=0.5,
                        max_value=100.0,
                        value=2.5,
                        step=0.5,
                    )
                notes = st.text_input("Notes (optional)", placeholder="Textbook chapters, key formulas, etc.")
                submitted_topic = st.form_submit_button("Add Chapter", type="primary", use_container_width=True)
                if submitted_topic:
                    try:
                        db.add_topic(
                            subject_id=int(selected_sid),
                            title=topic_title,
                            difficulty=difficulty,
                            estimated_hours=float(est_hours),
                            notes=notes,
                        )
                        st.success(f"Added chapter **{topic_title.strip()}**.")
                        st.rerun()
                    except ValueError as err:
                        st.error(str(err))
        st.markdown("</div>", unsafe_allow_html=True)

    # ------------------------------------------------------------------
    # Existing Subjects & Chapters List with Edit / Delete
    # ------------------------------------------------------------------
    st.markdown("### 📚 Enrolled Subjects & Syllabus")
    if not subjects:
        st.info("No subjects added yet. Use the form above to add your first course.")
        return

    for subj in subjects:
        sid = int(subj["id"])
        s_topics = [t for t in topics if int(t["subject_id"]) == sid]
        d_left = days_until(subj["exam_date"], reference_date=today)
        done_cnt = sum(1 for t in s_topics if t["status"] == "Completed")
        total_hrs = sum(t["estimated_hours"] for t in s_topics)
        rem_hrs = sum(t["remaining_hours"] for t in s_topics)

        header_label = (
            f"{subj['name']}  •  Exam: {format_date_human(subj['exam_date'])} "
            f"({d_left}d left)  •  {done_cnt}/{len(s_topics)} chapters  •  {rem_hrs:.1f}h remaining"
        )
        with st.expander(header_label, expanded=True):
            # Subject edit & delete controls
            with st.popover("✏️ Edit / Delete Subject"):
                with st.form(f"edit_subj_form_{sid}"):
                    new_name = st.text_input("Subject Name", value=subj["name"])
                    new_exam = st.date_input(
                        "Examination Date",
                        value=max(today, parse_iso_date(subj["exam_date"])),
                        min_value=today,
                    )
                    new_prio = st.selectbox(
                        "Priority",
                        options=[4, 3, 2, 1],
                        index=[4, 3, 2, 1].index(int(subj["priority"])),
                        format_func=lambda p: f"{p} - {PRIORITY_LABELS[p]}",
                    )
                    new_color = st.color_picker("Color", value=subj["color"])
                    save_col, del_col = st.columns(2)
                    with save_col:
                        if st.form_submit_button("Save Changes", type="primary", use_container_width=True):
                            try:
                                db.update_subject(
                                    sid,
                                    name=new_name,
                                    exam_date=new_exam,
                                    priority=int(new_prio),
                                    color=new_color,
                                    reference_date=today,
                                )
                                st.success("Subject updated.")
                                st.rerun()
                            except ValueError as err:
                                st.error(str(err))
                    with del_col:
                        if st.form_submit_button("Delete Subject", use_container_width=True):
                            db.delete_subject(sid)
                            st.warning(f"Deleted subject {subj['name']}.")
                            st.rerun()

            if not s_topics:
                st.caption("No chapters added under this subject yet.")
                continue

            st.caption(f"Priority: **{PRIORITY_LABELS.get(subj['priority'], 'High')}** • Total Syllabus: **{total_hrs:.1f}h**")
            for t in s_topics:
                tid = int(t["id"])
                c_info, c_status, c_actions = st.columns([3.0, 1.3, 1.5])
                with c_info:
                    diff_badge = badge_html(t["difficulty"], t["difficulty"])
                    st.markdown(
                        f"""
                        <div style="padding:0.45rem 0.65rem;border-left:3px solid {html.escape(subj['color'])};background:#F8FAFC;border-radius:8px;margin-bottom:0.35rem;">
                            <div style="font-weight:600;color:#0F172A;">{html.escape(t['title'])} &nbsp; {diff_badge}</div>
                            <div style="font-size:0.8rem;color:#475569;">
                                Est: {t['estimated_hours']:.1f}h • Done: {t['completed_hours']:.1f}h • Remaining: {t['remaining_hours']:.1f}h
                                {(' • ' + html.escape(t['notes'])) if t['notes'] else ''}
                            </div>
                        </div>
                        """,
                        unsafe_allow_html=True,
                    )
                with c_status:
                    is_done = t["status"] == "Completed"
                    btn_label = "↩ Reopen" if is_done else "✓ Complete"
                    if st.button(btn_label, key=f"subj_toggle_{tid}", use_container_width=True):
                        db.set_topic_completion(tid, not is_done)
                        st.rerun()
                with c_actions:
                    b_edit, b_del = st.columns(2)
                    with b_edit:
                        with st.popover("✏️"):
                            with st.form(f"edit_topic_form_{tid}"):
                                e_title = st.text_input("Title", value=t["title"])
                                e_diff = st.selectbox(
                                    "Difficulty",
                                    options=list(DIFFICULTY_LEVELS),
                                    index=list(DIFFICULTY_LEVELS).index(t["difficulty"]),
                                )
                                e_hrs = st.number_input(
                                    "Estimated Hours",
                                    min_value=0.5,
                                    max_value=100.0,
                                    value=float(t["estimated_hours"]),
                                    step=0.5,
                                )
                                e_notes = st.text_input("Notes", value=t["notes"])
                                if st.form_submit_button("Save Topic", type="primary", use_container_width=True):
                                    try:
                                        db.update_topic(
                                            tid,
                                            title=e_title,
                                            difficulty=e_diff,
                                            estimated_hours=float(e_hrs),
                                            notes=e_notes,
                                        )
                                        st.success("Topic updated.")
                                        st.rerun()
                                    except ValueError as err:
                                        st.error(str(err))
                    with b_del:
                        if st.button("🗑️", key=f"del_topic_{tid}", help="Delete topic", use_container_width=True):
                            db.delete_topic(tid)
                            st.rerun()
