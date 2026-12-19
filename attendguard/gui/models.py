"""View-models for the attendguard GUI.

These are data classes built from service layer results.
They contain no domain logic - all math lives in attendguard.service.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional

from attendguard.models import StudentRecord, SubjectStats, Alert, AlertType, AlertPriority
from attendguard.service import Tier


@dataclass
class StudentViewModel:
    """View-model for a student's per-subject attendance data."""
    student_id: str
    student_name: str
    overall_pct: float  # percentage as float 0-100
    overall_tier: str   # "SAFE" / "WARNING" / "CRITICAL"
    subjects: Dict[str, "SubjectViewModel"] = field(default_factory=dict)
    past_alerts: List["AlertViewModel"] = field(default_factory=list)
    active_streak: Optional[int] = None  # length of active streak, or None
    worst_subjects: List[str] = field(default_factory=list)

    def get_subject_list(self) -> List["SubjectViewModel"]:
        """Return subjects as a list sorted by tier (worst first)."""
        return sorted(
            self.subjects.values(),
            key=lambda s: {"SAFE": 0, "WARNING": 1, "CRITICAL": 2}.get(s.tier, 99),
            reverse=False,
        )


@dataclass
class SubjectViewModel:
    """View-model for a single subject's attendance."""
    subject_code: str
    subject_name: str
    attended: int
    total: int
    pct: float  # percentage as float 0-100
    tier: str   # "SAFE" / "WARNING" / "CRITICAL"
    bunks: int  # safe bunks remaining
    recovery: int  # classes needed to recover


@dataclass
class AlertViewModel:
    """View-model for a proposed alert."""
    student_id: str
    student_name: str
    alert_type: str   # e.g. "LONG_LEAVE", "SUDDEN_DROP", "TIER_WARNING", "TIER_CRITICAL"
    priority: str     # e.g. "high", "medium", "low"
    tier: str         # e.g. "CRITICAL", "WARNING", "SAFE"
    message: str      # human-readable message
    fingerprint: str  # HMAC-SHA256 fingerprint
    bunks: int = 0
    recovery: int = 0
    subject_code: str = ""
    drop_pct: float = 0.0
    drop_percentage_points: float = 0.0
    streak_end: str = ""
    streak_length: int = 0


@dataclass
class DashboardSummary:
    """Summary cards for the dashboard view."""
    total_students: int
    class_avg_pct: float  # 0-100
    safe_count: int
    warning_count: int
    critical_count: int
    active_streaks: int
    drops_this_week: int


@dataclass
class ChartData:
    """Data for Canvas-drawn charts."""
    # Tier donut chart: slice labels, values, colors
    tier_slices: List[tuple[str, int, str]] = field(default_factory=list)
    # Overall % histogram: subject labels, values
    histogram_labels: List[str] = field(default_factory=list)
    histogram_values: List[float] = field(default_factory=list)


@dataclass
class SettingsViewModel:
    """View-model for the settings dialog."""
    warn_threshold: int = 65  # percentage
    safe_threshold: int = 75  # percentage
    streak_length: int = 3
    drop_sensitivity: int = 5  # percentage points
    ntfy_server: str = "https://ntfy.sh"
    alert_cooldown: int = 7  # days
    theme: str = "light"
    font_size: int = 12
    show_contact_details: bool = False
    attendsguard_secret_warning: bool = True  # shown when secret missing and live mode