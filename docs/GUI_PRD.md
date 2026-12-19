# Red Line GUI Product Requirements Document

## Users
- **Class Advisor**: Needs quick overview of class risk, per-student breakdowns, and safe-bunks/recovery figures to advise students. Wants to run alerts and export reports.
- **HOD (Head of Department)**: Needs class-wide summaries (counts per tier), and alerts when multiple students cross thresholds. Wants to monitor overall class health.
- **Student**: Receives minimal PII in alerts; can look up their subscription topic; sees safe bunks remaining and classes to recover. Can view their own attendance trend and what-if simulation.

## Non-Goals (out of scope for M1-M5)
- Web dashboard or separate app backend
- ERP API connector beyond CSV column mapping
- WhatsApp/Email channels beyond optional ntfy SMS
- Real-time attendance tracking
- Integration with institutional ERPs beyond CSV column remapping
- Multi-user login / authentication
- Database-backed student records (attendguard remains file-based/CSV)
- Print hardware integration beyond HTML export

## GUI Functional Requirements

### G1: Service Layer
- `attendguard.service.load_dataset(path, config)` → returns dataset dict
- `attendguard.service.validate(ds)` → (valid_rows, errors) with row numbers
- `attendguard.service.audit(ds, filters)` → per-stat table sorted by risk
- `attendguard.service.student_detail(ds, id)` → per-student breakdown
- `attendguard.service.scan_alerts(ds)` → proposed alerts list
- `attendguard.service.send_alerts(ds, channel, send)` → (sent, skipped, failed) with fingerprints
- `attendguard.service.alert_history(student_id)` → list of sent alerts
- `attendguard.service.simulate(ds, id, attend, skip)` → projected pct and tier
- `attendguard.service.export(ds, fmt, path)` → save file
- All service functions return dataclasses/dicts — **NO printing, NO argparse, NO filesystem I/O** except what's needed for the function's purpose.

### G2: Shell and Threading
- Command: `attendguard gui [--file PATH] [--theme light|dark]`
- Main window with:
  - Menu bar: File (Open CSV, Open Recent, Export, Quit), View (Theme, Refresh), Tools (Settings, Generate Demo Data), Help (About, Shortcuts)
  - Toolbar with icons for primary actions
  - Left navigation panel: Dashboard / Students / Alerts / History / Settings
  - Central content area showing the active view
  - Status bar with progress indicator and last-load time
- Window size and last folder remembered in per-user config (JSON, not in repo)
- Worker thread for file loading/auditing/sending; UI remains responsive
- Progress callback via queue + `after()` polling

### G3: Import and Validation
- Open CSV via file dialog **and** drag-and-drop (graceful fallback)
- Validation results dialog: total rows, skipped rows, errors with row numbers in sortable table
- "Continue with valid rows" / "Cancel" choice
- Column-mapping dialog when required columns missing: let user map them, offer to save mapping to `attendguard.toml`

### G4: Dashboard
- Summary cards: students, class average, counts of SAFE / WARNING / CRITICAL, active leave streaks, drops this week
- Canvas charts: tier donut, overall % histogram, per-subject average bars (resize with window, text labels not color alone)
- Student table (`ttk.Treeview`): ID, name, section, overall %, worst subject, tier badge (colored row tags + text label), safe bunks, classes to recover
- Sortable columns, search box, filters (tier, subject, section, threshold)
- Virtualized/paged: 5,000+ students stay smooth
- Row context menu: View details, Copy ID, Preview alert
- Double-click or Enter opens student panel

### G5: Student Panel
- Per-subject table (attended/total, %, tier, bunks/recovery)
- Trend line chart with 75% and 65% reference lines
- Streak history
- Past alerts for this student
- What-If simulator: two spinboxes/sliders (attend N, skip M) that update projected overall % and tier live by calling `service.simulate`, with debouncing (300ms)

### G6: Alerts
- Preview table of proposed alerts: student, type, priority, message preview, channel, "already sent" flag
- Channel selector (Console / SMS log / ntfy)
- Mode switch: **Dry run (default)** vs **Live**
- Live mode: confirmation dialog stating exact number of alerts and channel; requires typing "SEND"
- Per-alert result: sent / skipped-duplicate / queued-offline / failed
- "Flush outbox" button
- History viewer with filters (student, channel, date, tier)
- Phone masking in every view unless Settings → "Show contact details" is on

### G7: Reports and Export
- Export audit as CSV / JSON / HTML via save dialog
- "Print-ready HTML" opens default browser
- Optional: export a single student's report

### G8: Settings and Polish
- Settings dialog: thresholds (validated: 0 < warn < safe ≤ 100), streak length, drop sensitivity, ML-leave handling, ntfy server URL, alert cooldown, theme, font size
- ATTENDGUARD_SECRET read from environment only, never stored; clear warning if missing when Live mode selected
- Keyboard shortcuts (Ctrl+O, Ctrl+E, Ctrl+F, F5, Ctrl+Q, Esc)
- Tooltips on all interactive elements
- Friendly empty state: "Open a CSV or generate demo data"
- Errors as readable dialogs with "Copy details" button
- Logging to file; never show raw tracebacks to the user

### G9: Quality
- **Testability**: all logic lives in `controller.py`, `models.py` and `service.py`; unit-test without display
- GUI smoke tests under `xvfb-run` (skipped if no display)
- Test cases: load/valid/malformed/empty CSV; filters and sort; simulator math equals `calc` output; dry-run vs. live gating; dedupe idempotency across CLI and GUI; worker-thread error propagation; cancel during load; closing window mid-job
- Benchmark: 300k-row load and first render < 2s; table filter response < 150ms
- Accessibility: logical tab order, keyboard-only operation, tier shown by text and color, minimum contrast 4.5:1, scalable fonts
- ruff, mypy, coverage gates stay green; CI runs GUI smoke tests under xvfb

### G10: Packaging and Docs
- `attendguard gui` and `python -m attendguard.gui` entry points
- `.desktop` launcher file for Linux
- `scripts/build_exe.sh` and `.bat` using PyInstaller (dev-only) → single-folder build
- README: install (including `sudo apt install python3-tk`), screenshots, GUI walkthrough, keyboard shortcuts, troubleshooting (no display, missing Tk, HiDPI scaling), privacy notes
- Update CHANGELOG and architecture diagram

## Assumptions
- CSV input uses date format YYYY-MM-DD unless configured otherwise
- Student IDs are unique strings; phone numbers can be masked for output
- Default threshold for "at risk" is 75% (3/4 classes attended)
- Status codes: P=present, A=absent, OD=on-duty, ML=medical leave
- ntfy secret from env var `ATTENDGUARD_SECRET`; live mode refuses to start without it
- User has Tkinter available (stdlib on Python 3.11+)

## Non-Functional Requirements
- UI never freezes: file loading, auditing, sending on worker thread
- Offline by default; network only on explicit ntfy send
- Dry-run default for alerts; live send requires confirmation
- No raw tracebacks shown to user
- PII minimization: phone numbers masked