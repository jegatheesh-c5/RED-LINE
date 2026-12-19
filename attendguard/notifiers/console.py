"""Console notifier for attendguard alerts.

Prints alert to stdout. Default notifier, offline-capable.
"""

from __future__ import annotations

from .base import Notifier


class ConsoleNotifier(Notifier):
    """Console notifier — prints alert to stdout.

    Default notifier. Used in dry-run mode or with --send flag.
    """

    def send(self, alert: object) -> None:
        """Print alert to console."""
        from .models import Alert

        if isinstance(alert, Alert):
            lines: list[str] = []
            lines.append(f"Attendance Alert — {alert.student_name} ({alert.student_id})")
            lines.append(f"Tier: {alert.tier} (Priority: {alert.priority})")
            lines.append("")
            if alert.alert_type == alert.AlertType.LONG_LEAVE:
                lines.append(f"Long leave streak: {alert.streak_length} days")
                if alert.streak_end:
                    lines.append(f"  Streak ended: {alert.streak_end}")
                lines.append(f"  Safe bunks remaining: {alert.bunks}")
                lines.append(f"  Classes to recover: {alert.recovery}")
            elif alert.alert_type == alert.AlertType.SUDDEN_DROP:
                lines.append(f"Sudden drop: {alert.drop_percentage_points:.1f} percentage points")
                lines.append(f"  Subject: {alert.subject_code}")
                lines.append(f"  Safe bunks remaining: {alert.bunks}")
                lines.append(f"  Classes to recover: {alert.recovery}")
            elif alert.alert_type in (alert.AlertType.TIER_WARNING, alert.AlertType.TIER_CRITICAL):
                lines.append(f"Threshold alert: entering {alert.tier} tier")
                lines.append(f"  Subject: {alert.subject_code}")
                lines.append(f"  Safe bunks remaining: {alert.bunks}")
                lines.append(f"  Classes to recover: {alert.recovery}")
            lines.append("")
            lines.append("Please attend upcoming classes continuously and report to your class advisor.")
            lines.append("This is an automated message from attendguard.")
            print("\n".join(lines))
        else:
            print(str(alert))
