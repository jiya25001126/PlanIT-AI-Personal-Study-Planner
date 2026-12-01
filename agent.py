"""Goal-Based AI Study Agent implementation for PlanIT.

Architecture Overview (Russell & Norvig Goal-Based Agent):
    A. PERCEPTION       -> Reads student profile, subjects, topics, deadlines, and session history.
    B. GOAL FORMULATION -> Defines primary completion goals and secondary balance/revision/capacity goals.
    C. DECISION MAKING  -> Evaluates priorities, detects impossible deadlines, and builds optimal plans.
    D. ACTION           -> Generates and persists personalized timetables and next-topic recommendations.
    E. FEEDBACK         -> Tracks completions, detects missed sessions, recalculates workload, and reschedules.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date, timedelta
from typing import Any, Dict, List, Optional

from database import DatabaseManager
from scheduler import DeadlineAlert, ScheduleResult, StudyScheduler, TopicWorkload
from utils.helpers import parse_iso_date, round_hours


@dataclass
class AgentPerception:
    """Snapshot of the student's current academic environment perceived by the agent."""

    reference_date: date
    profile: Dict[str, Any]
    subjects: List[Dict[str, Any]]
    topics: List[Dict[str, Any]]
    sessions: List[Dict[str, Any]]
    missed_sessions: List[Dict[str, Any]]
    already_completed_today_hours: float
    total_topics: int
    completed_topics: int
    pending_topics: int
    total_estimated_hours: float
    total_completed_hours: float
    total_pending_hours: float


@dataclass
class AgentGoals:
    """Explicit goals formulated by the Goal-Based Agent."""

    primary_goal: str
    secondary_goals: List[str]
    daily_hour_limit: float
    revision_reserve_ratio: float
    pending_topic_count: int
    target_completion_hours: float
    earliest_exam_date: Optional[date] = None
    latest_exam_date: Optional[date] = None


@dataclass
class RescheduleReport:
    """Structured summary of an automatic feedback & rescheduling cycle."""

    missed_detected_count: int
    rescheduled_tasks: List[Dict[str, Any]] = field(default_factory=list)
    unschedulable_tasks: List[Dict[str, Any]] = field(default_factory=list)
    alerts: List[DeadlineAlert] = field(default_factory=list)
    new_sessions_count: int = 0
    feasibility_status: str = "Feasible"
    summary_message: str = ""


class GoalBasedStudyAgent:
    """
    Intelligent Goal-Based AI Agent for PlanIT.

    Orchestrates Perception -> Goal Formulation -> Decision Making -> Action -> Feedback
    to continuously keep the student on track to finish their syllabus before examinations.
    """

    def __init__(self, db: DatabaseManager) -> None:
        self.db = db

    # ==================================================================
    # A. PERCEPTION
    # ==================================================================
    def perceive(self, reference_date: Optional[date] = None) -> AgentPerception:
        """
        PERCEPTION STAGE:
        Collects current state from persistent SQLite storage:
        - Student profile (name, daily available study hours, preferred timings)
        - Academic subjects & examination dates
        - Chapters/topics with difficulty, estimated hours, and completion progress
        - Existing scheduled, completed, and missed study sessions
        """
        ref = reference_date or date.today()
        profile = self.db.get_profile()
        subjects = self.db.list_subjects()
        topics = self.db.list_topics()
        sessions = self.db.list_sessions()

        # Identify sessions that are already flagged Missed and awaiting rescheduling,
        # as well as any Scheduled sessions strictly before today that were missed.
        missed_sessions = [
            s for s in sessions if s["status"] == "Missed" and s.get("was_rescheduled", 0) == 0
        ]

        ref_iso = ref.isoformat()
        completed_today = round_hours(
            sum(
                s["planned_hours"]
                for s in sessions
                if s["session_date"] == ref_iso and s["status"] == "Completed"
            )
        )

        total_topics = len(topics)
        completed_topics = sum(1 for t in topics if t["status"] == "Completed")
        pending_topics = total_topics - completed_topics
        total_est = round_hours(sum(t["estimated_hours"] for t in topics))
        total_comp = round_hours(
            sum(
                t["estimated_hours"] if t["status"] == "Completed" else t["completed_hours"]
                for t in topics
            )
        )
        total_pend = round_hours(sum(t["remaining_hours"] for t in topics))

        return AgentPerception(
            reference_date=ref,
            profile=profile,
            subjects=subjects,
            topics=topics,
            sessions=sessions,
            missed_sessions=missed_sessions,
            already_completed_today_hours=completed_today,
            total_topics=total_topics,
            completed_topics=completed_topics,
            pending_topics=pending_topics,
            total_estimated_hours=total_est,
            total_completed_hours=total_comp,
            total_pending_hours=total_pend,
        )

    # ==================================================================
    # B. GOAL FORMULATION
    # ==================================================================
    def formulate_goals(self, perception: AgentPerception) -> AgentGoals:
        """
        GOAL FORMULATION STAGE:
        Translates the student's perceived academic state into explicit agent goals:
        1. Primary Goal: Complete all pending syllabus topics prior to exam dates.
        2. Secondary Goals:
           - Prioritize difficult (Hard > Medium > Easy) and high-urgency topics
           - Maintain a balanced daily subject routine
           - Reserve pre-exam revision buffers
           - Strictly respect daily study-hour limits to prevent burnout
        """
        exam_dates = [parse_iso_date(s["exam_date"]) for s in perception.subjects]
        earliest = min(exam_dates) if exam_dates else None
        latest = max(exam_dates) if exam_dates else None

        return AgentGoals(
            primary_goal="Complete 100% of pending syllabus topics before each examination deadline.",
            secondary_goals=[
                "Prioritize upcoming examinations and Hard/Medium difficulty chapters.",
                "Balance daily study sessions across subjects to reduce cognitive fatigue.",
                f"Reserve ~{int(perception.profile['revision_ratio'] * 100)}% capacity for pre-exam revision.",
                f"Never exceed the daily cap of {perception.profile['daily_hours']:.1f} study hours.",
            ],
            daily_hour_limit=float(perception.profile["daily_hours"]),
            revision_reserve_ratio=float(perception.profile["revision_ratio"]),
            pending_topic_count=perception.pending_topics,
            target_completion_hours=perception.total_pending_hours,
            earliest_exam_date=earliest,
            latest_exam_date=latest,
        )

    # ==================================================================
    # C. DECISION MAKING
    # ==================================================================
    def _build_workloads(self, perception: AgentPerception) -> List[TopicWorkload]:
        """Convert perceived topic records into normalized scheduling workloads."""
        missed_topic_ids = {
            int(s["topic_id"])
            for s in perception.missed_sessions
            if s.get("topic_id") is not None
        }
        workloads: List[TopicWorkload] = []
        for t in perception.topics:
            if t["status"] == "Completed" or t["remaining_hours"] <= 0:
                continue
            workloads.append(
                TopicWorkload(
                    topic_id=int(t["id"]),
                    subject_id=int(t["subject_id"]),
                    subject_name=t["subject_name"],
                    subject_color=t["subject_color"],
                    subject_priority=int(t["subject_priority"]),
                    exam_date=parse_iso_date(t["exam_date"]),
                    title=t["title"],
                    difficulty=t["difficulty"],
                    estimated_hours=float(t["estimated_hours"]),
                    completed_hours=float(t["completed_hours"]),
                    remaining_hours=float(t["remaining_hours"]),
                    had_missed_session=int(t["id"]) in missed_topic_ids,
                )
            )
        return workloads

    def decide_schedule(
        self,
        perception: AgentPerception,
        goals: AgentGoals,
    ) -> ScheduleResult:
        """
        DECISION MAKING STAGE:
        Evaluates all pending workloads against formulated goals, checks deadline
        feasibility, detects impossible timelines, and produces an optimized timetable.
        """
        workloads = self._build_workloads(perception)
        scheduler = StudyScheduler(
            daily_hours=goals.daily_hour_limit,
            preferred_timings=perception.profile["preferred_timings"],
            session_block_hours=float(perception.profile.get("session_block_hours", 1.5)),
            revision_ratio=goals.revision_reserve_ratio,
        )
        return scheduler.generate_schedule(
            workloads=workloads,
            subjects=perception.subjects,
            reference_date=perception.reference_date,
            already_completed_today=perception.already_completed_today_hours,
        )

    # ==================================================================
    # D. ACTION
    # ==================================================================
    def generate_study_plan(self, reference_date: Optional[date] = None) -> ScheduleResult:
        """
        ACTION STAGE:
        Executes Perception -> Goal Formulation -> Decision Making, then persists
        the generated timetable to SQLite so schedules survive application restarts.
        """
        perception = self.perceive(reference_date=reference_date)
        goals = self.formulate_goals(perception)
        result = self.decide_schedule(perception, goals)
        self.db.replace_future_scheduled_sessions(
            from_date=perception.reference_date,
            new_sessions=result.sessions,
        )
        return result

    def recommend_next_topic(self, reference_date: Optional[date] = None) -> Optional[Dict[str, Any]]:
        """
        ACTION STAGE (Recommendation):
        Selects the single highest-priority topic to study next, factoring in
        today's remaining scheduled tasks or live priority scoring if unscheduled.
        """
        ref = reference_date or date.today()
        perception = self.perceive(reference_date=ref)
        ref_iso = ref.isoformat()

        # First check if there is already a scheduled session for today or upcoming days
        upcoming_scheduled = [
            s for s in perception.sessions
            if s["status"] == "Scheduled" and s["session_date"] >= ref_iso
        ]
        if upcoming_scheduled:
            top = upcoming_scheduled[0]
            days_left = (parse_iso_date(top["exam_date"]) - ref).days
            return {
                "subject_name": top["subject_name"],
                "subject_color": top["subject_color"],
                "topic_title": top["topic_title"],
                "difficulty": top.get("difficulty", "Medium"),
                "session_type": top["session_type"],
                "planned_hours": top["planned_hours"],
                "session_date": top["session_date"],
                "time_slot": top["time_slot"],
                "days_until_exam": days_left,
                "reason": (
                    f"Scheduled for {top['session_date']} ({top['time_slot']}) • "
                    f"Exam in {max(0, days_left)} day(s)."
                ),
                "session_id": top["id"],
                "topic_id": top["topic_id"],
            }

        # Fallback: rank pending topics directly via priority score
        workloads = self._build_workloads(perception)
        future_workloads = [w for w in workloads if w.exam_date > ref]
        candidates = future_workloads if future_workloads else workloads
        if not candidates:
            return None

        best = max(
            candidates,
            key=lambda w: StudyScheduler.compute_topic_priority(w, ref),
        )
        days_left = (best.exam_date - ref).days
        return {
            "subject_name": best.subject_name,
            "subject_color": best.subject_color,
            "topic_title": best.title,
            "difficulty": best.difficulty,
            "session_type": "Study",
            "planned_hours": min(float(perception.profile.get("session_block_hours", 1.5)), best.remaining_hours),
            "session_date": ref_iso,
            "time_slot": "Next Available Slot",
            "days_until_exam": days_left,
            "reason": (
                f"Highest priority ({best.difficulty} difficulty, {best.remaining_hours:.1f}h remaining, "
                f"exam in {days_left} day(s)). Generate a timetable to lock in your slot."
            ),
            "session_id": None,
            "topic_id": best.topic_id,
        }

    # ==================================================================
    # E. FEEDBACK & AUTOMATIC RESCHEDULING
    # ==================================================================
    def detect_and_reschedule_missed_sessions(
        self,
        reference_date: Optional[date] = None,
        force_regenerate: bool = False,
    ) -> RescheduleReport:
        """
        FEEDBACK STAGE:
        1. Detects any past-due Scheduled sessions (session_date < today) and marks them Missed.
        2. Collects all unprocessed Missed sessions (auto-detected + manually flagged).
        3. Verifies incomplete tasks remain in pending workload.
        4. Recalculates remaining workload, rechecks exam deadlines, and reprioritizes topics.
        5. Generates a revised timetable within daily study-hour limits.
        6. Logs every rescheduled task and returns a detailed RescheduleReport.
        """
        ref = reference_date or date.today()
        newly_flagged = self.db.auto_flag_past_scheduled_as_missed(reference_date=ref)
        unprocessed_missed = self.db.get_unprocessed_missed_sessions()

        if not unprocessed_missed and not force_regenerate:
            perception = self.perceive(reference_date=ref)
            goals = self.formulate_goals(perception)
            workloads = self._build_workloads(perception)
            scheduler = StudyScheduler(
                daily_hours=goals.daily_hour_limit,
                preferred_timings=perception.profile["preferred_timings"],
                session_block_hours=float(perception.profile.get("session_block_hours", 1.5)),
                revision_ratio=goals.revision_reserve_ratio,
            )
            alerts = scheduler.detect_deadline_risks(
                workloads,
                perception.subjects,
                reference_date=ref,
                already_completed_today=perception.already_completed_today_hours,
            )
            return RescheduleReport(
                missed_detected_count=0,
                alerts=alerts,
                feasibility_status="Impossible" if any(a.severity == "Impossible" for a in alerts) else "Feasible",
                summary_message="No missed study sessions found. Your current timetable is up to date.",
            )

        # Run full Perception -> Goal Formulation -> Decision Making -> Action
        result = self.generate_study_plan(reference_date=ref)

        # Map newly scheduled sessions by topic_id and subject_id so we can report
        # exact new dates for each missed task.
        sessions_by_topic: Dict[int, List[Dict[str, Any]]] = {}
        sessions_by_subject_rev: Dict[int, List[Dict[str, Any]]] = {}
        for sess in result.sessions:
            if sess["topic_id"] is not None:
                sessions_by_topic.setdefault(int(sess["topic_id"]), []).append(sess)
            elif sess["session_type"] == "Revision":
                sessions_by_subject_rev.setdefault(int(sess["subject_id"]), []).append(sess)

        rescheduled_tasks: List[Dict[str, Any]] = []
        unschedulable_tasks: List[Dict[str, Any]] = []
        processed_ids: List[int] = []

        for missed in unprocessed_missed:
            processed_ids.append(int(missed["id"]))
            tid = missed.get("topic_id")
            sid = int(missed["subject_id"])

            # Check if topic was already manually completed after being missed
            if tid is not None:
                topic_rec = self.db.get_topic(int(tid))
                if topic_rec and topic_rec["status"] == "Completed":
                    self.db.add_reschedule_log(
                        missed_session_id=int(missed["id"]),
                        subject_name=missed["subject_name"],
                        topic_title=missed["topic_title"],
                        original_date=missed["session_date"],
                        new_date=None,
                        hours_reallocated=0.0,
                        reason="Topic was subsequently marked completed; no reschedule needed.",
                        status="Completed Already",
                    )
                    continue

            matching_new = (
                sessions_by_topic.get(int(tid), [])
                if tid is not None
                else sessions_by_subject_rev.get(sid, [])
            )

            if matching_new:
                earliest_new = matching_new[0]
                item = {
                    "missed_session_id": int(missed["id"]),
                    "subject_name": missed["subject_name"],
                    "topic_title": missed["topic_title"],
                    "original_date": missed["session_date"],
                    "new_date": earliest_new["session_date"],
                    "new_time_slot": earliest_new["time_slot"],
                    "hours_reallocated": float(missed["planned_hours"]),
                    "status": "Rescheduled",
                }
                rescheduled_tasks.append(item)
                self.db.add_reschedule_log(
                    missed_session_id=int(missed["id"]),
                    subject_name=missed["subject_name"],
                    topic_title=missed["topic_title"],
                    original_date=missed["session_date"],
                    new_date=earliest_new["session_date"],
                    hours_reallocated=float(missed["planned_hours"]),
                    reason=(
                        f"Auto-rescheduled missed {missed['session_type'].lower()} session "
                        f"from {missed['session_date']} to {earliest_new['session_date']} ({earliest_new['time_slot']})."
                    ),
                    status="Rescheduled",
                )
            else:
                item = {
                    "missed_session_id": int(missed["id"]),
                    "subject_name": missed["subject_name"],
                    "topic_title": missed["topic_title"],
                    "original_date": missed["session_date"],
                    "new_date": None,
                    "new_time_slot": None,
                    "hours_reallocated": float(missed["planned_hours"]),
                    "status": "At Risk / Unscheduled",
                }
                unschedulable_tasks.append(item)
                self.db.add_reschedule_log(
                    missed_session_id=int(missed["id"]),
                    subject_name=missed["subject_name"],
                    topic_title=missed["topic_title"],
                    original_date=missed["session_date"],
                    new_date=None,
                    hours_reallocated=float(missed["planned_hours"]),
                    reason="Cannot fit within daily study hours before examination deadline.",
                    status="At Risk / Unscheduled",
                )

        self.db.mark_missed_sessions_processed(processed_ids)

        if unprocessed_missed:
            msg = (
                f"Detected {len(unprocessed_missed)} missed session(s) "
                f"({len(newly_flagged)} past-due auto-detected). "
                f"Rescheduled {len(rescheduled_tasks)} task(s) across {len(result.sessions)} total planned sessions."
            )
        else:
            msg = f"Regenerated timetable with {len(result.sessions)} optimized study sessions."

        return RescheduleReport(
            missed_detected_count=len(unprocessed_missed),
            rescheduled_tasks=rescheduled_tasks,
            unschedulable_tasks=unschedulable_tasks,
            alerts=result.alerts,
            new_sessions_count=len(result.sessions),
            feasibility_status=result.feasibility_status,
            summary_message=msg,
        )

    # ==================================================================
    # Analytics Helpers for Dashboard & Progress Views
    # ==================================================================
    def get_analytics_summary(self, reference_date: Optional[date] = None) -> Dict[str, Any]:
        """Compute clean progress, subject breakdown, and countdown metrics."""
        ref = reference_date or date.today()
        perception = self.perceive(reference_date=ref)

        completion_pct = (
            round((perception.total_completed_hours / perception.total_estimated_hours) * 100, 1)
            if perception.total_estimated_hours > 0
            else 0.0
        )
        topic_pct = (
            round((perception.completed_topics / perception.total_topics) * 100, 1)
            if perception.total_topics > 0
            else 0.0
        )

        subject_stats: List[Dict[str, Any]] = []
        for subj in perception.subjects:
            sid = int(subj["id"])
            s_topics = [t for t in perception.topics if int(t["subject_id"]) == sid]
            s_total = len(s_topics)
            s_done = sum(1 for t in s_topics if t["status"] == "Completed")
            s_est_hrs = round_hours(sum(t["estimated_hours"] for t in s_topics))
            s_done_hrs = round_hours(
                sum(
                    t["estimated_hours"] if t["status"] == "Completed" else t["completed_hours"]
                    for t in s_topics
                )
            )
            s_pend_hrs = round_hours(sum(t["remaining_hours"] for t in s_topics))
            s_pct = round((s_done_hrs / s_est_hrs) * 100, 1) if s_est_hrs > 0 else 0.0
            days_left = (parse_iso_date(subj["exam_date"]) - ref).days

            subject_stats.append(
                {
                    "id": sid,
                    "name": subj["name"],
                    "color": subj["color"],
                    "exam_date": subj["exam_date"],
                    "days_left": days_left,
                    "priority": subj["priority"],
                    "total_topics": s_total,
                    "completed_topics": s_done,
                    "pending_topics": s_total - s_done,
                    "estimated_hours": s_est_hrs,
                    "completed_hours": s_done_hrs,
                    "pending_hours": s_pend_hrs,
                    "completion_pct": s_pct,
                }
            )

        ref_iso = ref.isoformat()
        week_end_iso = (ref + timedelta(days=6)).isoformat()
        today_sessions = [s for s in perception.sessions if s["session_date"] == ref_iso]
        week_sessions = [
            s for s in perception.sessions if ref_iso <= s["session_date"] <= week_end_iso
        ]

        return {
            "profile": perception.profile,
            "reference_date": ref_iso,
            "total_subjects": len(perception.subjects),
            "total_topics": perception.total_topics,
            "completed_topics": perception.completed_topics,
            "pending_topics": perception.pending_topics,
            "total_estimated_hours": perception.total_estimated_hours,
            "total_completed_hours": perception.total_completed_hours,
            "total_pending_hours": perception.total_pending_hours,
            "completion_pct": completion_pct,
            "topic_completion_pct": topic_pct,
            "subject_stats": subject_stats,
            "today_sessions": today_sessions,
            "week_sessions": week_sessions,
            "unprocessed_missed_count": len(perception.missed_sessions),
        }
