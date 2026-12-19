"""
Red Line Configuration — TOML loading, defaults, validation.

Runtime: standard library only (tomllib for Python 3.11+).
Dev: ruff, mypy for lint/type check.
"""

from __future__ import annotations

from fractions import Fraction
from pathlib import Path
from typing import Any, Literal

try:
    import tomllib  # Python 3.11+
except ImportError:  # pragma: no-fallback
    import tomli as tomllib  # type: ignore[no-reason]


# ──────────────────────────────────────────────────────────────────────
# Default configuration values
# ──────────────────────────────────────────────────────────────────────


DEFAULT_THRESHOLD: Fraction = Fraction(3, 4)       # 75%
DEFAULT_STREAK_LENGTH: int = 3                     # consecutive absent days
DEFAULT_DROP_DAYS: int = 7                         # for sudden drop detection
DEFAULT_COOLDOWN_DAYS: int = 7                     # before re-alert
DEFAULT_MIN_SESSIONS_PER_DAY: int = 1              # to count as "working day"

# Status code handling defaults
DEFAULT_OD_COUNTS_AS: Literal["present", "excluded", "absent"] = "present"
DEFAULT_ML_COUNTS_AS: Literal["present", "excluded", "absent"] = "excluded"

# Column mapping defaults (long-format CSV)
DEFAULT_COLUMN_MAPPING: dict[str, str] = {
    "date": "date",
    "period": "period",
    "subject_code": "subject_code",
    "subject_name": "subject_name",
    "student_id": "student_id",
    "student_name": "student_name",
    "status": "status",
}

# Optional column mappings (may be absent)
OPTIONAL_COLUMNS: frozenset[str] = frozenset({
    "phone", "class_section", "advisor_name", "advisor_contact",
})

# Valid status codes
VALID_STATUS_CODES: frozenset[str] = frozenset({"P", "A", "OD", "ML"})


# ──────────────────────────────────────────────────────────────────────
# TOML config loading
# ──────────────────────────────────────────────────────────────────────


def load_config(config_path: str | Path | None = None) -> dict[str, Any]:
    """Load configuration from TOML file, merging with defaults.

    The config file is optional. If it doesn't exist, all defaults are used.
    If config_path is None, looks for 'attendguard.toml' in:
    1. Current working directory
    2. Home directory ~/.attendguard/

    Returns merged dict of (defaults + user overrides).
    """
    # Determine config file path
    config_file: Path | None = None
    if config_path is not None:
        config_file = Path(config_path)
    else:
        # Check current directory
        cwd_config = Path("attendguard.toml")
        if cwd_config.is_file():
            config_file = cwd_config
        else:
            # Check home directory
            home_config = Path.home() / ".attendguard" / "attendguard.toml"
            if home_config.is_file():
                config_file = home_config

    # Start with defaults
    config: dict[str, Any] = {
        "threshold": float(DEFAULT_THRESHOLD),
        "streak_length": DEFAULT_STREAK_LENGTH,
        "drop_days": DEFAULT_DROP_DAYS,
        "cooldown_days": DEFAULT_COOLDOWN_DAYS,
        "min_sessions_per_day": DEFAULT_MIN_SESSIONS_PER_DAY,
        "od_counts_as": DEFAULT_OD_COUNTS_AS,
        "ml_counts_as": DEFAULT_ML_COUNTS_AS,
        "column_mapping": dict(DEFAULT_COLUMN_MAPPING),
    }

    # Merge with user config if found
    if config_file is not None:
        try:
            with open(config_file, "rb") as f:
                user_config = tomllib.load(f)
            _merge_config(config, user_config)
        except (tomllib.TOMLDecodeError, OSError):  # fail gracefully, use defaults
            pass  # keep defaults on parse error

    return config


def _merge_config(base: dict[str, Any], override: dict[str, Any]) -> None:
    """Recursively merge override into base, preserving base keys for missing override keys."""
    for key, value in override.items():
        if key in base and isinstance(base[key], dict) and isinstance(value, dict):
            _merge_config(base[key], value)
        else:
            base[key] = value


# ──────────────────────────────────────────────────────────────────────
# Configuration validation helpers
# ──────────────────────────────────────────────────────────────────────


def validate_threshold(value: str | float | Fraction) -> Fraction:
    """Validate and convert threshold value to Fraction.

    Accepts: Fraction, float, or string like "75", "75%", "3/4".
    Defaults to Fraction(3, 4) if invalid.
    """
    if isinstance(value, Fraction):
        if value.denominator == 0:
            return DEFAULT_THRESHOLD
        if not (Fraction(1, 1) >= value >= Fraction(0, 1)):
            return DEFAULT_THRESHOLD
        return value
    if isinstance(value, float):
        f = Fraction(value).limit_denominator(1000)
        if not (Fraction(1, 1) >= f >= Fraction(0, 1)):
            return DEFAULT_THRESHOLD
        return f
    if isinstance(value, str):
        s = value.strip().lower()
        # Try fraction like "3/4"
        if "/" in s:
            try:
                num, den = s.split("/")
                f = Fraction(int(num), int(den))
                if not (Fraction(1, 1) >= f >= Fraction(0, 1)):
                    return DEFAULT_THRESHOLD
                return f
            except (ValueError, ZeroDivisionError):
                pass
        # Try percentage like "75%" or "75"
        try:
            pct = float(s.replace("%", ""))
            if 0 <= pct <= 100:
                return Fraction(pct, 100).limit_denominator(1000)
        except ValueError:
            pass
    return DEFAULT_THRESHOLD


def validate_streak_length(value: int) -> int:
    """Validate streak length must be positive."""
    if value < 1:
        return DEFAULT_STREAK_LENGTH
    return value


def validate_drop_days(value: int) -> int:
    """Validate drop detection days must be positive."""
    if value < 1:
        return DEFAULT_DROP_DAYS
    return value


def validate_cooldown_days(value: int) -> int:
    """Validate cooldown days must be positive."""
    if value < 1:
        return DEFAULT_COOLDOWN_DAYS
    return value


# ──────────────────────────────────────────────────────────────────────
# Config file initialization (for `init` command)
# ──────────────────────────────────────────────────────────────────────


def init_config(config_path: str | Path | None = None) -> Path:
    """Create a default attendguard.toml config file.

    If config_path is provided, use that path.
    Otherwise, create at ./attendguard.toml or ~/.attendguard/attendguard.toml.
    """
    if config_path is not None:
        target = Path(config_path)
    else:
        target = Path("attendguard.toml")

    # Don't overwrite existing config
    if target.is_file():
        return target

    # Ensure parent directory exists
    target.parent.mkdir(parents=True, exist_ok=True)

    # Write default config
    default_toml = '''# Red Line Attendance Config
# Generated by attendguard init

# Attendance threshold (Fraction as decimal, fraction, or percentage)
threshold = 75  # or "3/4", "75%", "0.75"

# Leave streak: consecutive working days absent for this many days
streak_length = 3

# Sudden drop: compare overall % as of latest date vs. N days earlier
drop_days = 7

# Cooldown before re-alerting (days)
cooldown_days = 7

# Minimum sessions held on a date for it to be a "working day"
min_sessions_per_day = 1

# Status code handling
# od_counts_as = "present"  # OD (on-duty) counts as present/excluded/absent
# ml_counts_as = "excluded"  # ML (medical leave) counts as present/excluded/absent

# Column mapping from ERP export to default names
# column_mapping.date = "date"
# column_mapping.period = "period"
# column_mapping.subject_code = "subject_code"
# column_mapping.subject_name = "subject_name"
# column_mapping.student_id = "student_id"
# column_mapping.student_name = "student_name"
# column_mapping.status = "status"

# Optional columns (may be absent from export)
# phone = "phone"
# class_section = "section"
# advisor_name = "advisor"
# advisor_contact = "advisor_phone"
'''

    with open(target, "w", encoding="utf-8") as f:
        f.write(default_toml)

    return target