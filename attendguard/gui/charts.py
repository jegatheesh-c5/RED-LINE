"""Canvas-drawn charts for the attendguard GUI.

No matplotlib dependency - all charts drawn on Tkinter Canvas.
Charts resize with window and use text labels (never color-alone information).
"""

from __future__ import annotations

from typing import Any, Dict, List, Tuple

import tkinter as tk
from tkinter import ttk
import math


# ──────────────────────────────────────────────────────────────────────
# Tier Donut Chart
# ──────────────────────────────────────────────────────────────────────

def draw_tier_donut(
    canvas: tk.Canvas,
    width: int,
    height: int,
    safe_count: int,
    warning_count: int,
    critical_count: int,
    safe_color: str = "#2ecc71",
    warning_color: str = "#f39c12",
    critical_color: str = "#e74c3c",
) -> None:
    """Draw a tier donut chart on the given canvas.

    Parameters
    ----------
    canvas : tk.Canvas
        The Tkinter canvas to draw on.
    width, height : int
        Canvas dimensions.
    safe_count, warning_count, critical_count : int
        Count of students/tickets per tier.
    safe_color, warning_color, critical_color : str
        Hex color strings for each tier slice.
    """
    center_x = width / 2
    center_y = height / 2
    radius = min(width, height) / 3 - 20

    total = safe_count + warning_count + critical_count
    if total == 0:
        # Draw empty state text
        canvas.create_text(
            center_x, center_y,
            text="No data",
            fill="#7f8c8d",
            font=("System", 10),
            anchor="center",
        )
        return

    # Draw each slice as a pie slice
    slices = [
        ("SAFE", safe_count, safe_color),
        ("WARNING", warning_count, warning_color),
        ("CRITICAL", critical_count, critical_color),
    ]

    start_angle = 90  # Start at top (12 o'clock)

    for i, (label, count, color) in enumerate(slices):
        if total > 0:
            extent = 360 * count / total
        else:
            extent = 0

        # Draw the pie slice
        canvas.create_arc(
            center_x - radius, center_y - radius,
            center_x + radius, center_y + radius,
            start=start_angle,
            extent=extent,
            style="pieslice",
            outline="",
            fill=color,
        )

        # Calculate middle angle for label
        mid_angle = start_angle + extent / 2
        label_radius = radius * 0.55
        label_x = center_x + label_radius * math.cos(math.radians(mid_angle - 90))
        label_y = center_y - label_radius * math.sin(math.radians(mid_angle - 90))

        # Text label with count and percentage
        pct = f"{100 * count / total:.1f}%" if total > 0 else "0%"
        label_text = f"{label}\n{count} ({pct})"

        # Choose text color for contrast
        text_color = "white" if color in ("#e74c3c", "#2ecc71") else "black"

        canvas.create_text(
            label_x, label_y,
            text=label_text,
            fill=text_color,
            font=("System", 9, "bold"),
            anchor="center",
        )

        start_angle += extent


# ──────────────────────────────────────────────────────────────────────
# Overall % Histogram
# ──────────────────────────────────────────────────────────────────────

def draw_histogram(
    canvas: tk.Canvas,
    width: int,
    height: int,
    subject_data: Dict[str, float],
    max_height: int = 200,
) -> None:
    """Draw an overall % histogram on the given canvas.

    Each bar represents a subject's attendance percentage.
    Bars are labeled with subject code and percentage.

    Parameters
    ----------
    canvas : tk.Canvas
        The Tkinter canvas to draw on.
    width, height : int
        Canvas dimensions.
    subject_data : dict[str, float]
        Mapping of subject code to percentage (0-100).
    max_height : int
        Maximum bar height in pixels.
    """
    canvas.delete("histogram")

    if not subject_data:
        canvas.create_text(
            width / 2, height / 2,
            text="No subject data",
            fill="#7f8c8d",
            font=("System", 12),
            anchor="center",
        )
        return

    bar_width = 35
    bar_spacing = 8
    available_width = width - 100  # Leave margin
    num_subjects = len(subject_data)
    total_width = num_subjects * (bar_width + bar_spacing) - bar_spacing
    start_x = (width - total_width) / 2

    max_pct = max(subject_data.values()) if subject_data else 100
    scale = max_height / max_pct if max_pct > 0 else 1

    for i, (subject, pct) in enumerate(subject_data.items()):
        bar_x = start_x + i * (bar_width + bar_spacing)
        bar_height = pct * scale
        bar_y = height - 40 - bar_height  # 40px from bottom

        # Determine tier color
        if pct >= 75:
            tier = "SAFE"
            bar_color = "#2ecc71"  # green
        elif pct >= 65:
            tier = "WARNING"
            bar_color = "#f39c12"  # orange
        else:
            tier = "CRITICAL"
            bar_color = "#e74c3c"  # red

        # Draw bar foreground
        canvas.create_rectangle(
            bar_x, bar_y,
            bar_x + bar_width, bar_y + bar_height,
            fill=bar_color,
            outline="",
        )

        # Draw subject label below x-axis
        canvas.create_text(
            bar_x + bar_width / 2, height - 15,
            text=subject,
            fill="black",
            font=("System", 8),
            anchor="n",
        )

        # Draw percentage label on top of bar (white text on colored bar)
        pct_text = f"{pct:.1f}%"
        text_color = "white" if bar_color in ("#e74c3c", "#2ecc71") else "black"
        canvas.create_text(
            bar_x + bar_width / 2, bar_y - 5,
            text=pct_text,
            fill=text_color,
            font=("System", 9, "bold"),
            anchor="s",
        )


# ──────────────────────────────────────────────────────────────────────
# Trend Line Chart
# ──────────────────────────────────────────────────────────────────────

def draw_trend_chart(
    canvas: tk.Canvas,
    width: int,
    height: int,
    dates: List[str],
    percentages: List[float],
    warn_threshold: float = 75,
    crit_threshold: float = 65,
) -> None:
    """Draw a trend line chart showing overall % over time.

    Parameters
    ----------
    canvas : tk.Canvas
        The Tkinter canvas to draw on.
    width, height : int
        Canvas dimensions.
    dates : list[str]
        List of date strings.
    percentages : list[float]
        List of overall percentages (0-100).
    warn_threshold, crit_threshold : float
        Horizontal line positions in percentage points.
    """
    canvas.delete("trend")

    if len(dates) < 2 or len(percentages) < 2:
        canvas.create_text(
            width / 2, height / 2,
            text="Not enough data for trend chart",
            fill="#7f8c8d",
            font=("System", 12),
            anchor="center",
        )
        return

    # Add reference lines for 75% and 65%
    margin_left = 50
    margin_bottom = 40
    margin_top = 20
    margin_right = 20

    plot_width = width - margin_left - margin_right
    plot_height = height - margin_top - margin_bottom

    # Find min/max for scaling
    min_pct = min(percentages)
    max_pct = max(percentages)
    if min_pct == max_pct:
        min_pct -= 10
        max_pct += 10

    # Scale functions
    def x_from_idx(i: int) -> float:
        return margin_left + i * plot_width / (len(dates) - 1)

    def y_from_pct(p: float) -> float:
        """Convert percentage to y coordinate (inverted: higher pct = lower y)."""
        return margin_top + (1 - (p - min_pct) / (max_pct - min_pct)) * plot_height

    # Draw axes
    canvas.create_line(margin_left, margin_top, margin_left, height - margin_bottom, axis="y")
    canvas.create_line(margin_left, height - margin_bottom, width - margin_right, height - margin_bottom, axis="x")

    # Draw reference lines (75% and 65%)
    if max_pct > warn_threshold:
        y_warn = y_from_pct(warn_threshold)
        canvas.create_line(margin_left, y_warn, width - margin_right, y_warn, fill="#f39c12", dash=(5, 5))
        # Label
        canvas.create_text(
            margin_left - 5, y_warn,
            text="75%",
            fill="#f39c12",
            font=("System", 8),
            anchor="e",
        )

    if max_pct > crit_threshold:
        y_crit = y_from_pct(crit_threshold)
        canvas.create_line(margin_left, y_crit, width - margin_right, y_crit, fill="#e74c3c", dash=(5, 5))
        # Label
        canvas.create_text(
            margin_left - 5, y_crit,
            text="65%",
            fill="#e74c3c",
            font=("System", 8),
            anchor="e",
        )

    # Draw trend line
    points = []
    for i, pct in enumerate(percentages):
        x = x_from_idx(i)
        y = y_from_pct(pct)
        points.extend([x, y])

    if len(points) >= 4:
        canvas.create_line(
            *points, fill="#e67e22", width=2, smooth=True, tags="trend"
        )

    # Draw data points
    for i, pct in enumerate(percentages):
        x = x_from_idx(i)
        y = y_from_pct(pct)
        canvas.create_oval(
            x - 4, y - 4, x + 4, y + 4,
            fill="#e67e22", outline="white", width=1, tags="trend"
        )

    # Y-axis labels
    for label_pct in [0, 50, 100]:
        if min_pct <= label_pct <= max_pct:
            y = y_from_pct(label_pct)
            canvas.create_line(margin_left - 3, y, margin_left, y, fill="gray")
            canvas.create_text(
                margin_left - 8, y,
                text=f"{label_pct}%",
                fill="gray",
                font=("System", 8),
                anchor="e",
            )