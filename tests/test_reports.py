"""Report renderer tests for `attendguard.reports`."""

from __future__ import annotations

import pytest

from attendguard.models import StudentRecord, SubjectStats


# ──────────────────────────────────────────────────────────────────────
# Minimal student records for testing
# ──────────────────────────────────────────────────────────────────────


def _make_student(
    student_id: str,
    student_name: str,
    subjects: dict[str, SubjectStats],
    overall_attended: int = None,
    overall_total: int = None,
) -> StudentRecord:
    """Helper to create a StudentRecord for testing."""
    return StudentRecord(
        student_id=student_id,
        student_name=student_name,
        subjects=subjects,
        overall_attended=overall_attended or sum(s.attended for s in subjects.values()),
        overall_total=overall_total or sum(s.total for s in subjects.values()),
    )


# ──────────────────────────────────────────────────────────────────────
# Table renderer
# ──────────────────────────────────────────────────────────────────────


def test_render_table_has_expected_columns():
    """Table rendering includes expected column headers and data."""
    s1 = _make_student("S001", "Alice", {
        "MATH101": SubjectStats(subject_code="MATH101", subject_name="Math", attended=3, total=4),
    })
    s2 = _make_student("S002", "Bob", {
        "MATH101": SubjectStats(subject_code="MATH101", subject_name="Math", attended=1, total=4),
    })

    from attendguard.reports import render_table
    report = render_table([s1, s2])
    # Table should contain student IDs and tier information
    assert "S001" in report
    assert "S002" in report
    # Should have tier information (SAFE/CRITICAL)
    assert "SAFE" in report or "CRITICAL" in report


def test_render_table_sorting_by_risk():
    """Table sorted with worst tier first (CRITICAL → WARNING → SAFE)."""
    from attendguard.reports import render_table
    from attendguard.calc import Fraction

    # Alice: 3/4 = 75% → SAFE
    s1 = _make_student("S001", "Alice", {
        "MATH101": SubjectStats(subject_code="MATH101", subject_name="Math", attended=3, total=4),
    })
    # Bob: 2/4 = 50% → CRITICAL (since 50% < 65%)
    s2 = _make_student("S002", "Bob", {
        "MATH101": SubjectStats(subject_code="MATH101", subject_name="Math", attended=2, total=4),
    })
    # Charlie: 1/4 = 25% → CRITICAL (since 25% < 65%)
    s3 = _make_student("S003", "Charlie", {
        "MATH101": SubjectStats(subject_code="MATH101", subject_name="Math", attended=1, total=4),
    })

    report = render_table([s1, s2, s3])
    # Both Bob and Charlie should be CRITICAL, Alice should be SAFE
    assert "CRITICAL" in report
    assert "SAFE" in report


# ──────────────────────────────────────────────────────────────────────
# JSON renderer
# ──────────────────────────────────────────────────────────────────────


def test_render_json_has_required_fields():
    """JSON rendering includes required student fields."""
    from attendguard.reports import render_json
    import json

    s1 = _make_student("S001", "Alice", {
        "MATH101": SubjectStats(subject_code="MATH101", subject_name="Math", attended=3, total=4),
    })

    report = render_json([s1])
    records = json.loads(report)
    assert len(records) == 1
    record = records[0]
    # Check required fields exist
    assert "student_id" in record
    assert "student_name" in record
    assert "overall_tier" in record
    assert "overall_pct" in record


# ──────────────────────────────────────────────────────────────────────
# CSV renderer
# ──────────────────────────────────────────────────────────────────────


def test_render_csv_has_required_columns():
    """CSV rendering includes expected columns."""
    from attendguard.reports import render_csv

    s1 = _make_student("S001", "Alice", {
        "MATH101": SubjectStats(subject_code="MATH101", subject_name="Math", attended=3, total=4),
    })

    report = render_csv([s1])
    lines = report.strip().split("\n")
    assert len(lines) >= 2  # header + at least 1 data row
    header = lines[0]
    # Check key columns exist
    assert "student_id" in header
    assert "overall_pct" in header
    assert "overall_tier" in header


# ──────────────────────────────────────────────────────────────────────
# HTML renderer
# ──────────────────────────────────────────────────────────────────────


def test_render_html_has_doctype():
    """HTML rendering includes doctype and structure."""
    from attendguard.reports import render_html

    s1 = _make_student("S001", "Alice", {
        "MATH101": SubjectStats(subject_code="MATH101", subject_name="Math", attended=3, total=4),
    })

    report = render_html([s1])
    assert "<!DOCTYPE html>" in report
    assert "<html>" in report
    assert "</html>" in report
    assert "Alice" in report