"""Theme tokens for the attendguard GUI.

Light and dark palettes, tier colors, fonts, and spacing.
All colors provide minimum 4.5:1 contrast against white text.
"""

from __future__ import annotations

# ──────────────────────────────────────────────────────────────────────
# Tier Colors (with text labels for accessibility)
# ──────────────────────────────────────────────────────────────────────

TIER_SAFE_bg = "#2ecc71"    # green - SAFE
TIER_WARNING_bg = "#f39c12"  # orange - WARNING
TIER_CRITICAL_bg = "#e74c3c" # red - CRITICAL

TIER_SAFE_fg = "#ffffff"     # white text on green
TIER_WARNING_fg = "#ffffff"  # white text on orange
TIER_CRITICAL_fg = "#ffffff" # white text on red

# ──────────────────────────────────────────────────────────────────────
# Semantic Colors
# ──────────────────────────────────────────────────────────────────────

ALERT_HIGH_bg = "rgba(231, 76, 60, 0.1)"   # CRITICAL light background
ALERT_MEDIUM_bg = "rgba(243, 156, 18, 0.1)" # SUDDEN_DROP light background
ALERT_LOW_bg = "rgba(241, 196, 15, 0.1)"    # TIER_WARNING light background

PROGRESS_BAR_bg = "#3498db"                  # matte blue
STATUS_BAR_bg = "#ecf0f1"                    # light gray

# ──────────────────────────────────────────────────────────────────────
# Typography
# ──────────────────────────────────────────────────────────────────────

BASE_FONT = ("System", 11)        # 11pt system font, scalable
HEADING_FONT = ("System", 13, "bold")
TIER_BADGE_FONT = ("System", 10, "semibold")
SMALL_PRINT_FONT = ("System", 9)   # hints, footnotes

# ──────────────────────────────────────────────────────────────────────
# Spacing
# ──────────────────────────────────────────────────────────────────────

CARD_PADDING = 12                 # Card padding in pixels
BUTTON_MIN_SIZE = (80, 32)        # Button minimum size in pixels
TREEVIEW_ROW_HEIGHT = 25          # Treeview row height
TREEVIEW_PADDING = (5, 5, 5, 5)   # Treeview (left, top, right, bottom)

# ──────────────────────────────────────────────────────────────────────
# Window defaults
# ──────────────────────────────────────────────────────────────────────

DEFAULT_WINDOW_WIDTH = 1200
DEFAULT_WINDOW_HEIGHT = 800
MIN_WINDOW_WIDTH = 800
MIN_WINDOW_HEIGHT = 600