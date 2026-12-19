"""Red Line Service layer — pure functions, no I/O, no printing, no argparse.

All functions return dataclasses/dicts — the GUI (or CLI) handles display.
This file is the single source of truth for domain logic; neither GUI nor CLI
reimplement tier/bunk/recovery math.
"""

from __future__ import annotations

from collections import defaultdict
from datetime import date, timedelta
from fractions import Fraction
from typing import Any, Dict, List, Optional, Set, Tuple

from .calc import (
    Fraction,
    Tier,
    bunks_remaining,
    classes_to_recover,
    overall_pct,
    overall_tier,
    pct_attended,
    tier_from_pct,
)
from .models import (
    Alert,
    AlertType,
    AlertPriority,
    Session,
    Record,
    StudentRecord,
    SubjectStats,
)
from .state import State


# ──────────────────────────────────────────────────────────────────────
# Config & Dataset
# ──────────────────────────────────────────────────────────────────────

DEFAULT_THRESHOLD: Fraction = Fraction(3, 4)  # 75%

# Column mapping defaults (can be overridden in attendguard.toml)
DEFAULT_COLUMN_MAPPING: dict[str, str] = {
    "date": "date",
    "period": "period",
    "subject_code": "subject_code",
    "subject_name": "subject_name",
    "student_id": "student_id",
    "student_name": "student_name",
    "status": "status",
}


def load_dataset(path: str, config_path: str | None = None) -> dict[str, Any]:
    """Load and validate a CSV attendance file.

    Returns a dict with keys:
      - valid: list[dict] of validated row dicts
      - errors: list[dict] of validation errors {row_number, message}
      - config: dict of loaded config (threshold, column mapping, etc.)
      - raw_totals: int — total rows in file
    """
    from .ingest import stream_csv

    valid, errors = stream_csv(path)

    # Build config
    config: dict[str, Any] = {
        "threshold": DEFAULT_THRESHOLD,
        "column_mapping": dict(DEFAULT_COLUMN_MAPPING),
        "od_counts_as": "excluded",
        "ml_counts_as": "excluded",
    }

    # Try to load user config if it exists
    import os
    import tomllib

    user_config_path = config_path or "attendguard.toml"
    if os.path.exists(user_config_path):
        with open(user_config_path, "rb") as f:
            user_cfg = tomllib.load(f)
        # Merge user config defaults
        if "threshold" in user_cfg:
            threshold_str = user_cfg["threshold"]
            config["threshold"] = _parse_fraction(str(threshold_str))
        if "od_counts_as" in user_cfg:
            config["od_counts_as"] = user_cfg["od_counts_as"]
        if "ml_counts_as" in user_cfg:
            config["ml_counts_as"] = user_cfg["ml_counts_as"]
        if "column_mapping" in user_cfg:
            config["column_mapping"] = {
                k: user_cfg["column_mapping"][k] for k in DEFAULT_COLUMN_MAPPING if k in user_cfg["column_mapping"]
            }

    return {
        "valid": valid,
        "errors": errors,
        "config": config,
        "raw_totals": len(valid) + len(errors),
    }


def _parse_fraction(s: str) -> Fraction:
    """Parse a fraction string like '3/4', '75%', '75', or '0.75'."""
    s = s.strip()
    if s.endswith("%"):
        return Fraction(int(s[:-1]), 100)
    if "/" in s:
        numerator, denominator = s.split("/")
        return Fraction(int(numerator), int(denominator))
    try:
        return Fraction(float(s))
    except ValueError:
        return Fraction(3, 4)  # default


def validate(ds: dict[str, Any], threshold: Fraction | None = None) -> dict[str, Any]:
    """Validate/process a dataset dict (return from load_dataset).

    Returns dict with:
      - valid: list of valid row dicts (with computed fields added)
      - errors: list of error dicts
      - summary: dict of summary statistics
    """
    threshold = threshold or ds["config"]["threshold"]
    valid_rows: List[dict[str, Any]] = []
    errors: List[dict[str, Any]] = []
    subject_stats: dict[str, dict[str, int]] = defaultdict(lambda: {"attended": 0, "total": 0, "absent": 0})
    student_overall: dict[str, dict[str, int]] = defaultdict(lambda: {"attended": 0, "total": 0, "absent": 0})

    for row in ds["valid"]:
        mapping = ds["config"].get("column_mapping", DEFAULT_COLUMN_MAPPING)
        date_str = row.get(mapping.get("date", "date"), "")
        period = row.get(mapping.get("period", "period"), "")
        subject_code = row.get(mapping.get("subject_code", "subject_code"), "")
        subject_name = row.get(mapping.get("subject_name", "subject_name"), "")
        student_id = row.get(mapping.get("student_id", "student_id"), "")
        student_name = row.get(mapping.get("student_name", "student_name"), "")
        status = row.get(mapping.get("status", "status"), "P")

        # Validate date
        try:
            from datetime import datetime

            parsed_date = datetime.strptime(str(date_str), "%Y-%m-%d").date()
        except (ValueError, TypeError):
            errors.append({"row_number": row.get("_row_num", 0), "message": f"Invalid date: {date_str}"})
            continue

        # Validate status
        if status not in ("P", "A", "OD", "ML"):
            errors.append({"row_number": row.get("_row_num", 0), "message": f"Unknown status: {status}"})
            continue

        # Count per subject
        subject_stats[subject_code]["total"] += 1
        if status in ("A", "ML"):
            subject_stats[subject_code]["absent"] += 1
        if status in ("P", "OD"):
            subject_stats[subject_code]["attended"] += 1

        # Count per student
        student_overall[student_id]["total"] += 1
        if status in ("A", "ML"):
            student_overall[student_id]["absent"] += 1
        if status in ("P", "OD"):
            student_overall[student_id]["attended"] += 1

        # Compute per-subject percentage
        stats = subject_stats[subject_code]
        pct = pct_attended(stats["attended"], stats["total"]) if stats["total"] > 0 else Fraction(0, 1)
        tier = tier_from_pct(pct)

        valid_rows.append({
            "student_id": student_id,
            "student_name": student_name,
            "date": str(date_str),
            "period": period,
            "subject_code": subject_code,
            "subject_name": subject_name,
            "status": status,
            "attended": stats["attended"],
            "total": stats["total"],
            "pct": pct,
            "tier": tier,
        })

    # Build summary
    total_students = len(set(r["student_id"] for r in valid_rows))
    total_subjects = len(set(r["subject_code"] for r in valid_rows))
    tier_counts: dict[str, int] = {"SAFE": 0, "WARNING": 0, "CRITICAL": 0}
    for r in valid_rows:
        tier_counts[r["tier"]] = tier_counts.get(r["tier"], 0) + 1

    overall_attended = sum(r["attended"] for r in valid_rows)
    overall_total = sum(r["total"] for r in valid_rows)
    overall_pct_value = overall_pct([(r["attended"], r["total"]) for r in valid_rows]) if valid_rows else Fraction(0, 1)
    overall_tier_value = overall_tier(overall_pct_value, [r["tier"] for r in valid_rows])

    summary = {
        "total_students": total_students,
        "total_rows": len(valid_rows),
        "tier_counts": tier_counts,
        "overall_pct": overall_pct_value,
        "overall_tier": overall_tier_value,
        "subject_count": total_subjects,
    }

    return {
        "valid": valid_rows,
        "errors": errors,
        "summary": summary,
    }


def audit(ds: dict[str, Any], filters: dict[str, Any] | None = None) -> dict[str, Any]:
    """Run audit on a dataset, returning per-stat table sorted by risk.

    Returns dict with:
      - table: list of per-student-per-subject rows sorted by tier (worst first)
      - summary: dict of summary counts per tier
      - overall: dict with overall pct and tier
    """
    valid = ds["valid"]
    config = ds["config"]
    threshold = _parse_fraction(str(config["threshold"])) if isinstance(config["threshold"], str) else config["threshold"]

    if filters is None:
        filters = {}

    subject_filter = filters.get("subject")
    tier_filter = filters.get("tier")

    # Compute per-student, per-subject stats from valid rows
    subject_stats: dict[str, dict[str, int]] = defaultdict(lambda: {"attended": 0, "total": 0, "absent": 0})
    student_overall: dict[str, dict[str, int]] = defaultdict(lambda: {"attended": 0, "total": 0, "absent": 0})

    for row in valid:
        subj = row["subject_code"]
        stat = subject_stats[subj]
        stat["total"] += 1
        if row["status"] in ("A", "ML"):
            stat["absent"] += 1
        if row["status"] in ("P", "OD"):
            stat["attended"] += 1

        stud = row["student_id"]
        stud_stat = student_overall[stud]
        stud_stat["total"] += 1
        if row["status"] in ("A", "ML"):
            stud_stat["absent"] += 1
        if row["status"] in ("P", "OD"):
            stud_stat["attended"] += 1

    # Build table rows
    table_rows: List[dict[str, Any]] = []
    for subj, stats in subject_stats.items():
        pct = overall_pct([(stats["attended"], stats["total"])]) if stats["total"] > 0 else Fraction(0, 1)
        tier = tier_from_pct(pct)
        bunks = bunks_remaining(stats["attended"], stats["total"])
        recovery = classes_to_recover(stats["attended"], stats["total"])

        table_rows.append({
            "subject_code": subj,
            "subject_name": subj,
            "attended": stats["attended"],
            "total": stats["total"],
            "pct": pct,
            "tier": tier,
            "bunks": bunks,
            "recovery": recovery,
        })

    # Sort by tier worst first: CRITICAL > WARNING > SAFE
    tier_order: dict[str, int] = {"SAFE": 0, "WARNING": 1, "CRITICAL": 2}
    table_rows.sort(key=lambda r: tier_order.get(r["tier"], 99))

    # Compute overall
    total_attended = sum(s["attended"] for s in subject_stats.values()) if subject_stats else 0
    total_held = sum(s["total"] for s in subject_stats.values()) if subject_stats else 0
    overall_pct_value = overall_pct([(s["attended"], s["total"]) for s in subject_stats.values()]) if subject_stats else Fraction(0, 1)
    # Collect subject tiers from table_rows
    subject_tiers = [r["tier"] for r in table_rows if r.get("tier")]  # type: ignore
    overall_tier_value = overall_tier(overall_pct_value, subject_tiers) if subject_tiers else "SAFE"

    # Count per tier from table rows
    tier_counts: dict[str, int] = {"SAFE": 0, "WARNING": 0, "CRITICAL": 0}
    for row in table_rows:
        tier_counts[row["tier"]] = tier_counts.get(row["tier"], 0) + 1

    return {
        "table": table_rows,
        "summary": {"tier_counts": tier_counts, "total_students": len(set(r["student_id"] for r in valid)) if valid else 0},
        "overall": {"pct": overall_pct_value, "tier": overall_tier_value, "total_attended": total_attended, "total_held": total_held},
    }


def student_detail(ds: dict[str, Any], student_id: str) -> dict[str, Any]:
    """Per-student breakdown across all subjects.

    Returns dict with:
      - student_id, student_name
      - subjects: dict[subject_code -> {attended, total, pct, tier, bunks, recovery}]
      - overall_attended, overall_total, overall_pct, overall_tier
      - worst_subjects: list of subject_codes whose tier matches overall tier
    """
    valid = ds["valid"]

    # Find student records
    student_records = [r for r in valid if r["student_id"] == student_id]
    if not student_records:
        return {
            "student_id": student_id,
            "student_name": "",
            "subjects": {},
            "overall_attended": 0,
            "overall_total": 0,
            "overall_pct": Fraction(0, 1),
            "overall_tier": "SAFE",
            "worst_subjects": [],
        }

    student_name = student_records[0]["student_name"]

    # Group by subject
    subjects: dict[str, dict[str, int]] = defaultdict(lambda: {"attended": 0, "total": 0})
    for r in student_records:
        subj = r["subject_code"]
        subjects[subj]["total"] += 1
        if r["status"] in ("A", "ML"):
            subjects[subj]["absent_ct"] = subjects[subj].get("absent_ct", 0) + 1  # noqa: E712  # noqa: SIM112
        if r["status"] in ("P", "OD"):
            subjects[subj]["attended"] += 1

    # Compute per-subject stats
    subjects_out: dict[str, dict[str, Any]] = {}
    for subj, stats in subjects.items():
        attended = stats.get("attended", 0)
        total = stats["total"]
        pct = overall_pct([(attended, total)]) if total > 0 else Fraction(0, 1)
        tier = tier_from_pct(pct)
        bunks = bunks_remaining(attended, total)
        recovery = classes_to_recover(attended, total)
        subjects_out[subj] = {
            "attended": attended,
            "total": total,
            "pct": pct,
            "tier": tier,
            "bunks": bunks,
            "recovery": recovery,
        }

    # Compute overall
    overall_attended = sum(s.get("attended", 0) for s in subjects_out.values())
    overall_total = sum(s.get("total", 0) for s in subjects_out.values())
    overall_pct_value = overall_pct([(s.get("attended", 0), s.get("total", 1)) for s in subjects_out.values()]) if subjects_out else Fraction(0, 1)
    # Collect subject tiers for overall_tier function
    subject_tiers = [sstats["tier"] for sstats in subjects_out.values() if sstats.get("tier")]
    overall_tier_result = overall_tier(overall_pct_value, subject_tiers) if subject_tiers else ("SAFE", [])
    overall_tier_value = overall_tier_result[0]  # first element is the tier string

    # Worst subjects: those whose tier matches overall tier
    tier_order: dict[str, int] = {"SAFE": 0, "WARNING": 1, "CRITICAL": 2}
    target_rank = tier_order.get(overall_tier_value, 0)
    worst_subjects: List[str] = []
    for subj, sstats in subjects_out.items():
        if tier_order.get(sstats["tier"], 99) >= target_rank and overall_tier_value != "SAFE":
            worst_subjects.append(subj)

    return {
        "student_id": student_id,
        "student_name": student_name,
        "subjects": subjects_out,
        "overall_attended": overall_attended,
        "overall_total": overall_total,
        "overall_pct": overall_pct_value,
        "overall_tier": overall_tier_value,
        "worst_subjects": worst_subjects,
    }


def scan_alerts(ds: dict[str, Any], threshold: Fraction | None = None) -> List[dict[str, Any]]:
    """Run the alert engine on a dataset, returning proposed alerts (no sending).

    Returns list of alert dicts with keys:
      - student_id, student_name, alert_type, priority, tier, message,
      - fingerprint, bunks, recovery, subject_code, drop_pct, drop_percentage_points,
      - streak_end, streak_length (for LONG_LEAVE)
    """
    threshold = threshold or ds["config"]["threshold"]
    valid = ds["valid"]
    alerts: List[dict[str, Any]] = []

    # 1. TIER_WARNING / TIER_CRITICAL per subject
    # Build per-subject per-student stats
    student_subject_stats: dict[str, dict[str, dict[str, int]]] = defaultdict(lambda: defaultdict(lambda: {"attended": 0, "total": 0}))
    for row in valid:
        sid = row["student_id"]
        subj = row["subject_code"]
        status = row["status"]
        student_subject_stats[sid][subj]["total"] += 1
        if status in ("P", "OD"):
            student_subject_stats[sid][subj]["attended"] += 1

    for sid, subjects in student_subject_stats.items():
        for subj, stats in subjects.items():
            attended = stats["attended"]
            total = stats["total"]
            pct = overall_pct([(attended, total)]) if total > 0 else Fraction(0, 1)
            tier = tier_from_pct(pct)

            if Fraction(65, 100) <= pct < threshold:
                trigger = f"{subj}|{pct}|{total - attended} absent out of {total}"
                fingerprint = _fingerprint(sid, AlertType.TIER_WARNING, trigger)
                alerts.append({
                    "student_id": sid,
                    "student_name": "",
                    "alert_type": AlertType.TIER_WARNING,
                    "priority": AlertPriority.LOW,
                    "tier": tier,
                    "message": "",
                    "fingerprint": fingerprint,
                    "bunks": bunks_remaining(attended, total),
                    "recovery": classes_to_recover(attended, total),
                    "subject_code": subj,
                    "drop_pct": Fraction(0, 1),
                    "drop_percentage_points": 0.0,
                    "streak_end": "",
                    "streak_length": 0,
                })
            elif pct < Fraction(65, 100):
                trigger = f"{subj}|{pct}|{total - attended} absent out of {total}"
                fingerprint = _fingerprint(sid, AlertType.TIER_CRITICAL, trigger)
                alerts.append({
                    "student_id": sid,
                    "student_name": "",
                    "alert_type": AlertType.TIER_CRITICAL,
                    "priority": AlertPriority.HIGH,
                    "tier": tier,
                    "message": "",
                    "fingerprint": fingerprint,
                    "bunks": bunks_remaining(attended, total),
                    "recovery": classes_to_recover(attended, total),
                    "subject_code": subj,
                    "drop_pct": Fraction(0, 1),
                    "drop_percentage_points": 0.0,
                    "streak_end": "",
                    "streak_length": 0,
                })

    # 2. SUDDEN_DROP: compare overall % latest vs. N days earlier
    from datetime import date as dte, timedelta

    # Group records by student and date
    student_dates: dict[str, dict[str, list[dict[str, any]]]] = defaultdict(lambda: defaultdict(list))
    for row in valid:
        sid = row["student_id"]
        date_str = row["date"]
        student_dates[sid][date_str].append(row)

    for sid, dates in student_dates.items():
        sorted_dates = sorted(dates.keys())
        if len(sorted_dates) < 2:
            continue

        # Compute overall % per date (weighted across subjects)
        date_pcts: List[Tuple[str, Fraction]] = []
        for d in sorted_dates:
            group = dates[d]
            subject_attended_sum = 0
            subject_held_sum = 0
            for r in group:
                subj_code = r["subject_code"]
                status = r["status"]
                if status in ("P", "OD"):
                    subject_attended_sum += 1
                subject_held_sum += 1

            total_attended = subject_attended_sum
            total_held = subject_held_sum
            pct = overall_pct([(total_attended, total_held)]) if total_held > 0 else Fraction(0, 1)
            date_pcts.append((d, pct))

        if len(date_pcts) < 2:
            continue

        # Latest percentage
        latest_date, latest_pct = date_pcts[-1]

        # Earlier percentage (7 days before)
        try:
            latest_dt = dte.fromisoformat(latest_date)
            earlier_dt = latest_dt - timedelta(days=7)
            earlier_date = earlier_dt.isoformat()
        except (ValueError, TypeError):
            earlier_date = ""
            earlier_pct = Fraction(0, 1)

        # Find closest date to earlier_dt
        previous_pct = Fraction(0, 1)
        for dp_date, dp_pct in date_pcts:
            try:
                dt = dte.fromisoformat(dp_date)
                if dt <= dte.fromisoformat(earlier_date) if earlier_date else False:
                    previous_pct = dp_pct
            except (ValueError, TypeError):
                continue

        # Calculate drop
        pct_drop = latest_pct - previous_pct
        drop_pp = float(pct_drop.numerator) / float(pct_drop.denominator) * 100

        # Tier info
        latest_tier = tier_from_pct(latest_pct)
        previous_tier = tier_from_pct(previous_pct)

        # Trigger: drop >= 5pp OR tier downgrade
        drop_triggered = drop_pp >= float(Fraction(5, 10)) or latest_tier != previous_tier

        if drop_triggered:
            trigger = f"overall|{latest_pct}|{previous_pct}|{latest_date}|{earlier_date}"
            fingerprint = _fingerprint(sid, AlertType.SUDDEN_DROP, trigger)
            alerts.append({
                "student_id": sid,
                "student_name": "",
                "alert_type": AlertType.SUDDEN_DROP,
                "priority": AlertPriority.MEDIUM,
                "tier": latest_tier,
                "message": "",
                "fingerprint": fingerprint,
                "bunks": bunks_remaining(0, 0),
                "recovery": classes_to_recover(0, 0),
                "subject_code": "",
                "drop_pct": latest_pct,
                "drop_percentage_points": round(drop_pp, 1),
                "streak_end": "",
                "streak_length": 0,
            })

    # 3. LONG_LEAVE: consecutive working days absent >= 3
    from .analytics import compute_streaks

    for sid, _ in student_dates.items():
        streaks_result = compute_streaks(valid, sid, streak_minimum=3)
        if streaks_result["active_streak"] and streaks_result["active_streak"]["length"] >= 3:
            streak = streaks_result["active_streak"]
            trigger = f"streak|{streak['length']}|{len(streaks_result['past_streaks'])}"
            fingerprint = _fingerprint(sid, AlertType.LONG_LEAVE, trigger)
            alerts.append({
                "student_id": sid,
                "student_name": "",
                "alert_type": AlertType.LONG_LEAVE,
                "priority": AlertPriority.HIGH,
                "tier": "CRITICAL",
                "message": "",
                "fingerprint": fingerprint,
                "bunks": bunks_remaining(0, 0),
                "recovery": classes_to_recover(0, 0),
                "subject_code": "",
                "drop_pct": Fraction(0, 1),
                "drop_percentage_points": 0.0,
                "streak_end": streak.get("end", ""),
                "streak_length": streak.get("length", 0),
            })

    # Sort by priority (worst first: HIGH > MEDIUM > LOW)
    # Note: TIER_CRITICAL and LONG_LEAVE both map to HIGH priority
    priority_order = {
        AlertPriority.HIGH: 0,
        AlertPriority.MEDIUM: 1,
        AlertPriority.LOW: 2,
    }
    alerts.sort(key=lambda a: priority_order.get(a["priority"], 99))

    return alerts


def _fingerprint(student_id: str, alert_type: AlertType, trigger_details: str) -> str:
    """Generate HMAC-SHA256 fingerprint for alert idempotency."""
    import hashlib
    import hmac
    from attendguard.state import State

    state = State()
    secret = state.secret
    message = f"{student_id}|{alert_type}|{trigger_details}"
    return hmac.new(secret.encode("utf-8"), message.encode("utf-8"), hashlib.sha256).hexdigest()


def send_alerts(ds: dict[str, Any], channel: str = "console", send: bool = False) -> dict[str, Any]:
    """Send pending alerts; returns result dict.

    Returns dict with:
      - sent: count of successfully sent alerts
      - skipped: count of duplicate (fingerprint) alerts
      - failed: count of failed sends
      - results: list of {student_id, alert_type, result, fingerprint}
    """
    from .notifiers import ConsoleNotifier, SMSLogNotifier, NtfyNotifier

    alerts = scan_alerts(ds)
    state = State()

    sent = 0
    skipped = 0
    failed = 0
    results: List[dict[str, Any]] = []

    for alert in alerts:
        fingerprint = alert["fingerprint"]

        # Idempotency check
        if state.fingerprint_exists(fingerprint):
            skipped += 1
            results.append({**alert, "result": "skipped_duplicate"})
            continue

        # Send based on channel
        if channel == "console":
            notifier = ConsoleNotifier()
        elif channel == "sms-log":
            notifier = SMSLogNotifier()
        elif channel == "ntfy":
            try:
                notifier = NtfyNotifier()
            except ValueError:
                failed += 1
                results.append({**alert, "result": "failed_ntfy_no_secret"})
                continue
        else:
            notifier = ConsoleNotifier()
            skipped += 1
            results.append({**alert, "result": "skipped_unknown_channel"})
            continue

        if send:
            try:
                notifier.send(alert.__dict__ if hasattr(alert, '__dict__') else str(alert))
                state.record_sent(alert.__dict__ if hasattr(alert, '__dict__') else {}, channel)
                sent += 1
                results.append({**alert, "result": "sent"})
            except Exception as e:
                failed += 1
                results.append({**alert, "result": f"failed:{str(e)[:50]}"})
        else:
            # Dry run: just show what would be sent
            results.append({**alert, "result": "would_send"})

    return {
        "sent": sent,
        "skipped": skipped,
        "failed": failed,
        "results": results,
    }


def alert_history(student_id: str, state: State | None = None) -> List[dict[str, Any]]:
    """Get sent alerts history for a student."""
    if state is None:
        state = State()
    return state.history_for_student(student_id)


def simulate(ds: dict[str, Any], student_id: str, attend: int, skip: int) -> dict[str, Any]:
    """What-if projection: attending N additional classes, skipping M.

    Returns dict with:
      - student_id, projected_pct, projected_tier, 
      - current_pct, current_tier, adjustment
    """
    from .calc import Fraction

    detail = student_detail(ds, student_id)
    if not detail["subjects"]:
        return {
            "student_id": student_id,
            "projected_pct": Fraction(0, 1),
            "projected_tier": "SAFE",
            "current_pct": Fraction(0, 1),
            "current_tier": "SAFE",
            "adjustment": 0,
        }

    current_pct = detail["overall_pct"]
    current_tier = detail["overall_tier"]

    # Compute projected overall: add 'attend' attended, 'skip' total
    new_attended = detail["overall_attended"] + attend
    new_total = detail["overall_total"] + skip

    if new_total == 0:
        projected_pct = Fraction(0, 1)
    else:
        projected_pct = overall_pct([(new_attended, new_total)])

    # Collect subject tiers for overall_tier function
    proj_subject_tiers = [sstats["tier"] for sstats in detail["subjects"].values() if sstats.get("tier")]
    projected_tier_result = overall_tier(projected_pct, proj_subject_tiers) if proj_subject_tiers else ("SAFE", [])
    projected_tier = projected_tier_result[0]  # first element is the tier string

    adjustment = projected_pct - current_pct

    return {
        "student_id": student_id,
        "current_pct": current_pct,
        "current_tier": current_tier,
        "projected_pct": projected_pct,
        "projected_tier": projected_tier,
        "adjustment": adjustment,
    }


def export(ds: dict[str, Any], fmt: str = "csv", path: str | None = None) -> str:
    """Export dataset to a file.

    Returns the path written.
    """
    import os
    from datetime import datetime

    if path is None:
        path = f"attendguard_export_{datetime.now().strftime('%Y%m%d_%H%M%S')}.{fmt}"

    valid = ds["valid"]

    if fmt == "csv":
        import csv
        with open(path, "w", newline="") as f:
            writer = csv.writer(f)
            writer.writerow(["student_id", "student_name", "date", "period", "subject_code", "subject_name", "status", "attended", "total", "pct", "tier"])
            for row in valid:
                writer.writerow([
                    row["student_id"],
                    row["student_name"],
                    row["date"],
                    row["period"],
                    row["subject_code"],
                    row["subject_name"],
                    row["status"],
                    row["attended"],
                    row["total"],
                    float(row["pct"]) if isinstance(row["pct"], Fraction) else row["pct"],
                    row["tier"],
                ])
    elif fmt == "json":
        import json
        with open(path, "w") as f:
            json.dump({
                "valid": valid,
                "exported_at": datetime.now().isoformat(),
            }, f, default=lambda o: o.numerator / o.denominator if isinstance(o, Fraction) else o)
    elif fmt == "html":
        html_lines = [
            "<!DOCTYPE html>",
            "<html>",
            "<head><meta charset=\"utf-8\"><title>AttendGuard Export</title></head>",
            "<body><h1>AttendGuard Export</h1>",
            f"<p>Exported: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}</p>",
            "<table border=\"1\">",
            "<tr><th>Student ID</th><th>Name</th><th>Date</th><th>Period</th><th>Subject</th><th>Status</th><th>Attended</th><th>Total</th><th>%</th><th>Tier</th></tr>",
        ]
        for row in valid:
            html_lines.append(
                f"<tr><td>{row['student_id']}</td>"
                f"<td>{row['student_name']}</td>"
                f"<td>{row['date']}</td>"
                f"<td>{row['period']}</td>"
                f"<td>{row['subject_code']}</td>"
                f"<td>{row['status']}</td>"
                f"<td>{row['attended']}</td>"
                f"<td>{row['total']}</td>"
                f"<td>{float(row['pct']) if isinstance(row['pct'], Fraction) else row['pct']}</td>"
                f"<td>{row['tier']}</td></tr>"
            )
        html_lines += [
            "</table>",
            "</body>",
            "</html>"
        ]
        with open(path, "w") as f:
            f.write("\n".join(html_lines))

    return path