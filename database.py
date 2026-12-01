"""SQLite persistent storage layer for PlanIT."""

from __future__ import annotations

import json
import sqlite3
from contextlib import contextmanager
from datetime import date, datetime, timedelta
from pathlib import Path
from typing import Any, Dict, Iterator, List, Optional

from utils.helpers import (
    SUBJECT_PALETTE,
    parse_iso_date,
    round_hours,
    validate_daily_hours,
    validate_preferred_timings,
    validate_student_name,
    validate_subject_input,
    validate_topic_input,
)


DEFAULT_DB_PATH = Path(__file__).resolve().parent / "data" / "planit.db"


class DatabaseManager:
    """Handles all SQLite persistence for PlanIT."""

    def __init__(self, db_path: str | Path | None = None) -> None:
        self.db_path = Path(db_path) if db_path is not None else DEFAULT_DB_PATH
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self._init_schema()

    @contextmanager
    def _connect(self) -> Iterator[sqlite3.Connection]:
        conn = sqlite3.connect(str(self.db_path), check_same_thread=False)
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA foreign_keys = ON;")
        try:
            yield conn
            conn.commit()
        except Exception:
            conn.rollback()
            raise
        finally:
            conn.close()

    def _init_schema(self) -> None:
        """Create tables if they do not yet exist and ensure default student profile."""
        with self._connect() as conn:
            conn.executescript(
                """
                CREATE TABLE IF NOT EXISTS student_profile (
                    id INTEGER PRIMARY KEY CHECK (id = 1),
                    name TEXT NOT NULL DEFAULT 'Student',
                    daily_hours REAL NOT NULL DEFAULT 4.0,
                    preferred_timings TEXT NOT NULL DEFAULT '["Morning", "Evening"]',
                    session_block_hours REAL NOT NULL DEFAULT 1.5,
                    revision_ratio REAL NOT NULL DEFAULT 0.2,
                    updated_at TEXT NOT NULL
                );

                CREATE TABLE IF NOT EXISTS subjects (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    name TEXT NOT NULL UNIQUE COLLATE NOCASE,
                    exam_date TEXT NOT NULL,
                    priority INTEGER NOT NULL DEFAULT 3,
                    color TEXT NOT NULL DEFAULT '#4F46E5',
                    created_at TEXT NOT NULL
                );

                CREATE TABLE IF NOT EXISTS topics (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    subject_id INTEGER NOT NULL,
                    title TEXT NOT NULL,
                    difficulty TEXT NOT NULL CHECK (difficulty IN ('Easy', 'Medium', 'Hard')),
                    estimated_hours REAL NOT NULL,
                    completed_hours REAL NOT NULL DEFAULT 0.0,
                    status TEXT NOT NULL DEFAULT 'Pending'
                        CHECK (status IN ('Pending', 'In Progress', 'Completed')),
                    notes TEXT NOT NULL DEFAULT '',
                    completed_at TEXT,
                    created_at TEXT NOT NULL,
                    FOREIGN KEY (subject_id) REFERENCES subjects(id) ON DELETE CASCADE,
                    UNIQUE (subject_id, title)
                );

                CREATE TABLE IF NOT EXISTS study_sessions (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    session_date TEXT NOT NULL,
                    time_slot TEXT NOT NULL,
                    timing_label TEXT NOT NULL,
                    subject_id INTEGER NOT NULL,
                    topic_id INTEGER,
                    session_type TEXT NOT NULL DEFAULT 'Study'
                        CHECK (session_type IN ('Study', 'Revision')),
                    planned_hours REAL NOT NULL,
                    priority_score REAL NOT NULL DEFAULT 0.0,
                    status TEXT NOT NULL DEFAULT 'Scheduled'
                        CHECK (status IN ('Scheduled', 'Completed', 'Missed')),
                    was_rescheduled INTEGER NOT NULL DEFAULT 0,
                    notes TEXT NOT NULL DEFAULT '',
                    created_at TEXT NOT NULL,
                    FOREIGN KEY (subject_id) REFERENCES subjects(id) ON DELETE CASCADE,
                    FOREIGN KEY (topic_id) REFERENCES topics(id) ON DELETE CASCADE
                );

                CREATE TABLE IF NOT EXISTS reschedule_logs (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    timestamp TEXT NOT NULL,
                    missed_session_id INTEGER,
                    subject_name TEXT NOT NULL,
                    topic_title TEXT NOT NULL,
                    original_date TEXT NOT NULL,
                    new_date TEXT,
                    hours_reallocated REAL NOT NULL,
                    reason TEXT NOT NULL,
                    status TEXT NOT NULL
                );
                """
            )
            now = datetime.now().isoformat(timespec="seconds")
            conn.execute(
                """
                INSERT OR IGNORE INTO student_profile
                    (id, name, daily_hours, preferred_timings, session_block_hours, revision_ratio, updated_at)
                VALUES
                    (1, 'Alex', 4.0, '["Morning", "Evening"]', 1.5, 0.2, ?)
                """,
                (now,),
            )

    # ------------------------------------------------------------------
    # Student Profile
    # ------------------------------------------------------------------
    def get_profile(self) -> Dict[str, Any]:
        with self._connect() as conn:
            row = conn.execute("SELECT * FROM student_profile WHERE id = 1").fetchone()
        data = dict(row)
        try:
            data["preferred_timings"] = json.loads(data["preferred_timings"])
        except (TypeError, json.JSONDecodeError):
            data["preferred_timings"] = ["Morning", "Evening"]
        return data

    def update_profile(
        self,
        name: str,
        daily_hours: float,
        preferred_timings: List[str],
        session_block_hours: float = 1.5,
        revision_ratio: float = 0.2,
    ) -> Dict[str, Any]:
        ok_name, cleaned_or_err = validate_student_name(name)
        if not ok_name:
            raise ValueError(cleaned_or_err)
        ok_hrs, err_hrs = validate_daily_hours(daily_hours)
        if not ok_hrs:
            raise ValueError(err_hrs)
        block = float(session_block_hours)
        if block < 0.5 or block > 4.0:
            raise ValueError("Session block length must be between 0.5 and 4.0 hours.")
        rev = float(revision_ratio)
        if rev < 0.0 or rev > 0.5:
            raise ValueError("Revision reserve ratio must be between 0% and 50%.")

        timings = validate_preferred_timings(preferred_timings)
        now = datetime.now().isoformat(timespec="seconds")
        with self._connect() as conn:
            conn.execute(
                """
                UPDATE student_profile
                SET name = ?, daily_hours = ?, preferred_timings = ?,
                    session_block_hours = ?, revision_ratio = ?, updated_at = ?
                WHERE id = 1
                """,
                (
                    cleaned_or_err,
                    round_hours(daily_hours),
                    json.dumps(timings),
                    round_hours(block),
                    round(rev, 2),
                    now,
                ),
            )
        return self.get_profile()

    # ------------------------------------------------------------------
    # Subjects CRUD
    # ------------------------------------------------------------------
    def list_subjects(self) -> List[Dict[str, Any]]:
        with self._connect() as conn:
            rows = conn.execute(
                "SELECT * FROM subjects ORDER BY exam_date ASC, priority DESC, name ASC"
            ).fetchall()
        return [dict(r) for r in rows]

    def get_subject(self, subject_id: int) -> Optional[Dict[str, Any]]:
        with self._connect() as conn:
            row = conn.execute("SELECT * FROM subjects WHERE id = ?", (subject_id,)).fetchone()
        return dict(row) if row else None

    def add_subject(
        self,
        name: str,
        exam_date: str | date,
        priority: int = 3,
        color: Optional[str] = None,
        reference_date: Optional[date] = None,
    ) -> int:
        ok, err = validate_subject_input(name, exam_date, priority, reference_date=reference_date)
        if not ok:
            raise ValueError(err)

        iso_exam = parse_iso_date(exam_date).isoformat()
        existing_count = len(self.list_subjects())
        chosen_color = color or SUBJECT_PALETTE[existing_count % len(SUBJECT_PALETTE)]
        now = datetime.now().isoformat(timespec="seconds")

        with self._connect() as conn:
            try:
                cur = conn.execute(
                    """
                    INSERT INTO subjects (name, exam_date, priority, color, created_at)
                    VALUES (?, ?, ?, ?, ?)
                    """,
                    (name.strip(), iso_exam, int(priority), chosen_color, now),
                )
                return int(cur.lastrowid)
            except sqlite3.IntegrityError as exc:
                raise ValueError(f"Subject '{name.strip()}' already exists.") from exc

    def update_subject(
        self,
        subject_id: int,
        name: str,
        exam_date: str | date,
        priority: int = 3,
        color: Optional[str] = None,
        reference_date: Optional[date] = None,
    ) -> None:
        ok, err = validate_subject_input(name, exam_date, priority, reference_date=reference_date)
        if not ok:
            raise ValueError(err)
        existing = self.get_subject(subject_id)
        if not existing:
            raise ValueError("Subject not found.")

        iso_exam = parse_iso_date(exam_date).isoformat()
        chosen_color = color or existing["color"]
        with self._connect() as conn:
            try:
                conn.execute(
                    """
                    UPDATE subjects
                    SET name = ?, exam_date = ?, priority = ?, color = ?
                    WHERE id = ?
                    """,
                    (name.strip(), iso_exam, int(priority), chosen_color, subject_id),
                )
            except sqlite3.IntegrityError as exc:
                raise ValueError(f"Another subject named '{name.strip()}' already exists.") from exc

    def delete_subject(self, subject_id: int) -> None:
        with self._connect() as conn:
            conn.execute("DELETE FROM subjects WHERE id = ?", (subject_id,))

    # ------------------------------------------------------------------
    # Topics / Chapters CRUD
    # ------------------------------------------------------------------
    def list_topics(self, subject_id: Optional[int] = None) -> List[Dict[str, Any]]:
        query = """
            SELECT t.*, s.name AS subject_name, s.exam_date AS exam_date,
                   s.priority AS subject_priority, s.color AS subject_color
            FROM topics t
            JOIN subjects s ON t.subject_id = s.id
        """
        params: tuple[Any, ...] = ()
        if subject_id is not None:
            query += " WHERE t.subject_id = ?"
            params = (subject_id,)
        query += " ORDER BY s.exam_date ASC, t.id ASC"
        with self._connect() as conn:
            rows = conn.execute(query, params).fetchall()
        results = []
        for r in rows:
            d = dict(r)
            if d["status"] == "Completed":
                d["remaining_hours"] = 0.0
            else:
                d["remaining_hours"] = max(0.0, round_hours(d["estimated_hours"] - d["completed_hours"]))
            results.append(d)
        return results

    def get_topic(self, topic_id: int) -> Optional[Dict[str, Any]]:
        with self._connect() as conn:
            row = conn.execute(
                """
                SELECT t.*, s.name AS subject_name, s.exam_date AS exam_date,
                       s.priority AS subject_priority, s.color AS subject_color
                FROM topics t
                JOIN subjects s ON t.subject_id = s.id
                WHERE t.id = ?
                """,
                (topic_id,),
            ).fetchone()
        if not row:
            return None
        d = dict(row)
        d["remaining_hours"] = (
            0.0 if d["status"] == "Completed" else max(0.0, round_hours(d["estimated_hours"] - d["completed_hours"]))
        )
        return d

    def add_topic(
        self,
        subject_id: int,
        title: str,
        difficulty: str,
        estimated_hours: float,
        notes: str = "",
    ) -> int:
        if not self.get_subject(subject_id):
            raise ValueError("Selected subject does not exist.")
        ok, err = validate_topic_input(title, difficulty, estimated_hours)
        if not ok:
            raise ValueError(err)

        now = datetime.now().isoformat(timespec="seconds")
        with self._connect() as conn:
            try:
                cur = conn.execute(
                    """
                    INSERT INTO topics
                        (subject_id, title, difficulty, estimated_hours, completed_hours, status, notes, created_at)
                    VALUES (?, ?, ?, ?, 0.0, 'Pending', ?, ?)
                    """,
                    (subject_id, title.strip(), difficulty, round_hours(estimated_hours), notes.strip(), now),
                )
                return int(cur.lastrowid)
            except sqlite3.IntegrityError as exc:
                raise ValueError(f"Topic '{title.strip()}' already exists in this subject.") from exc

    def update_topic(
        self,
        topic_id: int,
        title: str,
        difficulty: str,
        estimated_hours: float,
        notes: str = "",
        subject_id: Optional[int] = None,
    ) -> None:
        existing = self.get_topic(topic_id)
        if not existing:
            raise ValueError("Topic not found.")
        ok, err = validate_topic_input(title, difficulty, estimated_hours)
        if not ok:
            raise ValueError(err)

        target_subject = subject_id if subject_id is not None else existing["subject_id"]
        if not self.get_subject(target_subject):
            raise ValueError("Target subject does not exist.")

        est = round_hours(estimated_hours)
        comp = min(existing["completed_hours"], est)
        status = existing["status"]
        if status == "Completed":
            comp = est
        elif comp <= 0:
            status = "Pending"
        elif comp < est:
            status = "In Progress"

        with self._connect() as conn:
            try:
                conn.execute(
                    """
                    UPDATE topics
                    SET subject_id = ?, title = ?, difficulty = ?, estimated_hours = ?,
                        completed_hours = ?, status = ?, notes = ?
                    WHERE id = ?
                    """,
                    (target_subject, title.strip(), difficulty, est, round_hours(comp), status, notes.strip(), topic_id),
                )
            except sqlite3.IntegrityError as exc:
                raise ValueError(f"Topic '{title.strip()}' already exists in this subject.") from exc

    def delete_topic(self, topic_id: int) -> None:
        with self._connect() as conn:
            conn.execute("DELETE FROM topics WHERE id = ?", (topic_id,))

    def set_topic_completion(self, topic_id: int, completed: bool) -> None:
        """Mark a topic fully Completed or reset to Pending."""
        topic = self.get_topic(topic_id)
        if not topic:
            raise ValueError("Topic not found.")
        now = datetime.now().isoformat(timespec="seconds")
        with self._connect() as conn:
            if completed:
                conn.execute(
                    """
                    UPDATE topics
                    SET status = 'Completed', completed_hours = estimated_hours, completed_at = ?
                    WHERE id = ?
                    """,
                    (now, topic_id),
                )
                # Remove future uncompleted study blocks for a topic now completed
                conn.execute(
                    """
                    DELETE FROM study_sessions
                    WHERE topic_id = ? AND status = 'Scheduled' AND session_type = 'Study'
                    """,
                    (topic_id,),
                )
            else:
                conn.execute(
                    """
                    UPDATE topics
                    SET status = 'Pending', completed_hours = 0.0, completed_at = NULL
                    WHERE id = ?
                    """,
                    (topic_id,),
                )

    def add_topic_progress_hours(self, topic_id: int, hours_done: float) -> None:
        """Increment completed hours for a topic and update status cleanly."""
        topic = self.get_topic(topic_id)
        if not topic:
            return
        new_comp = min(topic["estimated_hours"], round_hours(topic["completed_hours"] + max(0.0, hours_done)))
        now = datetime.now().isoformat(timespec="seconds")
        if new_comp >= topic["estimated_hours"] - 0.01:
            status = "Completed"
            new_comp = topic["estimated_hours"]
            comp_at = now
        elif new_comp > 0:
            status = "In Progress"
            comp_at = None
        else:
            status = "Pending"
            comp_at = None

        with self._connect() as conn:
            conn.execute(
                """
                UPDATE topics
                SET completed_hours = ?, status = ?, completed_at = ?
                WHERE id = ?
                """,
                (round_hours(new_comp), status, comp_at, topic_id),
            )

    # ------------------------------------------------------------------
    # Study Sessions & Schedule Persistence
    # ------------------------------------------------------------------
    def list_sessions(
        self,
        start_date: Optional[str | date] = None,
        end_date: Optional[str | date] = None,
        status: Optional[str] = None,
    ) -> List[Dict[str, Any]]:
        query = """
            SELECT ss.*, s.name AS subject_name, s.color AS subject_color,
                   s.exam_date AS exam_date,
                   COALESCE(t.title, s.name || ' Comprehensive Revision') AS topic_title,
                   COALESCE(t.difficulty, 'Medium') AS difficulty
            FROM study_sessions ss
            JOIN subjects s ON ss.subject_id = s.id
            LEFT JOIN topics t ON ss.topic_id = t.id
            WHERE 1=1
        """
        params: List[Any] = []
        if start_date is not None:
            query += " AND ss.session_date >= ?"
            params.append(parse_iso_date(start_date).isoformat())
        if end_date is not None:
            query += " AND ss.session_date <= ?"
            params.append(parse_iso_date(end_date).isoformat())
        if status is not None:
            query += " AND ss.status = ?"
            params.append(status)
        query += " ORDER BY ss.session_date ASC, ss.time_slot ASC, ss.id ASC"
        with self._connect() as conn:
            rows = conn.execute(query, tuple(params)).fetchall()
        return [dict(r) for r in rows]

    def get_session(self, session_id: int) -> Optional[Dict[str, Any]]:
        with self._connect() as conn:
            row = conn.execute(
                """
                SELECT ss.*, s.name AS subject_name, s.color AS subject_color,
                       s.exam_date AS exam_date,
                       COALESCE(t.title, s.name || ' Comprehensive Revision') AS topic_title
                FROM study_sessions ss
                JOIN subjects s ON ss.subject_id = s.id
                LEFT JOIN topics t ON ss.topic_id = t.id
                WHERE ss.id = ?
                """,
                (session_id,),
            ).fetchone()
        return dict(row) if row else None

    def replace_future_scheduled_sessions(
        self,
        from_date: str | date,
        new_sessions: List[Dict[str, Any]],
    ) -> int:
        """Delete uncompleted Scheduled sessions from ``from_date`` onward and insert newly planned ones."""
        iso_from = parse_iso_date(from_date).isoformat()
        now = datetime.now().isoformat(timespec="seconds")
        with self._connect() as conn:
            conn.execute(
                "DELETE FROM study_sessions WHERE session_date >= ? AND status = 'Scheduled'",
                (iso_from,),
            )
            for sess in new_sessions:
                conn.execute(
                    """
                    INSERT INTO study_sessions
                        (session_date, time_slot, timing_label, subject_id, topic_id,
                         session_type, planned_hours, priority_score, status, was_rescheduled, notes, created_at)
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?, 'Scheduled', 0, ?, ?)
                    """,
                    (
                        parse_iso_date(sess["session_date"]).isoformat(),
                        sess["time_slot"],
                        sess["timing_label"],
                        int(sess["subject_id"]),
                        int(sess["topic_id"]) if sess.get("topic_id") is not None else None,
                        sess.get("session_type", "Study"),
                        round_hours(sess["planned_hours"]),
                        round(float(sess.get("priority_score", 0.0)), 3),
                        sess.get("notes", ""),
                        now,
                    ),
                )
        return len(new_sessions)

    def mark_session_completed(self, session_id: int) -> None:
        session = self.get_session(session_id)
        if not session:
            raise ValueError("Study session not found.")
        if session["status"] == "Completed":
            return
        with self._connect() as conn:
            conn.execute(
                "UPDATE study_sessions SET status = 'Completed' WHERE id = ?",
                (session_id,),
            )
        if session["session_type"] == "Study" and session["topic_id"] is not None:
            self.add_topic_progress_hours(session["topic_id"], session["planned_hours"])

    def mark_session_missed(self, session_id: int) -> None:
        session = self.get_session(session_id)
        if not session:
            raise ValueError("Study session not found.")
        if session["status"] == "Completed":
            raise ValueError("Completed sessions cannot be marked as missed.")
        with self._connect() as conn:
            conn.execute(
                "UPDATE study_sessions SET status = 'Missed', was_rescheduled = 0 WHERE id = ?",
                (session_id,),
            )

    def auto_flag_past_scheduled_as_missed(self, reference_date: Optional[date] = None) -> List[Dict[str, Any]]:
        """Identify Scheduled sessions strictly before ``reference_date`` and mark them Missed."""
        ref_iso = (reference_date or date.today()).isoformat()
        with self._connect() as conn:
            rows = conn.execute(
                """
                SELECT ss.*, s.name AS subject_name,
                       COALESCE(t.title, s.name || ' Comprehensive Revision') AS topic_title
                FROM study_sessions ss
                JOIN subjects s ON ss.subject_id = s.id
                LEFT JOIN topics t ON ss.topic_id = t.id
                WHERE ss.session_date < ? AND ss.status = 'Scheduled'
                ORDER BY ss.session_date ASC
                """,
                (ref_iso,),
            ).fetchall()
            if rows:
                conn.execute(
                    """
                    UPDATE study_sessions
                    SET status = 'Missed', was_rescheduled = 0
                    WHERE session_date < ? AND status = 'Scheduled'
                    """,
                    (ref_iso,),
                )
        return [dict(r) for r in rows]

    def get_unprocessed_missed_sessions(self) -> List[Dict[str, Any]]:
        """Return Missed sessions that have not yet been processed by the rescheduler."""
        with self._connect() as conn:
            rows = conn.execute(
                """
                SELECT ss.*, s.name AS subject_name, s.exam_date AS exam_date,
                       COALESCE(t.title, s.name || ' Comprehensive Revision') AS topic_title
                FROM study_sessions ss
                JOIN subjects s ON ss.subject_id = s.id
                LEFT JOIN topics t ON ss.topic_id = t.id
                WHERE ss.status = 'Missed' AND ss.was_rescheduled = 0
                ORDER BY ss.session_date ASC, ss.id ASC
                """
            ).fetchall()
        return [dict(r) for r in rows]

    def mark_missed_sessions_processed(self, session_ids: List[int]) -> None:
        if not session_ids:
            return
        placeholders = ",".join("?" for _ in session_ids)
        with self._connect() as conn:
            conn.execute(
                f"UPDATE study_sessions SET was_rescheduled = 1 WHERE id IN ({placeholders})",
                tuple(session_ids),
            )

    def add_reschedule_log(
        self,
        missed_session_id: Optional[int],
        subject_name: str,
        topic_title: str,
        original_date: str,
        new_date: Optional[str],
        hours_reallocated: float,
        reason: str,
        status: str,
    ) -> None:
        now = datetime.now().isoformat(timespec="seconds")
        with self._connect() as conn:
            conn.execute(
                """
                INSERT INTO reschedule_logs
                    (timestamp, missed_session_id, subject_name, topic_title,
                     original_date, new_date, hours_reallocated, reason, status)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    now,
                    missed_session_id,
                    subject_name,
                    topic_title,
                    original_date,
                    new_date,
                    round_hours(hours_reallocated),
                    reason,
                    status,
                ),
            )

    def list_reschedule_logs(self, limit: int = 50) -> List[Dict[str, Any]]:
        with self._connect() as conn:
            rows = conn.execute(
                "SELECT * FROM reschedule_logs ORDER BY id DESC LIMIT ?",
                (int(limit),),
            ).fetchall()
        return [dict(r) for r in rows]

    # ------------------------------------------------------------------
    # Data Management: Export / Reset / Sample Curriculum
    # ------------------------------------------------------------------
    def export_all_json(self) -> str:
        payload = {
            "exported_at": datetime.now().isoformat(timespec="seconds"),
            "profile": self.get_profile(),
            "subjects": self.list_subjects(),
            "topics": self.list_topics(),
            "sessions": self.list_sessions(),
            "reschedule_logs": self.list_reschedule_logs(limit=200),
        }
        return json.dumps(payload, indent=2)

    def clear_all_study_data(self) -> None:
        """Delete all subjects, topics, sessions, and logs while keeping student profile."""
        with self._connect() as conn:
            conn.execute("DELETE FROM reschedule_logs")
            conn.execute("DELETE FROM study_sessions")
            conn.execute("DELETE FROM topics")
            conn.execute("DELETE FROM subjects")

    def load_sample_curriculum(self, reference_date: Optional[date] = None) -> None:
        """Populate a realistic sample student workload for instant exploration."""
        ref = reference_date or date.today()
        self.clear_all_study_data()
        self.update_profile(
            name="Jiya",
            daily_hours=4.5,
            preferred_timings=["Morning", "Evening"],
            session_block_hours=1.5,
            revision_ratio=0.2,
        )

        sample_subjects = [
            {
                "name": "Artificial Intelligence",
                "exam_date": ref + timedelta(days=9),
                "priority": 4,
                "color": "#4F46E5",
                "topics": [
                    ("Search Algorithms & Heuristics", "Hard", 3.0, True),
                    ("Goal-Based & Utility Agents", "Medium", 2.0, True),
                    ("Constraint Satisfaction Problems", "Hard", 3.5, False),
                    ("Knowledge Representation & Logic", "Hard", 4.0, False),
                    ("Bayesian Networks & Uncertainty", "Hard", 3.0, False),
                ],
            },
            {
                "name": "Database Management Systems",
                "exam_date": ref + timedelta(days=13),
                "priority": 3,
                "color": "#2563EB",
                "topics": [
                    ("ER Modeling & Relational Algebra", "Easy", 2.0, True),
                    ("SQL Queries & Joins", "Medium", 2.5, False),
                    ("Normalization (1NF to BCNF)", "Hard", 3.5, False),
                    ("Transactions & Concurrency Control", "Hard", 3.0, False),
                ],
            },
            {
                "name": "Software Engineering",
                "exam_date": ref + timedelta(days=18),
                "priority": 2,
                "color": "#7C3AED",
                "topics": [
                    ("SDLC & Agile Methodologies", "Easy", 1.5, True),
                    ("Requirements Engineering", "Easy", 2.0, False),
                    ("System Architecture & Design Patterns", "Medium", 3.0, False),
                    ("Software Testing & QA", "Medium", 2.5, False),
                ],
            },
        ]

        for subj in sample_subjects:
            sid = self.add_subject(
                name=subj["name"],
                exam_date=subj["exam_date"],
                priority=subj["priority"],
                color=subj["color"],
                reference_date=ref,
            )
            for title, diff, hrs, is_done in subj["topics"]:
                tid = self.add_topic(
                    subject_id=sid,
                    title=title,
                    difficulty=diff,
                    estimated_hours=hrs,
                )
                if is_done:
                    self.set_topic_completion(tid, True)
