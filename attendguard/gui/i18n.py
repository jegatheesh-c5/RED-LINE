"""Internationalization string table for the attendguard GUI.

Currently English only; structure ready for Tamil/other locales.
"""

from __future__ import annotations

# ──────────────────────────────────────────────────────────────────────
# Main Window
# ──────────────────────────────────────────────────────────────────────

MAIN_WINDOW_TITLE = "Red Line - Attendance & Defaulter Alert Engine"
WELCOME_MESSAGE = "Open a CSV file or generate demo data to begin"

# ──────────────────────────────────────────────────────────────────────
# Menu Bar
# ──────────────────────────────────────────────────────────────────────

MENU_FILE = "File"
MENU_VIEW = "View"
MENU_TOOLS = "Tools"
MENU_HELP = "Help"

MENU_FILE_OPEN = "Open CSV..."
MENU_FILE_RECENT = "Recent"
MENU_FILE_EXPORT = "Export..."
MENU_FILE_QUIT = "Quit"

MENU_VIEW_THEME = "Theme..."
MENU_VIEW_REFRESH = "Refresh"

MENU_TOOLS_SETTINGS = "Settings..."
MENU_TOOLS_DEMO = "Generate Demo Data"

MENU_HELP_ABOUT = "About..."
MENU_HELP_SHORTCUTS = "Shortcuts..."

# ──────────────────────────────────────────────────────────────────────
# Toolbar
# ──────────────────────────────────────────────────────────────────────

TOOLBAR_OPEN = "Browse..."
TOOLBAR_DEMO = "Demo"
TOOLBAR_ALERTS = "Alerts"
TOOLBAR_EXPORT = "Export"

# ──────────────────────────────────────────────────────────────────────
# Navigation Panel
# ──────────────────────────────────────────────────────────────────────

NAV_DASHBOARD = "Dashboard"
NAV_STUDENTS = "Students"
NAV_ALERTS = "Alerts"
NAV_HISTORY = "History"
NAV_SETTINGS = "Settings"

# ──────────────────────────────────────────────────────────────────────
# Dashboard View
# ──────────────────────────────────────────────────────────────────────

DASHBOARD_TITLE = "Dashboard"
SUMMARY_CARDS_TITLE = "Summary"
STUDENTS_LABEL = "Students"
CLASS_AVG_LABEL = "Class Average"
SAFE_LABEL = "SAFE"
WARNING_LABEL = "WARNING"
CRITICAL_LABEL = "CRITICAL"
TIER_DONUT_TITLE = "Tier Distribution"
OVERALL_PCT_HISTOGRAM_TITLE = "Overall % by Subject"
ACTIVE_STREAKS_LABEL = "Active Leave Streaks"
DROPS_THIS_WEEK_LABEL = "Drops This Week"
SEARCH_PLACEHOLDER = "Search..."
FILTER_TIER_LABEL = "Tier:"
FILTER_SUBJECT_LABEL = "Subject:"
FILTER_SECTION_LABEL = "Section:"

# ──────────────────────────────────────────────────────────────────────
# Student Panel View
# ──────────────────────────────────────────────────────────────────────

STUDENT_PANEL_TITLE = "Student Panel"
PER_SUBJECT_TITLE = "Per-Subject Attendance"
TREND_CHART_TITLE = "Attendance Trend"
WHAT_IF_TITLE = "What-If Simulator"
ATTRIBUTE_ATTEND = "Attend"
ATTRIBUTE_SKIP = "Skip"
PROJECTED_PCT_LABEL = "Projected %"
TIER_LABEL = "Tier"
PAST_ALERTS_TITLE = "Past Alerts"
SEND_ALERTS_BUTTON = "Send Alerts"
FLUSH_OUTBOX_BUTTON = "Flush Outbox"
CLOSE_BUTTON = "Close"

# ──────────────────────────────────────────────────────────────────────
# Alerts Panel View
# ──────────────────────────────────────────────────────────────────────

ALERTS_PANEL_TITLE = "Proposed Alerts"
MODE_DRY_RUN = "Dry run"
MODE_LIVE = "Live"
MODE_LIVE_CONFIRMATION = "Live mode requires confirmation. Are you sure you want to send {count} alerts to {channel}? Type \"SEND\" to confirm."
CHANNEL_CONSOLE = "Console"
CHANNEL_SMS_LOG = "SMS log"
CHANNEL_NTFY = "NTFY"
PREVIEW_TITLE = "Preview"
ALREADY_SENT_LABEL = "Already sent"

# ──────────────────────────────────────────────────────────────────────
# Settings Dialog
# ──────────────────────────────────────────────────────────────────────

SETTINGS_DIALOG_TITLE = "Settings"
THRESHOLDS_TITLE = "Thresholds"
WARN_LABEL = "Warn:"
SAFE_LABEL = "Safe:"
STREAK_LENGTH_LABEL = "Leave streak (days):"
DROP_SENSITIVITY_LABEL = "Sudden drop sensitivity (pp):"
NTFY_SERVER_LABEL = "NTFY server URL:"
ALERT_COOLDOWN_LABEL = "Alert cooldown (days):"
THEME_LABEL = "Theme:"
FONT_SIZE_LABEL = "Font size:"
SHOW_CONTACT_DETAILS = "Show contact details"
SAVE_BUTTON = "Save"
CANCEL_BUTTON = "Cancel"

# ──────────────────────────────────────────────────────────────────────
# Empty States
# ──────────────────────────────────────────────────────────────────────

EMPTY_NO_CSV = "Open a CSV file or generate demo data to begin"
EMPTY_NO_ALERTS = "No proposed alerts. Verify data and thresholds."
EMPTY_NO_STUDENT = "Select a student from the table to view details."
EMPTY_NO_HISTORY = "No alerts sent yet. Run alerts to generate history."

# ──────────────────────────────────────────────────────────────────────
# Charts
# ──────────────────────────────────────────────────────────────────────

TIER_DONUT_TITLE = "Tier Distribution"
OVERALL_HISTOGRAM_TITLE = "Overall % by Subject"
TREND_CHART_TITLE = "Attendance Trend"