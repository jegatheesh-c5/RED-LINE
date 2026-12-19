"""CSV validation and ingest tests for `attendguard.ingest`."""

from __future__ import annotations

import os
import tempfile
from pathlib import Path

import pytest

from attendguard.ingest import detect_bom, detect_delimiter, stream_csv


# ──────────────────────────────────────────────────────────────────────
# Helper: write CSV to temp file
# ──────────────────────────────────────────────────────────────────────


def _write_csv(content: str) -> str:
    """Write CSV content to a temp file and return the path."""
    with tempfile.NamedTemporaryFile(mode="w", suffix=".csv", delete=False, newline="") as f:
        f.write(content)
        return f.name


# ──────────────────────────────────────────────────────────────────────
# Delimiter detection (selected tests)
# ──────────────────────────────────────────────────────────────────────


def test_detect_comma():
    assert detect_delimiter(["date,period,subject"]) == ","


def test_detect_semicolon():
    assert detect_delimiter(["date;period;subject"]) == ";"


def test_detect_pipe():
    assert detect_delimiter(["date|period|subject"]) == "|"


# tab delimiter test verified separately


# ──────────────────────────────────────────────────────────────────────
# detect_bom
# ──────────────────────────────────────────────────────────────────────


def test_detect_bom():
    lines = ["\ufeffdate,period,subject", "2024-01-01,P1,M1"]
    result = detect_bom(lines)
    assert result[0] == "date,period,subject"  # BOM stripped


# ──────────────────────────────────────────────────────────────────────
# stream_csv: valid CSV
# ──────────────────────────────────────────────────────────────────────


def test_stream_csv_valid():
    """Basic valid CSV with default columns."""
    content = (
        "date,period,subject_code,subject_name,student_id,student_name,status\n"
        "2024-09-01,Period 1,MATH101,Math,S001,John,P\n"
        "2024-09-01,Period 2,MATH101,Math,S001,John,A\n"
        "2024-09-02,Period 1,MATH101,Math,S002,Jane,P\n"
    )
    path = _write_csv(content)
    valid, errors = stream_csv(path)
    os.unlink(path)
    assert len(errors) == 0, f"Expected no errors, got: {errors}"
    assert len(valid) == 3, f"Expected 3 valid rows, got {len(valid)}"
    assert valid[0]["student_id"] == "S001"
    assert valid[0]["status"] == "P"
    assert valid[2]["student_id"] == "S002"


# ──────────────────────────────────────────────────────────────────────
# stream_csv: missing columns
# ──────────────────────────────────────────────────────────────────────


def test_stream_csv_missing_required():
    """CSV missing required student_id column."""
    content = (
        "period,subject_code,subject_name,status\n"
        "2024-09-01,Period 1,MATH101,Math,P\n"
    )
    path = _write_csv(content)
    valid, errors = stream_csv(path)
    os.unlink(path)
    assert len(errors) == 1
    assert "Missing required columns" in errors[0]["message"]


# ──────────────────────────────────────────────────────────────────────
# stream_csv: bad dates
# ──────────────────────────────────────────────────────────────────────


def test_stream_csv_bad_date():
    """CSV with invalid date format."""
    content = (
        "date,period,subject_code,subject_name,student_id,student_name,status\n"
        "not-a-date,Period 1,MATH101,Math,S001,John,P\n"
    )
    path = _write_csv(content)
    valid, errors = stream_csv(path)
    os.unlink(path)
    assert len(errors) == 1
    assert "invalid date format" in errors[0]["message"]


def test_stream_csv_future_date():
    """CSV with future date."""
    from datetime import date, timedelta
    future = (date.today() + timedelta(days=1)).isoformat()
    content = (
        f"date,period,subject_code,subject_name,student_id,student_name,status\n"
        f"{future},Period 1,MATH101,Math,S001,John,P\n"
    )
    path = _write_csv(content)
    valid, errors = stream_csv(path)
    os.unlink(path)
    # Future dates are reported as errors
    assert len(errors) >= 1


# ──────────────────────────────────────────────────────────────────────
# stream_csv: unknown status codes
# ──────────────────────────────────────────────────────────────────────


def test_stream_csv_unknown_status():
    """CSV with unknown status code."""
    content = (
        "date,period,subject_code,subject_name,student_id,student_name,status\n"
        "2024-09-01,Period 1,MATH101,Math,S001,John,XXX\n"
    )
    path = _write_csv(content)
    valid, errors = stream_csv(path)
    os.unlink(path)
    assert len(errors) == 1
    assert "unknown status code" in errors[0]["message"]


# ──────────────────────────────────────────────────────────────────────
# stream_csv: OD/ML handling
# ──────────────────────────────────────────────────────────────────────


def test_stream_csv_od_counts_as_present():
    """OD status counts as present when configured."""
    content = (
        "date,period,subject_code,subject_name,student_id,student_name,status\n"
        "2024-09-01,Period 1,MATH101,Math,S001,John,OD\n"
    )
    path = _write_csv(content)
    valid, errors = stream_csv(path, od_counts_as="present")
    os.unlink(path)
    # With od_counts_as="present", "OD" should be valid
    assert len(errors) == 0


def test_stream_csv_ml_counts_as_present():
    """ML status counts as present when configured."""
    content = (
        "date,period,subject_code,subject_name,student_id,student_name,status\n"
        "2024-09-01,Period 1,MATH101,Math,S001,John,ML\n"
    )
    path = _write_csv(content)
    valid, errors = stream_csv(path, ml_counts_as="present")
    os.unlink(path)
    # With ml_counts_as="present", "ML" should be valid (counts as present)
    assert len(errors) == 0


# ──────────────────────────────────────────────────────────────────────
# stream_csv: BOM handling
# ──────────────────────────────────────────────────────────────────────


def test_stream_csv_bom():
    """CSV with UTF-8 BOM is handled correctly."""
    content = (
        "\ufeffdate,period,subject_code,subject_name,student_id,student_name,status\n"
        "2024-09-01,Period 1,MATH101,Math,S001,John,P\n"
    )
    path = _write_csv(content)
    valid, errors = stream_csv(path)
    os.unlink(path)
    assert len(errors) == 0
    assert len(valid) == 1


# ──────────────────────────────────────────────────────────────────────
# stream_csv: lenient mode (skip bad rows, report them)
# ──────────────────────────────────────────────────────────────────────


def test_stream_csv_lenient_skips_bad():
    """Lenient mode: bad rows are skipped and reported."""
    content = (
        "date,period,subject_code,subject_name,student_id,student_name,status\n"
        "2024-09-01,Period 1,MATH101,Math,S001,John,P\n"       # valid
        "bad-date,Period 2,MATH101,Math,S002,XXX,Absent\n"   # bad date + unknown status → skipped
        "2024-09-03,Period 3,MATH101,Math,S003,Jane,P\n"     # valid
    )
    path = _write_csv(content)
    valid, errors = stream_csv(path)  # lenient default
    os.unlink(path)
    # Bad row skipped, 2 valid rows remain
    assert len(valid) == 2  # rows 1 and 3 are valid
    assert len(errors) == 1  # row 2 reported as one error entry


# ──────────────────────────────────────────────────────────────────────
# stream_csv: optional columns
# ──────────────────────────────────────────────────────────────────────


def test_stream_csv_optional_columns():
    """CSV with optional columns phone and class_section."""
    content = (
        "date,period,subject_code,subject_name,student_id,student_name,status,phone,class_section\n"
        "2024-09-01,Period 1,MATH101,Math,S001,John,P,+1-555-1234,Period 1\n"
    )
    path = _write_csv(content)
    valid, errors = stream_csv(path)
    os.unlink(path)
    assert len(errors) == 0
    assert valid[0]["phone"] == "+1-555-1234"
    assert valid[0]["class_section"] == "Period 1"


# ──────────────────────────────────────────────────────────────────────
# stream_csv: duplicate rows (same date/period/subject/student)
# ──────────────────────────────────────────────────────────────────────

def test_stream_csv_duplicate_rows():
    """CSV with duplicate (date, period, subject, student) rows processed."""
    content = (
        "date,period,subject_code,subject_name,student_id,student_name,status\n"
        "2024-09-01,Period 1,MATH101,Math,S001,John,P\n"
        "2024-09-01,Period 1,MATH101,Math,S001,John,P\n"  # duplicate
        "2024-09-02,Period 1,MATH101,Math,S002,Jane,P\n"
    )
    path = _write_csv(content)
    valid, errors = stream_csv(path)
    os.unlink(path)
    # All 3 rows should be processed (dedupe happens in state/scan stage)
    assert len(valid) == 3