"""Comprehensive automated test suite for PlanIT."""

from __future__ import annotations

from collections import defaultdict
from datetime import date, timedelta
from pathlib import Path

import pytest

from agent import GoalBasedStudyAgent
from database import DatabaseManager


@pytest.fixture()
def temp_db(tmp_path: Path) -> DatabaseManager:
    """Create an isolated temporary SQLite database for each test."""
    return DatabaseManager(db_path=tmp_path / "test_planit.db")


def test_subject_and_topic_crud_and_validation(temp_db: DatabaseManager) -> None:
    today = date(2026, 12, 1)

    # Invalid / empty inputs
    with pytest.raises(ValueError, match="cannot be empty"):
        temp_db.add_subject("", today + timedelta(days=5), reference_date=today)
    with pytest.raises(ValueError, match="in the past"):
        temp_db.add_subject("Physics", today - timedelta(days=1), reference_date=today)
    with pytest.raises(ValueError, match="Priority"):
        temp_db.add_subject("Physics", today + timedelta(days=5), priority=9, reference_date=today)

    # Valid subject creation
    sid = temp_db.add_subject("Algorithms", today + timedelta(days=10), priority=4, reference_date=today)
    assert sid > 0
    with pytest.raises(ValueError, match="already exists"):
        temp_db.add_subject("algorithms", today + timedelta(days=12), reference_date=today)

    # Edit subject
    temp_db.update_subject(sid, "Algorithms & DS", today + timedelta(days=11), priority=3, reference_date=today)
    subj = temp_db.get_subject(sid)
    assert subj is not None
    assert subj["name"] == "Algorithms & DS"
    assert subj["exam_date"] == (today + timedelta(days=11)).isoformat()

    # Invalid topic inputs
    with pytest.raises(ValueError, match="cannot be empty"):
        temp_db.add_topic(sid, "   ", "Hard", 2.0)
    with pytest.raises(ValueError, match="Difficulty"):
        temp_db.add_topic(sid, "Graphs", "Impossible", 2.0)
    with pytest.raises(ValueError, match="greater than 0"):
        temp_db.add_topic(sid, "Graphs", "Hard", 0.0)

    # Valid topic creation & editing
    tid = temp_db.add_topic(sid, "Graph Algorithms", "Hard", 4.0, notes="BFS/DFS/Dijkstra")
    temp_db.update_topic(tid, "Graph Theory & Shortest Paths", "Medium", 3.5, notes="Updated")
    topic = temp_db.get_topic(tid)
    assert topic is not None
    assert topic["title"] == "Graph Theory & Shortest Paths"
    assert topic["difficulty"] == "Medium"
    assert topic["estimated_hours"] == 3.5

    # Delete topic and delete subject cascade
    tid2 = temp_db.add_topic(sid, "Dynamic Programming", "Hard", 5.0)
    temp_db.delete_topic(tid)
    assert temp_db.get_topic(tid) is None
    assert temp_db.get_topic(tid2) is not None
    temp_db.delete_subject(sid)
    assert temp_db.get_subject(sid) is None
    assert temp_db.get_topic(tid2) is None


def test_timetable_generation_respects_daily_limits_and_exam_dates(temp_db: DatabaseManager) -> None:
    today = date(2026, 12, 1)
    temp_db.update_profile(
        name="Jiya",
        daily_hours=4.0,
        preferred_timings=["Morning", "Evening"],
        session_block_hours=1.5,
        revision_ratio=0.2,
    )

    s1 = temp_db.add_subject("AI", today + timedelta(days=4), priority=4, reference_date=today)
    s2 = temp_db.add_subject("DBMS", today + timedelta(days=7), priority=3, reference_date=today)

    temp_db.add_topic(s1, "Search & Heuristics", "Hard", 3.0)
    temp_db.add_topic(s1, "Bayesian Networks", "Hard", 3.0)
    temp_db.add_topic(s2, "Normalization", "Medium", 3.0)
    temp_db.add_topic(s2, "Transactions", "Hard", 3.0)

    agent = GoalBasedStudyAgent(temp_db)
    result = agent.generate_study_plan(reference_date=today)

    assert result.feasibility_status == "Feasible"
    assert len(result.sessions) > 0
    assert result.total_study_hours_planned == pytest.approx(12.0, abs=0.05)

    # Verify daily hour limit is NEVER exceeded and no session occurs on/after exam date
    hours_per_day = defaultdict(float)
    exam_map = {s1: (today + timedelta(days=4)).isoformat(), s2: (today + timedelta(days=7)).isoformat()}
    for sess in result.sessions:
        hours_per_day[sess["session_date"]] += sess["planned_hours"]
        assert sess["session_date"] < exam_map[sess["subject_id"]]

    for d_str, hrs in hours_per_day.items():
        assert hrs <= 4.0 + 1e-6, f"Exceeded daily limit on {d_str}: {hrs}"


def test_impossible_deadline_detection(temp_db: DatabaseManager) -> None:
    today = date(2026, 12, 1)
    temp_db.update_profile(name="Alex", daily_hours=3.0, preferred_timings=["Morning"])
    s1 = temp_db.add_subject("Operating Systems", today + timedelta(days=2), priority=4, reference_date=today)
    # 2 days * 3h = 6h max capacity, but 10h required
    temp_db.add_topic(s1, "Memory Management", "Hard", 5.0)
    temp_db.add_topic(s1, "Concurrency & Deadlocks", "Hard", 5.0)

    agent = GoalBasedStudyAgent(temp_db)
    result = agent.generate_study_plan(reference_date=today)

    assert result.feasibility_status == "Impossible"
    assert any(a.severity == "Impossible" and a.deficit_hours == pytest.approx(4.0, abs=0.1) for a in result.alerts)
    assert len(result.unscheduled_topics) >= 1


def test_progress_tracking_and_persistence_across_restart(tmp_path: Path) -> None:
    db_file = tmp_path / "restart_test.db"
    today = date(2026, 12, 1)

    # First session instance
    db1 = DatabaseManager(db_path=db_file)
    db1.update_profile(name="Riya", daily_hours=5.0, preferred_timings=["Afternoon", "Night"])
    sid = db1.add_subject("Networks", today + timedelta(days=6), priority=3, reference_date=today)
    t1 = db1.add_topic(sid, "TCP/IP Stack", "Medium", 3.0)
    t2 = db1.add_topic(sid, "Routing Protocols", "Hard", 3.0)
    db1.set_topic_completion(t1, True)

    agent1 = GoalBasedStudyAgent(db1)
    agent1.generate_study_plan(reference_date=today)

    # Simulate application restart with fresh DatabaseManager and Agent instances
    db2 = DatabaseManager(db_path=db_file)
    agent2 = GoalBasedStudyAgent(db2)
    summary = agent2.get_analytics_summary(reference_date=today)

    assert summary["profile"]["name"] == "Riya"
    assert summary["profile"]["daily_hours"] == 5.0
    assert summary["total_subjects"] == 1
    assert summary["total_topics"] == 2
    assert summary["completed_topics"] == 1
    assert summary["pending_topics"] == 1
    assert summary["total_completed_hours"] == pytest.approx(3.0, abs=0.05)
    assert summary["total_pending_hours"] == pytest.approx(3.0, abs=0.05)
    assert summary["completion_pct"] == pytest.approx(50.0, abs=0.1)
    assert len(db2.list_sessions()) > 0
    assert db2.get_topic(t2)["status"] == "Pending"


def test_automatic_rescheduling_when_sessions_missed(temp_db: DatabaseManager) -> None:
    day1 = date(2026, 12, 1)
    day2 = date(2026, 12, 2)
    temp_db.update_profile(name="Jiya", daily_hours=3.0, preferred_timings=["Morning", "Evening"], session_block_hours=1.5)

    sid = temp_db.add_subject("Machine Learning", day1 + timedelta(days=5), priority=4, reference_date=day1)
    t1 = temp_db.add_topic(sid, "Linear & Logistic Regression", "Medium", 3.0)
    t2 = temp_db.add_topic(sid, "Neural Networks", "Hard", 3.0)

    agent = GoalBasedStudyAgent(temp_db)
    # Generate initial plan starting day1
    initial = agent.generate_study_plan(reference_date=day1)
    assert len(initial.sessions) > 0

    day1_sessions = temp_db.list_sessions(start_date=day1, end_date=day1)
    assert len(day1_sessions) >= 1

    # Suppose the student misses all planned sessions on day1 and opens the app on day2
    report = agent.detect_and_reschedule_missed_sessions(reference_date=day2)
    assert report.missed_detected_count == len(day1_sessions)
    assert len(report.rescheduled_tasks) >= 1
    assert report.feasibility_status in ("Feasible", "Tight")

    # Verify daily hours on day2..exam are still <= 3.0h and full 6.0h pending work is scheduled
    future_sessions = temp_db.list_sessions(start_date=day2, status="Scheduled")
    hours_by_day = defaultdict(float)
    study_hours_total = 0.0
    for s in future_sessions:
        hours_by_day[s["session_date"]] += s["planned_hours"]
        if s["session_type"] == "Study":
            study_hours_total += s["planned_hours"]

    assert study_hours_total == pytest.approx(6.0, abs=0.05)
    for d_str, hrs in hours_by_day.items():
        assert hrs <= 3.0 + 1e-6, f"Rescheduled day {d_str} exceeded daily cap: {hrs}"

    logs = temp_db.list_reschedule_logs()
    assert len(logs) >= 1
    assert any(l["status"] == "Rescheduled" for l in logs)

    # Running again immediately should find 0 unprocessed missed sessions
    report2 = agent.detect_and_reschedule_missed_sessions(reference_date=day2)
    assert report2.missed_detected_count == 0
    assert temp_db.get_topic(t1)["remaining_hours"] == 3.0
    assert temp_db.get_topic(t2)["remaining_hours"] == 3.0


def test_streamlit_app_renders_all_pages_without_errors(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """Smoke test the full Streamlit application across every navigation page via AppTest."""
    from streamlit.testing.v1 import AppTest
    import database

    monkeypatch.setattr(database, "DEFAULT_DB_PATH", tmp_path / "ui_test.db")

    main_path = Path(__file__).resolve().parent.parent / "main.py"
    at = AppTest.from_file(str(main_path), default_timeout=20)
    at.run()
    assert not at.exception

    # Load sample curriculum from Dashboard onboarding button
    load_btns = [b for b in at.button if "Load Sample Study Plan" in (b.label or "")]
    assert len(load_btns) == 1
    load_btns[0].click()
    at.run()
    assert not at.exception

    # Visit all 7 pages via sidebar navigation buttons
    for page_label in [
        "My Subjects",
        "AI Study Planner",
        "My Progress",
        "Exam Countdown",
        "Reschedule Tasks",
        "Settings",
        "Dashboard",
    ]:
        nav_btn = [b for b in at.sidebar.button if page_label in (b.label or "")][0]
        nav_btn.click()
        at.run()
        assert not at.exception, f"Exception on page {page_label}: {at.exception}"

    # Verify interactive Dashboard completion button works without error
    done_btns = [b for b in at.button if "Done" in (b.label or "")]
    if done_btns:
        done_btns[0].click()
        at.run()
        assert not at.exception
