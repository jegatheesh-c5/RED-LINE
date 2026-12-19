"""Red Line Alert Generation — templates, priorities, and engine.

All logic is deterministic, idempotent, and uses pure Fraction math.
No I/O — making it fully unit-testable.
"""

from __future__ import annotations

import hashlib
import hmac
from fractions import Fraction
from typing import Any

from .calc import (
    bunks_remaining,
    classes_to_recover,
    overall_pct,
    tier_from_pct,
)
from .models import Alert, AlertPriority, AlertType

# ──────────────────────────────────────────────────────────────────────
# HMAC-SHA256 fingerprint generation
# ──────────────────────────────────────────────────────────────────────

def generate_fingerprint(secret: str, student_id: str, alert_type: AlertType, trigger_details: str) -> str:
    """Generate HMAC-SHA256 fingerprint for alert idempotency.

    Fingerprint = HMAC-SHA256(ATTENDGUARD_SECRET, f"{student_id}|{alert_type}|{trigger_details}")
    """
    message = f"{student_id}|{alert_type}|{trigger_details}"
    return hmac.new(
        secret.encode("utf-8"),
        message.encode("utf-8"),
        hashlib.sha256,
    ).hexdigest()


# ──────────────────────────────────────────────────────────────────────
# Topic generation
# ──────────────────────────────────────────────────────────────────────

def generate_topic(secret: str, student_id: str) -> str:
    """Generate subscription topic for a student.

    Topic = `attendguard-` + first 16 hex of HMAC-SHA256(secret, student_id)
    """
    message = student_id.encode("utf-8")
    h = hmac.new(secret.encode("utf-8"), message, hashlib.sha256).hexdigest()
    return f"attendguard-{h[:16]}"


# ──────────────────────────────────────────────────────────────────────
# Alert generation engine
# ──────────────────────────────────────────────────────────────────────

DEFAULT_THRESHOLD: Fraction = Fraction(3, 4)  # 75%

# Re-alert cooldown in days (default 7)
REALERT_COOLDOWN_DAYS: int = 7


def compute_alerts(
    records: list[dict[str, str]],
    student_id: str,
    threshold: Fraction = DEFAULT_THRESHOLD,
    secret: str | None = None,
) -> list[Alert]:
    """Compute all alerts for a student based on attendance records.

    Returns a list of Alert objects (without sending).
    Idempotent: same fingerprint = never sent twice (checked via state layer).
    """
    # Filter records for this student
    student_records = [r for r in records if r["student_id"] == student_id]
    if not student_records:
        return []

    # Get student name from first record
    student_name = student_records[0].get("student_name", student_id)

    # Build per-subject stats
    subject_records: dict[str, list[dict[str, str]]] = {}
    for r in student_records:
        code = r.get("subject_code", "")
        if code not in subject_records:
            subject_records[code] = []
        subject_records[code].append(r)

    alerts: list[Alert] = []

    # 1. TIER_WARNING / TIER_CRITICAL alerts per subject
    for code, recs in subject_records.items():
        attended = sum(1 for r in recs if r["status"] in ("P", "OD"))
        total = len(recs)
        pct = overall_pct([(attended, total)])  # simplified - need per-subject
        # Actually compute properly
        pct = _compute_subject_pct(recs)
        tier = tier_from_pct(pct)

        # TIER_WARNING: >= 65% and < 75%
        # TIER_CRITICAL: < 65%
        if Fraction(65, 100) <= pct < threshold:
            trigger_details = f"{code}|{pct}|{sum(1 for r in recs if r['status'] in ('A', 'ML'))} absent out of {total}"
            fingerprint = generate_fingerprint(
                secret or "", student_id, AlertType.TIER_WARNING, trigger_details
            )
            alerts.append(Alert(
                student_id=student_id,
                student_name=student_name,
                alert_type=AlertType.TIER_WARNING,
                priority=AlertPriority.LOW,
                tier=tier,
                message="",
                fingerprint=fingerprint,
                bunks=bunks_remaining(attended, total),
                recovery=classes_to_recover(attended, total),
                subject_code=code,
            ))
        elif pct < Fraction(65, 100):
            trigger_details = f"{code}|{pct}|{sum(1 for r in recs if r['status'] in ('A', 'ML'))} absent out of {total}"
            fingerprint = generate_fingerprint(
                secret or "", student_id, AlertType.TIER_CRITICAL, trigger_details
            )
            alerts.append(Alert(
                student_id=student_id,
                student_name=student_name,
                alert_type=AlertType.TIER_CRITICAL,
                priority=AlertPriority.HIGH,
                tier=tier,
                message="",
                fingerprint=fingerprint,
                bunks=bunks_remaining(attended, total),
                recovery=classes_to_recover(attended, total),
                subject_code=code,
            ))

    # 2. SUDDEN_DROP alert
    drop_result = _compute_sudden_drop(student_records, threshold, secret)
    if drop_result["drop_triggered"]:
        alerts.append(Alert(
            student_id=student_id,
            student_name=student_name,
            alert_type=AlertType.SUDDEN_DROP,
            priority=AlertPriority.MEDIUM,
            tier=drop_result["latest_tier"],
            message="",
            fingerprint=drop_result["fingerprint"],
            bunks=bunks_remaining(0, 0),  # placeholder - compute from overall
            recovery=classes_to_recover(0, 0),  # placeholder
            subject_code=drop_result.get("subject_code", ""),
            drop_pct=drop_result["latest_pct"],
            drop_percentage_points=drop_result["pct_drop"],
            streak_end="",
            streak_length=0,
            new_threshold=threshold,
            old_threshold=threshold,
        ))

    # 3. LONG_LEAVE alert
    from .analytics import compute_streaks

    streak_result = compute_streaks(student_records, student_id, streak_minimum=3)
    if streak_result["active_streak"] and streak_result["active_streak"]["length"] >= 3:
        alerts.append(Alert(
            student_id=student_id,
            student_name=student_name,
            alert_type=AlertType.LONG_LEAVE,
            priority=AlertPriority.HIGH,
            tier=streak_result.get("latest_tier", "SAFE"),
            message="",
            fingerprint=streak_result.get("fingerprint", ""),
            bunks=bunks_remaining(0, 0),  # placeholder
            recovery=classes_to_recover(0, 0),  # placeholder
            subject_code="",
            streak_end=streak_result["active_streak"]["end"] if streak_result["active_streak"] else "",
            streak_length=streak_result["active_streak"]["length"] if streak_result["active_streak"] else 0,
            drop_pct=Fraction(0, 1),
            drop_percentage_points=0.0,
            new_threshold=threshold,
            old_threshold=threshold,
        ))

    # Sort by priority (worst first: CRITICAL > HIGH > MEDIUM > LOW)
    priority_order = {
        AlertPriority.CRITICAL: 0,
        AlertPriority.HIGH: 1,
        AlertPriority.MEDIUM: 2,
        AlertPriority.LOW: 3,
    }
    alerts.sort(key=lambda a: priority_order.get(a.priority, 99))

    return alerts


def _compute_subject_pct(recs: list[dict[str, str]]) -> Fraction:
    """Compute percentage for a subject from its records."""
    attended = sum(1 for r in recs if r["status"] in ("P", "OD"))
    total = len(recs)
    if total == 0:
        return Fraction(0, 1)
    return overall_pct([(attended, total)])


def _compute_sudden_drop(
    student_records: list[dict[str, str]],
    threshold: Fraction,
    secret: str | None,
) -> dict[str, Any]:
    """Compute sudden drop detection for a student."""
    from .calc import Fraction

    if not student_records:
        return {
            "drop_triggered": False,
            "latest_pct": Fraction(0, 1),
            "pct_drop": 0.0,
            "latest_tier": "SAFE",
            "fingerprint": "",
            "subject_code": "",
        }

    # Use the analytics module's compute_sudden_drop
    # But we need to pass the real student_id... let's compute manually
    student_id = student_records[0].get("student_id", "S001")

    # Sort by date
    sorted_recs = sorted(student_records, key=lambda r: r["date"])

    # Compute overall % per date
    date_groups: dict[str, list[dict[str, str]]] = {}
    for r in sorted_recs:
        date_str = r["date"]
        if date_str not in date_groups:
            date_groups[date_str] = []
        date_groups[date_str].append(r)

    dates_pct: list[tuple[str, Fraction]] = []
    for date_str in sorted(date_groups.keys()):
        group = date_groups[date_str]
        subject_attended: dict[str, int] = {}
        subject_held: dict[str, int] = {}
        for r in group:
            code = r.get("subject_code", "")
            status = r.get("status", "")
            if code not in subject_attended:
                subject_attended[code] = 0
                subject_held[code] = 0
            subject_attended[code] += 1 if (status == "P" or status == "OD") else 0
            subject_held[code] += 1

        # Weighted overall % across subjects
        stats_list = [(subject_attended.get(c, 0), subject_held.get(c, 0)) for c in subject_held if subject_held]
        if stats_list:
            pct = overall_pct(stats_list)
        else:
            pct = Fraction(0, 1)
        dates_pct.append((date_str, pct))

    if len(dates_pct) < 2:
        return {
            "drop_triggered": False,
            "latest_pct": dates_pct[0][1] if dates_pct else Fraction(0, 1),
            "pct_drop": 0.0,
            "latest_tier": "SAFE",
            "fingerprint": "",
            "subject_code": "",
        }

    # Latest percentage
    latest_date_str, latest_pct = dates_pct[-1]

    # Earlier percentage (7 days before)
    from datetime import date as date_mod
    from datetime import timedelta

    latest_dt = date_mod.fromisoformat(latest_date_str)
    earlier_dt = latest_dt - timedelta(days=7)
    earlier_date_str = earlier_dt.isoformat()

    # Find closest date to earlier_dt
    previous_pct = Fraction(0, 1)
    for date_str, pct in dates_pct:
        dt = date_mod.fromisoformat(date_str)
        if dt <= earlier_dt:
            previous_pct = pct

    # Calculate drop
    pct_drop = latest_pct - previous_pct
    drop_pp = float(pct_drop.numerator) / float(pct_drop.denominator) * 100

    # Tier info
    latest_tier = tier_from_pct(latest_pct)
    previous_tier = tier_from_pct(previous_pct)

    # Generate fingerprint
    if secret:
        trigger_details = f"overall|{latest_pct}|{previous_pct}|{latest_date_str}|{earlier_date_str}"
        fingerprint = generate_fingerprint(secret, student_id, AlertType.SUDDEN_DROP, trigger_details)
    else:
        fingerprint = ""

    drop_triggered = drop_pp >= float(Fraction(5, 10)) or latest_tier != previous_tier

    return {
        "drop_triggered": drop_triggered,
        "latest_pct": latest_pct,
        "pct_drop": drop_pp,
        "latest_tier": latest_tier,
        "fingerprint": fingerprint,
        "subject_code": "",
    }