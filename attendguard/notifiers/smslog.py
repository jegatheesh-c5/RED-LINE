"""SMS log notifier for attendguard alerts.

Writes alert to a local SMS log file in JSON lines format.

Offline-only notifier, no network required.
Phone numbers are masked for PII protection.
"""

from __future__ import annotations

import json
import re
import time
from typing import Any

from .base import Notifier


def _mask_phone(number: str) -> str:
    """Mask phone numbers, keeping only last 4 digits."""
    digits = re.sub(r"\D", "", number)
    if len(digits) <= 4:
        return number
    # Format: +***-***-last4
    return "+***-***-" + digits[-4:]


class SMSLogNotifier(Notifier):
    """SMS log notifier — writes alert to SMS log file in JSON lines format.

    Offline-only notifier, no network required.
    Phone numbers are masked for PII protection.
    """

    def __init__(self) -> None:
        self.log_file = "sms.log"

    def send(self, alert: Any) -> None:
        """Write alert to SMS log file in JSON lines format."""
        from ..models import Alert as AlertModel

        if isinstance(alert, AlertModel):
            # Build a serializable dict from the alert
            data: dict[str, Any] = {
                "student_id": alert.student_id,
                "student_name": alert.student_name,
                "alert_type": alert.alert_type,
                "priority": alert.priority,
                "tier": alert.tier,
                "message": str(alert),
                "fingerprint": alert.fingerprint,
                "bunks": alert.bunks,
                "recovery": alert.recovery,
                "sent_at": time.strftime("%Y-%m-%dT%H:%M:%SZ"),
            }

            # Mask phone numbers in the message
            masked_message = _mask_phone(data["message"])

            # Write as JSON line
            line = json.dumps({
                "student_id": alert.student_id,
                "student_name": alert.student_name,
                "alert_type": alert.alert_type,
                "priority": alert.priority,
                "tier": alert.tier,
                "message": masked_message,
                "fingerprint": alert.fingerprint,
                "bunks": alert.bunks,
                "recovery": alert.recovery,
                "sent_at": data["sent_at"],
            })

            with open(self.log_file, "a") as f:
                f.write(line + "\n")
        else:
            # Fallback for non-Alert objects
            import time
            line = json.dumps({
                "timestamp": time.strftime("%Y-%m-%dT%H:%M:%SZ"),
                "alert": str(alert),
            })
            with open(self.log_file, "a") as f:
                f.write(line + "\n")
