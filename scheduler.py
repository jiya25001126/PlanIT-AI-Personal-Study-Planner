"""Intelligent scheduling engine for PlanIT's Goal-Based Study Agent."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date, timedelta
from typing import Any, Dict, List, Optional, Tuple

from utils.helpers import (
    DIFFICULTY_WEIGHTS,
    TIMING_OPTIONS,
    TIMING_WINDOWS,
    daterange,
    format_minutes_hhmm,
    parse_iso_date,
    round_hours,
)


@dataclass
class TopicWorkload:
    """Normalized pending topic representation used by the scheduler."""

    topic_id: int
    subject_id: int
    subject_name: str
    subject_color: str
    subject_priority: int
    exam_date: date
    title: str
    difficulty: str
    estimated_hours: float
    completed_hours: float
    remaining_hours: float
    had_missed_session: bool = False
    priority_score: float = 0.0


@dataclass
class DeadlineAlert:
    """Represents an impossible or at-risk examination deadline detected by the agent."""

    subject_id: int
    subject_name: str
    exam_date: date
    days_left: int
    required_hours: float
    available_hours: float
    deficit_hours: float
    severity: str  # "Critical" | "Impossible" | "Warning"
    message: str


@dataclass
class ScheduleResult:
    """Complete output from the scheduling engine."""

    sessions: List[Dict[str, Any]] = field(default_factory=list)
    alerts: List[DeadlineAlert] = field(default_factory=list)
    unscheduled_topics: List[Dict[str, Any]] = field(default_factory=list)
    total_study_hours_planned: float = 0.0
    total_revision_hours_planned: float = 0.0
    feasibility_status: str = "Feasible"


class StudyScheduler:
    """
    Decision-making scheduling engine.

    Combines Earliest Deadline First (EDF) feasibility guarantees with
    difficulty weighting, subject priority, missed-session recovery boosts,
    balanced daily subject rotation, and pre-exam revision allocation.
    """

    def __init__(
        self,
        daily_hours: float,
        preferred_timings: List[str],
        session_block_hours: float = 1.5,
        revision_ratio: float = 0.2,
    ) -> None:
        self.daily_hours = max(0.5, float(daily_hours))
        self.preferred_timings = [t for t in preferred_timings if t in TIMING_OPTIONS] or ["Morning", "Evening"]
        self.session_block_hours = max(0.5, float(session_block_hours))
        self.revision_ratio = max(0.0, min(0.5, float(revision_ratio)))

    @staticmethod
    def compute_topic_priority(
        topic: TopicWorkload,
        current_date: date,
    ) -> float:
        """
        Compute dynamic priority score for a pending topic.

        Factors:
        - Examination urgency (inversely proportional to days remaining)
        - Topic difficulty weight (Hard > Medium > Easy)
        - Subject priority level (1..4)
        - Missed-session recovery boost (+12.0 if previously missed)
        """
        days_left = max(1, (topic.exam_date - current_date).days)
        urgency = 45.0 / days_left
        difficulty_pts = DIFFICULTY_WEIGHTS.get(topic.difficulty, 1.0) * 12.0
        subj_pts = topic.subject_priority * 4.5
        missed_pts = 12.0 if topic.had_missed_session else 0.0
        return round(urgency + difficulty_pts + subj_pts + missed_pts, 3)

    def detect_deadline_risks(
        self,
        workloads: List[TopicWorkload],
        subjects: List[Dict[str, Any]],
        reference_date: date,
        already_completed_today: float = 0.0,
    ) -> List[DeadlineAlert]:
        """
        Check cumulative EDF capacity against pending syllabus hours before each exam.
        Detects both past/today deadlines and mathematically impossible workloads.
        """
        alerts: List[DeadlineAlert] = []
        pending_by_subject: Dict[int, float] = {}
        for w in workloads:
            pending_by_subject[w.subject_id] = round_hours(
                pending_by_subject.get(w.subject_id, 0.0) + w.remaining_hours
            )

        sorted_subjects = sorted(subjects, key=lambda s: parse_iso_date(s["exam_date"]))
        cumulative_required = 0.0

        for subj in sorted_subjects:
            sid = int(subj["id"])
            exam_dt = parse_iso_date(subj["exam_date"])
            subj_pending = pending_by_subject.get(sid, 0.0)
            if subj_pending <= 0.0:
                continue

            days_left = (exam_dt - reference_date).days
            if days_left <= 0:
                alerts.append(
                    DeadlineAlert(
                        subject_id=sid,
                        subject_name=subj["name"],
                        exam_date=exam_dt,
                        days_left=days_left,
                        required_hours=subj_pending,
                        available_hours=0.0,
                        deficit_hours=subj_pending,
                        severity="Impossible",
                        message=(
                            f"{subj['name']} exam is {'today' if days_left == 0 else 'in the past'} "
                            f"({exam_dt.isoformat()}) with {subj_pending:.1f}h still pending. "
                            "No full study days remain before the exam."
                        ),
                    )
                )
                continue

            cumulative_required = round_hours(cumulative_required + subj_pending)
            # Capacity from reference_date through exam_dt - 1
            avail_days = days_left
            avail_hours = round_hours(max(0.0, self.daily_hours - already_completed_today) + max(0, avail_days - 1) * self.daily_hours)

            if cumulative_required > avail_hours + 0.01:
                deficit = round_hours(cumulative_required - avail_hours)
                recommended_daily = round_hours(cumulative_required / max(1, avail_days))
                alerts.append(
                    DeadlineAlert(
                        subject_id=sid,
                        subject_name=subj["name"],
                        exam_date=exam_dt,
                        days_left=days_left,
                        required_hours=cumulative_required,
                        available_hours=avail_hours,
                        deficit_hours=deficit,
                        severity="Impossible",
                        message=(
                            f"Impossible deadline for {subj['name']} (exam {exam_dt.isoformat()}, "
                            f"{days_left}d left): {cumulative_required:.1f}h cumulative work needed "
                            f"vs {avail_hours:.1f}h available (short by {deficit:.1f}h). "
                            f"Increase daily limit to ~{recommended_daily:.1f}h/day or trim scope."
                        ),
                    )
                )
            elif cumulative_required > avail_hours * 0.85:
                alerts.append(
                    DeadlineAlert(
                        subject_id=sid,
                        subject_name=subj["name"],
                        exam_date=exam_dt,
                        days_left=days_left,
                        required_hours=cumulative_required,
                        available_hours=avail_hours,
                        deficit_hours=0.0,
                        severity="Warning",
                        message=(
                            f"Tight schedule for {subj['name']} (exam {exam_dt.isoformat()}): "
                            f"{cumulative_required:.1f}h of {avail_hours:.1f}h capacity used (>85%). "
                            "Avoid missing sessions to stay on track."
                        ),
                    )
                )

        return alerts

    def _assign_time_slots_for_day(
        self,
        day_blocks: List[Dict[str, Any]],
        occupied_minutes_today: float = 0.0,
    ) -> List[Dict[str, Any]]:
        """
        Assign concrete non-overlapping HH:MM time slots to a day's study blocks,
        prioritizing the student's preferred study timings first.
        """
        ordered_windows: List[str] = list(self.preferred_timings) + [
            t for t in TIMING_OPTIONS if t not in self.preferred_timings
        ]
        # Track current cursor (in minutes) inside each timing window
        cursors: Dict[str, int] = {w: TIMING_WINDOWS[w][0] for w in TIMING_OPTIONS}

        # Offset first preferred window if some hours were already completed today
        if occupied_minutes_today > 0 and ordered_windows:
            first_w = ordered_windows[0]
            w_start, w_end = TIMING_WINDOWS[first_w]
            cursors[first_w] = min(w_end, int(w_start + occupied_minutes_today))

        assigned: List[Tuple[int, Dict[str, Any]]] = []
        for block in day_blocks:
            duration_mins = max(30, int(round(block["planned_hours"] * 60)))
            placed = False
            for window_name in ordered_windows:
                _, w_end = TIMING_WINDOWS[window_name]
                cur = cursors[window_name]
                if cur + duration_mins <= w_end:
                    start_m = cur
                    end_m = cur + duration_mins
                    cursors[window_name] = end_m + 15  # 15-min short break between blocks
                    enriched = dict(block)
                    enriched["timing_label"] = window_name
                    enriched["time_slot"] = f"{format_minutes_hhmm(start_m)} - {format_minutes_hhmm(end_m)}"
                    assigned.append((start_m, enriched))
                    placed = True
                    break

            if not placed:
                # Fallback: append after the latest window cursor while staying within 23:59
                fallback_w = ordered_windows[-1]
                cur = max(cursors[fallback_w], TIMING_WINDOWS[fallback_w][0])
                start_m = min(23 * 60 + 25, cur)
                end_m = min(23 * 60 + 55, start_m + duration_mins)
                cursors[fallback_w] = end_m + 10
                enriched = dict(block)
                enriched["timing_label"] = fallback_w
                enriched["time_slot"] = f"{format_minutes_hhmm(start_m)} - {format_minutes_hhmm(end_m)}"
                assigned.append((start_m, enriched))

        assigned.sort(key=lambda item: item[0])
        return [item[1] for item in assigned]

    def generate_schedule(
        self,
        workloads: List[TopicWorkload],
        subjects: List[Dict[str, Any]],
        reference_date: date,
        already_completed_today: float = 0.0,
    ) -> ScheduleResult:
        """
        Generate a complete, deadline-aware, balanced timetable from ``reference_date``
        up to the latest upcoming examination date.
        """
        result = ScheduleResult()
        active_workloads = [
            TopicWorkload(
                topic_id=w.topic_id,
                subject_id=w.subject_id,
                subject_name=w.subject_name,
                subject_color=w.subject_color,
                subject_priority=w.subject_priority,
                exam_date=w.exam_date,
                title=w.title,
                difficulty=w.difficulty,
                estimated_hours=w.estimated_hours,
                completed_hours=w.completed_hours,
                remaining_hours=round_hours(w.remaining_hours),
                had_missed_session=w.had_missed_session,
            )
            for w in workloads
            if w.remaining_hours > 0.0
        ]

        result.alerts = self.detect_deadline_risks(
            active_workloads,
            subjects,
            reference_date=reference_date,
            already_completed_today=already_completed_today,
        )

        # Filter to topics whose exams are strictly in the future (> reference_date)
        schedulable = [w for w in active_workloads if w.exam_date > reference_date]
        past_or_today = [w for w in active_workloads if w.exam_date <= reference_date]

        for w in past_or_today:
            result.unscheduled_topics.append(
                {
                    "topic_id": w.topic_id,
                    "subject_name": w.subject_name,
                    "topic_title": w.title,
                    "exam_date": w.exam_date.isoformat(),
                    "unscheduled_hours": w.remaining_hours,
                    "reason": "Examination date is today or has already passed.",
                }
            )

        if not subjects:
            return result

        future_exam_dates = [
            parse_iso_date(s["exam_date"])
            for s in subjects
            if parse_iso_date(s["exam_date"]) > reference_date
        ]
        if not future_exam_dates:
            if result.unscheduled_topics:
                result.feasibility_status = "Impossible"
            return result

        max_exam_date = max(future_exam_dates)
        plan_days = daterange(reference_date, max_exam_date - timedelta(days=1))

        # Track remaining daily capacity per date (never exceed self.daily_hours)
        day_capacity: Dict[date, float] = {}
        for d in plan_days:
            if d == reference_date:
                day_capacity[d] = round_hours(max(0.0, self.daily_hours - already_completed_today))
            else:
                day_capacity[d] = round_hours(self.daily_hours)

        day_blocks: Dict[date, List[Dict[str, Any]]] = {d: [] for d in plan_days}

        # Track remaining hours to allocate for each topic
        remaining_map: Dict[int, float] = {w.topic_id: w.remaining_hours for w in schedulable}

        # Step 1: Allocate core Study sessions day by day
        for d in plan_days:
            cap = day_capacity[d]
            if cap < 0.25:
                continue

            subject_hours_today: Dict[int, float] = {}
            while cap >= 0.25:
                candidates = [
                    w for w in schedulable
                    if remaining_map[w.topic_id] > 0.01 and w.exam_date > d
                ]
                if not candidates:
                    break

                # Compute dynamic score for day d with soft same-day subject balancing
                distinct_subjects_available = len({c.subject_id for c in candidates})

                def _rank_key(w: TopicWorkload) -> Tuple[float, float, int]:
                    base = self.compute_topic_priority(w, d)
                    already_today = subject_hours_today.get(w.subject_id, 0.0)
                    days_to_exam = (w.exam_date - d).days
                    # Encourage balanced study across subjects unless exam is imminent (<= 2 days)
                    balance_penalty = 0.0
                    if distinct_subjects_available > 1 and days_to_exam > 2 and already_today >= self.session_block_hours:
                        balance_penalty = 18.0 * (already_today / self.session_block_hours)
                    return (base - balance_penalty, -days_to_exam, -w.topic_id)

                chosen = max(candidates, key=_rank_key)
                rem_topic = remaining_map[chosen.topic_id]
                # Determine block length within remaining daily cap and topic requirement
                block_hrs = min(self.session_block_hours, rem_topic, cap)
                # Avoid tiny trailing slivers (<0.5h) when topic has more or cap allows
                if rem_topic - block_hrs > 0 and rem_topic - block_hrs < 0.5 and cap >= rem_topic:
                    block_hrs = rem_topic
                block_hrs = round_hours(block_hrs)
                if block_hrs < 0.25:
                    break

                score = self.compute_topic_priority(chosen, d)
                day_blocks[d].append(
                    {
                        "session_date": d.isoformat(),
                        "subject_id": chosen.subject_id,
                        "subject_name": chosen.subject_name,
                        "subject_color": chosen.subject_color,
                        "topic_id": chosen.topic_id,
                        "topic_title": chosen.title,
                        "difficulty": chosen.difficulty,
                        "session_type": "Study",
                        "planned_hours": block_hrs,
                        "priority_score": score,
                        "notes": f"Priority {score:.1f} • {chosen.difficulty} topic",
                    }
                )
                remaining_map[chosen.topic_id] = round_hours(rem_topic - block_hrs)
                cap = round_hours(cap - block_hrs)
                subject_hours_today[chosen.subject_id] = round_hours(
                    subject_hours_today.get(chosen.subject_id, 0.0) + block_hrs
                )

            day_capacity[d] = cap

        # Record any topics that could not be completely scheduled before their exam
        for w in schedulable:
            left = remaining_map.get(w.topic_id, 0.0)
            if left > 0.05:
                result.unscheduled_topics.append(
                    {
                        "topic_id": w.topic_id,
                        "subject_name": w.subject_name,
                        "topic_title": w.title,
                        "exam_date": w.exam_date.isoformat(),
                        "unscheduled_hours": left,
                        "reason": "Daily study hour limit reached before examination date.",
                    }
                )

        # Step 2: Reserve Revision sessions before each subject's exam where capacity allows
        if self.revision_ratio > 0:
            # Estimate total syllabus hours per subject (from all workloads or pending ones)
            subj_hours_map: Dict[int, float] = {}
            for w in active_workloads:
                subj_hours_map[w.subject_id] = subj_hours_map.get(w.subject_id, 0.0) + w.estimated_hours

            for subj in sorted(subjects, key=lambda s: parse_iso_date(s["exam_date"])):
                sid = int(subj["id"])
                exam_dt = parse_iso_date(subj["exam_date"])
                if exam_dt <= reference_date:
                    continue
                total_subj_hrs = subj_hours_map.get(sid, 0.0)
                if total_subj_hrs <= 0:
                    continue

                target_rev = round_hours(max(0.5, min(3.0, total_subj_hrs * self.revision_ratio)))
                # Prefer the last 3 days before exam (starting from exam_dt - 1 backwards, or forward)
                window_start = max(reference_date, exam_dt - timedelta(days=3))
                rev_days = daterange(window_start, exam_dt - timedelta(days=1))
                # Sort closest to exam first so final revision sits right before exam
                rev_days.sort(reverse=True)

                for d in rev_days:
                    if target_rev < 0.5:
                        break
                    cap = day_capacity.get(d, 0.0)
                    if cap < 0.5:
                        continue
                    alloc = round_hours(min(target_rev, cap, self.session_block_hours))
                    if alloc < 0.5:
                        continue
                    day_blocks[d].append(
                        {
                            "session_date": d.isoformat(),
                            "subject_id": sid,
                            "subject_name": subj["name"],
                            "subject_color": subj["color"],
                            "topic_id": None,
                            "topic_title": f"{subj['name']} – Comprehensive Revision",
                            "difficulty": "Medium",
                            "session_type": "Revision",
                            "planned_hours": alloc,
                            "priority_score": round(50.0 / max(1, (exam_dt - d).days), 3),
                            "notes": "Reserved pre-exam revision session",
                        }
                    )
                    day_capacity[d] = round_hours(cap - alloc)
                    target_rev = round_hours(target_rev - alloc)

        # Step 3: Assign concrete time slots for every scheduled day
        for d in plan_days:
            blocks = day_blocks[d]
            if not blocks:
                continue
            occupied_mins = already_completed_today * 60.0 if d == reference_date else 0.0
            slotted = self._assign_time_slots_for_day(blocks, occupied_minutes_today=occupied_mins)
            for s in slotted:
                result.sessions.append(s)
                if s["session_type"] == "Revision":
                    result.total_revision_hours_planned = round_hours(
                        result.total_revision_hours_planned + s["planned_hours"]
                    )
                else:
                    result.total_study_hours_planned = round_hours(
                        result.total_study_hours_planned + s["planned_hours"]
                    )

        if any(a.severity == "Impossible" for a in result.alerts) or result.unscheduled_topics:
            result.feasibility_status = "Impossible"
        elif any(a.severity == "Warning" for a in result.alerts):
            result.feasibility_status = "Tight"
        else:
            result.feasibility_status = "Feasible"

        return result
