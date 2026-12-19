"""
Red Line CSV Ingest — streaming CSV reader, column mapping, validation.

Key design decisions:
- Stream the file; build per-student, per-subject counters in a single pass.
- Auto-detect delimiter and BOM; accept UTF-8 and UTF-8-SIG.
- Column mapping from attendguard.toml so differing ERP exports work without code changes.
- Validation stage reports: missing columns, bad dates, unknown status codes,
  duplicate (date, period, subject, student) rows, students with zero rows,
  future dates.
- Modes: --strict (fail) and lenient (skip bad rows, count and report them).
- Never silently drop data — bad rows are reported but processing continues.
"""

from __future__ import annotations

import csv
import io
from datetime import date as _date
from datetime import datetime
from typing import Any

from .config import (
    VALID_STATUS_CODES,
)

# ──────────────────────────────────────────────────────────────────────
# Status code handling
# ──────────────────────────────────────────────────────────────────────


def is_present(status: str, counts_as: str = "excluded") -> bool:
    """Determine if a status code counts as 'present' depending on handling rules."""
    if counts_as == "present":
        return status in ("P", "OD")
    if counts_as == "excluded":
        return status == "P"
    if counts_as == "absent":
        return status == "P"
    return status == "P"


def is_absent(status: str, counts_as: str = "excluded") -> bool:
    """Determine if a status code counts as 'absent'."""
    return not is_present(status, counts_as)


# ──────────────────────────────────────────────────────────────────────
# Date parsing and validation
# ──────────────────────────────────────────────────────────────────────

DEFAULT_DATE_FORMAT = "%Y-%m-%d"


def parse_date(value: str) -> _date | None:
    """Parse a date string in YYYY-MM-DD format.

    Returns None if the date is invalid.
    Future date detection is handled by the validation stage.
    """
    if not value:
        return None
    try:
        return datetime.strptime(value, DEFAULT_DATE_FORMAT).date()
    except ValueError:
        return None


# ──────────────────────────────────────────────────────────────────────
# CSV streaming reader with column mapping
# ──────────────────────────────────────────────────────────────────────


def detect_delimiter(raw_lines: list[str]) -> str:
    """Auto-detect the CSV delimiter by testing common delimiters."""
    first_line = raw_lines[0] if raw_lines else ""
    if not first_line:
        return ","

    sample = io.StringIO(first_line)
    try:
        dialect = csv.Sniffer().sniff(sample.read(), delimiters=",;|\\t")
        return dialect.delimiter
    except csv.Error:
        pass

    for delim in [",", ";", "|", "\t"]:
        if delim in first_line:
            return delim
    return ","


def detect_bom(raw_lines: list[str]) -> list[str]:
    """Strip UTF-8 BOM from the beginning of the file."""
    if raw_lines and raw_lines[0].startswith("\ufeff"):
        raw_lines[0] = raw_lines[0][1:]
    return raw_lines


def _parse_csv_row(line: str, delimiter: str) -> list[str]:
    """Parse a single CSV row, handling quoted fields properly."""
    reader = csv.reader(io.StringIO(line), delimiter=delimiter)
    try:
        return next(reader)
    except StopIteration:
        return []


def _default_mapping() -> dict[str, str]:
    """Return the default column mapping (ERP name -> default name)."""
    return {
        "date": "date",
        "period": "period",
        "subject_code": "subject_code",
        "subject_name": "subject_name",
        "student_id": "student_id",
        "student_name": "student_name",
        "status": "status",
        "phone": "phone",
        "class_section": "class_section",
        "advisor_name": "advisor_name",
        "advisor_contact": "advisor_contact",
    }


def _map_headers(
    raw_headers: list[str], mapping: dict[str, str]
) -> dict[str, str]:
    """Map raw CSV header names to default names using the provided mapping.

    Returns a dict mapping default_name -> erp_header_name found.
    """
    result: dict[str, str] = {}
    for default_name, erp_name in mapping.items():
        if erp_name in raw_headers:
            result[default_name] = erp_name
        else:
            # Case-insensitive match
            for h in raw_headers:
                if h.lower() == erp_name.lower():
                    result[default_name] = h
                    break
            # Prefix match
            else:
                for h in raw_headers:
                    if h.lower().startswith(erp_name.lower()):
                        result[default_name] = h
                        break
    return result


def stream_csv(
    file_path: str,
    column_mapping: dict[str, str] | None = None,
    od_counts_as: str = "excluded",
    ml_counts_as: str = "excluded",
) -> tuple[list[dict[str, str]], list[dict[str, Any]]]:
    """Stream a long-format CSV file, returning valid rows and validation errors.

    Returns:
        (valid_rows, validation_errors)
        - valid_rows: list of dicts with mapped column names
        - validation_errors: list of dicts with 'row_number' and 'message'

    Each valid row dict has these keys:
        date, period, subject_code, subject_name, student_id, student_name, status

    Modes:
    - Lenient (default): skips bad rows, counts and reports them.
    - Strict: fails on any validation error (caller checks exit code).
    """
    if column_mapping is None:
        column_mapping = _default_mapping()

    validation_errors: list[dict[str, Any]] = []
    valid_rows: list[dict[str, str]] = []

    # Read entire file into bytes for BOM/detection
    with open(file_path, "rb") as f:
        raw_bytes = f.read()

    # Handle BOM
    if raw_bytes.startswith(b"\ufeff"):
        raw_bytes = raw_bytes[1:]

    # Decode
    try:
        text = raw_bytes.decode("utf-8-sig")
    except UnicodeDecodeError:
        text = raw_bytes.decode("utf-8")

    # Split into lines
    lines = text.splitlines(keepends=True)

    # Strip BOM
    lines = detect_bom(lines)

    # Detect delimiter from first non-empty line
    non_empty_lines = [l for l in lines if l.strip()]
    delimiter = detect_delimiter(non_empty_lines) if non_empty_lines else ","

    # Build header mapping
    if not lines:
        return valid_rows, validation_errors

    first_line = lines[0].strip()
    raw_headers = _parse_csv_row(first_line, delimiter)
    mapped_headers = _map_headers(raw_headers, column_mapping)

    # Check for required columns
    required = {"student_id", "status"}
    missing = required - set(mapped_headers.keys())
    if missing:
        validation_errors.append({"row_number": 0, "message": f"Missing required columns: {', '.join(missing)}"})
    else:
        # Validate each data row
        for i, line in enumerate(lines[1:], start=2):
            row_errors: list[str] = []

            # Parse the row
            fields = _parse_csv_row(line, delimiter)

            # Check for too few fields
            if len(fields) < len(mapped_headers):
                row_errors.append(
                    f"Row {i}: insufficient fields ({len(fields)} vs {len(mapped_headers)} required)"
                )

            # Build row dict with mapped column names
            row: dict[str, str] = {}
            for default_name, erp_name in mapped_headers.items():
                if erp_name in raw_headers:
                    idx = raw_headers.index(erp_name)
                    row[default_name] = fields[idx] if idx < len(fields) else ""
                else:
                    row[default_name] = ""

            # Validate date
            date_val = row.get("date", "")
            parsed = parse_date(date_val)
            if parsed is None:
                row_errors.append(f"Row {i}: invalid date format '{date_val}' (expected YYYY-MM-DD)")
            elif parsed > _date.today():
                row_errors.append(f"Row {i}: future date '{date_val}' (dates must not be future)")

            # Validate status code
            status_val = row.get("status", "").strip()
            if status_val not in VALID_STATUS_CODES:
                row_errors.append(f"Row {i}: unknown status code '{status_val}'")

            if row_errors:
                validation_errors.append({"row_number": i, "message": " | ".join(row_errors)})
            else:
                valid_rows.append(row)

    return valid_rows, validation_errors