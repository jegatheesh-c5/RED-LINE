"""Ntfy notifier for attendguard alerts.

Push notification via ntfy.sh service.

Requires network and ATTENDGUARD_SECRET environment variable.

Features:
- Graceful degradation on network failure
- Exponential backoff retries
- Phone number masking for PII protection
- 5 second timeout per attempt
"""

from __future__ import annotations

import os
import time
import urllib.error
import urllib.request
from typing import Any

from ..models import Alert
from .base import Notifier


class NtfyNotifier(Notifier):
    """Ntfy notifier — push notification via ntfy.sh service.

    Requires network and ATTENDGUARD_SECRET environment variable.

    Features:
    - Exponential backoff retries (max 3 attempts)
    - 5 second timeout per attempt
    - Phone number masking for PII protection
    - Graceful degradation on network failure
    """

    def __init__(self) -> None:
        self.secret = os.environ.get("ATTENDGUARD_SECRET", "")
        if not self.secret:
            raise ValueError("ATTENDGUARD_SECRET environment variable is required for ntfy notifier")
        self.topic = self._generate_topic()

    def _generate_topic(self) -> str:
        """Generate ntfy topic from secret and student id."""

        # Topic format: attendguard- + first 16 hex of HMAC-SHA256(secret, student_id)
        # Will be set per send() call
        return "attendguard"

    def _mask_phone(self, text: str) -> str:
        """Mask phone numbers in alert text for PII protection.

        Matches common phone number patterns and replaces all but the last 4 digits.
        """
        import re

        # Pattern for various phone formats
        def replace_phone(match: Any) -> str:
            number = match.group(0)
            # Keep last 4 digits, mask the rest
            if len(number) >= 4:
                digits = re.sub(r"\D", "", number)
                digits[-4:] if len(digits) > 4 else digits
                # Replace the original match with masked version
                # Preserve non-digit characters' positions approximately
                digit_positions = [i for i, c in enumerate(number) if c.isdigit()]
                if digit_positions:
                    digit_positions[-4:]
                    # This is a simplified approach - just return last 4 digits
                    # in a cleaned format
                    clean_digits = re.sub(r"\D", "", number)
                    if len(clean_digits) >= 4:
                        return "+***-***-" + clean_digits[-4:]
            return number

        return re.sub(r"(?:\+?1\s?)?(?:\(\d{3}\)|\d{3})[\s-]?\d{3}[\s-]?\d{4}", replace_phone, text)

    def send(self, alert: Any) -> None:
        """Send alert via ntfy service.

        Uses exponential backoff retries (max 3 attempts).
        Masks PII (phone numbers) in the alert message before sending.
        """
        if not isinstance(alert, Alert):
            return

        if not self.secret:
            raise ValueError("ATTENDGUARD_SECRET environment variable is required for ntfy notifier")

        # Mask PII in the alert message

        alert_text = str(alert)
        masked_text = self._mask_phone(alert_text)

        # Generate topic for this student's ID
        import hashlib
        import hmac

        message = alert.student_id.encode("utf-8")
        h = hmac.new(self.secret.encode("utf-8"), message, hashlib.sha256).hexdigest()
        topic = f"attendguard-{h[:16]}"

        url = f"https://ntfy.sh/{topic}"

        # Exponential backoff retry logic
        max_retries = 3
        base_delay = 1.0  # 1 second base delay

        for attempt in range(max_retries):
            try:
                # Encode masked message
                data = masked_text.encode("utf-8")
                req = urllib.request.Request(
                    url,
                    data=data,
                    headers={"Content-Type": "text/plain"},
                )
                with urllib.request.urlopen(req, timeout=5):
                    # ntfy doesn't really care about response body
                    return  # Success, exit
            except (urllib.error.URLError, urllib.error.HTTPError, OSError):
                if attempt < max_retries - 1:
                    # Exponential backoff: 1s, 2s, 4s
                    delay = base_delay * (2 ** attempt)
                    time.sleep(delay)
                    continue
                # All retries exhausted, silently fail in offline mode
                # Could log to stderr, but keep silent for offline capability
                return
            except Exception:
                # Unexpected error, stop retrying
                raise
