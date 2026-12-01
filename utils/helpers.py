"""Utility helpers, validation rules, and formatting functions for PlanIT."""

from __future__ import annotations

from datetime import date, datetime, timedelta
from typing import Iterable, List, Optional, Tuple


DIFFICULTY_LEVELS: Tuple[str, ...] = ("Easy", "Medium", "Hard")

DIFFICULTY_WEIGHTS: dict[str, float] = {
    "Easy": 1.0,
    "Medium": 1.35,
    "Hard": 1.75,
}

TIMING_OPTIONS: Tuple[str, ...] = ("Morning", "Afternoon", "Evening", "Night")

TIMING_WINDOWS: dict[str, Tuple[int, int]] = {
    # (start_minutes_from_midnight, end_minutes_from_midnight)
    "Morning": (7 * 60, 12 * 60),
    "Afternoon": (13 * 60, 17 * 60),
    "Evening": (17 * 60 + 30, 21 * 60),
    "Night": (21 * 60, 23 * 60 + 30),
}

SUBJECT_PALETTE: Tuple[str, ...] = (
    "#4F46E5",  # Indigo
    "#2563EB",  # Blue
    "#7C3AED",  # Violet
    "#0EA5E9",  # Sky
    "#6366F1",  # Periwinkle
    "#8B5CF6",  # Purple
    "#1D4ED8",  # Royal Blue
    "#9333EA",  # Deep Purple
)

PRIORITY_LABELS: dict[int, str] = {
    1: "Low",
    2: "Medium",
    3: "High",
    4: "Critical",
}


def parse_iso_date(value: str | date | datetime) -> date:
    """Parse an ISO date string or date/datetime object into a ``datetime.date``."""
    if isinstance(value, datetime):
        return value.date()
    if isinstance(value, date):
        return value
    return datetime.strptime(str(value).strip(), "%Y-%m-%d").date()


def format_date_human(value: str | date | datetime) -> str:
    """Format a date into a clean human-readable label like 'Dec 01, 2026'."""
    d = parse_iso_date(value)
    return d.strftime("%b %d, %Y")


def format_minutes_hhmm(minutes: int) -> str:
    """Convert minutes from midnight into HH:MM 24-hour string."""
    minutes = max(0, min(23 * 60 + 59, int(minutes)))
    h, m = divmod(minutes, 60)
    return f"{h:02d}:{m:02d}"


def days_until(exam_date: str | date, reference_date: Optional[date] = None) -> int:
    """Return signed number of days from ``reference_date`` (default today) to ``exam_date``."""
    ref = reference_date or date.today()
    target = parse_iso_date(exam_date)
    return (target - ref).days


def validate_student_name(name: str) -> Tuple[bool, str]:
    """Validate the student's display name."""
    cleaned = (name or "").strip()
    if not cleaned:
        return False, "Student name cannot be empty."
    if len(cleaned) < 2:
        return False, "Student name must be at least 2 characters long."
    if len(cleaned) > 60:
        return False, "Student name must be 60 characters or fewer."
    return True, cleaned


def validate_daily_hours(hours: float) -> Tuple[bool, str]:
    """Validate available daily study hours."""
    try:
        val = float(hours)
    except (TypeError, ValueError):
        return False, "Daily study hours must be a valid number."
    if val < 0.5 or val > 16.0:
        return False, "Daily study hours must be between 0.5 and 16.0 hours."
    return True, ""


def validate_subject_input(
    name: str,
    exam_date: str | date,
    priority: int = 3,
    reference_date: Optional[date] = None,
) -> Tuple[bool, str]:
    """Validate subject creation or edit fields."""
    cleaned = (name or "").strip()
    if not cleaned:
        return False, "Subject name cannot be empty."
    if len(cleaned) > 80:
        return False, "Subject name must be 80 characters or fewer."
    try:
        parsed_exam = parse_iso_date(exam_date)
    except ValueError:
        return False, "Please provide a valid examination date (YYYY-MM-DD)."

    ref = reference_date or date.today()
    if parsed_exam < ref:
        return False, "Examination date cannot be in the past."

    if priority not in (1, 2, 3, 4):
        return False, "Priority must be between 1 (Low) and 4 (Critical)."

    return True, ""


def validate_topic_input(
    title: str,
    difficulty: str,
    estimated_hours: float,
) -> Tuple[bool, str]:
    """Validate chapter/topic creation or edit fields."""
    cleaned = (title or "").strip()
    if not cleaned:
        return False, "Chapter / topic title cannot be empty."
    if len(cleaned) > 120:
        return False, "Chapter / topic title must be 120 characters or fewer."
    if difficulty not in DIFFICULTY_LEVELS:
        return False, f"Difficulty must be one of: {', '.join(DIFFICULTY_LEVELS)}."
    try:
        hours_val = float(estimated_hours)
    except (TypeError, ValueError):
        return False, "Estimated hours must be a valid number."
    if hours_val <= 0 or hours_val > 200:
        return False, "Estimated study hours must be greater than 0 and at most 200."
    return True, ""


def validate_preferred_timings(timings: Iterable[str]) -> List[str]:
    """Normalize and validate preferred study timing selections."""
    valid = [t for t in timings if t in TIMING_OPTIONS]
    return valid if valid else ["Morning", "Evening"]


def urgency_badge(days_left: int) -> Tuple[str, str]:
    """Return a human-friendly urgency label and hex color for exam countdowns."""
    if days_left < 0:
        return "Completed / Past", "#64748B"
    if days_left == 0:
        return "Exam Today!", "#DC2626"
    if days_left <= 3:
        return "Critical", "#EF4444"
    if days_left <= 7:
        return "High Urgency", "#F59E0B"
    if days_left <= 14:
        return "Moderate", "#4F46E5"
    return "On Track", "#10B981"


def round_hours(value: float) -> float:
    """Round hours cleanly to 2 decimal places."""
    return round(float(value), 2)


def daterange(start: date, end_inclusive: date) -> List[date]:
    """Generate a list of dates from ``start`` through ``end_inclusive``."""
    if end_inclusive < start:
        return []
    span = (end_inclusive - start).days + 1
    return [start + timedelta(days=i) for i in range(span)]
