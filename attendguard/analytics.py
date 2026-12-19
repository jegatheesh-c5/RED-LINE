"""Red Line Analytics — leave streaks, sudden drops, trends.

All logic uses pure Fraction math and is deterministic, idempotent,
and has no I/O — making it fully unit-testable.

Key definitions (from PRD):
- A = attended, T = total held, p = threshold (default 3/4)
- Working day = any date on which the class section had at least one session
- A day counts absent only if absent in ALL periods held that day
- Weekends and non-working dates neither count nor break a streak
- Student's overall risk tier = worst of overall tier and every subject tier
"""

from __future__ import annotations

from collections import defaultdict
from datetime import date, timedelta
from fractions import Fraction
from typing import Any

from .calc import (
    overall_pct,
    tier_from_pct,
)

#: Default threshold: 75% = 3/4
DEFAULT_THRESHOLD: Fraction = Fraction(3, 4)
DEFAULT_STREAK_MINIMUM: int = 3
DEFAULT_DROP_DAYS: int = 7
DEFAULT_DROP_PCT_THRESHOLD: Fraction = Fraction(5, 10)  # 5 percentage points


# ──────────────────────────────────────────────────────────────────────
# Leave streak analysis
# ──────────────────────────────────────────────────────────────────────

def compute_streaks(
    records: list[dict[str, str]],
    student_id: str,
    streak_minimum: int = DEFAULT_STREAK_MINIMUM,
    working_day_min_sessions: int = 1,
) -> dict[str, Any]:
    """Compute leave streaks for a student.

    A "leave streak" = consecutive working days absent for at least `streak_minimum`
    days. A "working day" is any date on which the class section had at least
    `working_day_min_sessions` sessions. A day counts as absent only if the student
    is absent in ALL periods held that day.

    Returns dict with:
    - active_streak: dict with 'start', 'end', 'length' for streak reaching latest date
    - past_streaks: list of completed streaks
    - all_dates: set of dates analyzed
    """
    # Filter records for this student
    student_records = [r for r in records if r["student_id"] == student_id]
    if not student_records:
        return {
            "active_streak": None,
            "past_streaks": [],
            "all_dates": set(),
        }

    # Group by date
    # First, determine which periods are held on each date for this student
    dates_with_periods: dict[str, list[str]] = defaultdict(list)  # date_str -> [period, ...]
    for r in student_records:
        date_str = r["date"]
        period = r["period"]
        dates_with_periods[date_str].append(period)

    # Determine working days: dates with at least working_day_min_sessions periods
    working_days: set[str] = set()
    for date_str, periods in dates_with_periods.items():
        if len(periods) >= working_day_min_sessions:
            working_days.add(date_str)

    # Determine absent days: dates where student is absent in ALL periods
    # A day counts absent only if absent in ALL periods held that day
    absent_days: set[str] = set()
    for date_str in working_days:
        # Get all periods held on that date for this student
        periods_on_date = dates_with_periods[date_str]
        # Check if student is absent in ALL periods
        all_absent = True
        for period in periods_on_date:
            # Find the record for this period
            period_record = next(
                (r for r in student_records if r["date"] == date_str and r["period"] == period),
                None,
            )
            if period_record is None or period_record["status"] != "A":
                all_absent = False
                break
        if all_absent:
            absent_days.add(date_str)

    # Compute streaks on working days only
    # A streak = consecutive working days absent (counted only if absent in all periods)
    # Sort absent days chronologically
    sorted_absent = sorted(absent_days)

    streaks: list[dict[str, Any]] = []
    past_streaks: list[dict[str, Any]] = []

    if not sorted_absent:
        return {
            "active_streak": None,
            "past_streaks": [],
            "all_dates": working_days,
        }

    # Group consecutive dates
    current_streak: list[str] = [sorted_absent[0]]
    for i in range(1, len(sorted_absent)):
        prev_date = sorted_absent[i - 1]
        curr_date = sorted_absent[i]
        # Check if consecutive (difference of 1 day)
        try:
            prev_dt = date.fromisoformat(prev_date)
            curr_dt = date.fromisoformat(curr_date)
            is_consecutive = (curr_dt - prev_dt).days == 1
        except ValueError:
            is_consecutive = False

        if is_consecutive:
            current_streak.append(curr_date)
        else:
            # End current streak
            if len(current_streak) >= streak_minimum:
                streaks.append({
                    "start": current_streak[0],
                    "end": current_streak[-1],
                    "length": len(current_streak),
                })
            current_streak = [curr_date]

    # Don't forget the last streak
    if len(current_streak) >= streak_minimum:
        streaks.append({
            "start": current_streak[0],
            "end": current_streak[-1],
            "length": len(current_streak),
        })

    # Determine active streak: streak that reaches the latest date in the data
    # The latest date is the most recent date in the records (not just absent dates)
    all_dates_set: set[str] = set()
    for r in student_records:
        all_dates_set.add(r["date"])
    latest_date: str = max(all_dates_set, key=lambda d: date.fromisoformat(d) if d else "")

    # Check if any streak is "active" (includes latest date)
    active_streak: dict[str, Any] | None = None
    latest_date_obj = date.fromisoformat(latest_date)
    for streak in streaks:
        streak_start = date.fromisoformat(streak["start"])
        streak_end = date.fromisoformat(streak["end"])
        if streak_start <= latest_date_obj <= streak_end:
            active_streak = {
                "start": streak["start"],
                "end": "",
                "length": streak["length"],
            }
            break

    # Past streaks are those that don't reach the latest date
    past_streaks = [
        s for s in streaks
        if not (date.fromisoformat(s["start"]) <= latest_date_obj <= date.fromisoformat(s["end"]))
    ]

    return {
        "active_streak": active_streak,
        "past_streaks": past_streaks,
        "all_dates": working_days,
    }


# ──────────────────────────────────────────────────────────────────────
# Sudden drop analysis
# ──────────────────────────────────────────────────────────────────────

def compute_sudden_drop(
    records: list[dict[str, str]],
    student_id: str,
    drop_days: int = DEFAULT_DROP_DAYS,
    drop_pct_threshold: Fraction = DEFAULT_DROP_PCT_THRESHOLD,
    tier_downgrade_trigger: bool = True,
) -> dict[str, Any]:
    """Compute sudden drop detection for a student.

    A sudden drop is triggered when:
    1. Overall % as of latest date vs. N days earlier drops by at least
       `drop_pct_threshold` percentage points, OR
    2. (Optional) Overall tier downgrades (SAFE → WARNING, WARNING → CRITICAL,
       SAFE → CRITICAL)

    Returns dict with:
    - drop_triggered: bool
    - drop_percentage_points: float (0 if no drop)
    - drop_percentage: Fraction (the overall % as of latest date)
    - previous_percentage: Fraction (the overall % N days earlier)
    - tier_downgrade: Optional[str] (if applicable)
    """
    # Get all records for this student, sorted by date
    student_records = [r for r in records if r["student_id"] == student_id]
    if not student_records:
        return {
            "drop_triggered": False,
            "drop_percentage_points": 0.0,
            "drop_percentage": Fraction(0, 1),
            "previous_percentage": Fraction(0, 1),
            "tier_downgrade": None,
        }

    # Sort by date
    student_records.sort(key=lambda r: r["date"])

    # Compute overall percentage per date using weighted mean
    # overall % = ΣA / ΣT across subjects (weighted), NOT mean of subject percentages
    dates_pct: list[tuple[str, Fraction]] = []  # (date_str, overall_pct)

    # Process records in order, grouping by date
    date_groups: dict[str, list[dict[str, str]]] = defaultdict(list)
    for r in student_records:
        date_groups[r["date"]].append(r)

    for date_str in sorted(date_groups.keys()):
        group = date_groups[date_str]
        # Group by subject within the date
        subject_attended: dict[str, int] = defaultdict(int)
        subject_held: dict[str, int] = defaultdict(int)
        for r in group:
            status = r["status"]
            if status == "P" or status == "OD":
                subject_attended[r["subject_code"]] += 1
            # OD counts as present, ML default excluded (handled elsewhere)
            subject_held[r["subject_code"]] += 1

        # Compute overall % for this date: ΣA / ΣT across subjects
        subject_stats: list[tuple[int, int]] = [
            (subject_attended[sc], subject_held[sc]) for sc in subject_held
        ] if subject_held else []
        if subject_stats:
            pct = overall_pct(subject_stats)
        else:
            pct = Fraction(0, 1)
        dates_pct.append((date_str, pct))

    if len(dates_pct) < 2:
        return {
            "drop_triggered": False,
            "drop_percentage_points": 0.0,
            "drop_percentage": dates_pct[0][1] if dates_pct else Fraction(0, 1),
            "previous_percentage": Fraction(0, 1),
            "tier_downgrade": None,
        }

    # Get percentage as of latest date
    latest_date_str, latest_pct = dates_pct[-1]
    # Get percentage as of drop_days earlier
    # Find the date that is drop_days before latest
    latest_dt = date.fromisoformat(latest_date_str)
    earlier_dt = latest_dt - timedelta(days=drop_days)
    # Find the closest date to earlier_dt in our data
    previous_pct = Fraction(0, 1)
    for date_str, pct in dates_pct:
        dt = date.fromisoformat(date_str)
        if dt <= earlier_dt:
            previous_pct = pct  # Take the last one before or on the earlier date

    # Calculate percentage point drop
    pct_drop = latest_pct - previous_pct
    drop_pp = float(pct_drop.numerator) / float(pct_drop.denominator) * 100  # percentage points

    # Check tier downgrade
    tier_downgrade: str | None = None
    if tier_downgrade_trigger:
        latest_tier = tier_from_pct(latest_pct)
        previous_tier = tier_from_pct(previous_pct)
        tier_order: dict[str, int] = {"SAFE": 0, "WARNING": 1, "CRITICAL": 2}
        if tier_order[latest_tier] > tier_order[previous_tier]:
            # Find which tier was crossed
            if latest_tier == "CRITICAL" and previous_tier != "CRITICAL":
                tier_downgrade = "SAFE → CRITICAL or worse"
            elif latest_tier == "WARNING" and previous_tier == "SAFE":
                tier_downgrade = "SAFE → WARNING"
            else:
                # General case: find the worst downgrade
                downgrades = []
                for tier_name, tier_rank in tier_order.items():
                    if tier_rank < tier_order[latest_tier] and tier_rank >= tier_order[previous_tier]:
                        downgrades.append(tier_name)
                if downgrades:
                    tier_downgrade = f"→ {', '.join(downgrades)}"

    # Determine if drop is triggered
    drop_triggered = drop_pp >= float(drop_pct_threshold) or tier_downgrade is not None

    return {
        "drop_triggered": drop_triggered,
        "drop_percentage_points": round(drop_pp, 1),
        "drop_percentage": latest_pct,
        "previous_percentage": previous_pct,
        "tier_downgrade": tier_downgrade,
    }


# ──────────────────────────────────────────────────────────────────────
# Trend analysis
# ──────────────────────────────────────────────────────────────────────

def compute_trend(
    records: list[dict[str, str]], student_id: str, window: int = 4
) -> dict[str, Any]:
    """Compute attendance trend for a student over rolling windows.

    Returns:
    - trend: "improving", "declining", or "stable"
    - pct_change: percentage point change over the window
    - dates_pct: list of (date, pct) tuples
    """
    student_records = [r for r in records if r["student_id"] == student_id]
    if not student_records:
        return {"trend": "stable", "pct_change": 0.0, "dates_pct": []}

    # Sort by date and compute per-date overall %
    student_records.sort(key=lambda r: r["date"])

    date_groups: dict[str, list[dict[str, str]]] = defaultdict(list)
    for r in student_records:
        date_groups[r["date"]].append(r)

    dates_pct: list[tuple[str, float]] = []
    for date_str in sorted(date_groups.keys()):
        group = date_groups[date_str]
        subject_attended: dict[str, int] = defaultdict(int)
        subject_held: dict[str, int] = defaultdict(int)
        for r in group:
            status = r["status"]
            if status == "P" or status == "OD":
                subject_attended[r["subject_code"]] += 1
            subject_held[r["subject_code"]] += 1

        subject_stats: list[tuple[int, int]] = [
            (subject_attended[sc], subject_held[sc]) for sc in subject_held
        ] if subject_held else []
        if subject_stats:
            pct = float(overall_pct(subject_stats) * 100)
        else:
            pct = 0.0
        dates_pct.append((date_str, pct))

    if len(dates_pct) < window:
        return {"trend": "stable", "pct_change": 0.0, "dates_pct": dates_pct}

    # Compare first window vs last window
    first_window = dates_pct[:window]
    last_window = dates_pct[-window:]

    first_avg = sum(p for _, p in first_window) / len(first_window)
    last_avg = sum(p for _, p in last_window) / len(last_window)

    pct_change = last_avg - first_avg

    if pct_change > 5:
        trend = "improving"
    elif pct_change < -5:
        trend = "declining"
    else:
        trend = "stable"

    return {
        "trend": trend,
        "pct_change": round(pct_change, 1),
        "dates_pct": dates_pct,
    }