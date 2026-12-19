"""Model-View-Presenter presenter for the attendguard GUI.

The presenter owns the app state, handles user events, runs background jobs
via the JobPool, and communicates results to views via after() polling.

Rule: Contains no domain logic - all math lives in attendguard.service.
Views are thin: they layout widgets and display data forwarded from the presenter.
"""

from __future__ import annotations

import json
import os
import sys
from collections import defaultdict
from fractions import Fraction
from typing import Any, Dict, List, Optional

import tkinter as tk
from tkinter import ttk, filedialog, messagebox

from attendguard.service import (
    load_dataset,
    validate,
    audit,
    student_detail,
    scan_alerts,
    send_alerts,
    alert_history,
    simulate,
    export,
)
from attendguard.theme import (
    TIER_SAFE_bg,
    TIER_WARNING_bg,
    TIER_CRITICAL_bg,
    STATUS_BAR_bg,
    PROGRESS_BAR_bg,
    CARD_PADDING,
    BUTTON_MIN_SIZE,
    TREEVIEW_ROW_HEIGHT,
)
from attendguard.gui.models import (
    StudentViewModel,
    SubjectViewModel,
    AlertViewModel,
    DashboardSummary,
    ChartData,
    SettingsViewModel,
)
from attendguard.gui.i18n import (
    MAIN_WINDOW_TITLE,
    WELCOME_MESSAGE,
    MENU_FILE,
    MENU_VIEW,
    MENU_TOOLS,
    MENU_HELP,
    MENU_FILE_OPEN,
    MENU_FILE_EXPORT,
    MENU_FILE_QUIT,
    MENU_VIEW_THEME,
    MENU_VIEW_REFRESH,
    MENU_TOOLS_SETTINGS,
    MENU_TOOLS_DEMO,
    MENU_HELP_ABOUT,
    MENU_HELP_SHORTCUTS,
    TOOLBAR_OPEN,
    TOOLBAR_DEMO,
    TOOLBAR_ALERTS,
    TOOLBAR_EXPORT,
    NAV_DASHBOARD,
    NAV_STUDENTS,
    NAV_ALERTS,
    NAV_HISTORY,
    NAV_SETTINGS,
    DASHBOARD_TITLE,
    SUMMARY_CARDS_TITLE,
    STUDENTS_LABEL,
    CLASS_AVG_LABEL,
    SAFE_LABEL,
    WARNING_LABEL,
    CRITICAL_LABEL,
    TIER_DONUT_TITLE,
    OVERALL_PCT_HISTOGRAM_TITLE,
    ACTIVE_STREAKS_LABEL,
    DROPS_THIS_WEEK_LABEL,
    SEARCH_PLACEHOLDER,
    FILTER_TIER_LABEL,
    FILTER_SUBJECT_LABEL,
    FILTER_SECTION_LABEL,
    STUDENT_PANEL_TITLE,
    PER_SUBJECT_TITLE,
    TREND_CHART_TITLE,
    WHAT_IF_TITLE,
    ATTRIBUTE_ATTEND,
    ATTRIBUTE_SKIP,
    PROJECTED_PCT_LABEL,
    TIER_LABEL,
    PAST_ALERTS_TITLE,
    SEND_ALERTS_BUTTON,
    FLUSH_OUTBOX_BUTTON,
    CLOSE_BUTTON,
    ALERTS_PANEL_TITLE,
    MODE_DRY_RUN,
    MODE_LIVE,
    MODE_LIVE_CONFIRMATION,
    CHANNEL_CONSOLE,
    CHANNEL_SMS_LOG,
    CHANNEL_NTFY,
    PREVIEW_TITLE,
    ALREADY_SENT_LABEL,
    SETTINGS_DIALOG_TITLE,
    THRESHOLDS_TITLE,
    WARN_LABEL,
    SAFE_LABEL,
    STREAK_LENGTH_LABEL,
    DROP_SENSITIVITY_LABEL,
    NTFY_SERVER_LABEL,
    ALERT_COOLDOWN_LABEL,
    THEME_LABEL,
    FONT_SIZE_LABEL,
    SHOW_CONTACT_DETAILS,
    SAVE_BUTTON,
    CANCEL_BUTTON,
    EMPTY_NO_CSV,
    EMPTY_NO_ALERTS,
    EMPTY_NO_STUDENT,
    EMPTY_NO_HISTORY,
    TIER_DONUT_TITLE,
    OVERALL_HISTOGRAM_TITLE,
    TREND_CHART_TITLE,
)
from attendguard.gui.charts import (
    draw_tier_donut,
    draw_histogram,
    draw_trend_chart,
)
from attendguard.gui.jobs import JobPool, JobResult, run_in_background


class AttendGuardPresenter:
    """MVP presenter for the attendguard GUI."""

    def __init__(self, root: tk.Tk):
        self.root = root
        self.dataset: dict[str, Any] | None = None
        self.current_view: str = "welcome"
        self.settings = SettingsViewModel()
        self.job_pool = None
        self.main_frame: tk.Frame | None = None
        self.navigation_frame: tk.Frame | None = None
        self.content_frame: tk.Frame | None = None
        self.progress_var = tk.DoubleVar()
        self.status_var = tk.StringVar(value="Ready")
        self._setup_main_window()
        self._poll_jobs()

    def _setup_main_window(self) -> None:
        self.root.title(MAIN_WINDOW_TITLE)
        self.root.minsize(800, 600)
        self._create_menu_bar()
        self._create_toolbar()
        self._create_navigation_panel()
        self.content_frame = tk.Frame(self.root, bg="#ecf0f1")
        self.content_frame.pack(side="right", fill="both", expand=True, padx=5, pady=5)
        self.status_bar = tk.Label(
            self.root,
            textvariable=self.status_var,
            bd=1,
            relief="sunken",
            anchor="w",
            bg="#ecf0f1",
            font=("System", 9),
        )
        self.status_bar.pack(side="bottom", fill="x")
        self.show_welcome()

    def _create_menu_bar(self) -> None:
        menubar = tk.Menu(self.root, font=("System", 9))
        file_menu = tk.Menu(menubar, tearoff=0, font=("System", 9))
        file_menu.add_command(label=MENU_FILE_OPEN, command=self._on_open_csv)
        file_menu.add_command(label=MENU_FILE_EXPORT, command=self._on_export)
        file_menu.add_separator()
        file_menu.add_command(label=MENU_FILE_QUIT, command=self._on_closing)
        menubar.add_cascade(label=MENU_FILE, menu=file_menu)
        view_menu = tk.Menu(menubar, tearoff=0, font=("System", 9))
        view_menu.add_command(label=MENU_VIEW_THEME, command=self._open_settings)
        view_menu.add_command(label=MENU_VIEW_REFRESH, command=self._refresh_current_view)
        menubar.add_cascade(label=MENU_VIEW, menu=view_menu)
        tools_menu = tk.Menu(menubar, tearoff=0, font=("System", 9))
        tools_menu.add_command(label=MENU_TOOLS_SETTINGS, command=self._open_settings)
        tools_menu.add_command(label=MENU_TOOLS_DEMO, command=self._on_generate_demo)
        menubar.add_cascade(label=MENU_TOOLS, menu=tools_menu)
        help_menu = tk.Menu(menubar, tearoff=0, font=("System", 9))
        help_menu.add_command(label=MENU_HELP_ABOUT, command=self._show_about)
        help_menu.add_command(label=MENU_HELP_SHORTCUTS, command=self._show_shortcuts)
        menubar.add_cascade(label=MENU_HELP, menu=help_menu)
        self.root.config(menu=menubar)

    def _create_toolbar(self) -> None:
        toolbar = tk.Frame(self.root, bg="#ecf0f1", relief="raised", bd=1)
        toolbar.pack(side="top", fill="x", padx=5, pady=5)
        btn_open = tk.Button(toolbar, text=TOOLBAR_OPEN, width=12, command=self._on_open_csv)
        btn_open.pack(side="left", padx=2)
        btn_demo = tk.Button(toolbar, text=TOOLBAR_DEMO, width=8, command=self._on_generate_demo)
        btn_demo.pack(side="left", padx=2)
        btn_alerts = tk.Button(toolbar, text=TOOLBAR_ALERTS, width=10, command=self._toggle_alerts_view)
        btn_alerts.pack(side="left", padx=2)
        btn_export = tk.Button(toolbar, text=TOOLBAR_EXPORT, width=10, command=self._on_export)
        btn_export.pack(side="left", padx=2)

    def _create_navigation_panel(self) -> None:
        self.navigation_frame = tk.Frame(self.root, bg="#2c3e9b", width=180)
        self.navigation_frame.pack(side="left", fill="y", padx=0, pady=5)
        self.navigation_frame.pack_propagate(False)
        tk.Label(
            self.navigation_frame,
            text="Red Line",
            fg="white",
            bg="#2c3e9b",
            font=("System", 13, "bold"),
            pady=10,
        ).pack(fill="x")
        btn_style = {"font": ("System", 10), "bg": "#34495e", "fg": "white",
                    "anchor": "w", "padx": 8, "pady": 4}
        tk.Button(self.navigation_frame, text=NAV_DASHBOARD, **btn_style,
                 command=self.show_dashboard).pack(fill="x", padx=5, pady=2)
        tk.Button(self.navigation_frame, text=NAV_STUDENTS, **btn_style,
                 command=self.show_students).pack(fill="x", padx=5, pady=2)
        tk.Button(self.navigation_frame, text=NAV_ALERTS, **btn_style,
                 command=self.show_alerts).pack(fill="x", padx=5, pady=2)
        tk.Button(self.navigation_frame, text=NAV_HISTORY, **btn_style,
                 command=self.show_history).pack(fill="x", padx=5, pady=2)
        tk.Button(self.navigation_frame, text=NAV_SETTINGS, **btn_style,
                 command=self._open_settings).pack(fill="x", padx=5, pady=2)

    def _clear_content(self) -> None:
        if self.content_frame:
            for widget in self.content_frame.winfo_children():
                widget.destroy()

    def show_welcome(self) -> None:
        self._clear_content()
        self.current_view = "welcome"
        frame = tk.Frame(self.content_frame, bg="#ecf0f1", padx=40, pady=40)
        frame.pack(expand=True)
        tk.Label(
            frame,
            text=MAIN_WINDOW_TITLE,
            fg="#2c3e9b",
            font=("System", 14, "bold"),
            bg="#ecf0f1",
        ).pack(pady=(0, 20))
        tk.Label(
            frame,
            text=WELCOME_MESSAGE,
            fg="#5d6d7e",
            font=("System", 12),
            bg="#ecf0f1",
            justify="center",
        ).pack(pady=10)
        btn_frame = tk.Frame(frame, bg="#ecf0f1")
        btn_frame.pack()
        tk.Button(
            btn_frame,
            text="Open CSV",
            font=("System", 11, "bold"),
            bg="#3498db",
            fg="white",
            width=15,
            command=self._on_open_csv,
        ).pack(side="left", padx=10)
        tk.Button(
            btn_frame,
            text="Generate Demo Data",
            font=("System", 11),
            bg="#95a5a6",
            fg="white",
            width=18,
            command=self._on_generate_demo,
        ).pack(side="left", padx=10)

    def show_dashboard(self) -> None:
        self._clear_content()
        self.current_view = "dashboard"
        self._build_dashboard()

    def show_students(self) -> None:
        self._clear_content()
        self.current_view = "students"
        self._build_students_table()

    def show_alerts(self) -> None:
        self._clear_content()
        self.current_view = "alerts"
        self._build_alerts_panel()

    def show_history(self) -> None:
        self._clear_content()
        self.current_view = "history"
        self._build_history_panel()

    def _refresh_current_view(self) -> None:
        if self.current_view == "dashboard":
            self._build_dashboard()
        elif self.current_view == "students":
            self._build_students_table()
        elif self.current_view == "alerts":
            self._build_alerts_panel()
        elif self.current_view == "history":
            self._build_history_panel()
        elif self.current_view == "welcome":
            self.show_welcome()

    def _build_dashboard(self) -> None:
        if not self.dataset:
            tk.Label(
                self.content_frame,
                text=EMPTY_NO_CSV,
                fg="#5d6d7e",
                bg="#ecf0f1",
                font=("System", 12),
            ).pack(expand=True)
            return
        from collections import defaultdict
        summary = self._compute_dashboard_summary(self.dataset)
        frame = tk.Frame(self.content_frame, bg="#ecf0f1", padx=20, pady=20)
        frame.pack(fill="both", expand=True)
        cards_frame = tk.Frame(frame, bg="#ecf0f1")
        cards_frame.pack(fill="x", pady=(0, 20))
        safe_card = tk.Frame(cards_frame, bg=TIER_SAFE_bg, padx=CARD_PADDING, pady=CARD_PADDING)
        safe_card.pack(side="left", fill="both", expand=True)
        tk.Label(safe_card, text=str(summary["safe_count"]), fg="white",
                font=("System", 12, "bold"), bg=TIER_SAFE_bg).pack()
        tk.Label(safe_card, text=SAFE_LABEL, fg="white", bg=TIER_SAFE_bg,
                font=("System", 10)).pack()
        warning_card = tk.Frame(cards_frame, bg=TIER_WARNING_bg, padx=CARD_PADDING, pady=CARD_PADDING)
        warning_card.pack(side="left", fill="both", expand=True)
        tk.Label(warning_card, text=str(summary["warning_count"]), fg="white",
                font=("System", 12, "bold"), bg=TIER_WARNING_bg).pack()
        tk.Label(warning_card, text=WARNING_LABEL, fg="white", bg=TIER_WARNING_bg,
                font=("System", 10)).pack()
        critical_card = tk.Frame(cards_frame, bg=TIER_CRITICAL_bg, padx=CARD_PADDING, pady=CARD_PADDING)
        critical_card.pack(side="left", fill="both", expand=True)
        tk.Label(critical_card, text=str(summary["critical_count"]), fg="white",
                font=("System", 12, "bold"), bg=TIER_CRITICAL_bg).pack()
        tk.Label(critical_card, text=CRITICAL_LABEL, fg="white", bg=TIER_CRITICAL_bg,
                font=("System", 10)).pack()
        avg_frame = tk.Frame(frame, bg="#ecf0f1")
        avg_frame.pack(fill="x", pady=5)
        tk.Label(avg_frame, text=f"{CLASS_AVG_LABEL}: {summary['class_avg_pct']:.1f}%",
                font=("System", 10), bg="#ecf0f1").pack(anchor="w")
        chart_frame = tk.LabelFrame(frame, text=TIER_DONUT_TITLE, bg="#ecf0f1",
                                   font=("System", 10, "bold"))
        chart_frame.pack(fill="both", expand=True, pady=10)
        canvas = tk.Canvas(chart_frame, width=300, height=300, bg="white")
        canvas.pack(padx=10, pady=10)
        draw_tier_donut(canvas, 300, 300,
                       summary["safe_count"], summary["warning_count"], summary["critical_count"])
        hist_frame = tk.LabelFrame(frame, text=OVERALL_PCT_HISTOGRAM_TITLE, bg="#ecf0f1",
                                  font=("System", 10, "bold"))
        hist_frame.pack(fill="both", expand=True, pady=5)
        canvas_hist = tk.Canvas(hist_frame, width=600, height=250, bg="white")
        canvas_hist.pack(padx=10, pady=10)
        subject_pcts = self._compute_subject_percentages(self.dataset)
        draw_histogram(canvas_hist, 600, 250, subject_pcts)
        stats_frame = tk.Frame(frame, bg="#ecf0f1")
        stats_frame.pack(fill="x", pady=5)
        tk.Label(stats_frame, text=f"{ACTIVE_STREAKS_LABEL}: {summary['active_streaks']}",
                font=("System", 10), bg="#ecf0f1").pack(anchor="w")
        tk.Label(stats_frame, text=f"{DROPS_THIS_WEEK_LABEL}: {summary['drops_this_week']}",
                font=("System", 10), bg="#ecf0f1").pack(anchor="w")
        table_frame = tk.LabelFrame(frame, text="Student Table", bg="#ecf0f1",
                                   font=("System", 10, "bold"))
        table_frame.pack(fill="both", expand=True, pady=5)
        columns = ("id", "name", "section", "%", "worst", "tier", "bunks", "recover")
        tree = ttk.Treeview(table_frame, columns=columns, show="headings", height=6)
        headings = {"id": "ID", "name": "Name", "section": "Section",
                   "%": "%", "worst": "Worst", "tier": "Tier",
                   "bunks": "Bunks", "recover": "Recover"}
        for col, hd in headings.items():
            tree.heading(col, text=hd)
            if col == "%":
                tree.column(col, width=60, minwidth=60, anchor="e")
            elif col in ("bunks", "recover"):
                tree.column(col, width=50, minwidth=50, anchor="e")
            else:
                tree.column(col, width=100, minwidth=100, anchor="w")
        scrollbar = ttk.Scrollbar(table_frame, orient="vertical", command=tree.yview)
        tree.configure(yscrollcommand=scrollbar.set)
        tree.pack(side="left", fill="both", expand=True)
        scrollbar.pack(side="right", fill="y")
        students = self._get_all_students(self.dataset)
        for student in students[:20]:
            values = (student["student_id"], student["student_name"],
                     student.get("section", ""),
                     f"{student['overall_pct']:.1f}%",
                     student.get("worst_subject", "N/A"),
                     student["overall_tier"],
                     student.get("bunks", 0), student.get("recovery", 0))
            tree.insert("", "end", values=values)
        tree.bind("<Double-1>", lambda e: self._on_student_double_click(tree))

    def _compute_dashboard_summary(self, ds: dict[str, Any]) -> dict[str, Any]:
        valid = ds.get("valid", [])
        total_students = len(set(r["student_id"] for r in valid)) if valid else 0
        tier_counts = {"SAFE": 0, "WARNING": 0, "CRITICAL": 0}
        for r in valid:
            tier_counts[r.get("tier", "SAFE")] = tier_counts.get(r.get("tier", "SAFE"), 0) + 1
        total_attended = sum(r.get("attended", 0) for r in valid)
        total_held = sum(r.get("total", 0) for r in valid)
        class_avg = (float(total_attended) / float(total_held) * 100) if total_held > 0 else 0.0
        return {
            "safe_count": tier_counts["SAFE"],
            "warning_count": tier_counts["WARNING"],
            "critical_count": tier_counts["CRITICAL"],
            "class_avg_pct": class_avg,
            "active_streaks": 0,
            "drops_this_week": 0,
        }

    def _compute_subject_percentages(self, ds: dict[str, Any]) -> dict[str, float]:
        from collections import defaultdict
        valid = ds.get("valid", [])
        sub_stats = defaultdict(lambda: {"attended": 0, "total": 0})
        for r in valid:
            subj = r.get("subject_code", "")
            sub_stats[subj]["total"] += 1
            if r.get("status") in ("P", "OD"):
                sub_stats[subj]["attended"] += 1
        return {
            subj: float(stats["attended"]) / float(stats["total"]) * 100
            for subj, stats in sub_stats.items()
            if stats["total"] > 0
        }

    def _get_all_students(self, ds: dict[str, Any]) -> List[dict[str, Any]]:
        from collections import defaultdict
        valid = ds.get("valid", [])
        student_data = defaultdict(lambda: {"attended": 0, "total": 0,
                                           "worst_subject": "N/A", "tier": "SAFE",
                                           "bunks": 0, "recovery": 0})
        for r in valid:
            sid = r["student_id"]
            student_data[sid]["total"] += 1
            if r.get("status") in ("P", "OD"):
                student_data[sid]["attended"] += 1
        result = []
        for sid, stats in student_data.items():
            pct = float(stats["attended"]) / float(stats["total"]) * 100 if stats["total"] > 0 else 0
            from attendguard.calc import tier_from_pct, overall_tier, bunks_remaining, classes_to_recover
            tier = tier_from_pct(Fraction(pct, 100))
            bunks = bunks_remaining(stats["attended"], stats["total"])
            recovery = classes_to_recover(stats["attended"], stats["total"])
            student_records = [r for r in valid if r["student_id"] == sid]
            subject_tiers = {}
            for rec in student_records:
                subj = rec.get("subject_code", "")
                sub_pct = float(rec.get("attended", 0)) / float(rec.get("total", 1)) * 100
                from attendguard.calc import tier_from_pct as tpt
                subject_tiers[subj] = tpt(Fraction(int(sub_pct), 10))
            worst_subj = max(subject_tiers, key=subject_tiers.get) if subject_tiers else "N/A"
            overall_t = overall_tier(Fraction(pct, 100)) if pct > 0 else "SAFE"
            result.append({
                "student_id": sid,
                "student_name": next(
                    (r["student_name"] for r in valid if r["student_id"] == sid),
                    "Unknown",
                ),
                "section": "N/A",
                "overall_pct": pct,
                "worst_subject": worst_subj,
                "overall_tier": overall_t,
                "bunks": bunks,
                "recovery": recovery,
            })
        return result

    def _build_students_table(self) -> None:
        if not self.dataset:
            tk.Label(
                self.content_frame,
                text=EMPTY_NO_CSV,
                fg="#5d6d7e",
                bg="#ecf0f1",
                font=("System", 12),
            ).pack(expand=True)
            return
        frame = tk.Frame(self.content_frame, bg="#ecf0f1", padx=20, pady=20)
        frame.pack(fill="both", expand=True)
        filt_frame = tk.Frame(frame, bg="#ecf0f1")
        filt_frame.pack(fill="x", pady=(0, 10))
        tk.Label(filt_frame, text="Search:", bg="#ecf0f1").pack(side="left")
        search_var = tk.StringVar()
        tk.Entry(filt_frame, textvariable=search_var, width=30).pack(side="left", padx=5)
        tk.Label(filt_frame, text=FILTER_TIER_LABEL, bg="#ecf0f1").pack(side="left", padx=(20, 2))
        tier_var = tk.StringVar(value="---")
        ttk.Combobox(filt_frame, textvariable=tier_var,
                    values=["---", "SAFE", "WARNING", "CRITICAL"], state="readonly").pack(side="left", padx=2)
        columns = ("id", "name", "section", "%", "worst", "tier", "bunks", "recover")
        tree = ttk.Treeview(frame, columns=columns, show="headings", height=15)
        headings = {"id": "ID", "name": "Name", "section": "Section",
                   "%": "%", "worst": "Worst Subj", "tier": "Tier",
                   "bunks": "Bunks", "recover": "Recover"}
        for col, hd in headings.items():
            tree.heading(col, text=hd)
            if col == "%":
                tree.column(col, width=60, minwidth=60, anchor="e")
            elif col in ("bunks", "recover"):
                tree.column(col, width=50, minwidth=50, anchor="e")
            else:
                tree.column(col, width=100, minwidth=100, anchor="w")
        scrollbar = ttk.Scrollbar(frame, orient="vertical", command=tree.yview)
        tree.configure(yscrollcommand=scrollbar.set)
        tree.pack(side="left", fill="both", expand=True)
        scrollbar.pack(side="right", fill="y")
        students = self._get_all_students(self.dataset)
        for s in students:
            tags = ("warning",) if s["overall_tier"] == "WARNING" else (
                ("critical",) if s["overall_tier"] == "CRITICAL" else ())
            tree.insert("", "end", values=(
                s["student_id"], s["student_name"], s["section"],
                f"{s['overall_pct']:.1f}%", s["worst_subject"], s["overall_tier"],
                s["bunks"], s["recovery"]), tags=tags)
        tree.tag_configure("warning", background="#f39c12", foreground="white")
        tree.tag_configure("critical", background="#e74c3c", foreground="white")
        search_entry = tk.Entry(filt_frame, textvariable=search_var, width=30)
        search_entry.pack(side="left", padx=5)
        search_entry.bind("<KeyRelease>",
                 lambda e: self._apply_filters(tree, students, search_var.get(), tier_var.get()))
        tree.bind("<Double-1>", lambda e: self._on_student_double_click(tree))

    def _apply_filters(self, tree, students, query, tier_filter) -> None:
        for r in tree.get_children():
            tree.delete(r)
        for s in students:
            match = True
            if query:
                match = match or query in str(s[1]).lower() or query in str(s[0]).lower()
            if tier_filter != "---":
                match = match and s["overall_tier"] == tier_filter
            if match:
                tree.insert("", "end", values=(
                    s["student_id"], s["student_name"], s["section"],
                    f"{s['overall_pct']:.1f}%", s["worst_subject"], s["overall_tier"],
                    s["bunks"], s["recovery"]))

    def _build_alerts_panel(self) -> None:
        if not self.dataset:
            tk.Label(
                self.content_frame,
                text=EMPTY_NO_CSV,
                fg="#5d6d7e",
                bg="#ecf0f1",
                font=("System", 12),
            ).pack(expand=True)
            return
        frame = tk.Frame(self.content_frame, bg="#ecf0f1", padx=20, pady=20)
        frame.pack(fill="both", expand=True)
        mode_frame = tk.LabelFrame(frame, text=ALERTS_PANEL_TITLE, bg="#ecf0f1",
                                  font=("System", 10, "bold"))
        mode_frame.pack(fill="x", pady=5)
        self.var_alert_mode = tk.StringVar(value=MODE_DRY_RUN)
        tk.Radiobutton(mode_frame, text=MODE_DRY_RUN, variable=self.var_alert_mode,
                      value=MODE_DRY_RUN, bg="#ecf0f1",
                      indicatoron=False, width=10).pack(anchor="w", padx=5, pady=2)
        tk.Radiobutton(mode_frame, text=MODE_LIVE, variable=self.var_alert_mode,
                      value=MODE_LIVE, bg="#ecf0f1",
                      indicatoron=False, width=10).pack(anchor="w", padx=5, pady=2)
        channel_frame = tk.LabelFrame(frame, text="Channel", bg="#ecf0f1",
                                     font=("System", 10, "bold"))
        channel_frame.pack(fill="x", pady=5)
        self.var_alert_channel = tk.StringVar(value=CHANNEL_CONSOLE)
        for ch in [CHANNEL_CONSOLE, CHANNEL_SMS_LOG, CHANNEL_NTFY]:
            tk.Radiobutton(channel_frame, text=ch, variable=self.var_alert_channel,
                          value=ch, bg="#ecf0f1",
                          indicatoron=False, width=20).pack(anchor="w", padx=5, pady=1)
        tree_frame = tk.Frame(frame, bg="#ecf0f1")
        tree_frame.pack(fill="both", expand=True, pady=5)
        columns = ("student", "type", "priority", "message", "channel", "already_sent")
        tree = ttk.Treeview(tree_frame, columns=columns, show="headings", height=10)
        headings = {"student": "Student", "type": "Type", "priority": "Priority",
                   "message": "Message Preview", "channel": "Channel", "already_sent": "Sent"}
        for col, hd in headings.items():
            tree.heading(col, text=hd)
            if col == "message":
                tree.column(col, width=300, minwidth=300, anchor="w")
            elif col == "already_sent":
                tree.column(col, width=60, minwidth=60, anchor="center")
            else:
                tree.column(col, width=100, minwidth=100, anchor="w")
        scrollbar = ttk.Scrollbar(tree_frame, orient="vertical", command=tree.yview)
        tree.configure(yscrollcommand=scrollbar.set)
        tree.pack(side="left", fill="both", expand=True)
        scrollbar.pack(side="right", fill="y")
        from attendguard.service import scan_alerts
        self._populate_alerts(tree, scan_alerts(self.dataset))
        btn_frame = tk.Frame(frame, bg="#ecf0f1")
        btn_frame.pack(fill="x", pady=5)
        tk.Button(btn_frame, text="Dry Run",
                 bg="#2ecc71", fg="white", width=12,
                 command=lambda: self._send_alerts(dry_run_mode=True)).pack(side="left", padx=5)
        tk.Button(btn_frame, text="Send Alerts (live confirmation required)",
                 bg="#e74c3c", fg="white", width=24,
                 command=lambda: self._send_alerts_live_confirm()).pack(side="left", padx=5)
        tk.Button(btn_frame, text="Flush Outbox",
                 bg="#9b59b6", fg="white", width=12,
                 command=self._flush_outbox).pack(side="right", padx=5)
        tk.Label(
            frame,
            text="Phone numbers masked unless Settings \u2192 Show contact details",
            fg="#7f8c8d", bg="#ecf0f1", font=("System", 9),
        ).pack(anchor="w", pady=5)

    def _populate_alerts(self, tree, alerts) -> None:
        from attendguard.service import scan_alerts as _sa
        if alerts is None:
            alerts = _sa(self.dataset)
        for r in tree.get_children():
            tree.delete(r)
        for alert in alerts:
            if alert["alert_type"] == "LONG_LEAVE":
                msg = f"{alert['streak_length']}-day leave streak"
            elif alert["alert_type"] == "SUDDEN_DROP":
                msg = f"{alert['drop_percentage_points']}pp drop"
            elif alert["alert_type"] == "TIER_WARNING":
                msg = f"Tier WARNING ({alert['subject_code']})"
            elif alert["alert_type"] == "TIER_CRITICAL":
                msg = f"Tier CRITICAL ({alert['subject_code']})"
            else:
                msg = alert["message"] or "No message"
            already_sent = "yes" if alert.get("fingerprint") else "no"
            values = (alert["student_id"], alert["alert_type"],
                     alert["priority"].upper(), msg,
                     alert.get("subject_code", ""), already_sent)
            tree.insert("", "end", values=values)

    def _send_alerts(self, dry_run_mode: bool = True) -> None:
        from attendguard.service import send_alerts
        from attendguard.gui.i18n import MODE_LIVE
        channel = self.var_alert_channel.get()
        send = not dry_run_mode
        if not dry_run_mode and self.var_alert_mode.get() == MODE_LIVE:
            alerts = scan_alerts(self.dataset)
            count = len(alerts)
            confirm = messagebox.askyesno("Confirm Alert Sending",
                 f"Send {count} alerts to {channel} channel?",
                 detail="Type 'SEND' to confirm.")
            if not confirm:
                return
        self.status_var.set("Sending alerts...")
        def run_send():
            return send_alerts(self.dataset, channel=channel, send=send)
        def on_result(result: JobResult):
            if result.is_ok:
                sent_data = result.data
                self.status_var.set(f"Sent {sent_data['sent']} alerts")
                self._refresh_current_view()
            else:
                self.status_var.set(f"Error: {result.error}")
                messagebox.showerror("Alert Error", f"Failed to send alerts: {result.error}")
        pool = run_in_background(run_send, on_result=on_result)
        pool.poll()

    def _send_alerts_live_confirm(self) -> None:
        from attendguard.service import scan_alerts
        from attendguard.gui.i18n import MODE_LIVE_CONFIRMATION
        alerts = scan_alerts(self.dataset)
        channel = self.var_alert_channel.get()
        msg = MODE_LIVE_CONFIRMATION.format(count=len(alerts), channel=channel)
        confirm = messagebox.askyesno("Confirm Live Alert Sending", msg)
        if confirm:
            self._send_alerts(dry_run_mode=False)

    def _flush_outbox(self) -> None:
        from attendguard.state import State
        State().flush_outbox()
        self.status_var.set("Flushed outbox of failed sends")
        messagebox.showinfo("Outbox Flushed", "Flushed outbox of failed sends")

    def _build_history_panel(self) -> None:
        frame = tk.Frame(self.content_frame, bg="#ecf0f1", padx=20, pady=20)
        frame.pack(fill="both", expand=True)
        filt_frame = tk.Frame(frame, bg="#ecf0f1")
        filt_frame.pack(fill="x", pady=(0, 10))
        tk.Label(filt_frame, text="Student:", bg="#ecf0f1").pack(side="left")
        student_filter = tk.StringVar()
        ttk.Combobox(filt_frame, textvariable=student_filter, width=20, state="readonly").pack(side="left", padx=5)
        tk.Label(filt_frame, text="Channel:", bg="#ecf0f1").pack(side="left", padx=(20, 2))
        channel_filter = tk.StringVar()
        ttk.Combobox(filt_frame, textvariable=channel_filter,
                    values=["console", "sms-log", "ntfy"], state="readonly").pack(side="left", padx=2)
        columns = ("student", "type", "tier", "sent_at", "channel", "status")
        tree = ttk.Treeview(frame, columns=columns, show="headings", height=15)
        headings = {"student": "Student", "type": "Type", "tier": "Tier",
                   "sent_at": "Sent At", "channel": "Channel", "status": "Status"}
        for col, hd in headings.items():
            tree.heading(col, text=hd)
            if col == "sent_at":
                tree.column(col, width=100, minwidth=100)
            elif col == "status":
                tree.column(col, width=70, minwidth=70, anchor="center")
            else:
                tree.column(col, width=100, minwidth=100, anchor="w")
        scrollbar = ttk.Scrollbar(frame, orient="vertical", command=tree.yview)
        tree.configure(yscrollcommand=scrollbar.set)
        tree.pack(side="left", fill="both", expand=True)
        scrollbar.pack(side="right", fill="y")
        from attendguard.service import alert_history
        self._populate_history(tree, alert_history(""), student_filter.get(), channel_filter.get())

    def _populate_history(self, tree, history, student_filter, channel_filter) -> None:
        filtered = [h for h in history if
                   (not student_filter or h.get("student_id", "") == student_filter) and
                   (not channel_filter or h.get("channel", "") == channel_filter)]
        for r in tree.get_children():
            tree.delete(r)
        for h in reversed(filtered):
            values = (h.get("student_id", ""), h.get("alert_type", ""),
                     h.get("tier", ""), h.get("sent_at", ""),
                     h.get("channel", ""), h.get("status", ""))
            tree.insert("", "end", values=values)
        if not filtered:
            tk.Label(frame, text=EMPTY_NO_HISTORY, fg="#5d6d7e",
                  bg="#ecf0f1", font=("System", 11)).pack(expand=True)

    def _open_settings(self) -> None:
        dialog = tk.Toplevel(self.root)
        dialog.title(SETTINGS_DIALOG_TITLE)
        dialog.geometry("400x500")
        dialog.resizable(False, False)
        dialog.transient(self.root)
        dialog.grab_set()
        form_frame = tk.Frame(dialog, padx=20, pady=20, bg="#ecf0f1")
        form_frame.pack(fill="both", expand=True)
        tk.Label(form_frame, text=THRESHOLDS_TITLE, font=("System", 10, "bold"), bg="#ecf0f1").pack(anchor="w", pady=(0, 10))
        tk.Label(form_frame, text=WARN_LABEL, bg="#ecf0f1").pack(anchor="w")
        warn_var = tk.IntVar(value=self.settings.warn_threshold)
        tk.Entry(form_frame, textvariable=warn_var, width=10).pack(anchor="w", pady=2)
        tk.Label(form_frame, text=SAFE_LABEL, bg="#ecf0f1").pack(anchor="w")
        safe_var = tk.IntVar(value=self.settings.safe_threshold)
        tk.Entry(form_frame, textvariable=safe_var, width=10).pack(anchor="w", pady=2)
        tk.Label(form_frame, text=STREAK_LENGTH_LABEL, bg="#ecf0f1").pack(anchor="w")
        streak_var = tk.IntVar(value=self.settings.streak_length)
        tk.Entry(form_frame, textvariable=streak_var, width=10).pack(anchor="w", pady=2)
        tk.Label(form_frame, text=DROP_SENSITIVITY_LABEL, bg="#ecf0f1").pack(anchor="w")
        drop_var = tk.IntVar(value=self.settings.drop_sensitivity)
        tk.Entry(form_frame, textvariable=drop_var, width=10).pack(anchor="w", pady=2)
        tk.Label(form_frame, text=NTFY_SERVER_LABEL, bg="#ecf0f1").pack(anchor="w", pady=(10, 0))
        ntfy_var = tk.StringVar(value=self.settings.ntfy_server)
        tk.Entry(form_frame, textvariable=ntfy_var, width=30).pack(anchor="w", pady=2)
        tk.Label(form_frame, text=ALERT_COOLDOWN_LABEL, bg="#ecf0f1").pack(anchor="w", pady=(10, 0))
        cooldown_var = tk.IntVar(value=self.settings.alert_cooldown)
        tk.Entry(form_frame, textvariable=cooldown_var, width=10).pack(anchor="w", pady=2)
        tk.Label(form_frame, text=THEME_LABEL, bg="#ecf0f1").pack(anchor="w", pady=(10, 0))
        tk.Frame(form_frame, bg="#ecf0f1").pack(anchor="w", pady=2)
        tk.Radiobutton(tk.Frame(form_frame, bg="#ecf0f1"), text="Light",
                      variable=tk.StringVar(value=self.settings.theme), value="light",
                      bg="#ecf0f1").pack(side="left")
        tk.Radiobutton(tk.Frame(form_frame, bg="#ecf0f1"), text="Dark",
                      variable=tk.StringVar(value=self.settings.theme), value="dark",
                      bg="#ecf0f1").pack(side="left", padx=(20, 0))
        tk.Label(form_frame, text=FONT_SIZE_LABEL, bg="#ecf0f1").pack(anchor="w", pady=(10, 0))
        font_size_var = tk.IntVar(value=self.settings.font_size)
        tk.Spinbox(form_frame, from_=8, to=24, textvariable=font_size_var, width=10).pack(anchor="w", pady=2)
        show_var = tk.BooleanVar(value=self.settings.show_contact_details)
        tk.Checkbutton(form_frame, text=SHOW_CONTACT_DETAILS, variable=show_var, bg="#ecf0f1").pack(anchor="w", pady=5)
        tk.Label(
            form_frame,
            text="ATTENDGUARD_SECRET is missing! Set env var to use Live alert sending.",
            fg="#e74c3c", bg="#fdd", font=("System", 9), wraplength=350,
        ).pack(anchor="w", pady=5)
        btn_frame = tk.Frame(dialog, bg="#ecf0f1")
        btn_frame.pack(fill="x", pady=15)
        def on_save():
            try:
                self.settings.warn_threshold = max(0, min(100, int(warn_var.get())))
                self.settings.safe_threshold = max(0, min(100, int(safe_var.get())))
                self.settings.streak_length = max(1, int(streak_var.get()))
                self.settings.drop_sensitivity = max(0, min(50, int(drop_var.get())))
                self.settings.ntfy_server = ntfy_var.get() or "https://ntfy.sh"
                self.settings.alert_cooldown = max(0, min(30, int(cooldown_var.get())))
                self.settings.theme = tk.StringVar(value=self.settings.theme).get()
                self.settings.font_size = max(8, min(24, int(font_size_var.get())))
                self.settings.show_contact_details = show_var.get()
                dialog.destroy()
                self._refresh_current_view()
                self.status_var.set("Settings saved")
            except ValueError:
                messagebox.showerror("Invalid Input", "Please enter valid numbers.")
        tk.Button(btn_frame, text=SAVE_BUTTON, bg="#27ae60", fg="white", width=10, command=on_save).pack(side="right", padx=5)
        tk.Button(btn_frame, text=CANCEL_BUTTON, bg="#95a5a6", fg="white", width=10, command=dialog.destroy).pack(side="right", padx=5)

    def _on_open_csv(self) -> None:
        filetypes = [("CSV files", "*.csv"), ("All files", "*.*")]
        path = filedialog.askopenfilename(filetypes=filetypes)
        if not path:
            return
        self.status_var.set(f"Loading {path}...")
        self.root.update_idletasks()
        try:
            from attendguard.service import load_dataset, validate
            ds = load_dataset(path)
            result = validate(ds)
            if result["errors"]:
                em = "Validation errors:\\n"
                for e in result["errors"][:10]:
                    em += f"  Row {e['row_number']}: {e['message']}\\n"
                if len(result["errors"]) > 10:
                    em += f"  ... and {len(result["errors"]) - 10} more"
                messagebox.showerror("Load Error", em)
                self.status_var.set("Error loading file")
                return
            self.dataset = result
            self.show_dashboard()
            self.status_var.set(f"Loaded {len(self.dataset.get('valid', []))} valid rows")
        except Exception as e:
            messagebox.showerror("Load Error", f"Failed to load CSV: {e}")
            self.status_var.set("Error loading file")

    def _on_generate_demo(self) -> None:
        from attendguard.demo import generate_demo_data
        generate_demo_data(seed=42, students=20, days=60)
        messagebox.showinfo("Demo Data", "Generated synthetic data with 20 students over 60 days")
        self.show_welcome()

    def _on_export(self) -> None:
        if not self.dataset:
            messagebox.showwarning("No Data", "No data loaded to export.")
            return
        path = filedialog.asksaveasfilename(
            defaultextension=".csv",
            filetypes=[("CSV", ".csv"), ("JSON", ".json"), ("HTML", ".html")],
        )
        if not path:
            return
        fmt = path.split(".")[-1] if "." in path else "csv"
        try:
            from attendguard.service import export
            export(self.dataset, fmt=fmt, path=path)
            self.status_var.set(f"Exported to {path}")
            messagebox.showinfo("Export", f"Data exported to {path}")
        except Exception as e:
            self.status_var.set("Export failed")
            messagebox.showerror("Export Error", f"Failed to export: {e}")

    def _toggle_alerts_view(self) -> None:
        views = {"dashboard": "show_students", "students": "show_alerts",
                "alerts": "show_dashboard"}
        target = views.get(self.current_view, "show_dashboard")
        getattr(self, target)()

    def _on_student_double_click(self, tree: ttk.Treeview) -> None:
        selection = tree.selection()
        if not selection:
            return
        item = tree.item(selection[0])
        values = item["values"]
        self.show_student_panel(values[0], values[1])

    def show_student_panel(self, student_id: str, student_name: str) -> None:
        if not self.dataset:
            messagebox.showwarning("No Data", "No dataset loaded.")
            return
        from attendguard.service import student_detail
        detail = student_detail(self.dataset, student_id)
        frame = tk.Frame(self.content_frame, bg="#ecf0f1", padx=20, pady=20)
        frame.pack(fill="both", expand=True)
        header_frame = tk.Frame(frame, bg="#ecf0f1")
        header_frame.pack(fill="x", pady=(0, 15))
        tk.Label(header_frame, text=f"{STUDENT_PANEL_TITLE} - {student_name} ({student_id})",
              font=("System", 12, "bold"), bg="#ecf0f1").pack(anchor="w")
        subj_frame = tk.LabelFrame(frame, text=PER_SUBJECT_TITLE, bg="#ecf0f1",
                                  font=("System", 10, "bold"))
        subj_frame.pack(fill="both", expand=True, pady=5)
        columns = ("subject", "attended", "total", "%", "tier", "bunks", "recovery")
        tree = ttk.Treeview(subj_frame, columns=columns, show="headings", height=8)
        headings = {"subject": "Subject", "attended": "Attended", "total": "Total",
                   "%": "%", "tier": "Tier", "bunks": "Bunks", "recovery": "Recover"}
        for col, hd in headings.items():
            tree.heading(col, text=hd)
            if col == "%":
                tree.column(col, width=60, minwidth=60, anchor="e")
            elif col in ("bunks", "recovery"):
                tree.column(col, width=50, minwidth=50, anchor="e")
            else:
                tree.column(col, width=100, minwidth=100, anchor="w")
        scrollbar = ttk.Scrollbar(subj_frame, orient="vertical", command=tree.yview)
        tree.configure(yscrollcommand=scrollbar.set)
        tree.pack(side="left", fill="both", expand=True)
        scrollbar.pack(side="right", fill="y")
        for subj_code, sstats in detail["subjects"].items():
            tree.insert("", "end", values=(subj_code, sstats["attended"], sstats["total"],
                 f"{sstats['pct']:.1f}%", sstats["tier"], sstats["bunks"], sstats["recovery"]))
        sim_frame = tk.LabelFrame(frame, text=WHAT_IF_TITLE, bg="#ecf0f1",
                                 font=("System", 10, "bold"))
        sim_frame.pack(fill="x", pady=5, expand=False)
        tk.Label(sim_frame, text=f"{ATTRIBUTE_ATTEND}:").pack(anchor="w")
        attend_var = tk.IntVar(value=0)
        tk.Spinbox(sim_frame, from_=0, to=100, textvariable=attend_var, width=10).pack(anchor="w", pady=2)
        tk.Label(sim_frame, text=f"{ATTRIBUTE_SKIP}:").pack(anchor="w")
        skip_var = tk.IntVar(value=0)
        tk.Spinbox(sim_frame, from_=0, to=100, textvariable=skip_var, width=10).pack(anchor="w", pady=2)
        def compute_projected():
            attend = attend_var.get()
            skip = skip_var.get()
            from attendguard.service import simulate
            result = simulate(self.dataset, student_id, attend, skip)
            messagebox.showinfo("Projection",
                 f"Current: {detail['overall_pct']:.1f}% ({detail['overall_tier']})\\n"
                 f"Projected: {result['projected_pct']:.1f}% ({result['projected_tier']})\\n"
                 f"Change: {result['adjustment']:.1f} percentage points")
        tk.Button(sim_frame, text="Compute", command=compute_projected).pack(anchor="w", pady=5)
        alerts_frame = tk.LabelFrame(frame, text=PAST_ALERTS_TITLE, bg="#ecf0f1",
                                    font=("System", 10, "bold"))
        alerts_frame.pack(fill="x", pady=5, expand=False)
        from attendguard.service import alert_history
        history = alert_history(student_id)
        if history:
            for h in history[:5]:
                tk.Label(alerts_frame,
                      text=f"{h['alert_type']} ({h['tier']}) on {h['sent_at']}",
                      fg="#555", bg="#ecf0f1", font=("System", 9),
                      anchor="w", justify="left").pack(anchor="w", padx=5, pady=2)
        else:
            tk.Label(alerts_frame,
                  text="No past alerts for this student",
                  fg="#7f8c8d", bg="#ecf0f1", font=("System", 10)).pack(anchor="w", padx=5, pady=5)
        btn_frame = tk.Frame(frame, bg="#ecf0f1")
        btn_frame.pack(fill="x", pady=10)
        tk.Button(btn_frame, text=SEND_ALERTS_BUTTON, bg="#3498db", fg="white", width=15,
                 command=lambda: self._send_student_alerts(student_id)).pack(side="left", padx=5)
        tk.Button(btn_frame, text=FLUSH_OUTBOX_BUTTON, bg="#9b59b6", fg="white", width=15,
                 command=self._flush_outbox).pack(side="right", padx=5)
        tk.Button(frame, text=CLOSE_BUTTON, bg="#95a5a6", fg="white", width=10,
               command=lambda: (frame.destroy(), self.show_alerts())).pack(anchor="e", pady=10)

    def _send_student_alerts(self, student_id: str) -> None:
        from attendguard.service import send_alerts, student_detail
        detail = student_detail(self.dataset, student_id)
        valid = [r for r in self.dataset.get("valid", []) if r["student_id"] == student_id]
        if not valid:
            messagebox.showinfo("No Data", f"No attendance data for student {student_id}")
            return
        ds = {"valid": valid, "config": self.dataset.get("config", {})}
        result = send_alerts(ds, channel="console", send=True)
        sent = result["sent"]
        skipped = result["skipped"]
        failed = result["failed"]
        msg = f"Sent: {sent}, Skipped (duplicate): {skipped}, Failed: {failed}"
        self.status_var.set(msg)
        messagebox.showinfo("Alert Results", msg)

    def _show_about(self) -> None:
        messagebox.showinfo("About Red Line",
              "Red Line: Offline-first Smart Attendance & Defaulter Alert Engine\n"
              "Version 0.1.0\n"
              "Copyright 2026")

    def _show_shortcuts(self) -> None:
        shortcuts = ("Ctrl+O: Open CSV\n"
                    "Ctrl+D: Generate Demo Data\n"
                    "F5: Refresh View\n"
                    "Esc: Close Dialog\n"
                    "Tab: Navigate fields\n"
                    "Ctrl+S: Save Settings")
        messagebox.showinfo("Keyboard Shortcuts", shortcuts)

    def _on_closing(self) -> None:
        config_path = os.path.join(os.path.dirname(os.path.dirname(__file__)), "gui_config.json")
        try:
            with open(config_path, "w") as f:
                json.dump({"geometry": self.root.geometry()}, f)
        except Exception:
            pass
        self.root.destroy()

    def _poll_jobs(self) -> None:
        if self.job_pool:
            results = self.job_pool.poll()
            for _name, result in results.items():
                pass
        self.root.after(100, self._poll_jobs)