"""
Red Line Attendance Reports — renderers for table, json, csv, html formats.

All renderers work on StudentRecord dataclasses and produce deterministic,
human-/machine-readable output. Editable template strings for message content.
"""

from __future__ import annotations

from fractions import Fraction
from typing import Any

from .calc import pct_display
from .models import StudentRecord

# ──────────────────────────────────────────────────────────────────────
# Report data preparation
# ──────────────────────────────────────────────────────────────────────


def _prepare_student_report(student: StudentRecord, threshold: Fraction = Fraction(3, 4)) -> dict[str, Any]:
    """Prepare data for a student report rendering."""
    overall_pct_val = student.overall_pct
    overall_tier_val = student.overall_tier
    overall_bunks = student.overall_bunks
    overall_recovery = student.overall_recovery

    # Subject details
    subject_rows: list[dict[str, Any]] = []
    for code, stats in sorted(student.subjects.items()):
        subject_rows.append({
            "code": code,
            "name": stats.subject_name,
            "attended": stats.attended,
            "total": stats.total,
            "pct": pct_display(stats.pct),
            "tier": stats.tier,
            "bunks": stats.bunks,
            "recovery": stats.recovery,
        })

    # Subjects causing worst tier
    causing = student.subjects_causing_worst_tier()

    return {
        "student_id": student.student_id,
        "student_name": student.student_name,
        "overall_pct": pct_display(overall_pct_val),
        "overall_tier": overall_tier_val,
        "overall_bunks": overall_bunks,
        "overall_recovery": overall_recovery,
        "subjects_causing_worst": causing,
        "subject_rows": subject_rows,
        "threshold": threshold,
    }


# ──────────────────────────────────────────────────────────────────────
# Table renderer (ASCII)
# ──────────────────────────────────────────────────────────────────────


def render_table(students: list[StudentRecord], threshold: Fraction = Fraction(3, 4)) -> str:
    """Render a class-wide table sorted by risk (worst tier first).

    Output format:
    +----------------+----------+----------+----------+----------+----------+
    | Student ID     | Overall  | Worst sub| Safe bunks| Recover  | Tier     |
    +================+==========+==========+==========+==========+==========+
    | s001           | 75.0%    | MATH101  | 0        | 4        | CRITICAL |
    +----------------+----------+----------+----------+----------+----------+
    Summary: 1 SAFE, 0 WARNING, 1 CRITICAL
    """
    # Sort by risk: CRITICAL > WARNING > SAFE, then by overall pct descending
    tier_rank: dict[str, int] = {"CRITICAL": 0, "WARNING": 1, "SAFE": 2}
    sorted_students = sorted(
        students,
        key=lambda s: (tier_rank.get(s.overall_tier, 99), -float(s.overall_pct)),
    )

    # Column widths (computed dynamically)
    col_widths = {
        "student_name": 14,
        "student_id": 10,
        "overall": 9,
        "worst_sub": 12,
        "safe_bunks": 11,
        "recover": 9,
        "tier": 9,
    }

    # Header
    lines: list[str] = []
    header = (
        f"| {col_widths['student_name']}s | "
        f"{col_widths['student_id']}s | "
        f"{col_widths['overall']}s | "
        f"{col_widths['worst_sub']}s | "
        f"{col_widths['safe_bunks']}s | "
        f"{col_widths['recover']}s | "
        f"{col_widths['tier']}s |"
    )
    lines.append(header)
    lines.append("-" * len(header))

    for s in sorted_students:
        data = _prepare_student_report(s, threshold)
        worst_sub = ", ".join(data["subjects_causing_worst"]) if data["subjects_causing_worst"] else "—"
        row = (
            f"| {data['student_name']:<{col_widths['student_name']}}s | "
            f"{data['student_id']:<{col_widths['student_id']}}s | "
            f"{data['overall_pct']:>{col_widths['overall']}}| "
            f"{worst_sub:<{col_widths['worst_sub']}}s | "
            f"{data['overall_bunks']:>{col_widths['safe_bunks']}d} | "
            f"{data['overall_recovery']:>{col_widths['recover']}d} | "
            f"{data['overall_tier']:>{col_widths['tier']}}|"
        )
        lines.append(row)

    # Summary
    tier_counts: dict[str, int] = {"SAFE": 0, "WARNING": 0, "CRITICAL": 0}
    for s in sorted_students:
        tier_counts[s.overall_tier] = tier_counts.get(s.overall_tier, 0) + 1

    lines.append("-" * len(header))
    summary = (
        f"Summary: {tier_counts['SAFE']} SAFE, "
        f"{tier_counts['WARNING']} WARNING, "
        f"{tier_counts['CRITICAL']} CRITICAL"
    )
    lines.append(summary)

    return "\n".join(lines)


# ──────────────────────────────────────────────────────────────────────
# JSON renderer
# ──────────────────────────────────────────────────────────────────────


def render_json(students: list[StudentRecord], threshold: Fraction = Fraction(3, 4)) -> str:
    """Render class-wide audit as JSON, one record per student."""
    import json

    tier_rank: dict[str, int] = {"CRITICAL": 0, "WARNING": 1, "SAFE": 2}
    sorted_students = sorted(
        students,
        key=lambda s: (tier_rank.get(s.overall_tier, 99), -float(s.overall_pct)),
    )

    records: list[dict[str, Any]] = []
    for s in sorted_students:
        data = _prepare_student_report(s, threshold)
        record = {
            "student_id": data["student_id"],
            "student_name": data["student_name"],
            "overall_pct": data["overall_pct"],
            "overall_pct_raw": float(data["overall_pct"].rstrip("%")) / 100,
            "overall_tier": data["overall_tier"],
            "overall_bunks": data["overall_bunks"],
            "overall_recovery": data["overall_recovery"],
            "subjects_causing_worst": data["subjects_causing_worst"],
            "subject_count": len(s.subjects),
        }
        records.append(record)

    return json.dumps(records, indent=2, ensure_ascii=False)


# ──────────────────────────────────────────────────────────────────────
# CSV renderer
# ──────────────────────────────────────────────────────────────────────


def render_csv(students: list[StudentRecord], threshold: Fraction = Fraction(3, 4)) -> str:
    """Render class-wide audit as CSV, one record per student."""
    import csv
    import io

    tier_rank: dict[str, int] = {"CRITICAL": 0, "WARNING": 1, "SAFE": 2}
    sorted_students = sorted(
        students,
        key=lambda s: (tier_rank.get(s.overall_tier, 99), -float(s.overall_pct)),
    )

    output = io.StringIO()
    writer = csv.writer(output)

    # Header
    writer.writerow([
        "student_id", "student_name", "overall_pct", "overall_tier",
        "overall_bunks", "overall_recovery",
        "subjects_causing_worst", "subject_count"
    ])

    for s in sorted_students:
        data = _prepare_student_report(s, threshold)
        writer.writerow([
            data["student_id"],
            data["student_name"],
            data["overall_pct"],
            data["overall_tier"],
            data["overall_bunks"],
            data["overall_recovery"],
            ",".join(data["subjects_causing_worst"]) if data["subjects_causing_worst"] else "",
            len(s.subjects),
        ])

    return output.getvalue()


# ──────────────────────────────────────────────────────────────────────
# HTML renderer
# ──────────────────────────────────────────────────────────────────────


def render_html(students: list[StudentRecord], threshold: Fraction = Fraction(3, 4)) -> str:
    """Render class-wide audit as HTML table, sorted by risk."""
    tier_colors: dict[str, str] = {"CRITICAL": "#ff4444", "WARNING": "#ff8800", "SAFE": "#44ff44"}

    tier_rank: dict[str, int] = {"CRITICAL": 0, "WARNING": 1, "SAFE": 2}
    sorted_students = sorted(
        students,
        key=lambda s: (tier_rank.get(s.overall_tier, 99), -float(s.overall_pct)),
    )

    lines: list[str] = []
    lines.append("<!DOCTYPE html>")
    lines.append("<html>")
    lines.append("<head>")
    lines.append('<meta charset="UTF-8">')
    lines.append("<title>Attendance Audit</title>")
    lines.append("<style>")
    lines.append("  body { font-family: sans-serif; margin: 20px; }")
    lines.append("  table { border-collapse: collapse; width: 100%; }")
    lines.append("  th, td { border: 1px solid #ddd; padding: 8px; text-align: left; }")
    lines.append("  th { background-color: #f2f2f2; }")
    lines.append(".tier-CRITICAL { color: #ff4444; }")
    lines.append(".tier-WARNING { color: #ff8800; }")
    lines.append(".tier-SAFE { color: #44ff44; }")
    lines.append("</style>")
    lines.append("</head>")
    lines.append("<body>")
    lines.append("<h1>Attendance Audit Report</h1>")
    lines.append("<table>")
    lines.append("<tr>")
    lines.append("<th>Student ID</th>")
    lines.append("<th>Student Name</th>")
    lines.append("<th>Overall %</th>")
    lines.append("<th>Tier</th>")
    lines.append("<th>Safe Bunks</th>")
    lines.append("<th>Classes to Recover</th>")
    lines.append("<th>Worst Subject(s)</th>")
    lines.append("</tr>")

    for s in sorted_students:
        data = _prepare_student_report(s, threshold)
        worst_sub = ", ".join(data["subjects_causing_worst"]) if data["subjects_causing_worst"] else "—"
        tier_color = tier_colors.get(data["overall_tier"], "")
        lines.append("<tr>")
        lines.append(f'<td>{data["student_id"]}</td>')
        lines.append(f'<td>{data["student_name"]}</td>')
        lines.append(f'<td>{data["overall_pct"]}</td>')
        tier_class = f' class="tier-{data["overall_tier"]}"' if tier_color else ""
        lines.append(f'<td{tier_class}>{data["overall_tier"]}</td>')
        lines.append(f'<td>{data["overall_bunks"]}</td>')
        lines.append(f'<td>{data["overall_recovery"]}</td>')
        lines.append(f'<td>{worst_sub}</td>')
        lines.append("</tr>")

    # Summary row
    tier_counts: dict[str, int] = {"SAFE": 0, "WARNING": 0, "CRITICAL": 0}
    for s in sorted_students:
        tier_counts[s.overall_tier] = tier_counts.get(s.overall_tier, 0) + 1

    lines.append("<tr>")
    lines.append('<td colspan="7">')
    lines.append(f'SAFE: {tier_counts["SAFE"]}, WARNING: {tier_counts["WARNING"]}, CRITICAL: {tier_counts["CRITICAL"]}')
    lines.append('</td>')
    lines.append("</tr>")

    lines.append("</table>")
    lines.append("</body>")
    lines.append("</html>")

    return "\n".join(lines)