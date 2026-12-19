# Red Line (attendguard) Roadmap

## Milestones (complete in order, test after each)

### M1: calc + models + tests
- [ ] Implement `calc.py` with pure Fraction math:
  - `pct(A, T)` → Fraction percentage, display 1 decimal
  - `tier(pct)` → SAFE / WARNING / CRITICAL
  - `bunks_safe(A, T)` → floor((4A-3T)/3) at 75%
  - `recovery(A, T)` → 3T-4A at 75%
  - `overall_tier(subject_pcts)` → worst of all
- [ ] Implement `models.py` dataclasses:
  - Session, Record, Student, SubjectStats, Alert
- [ ] Implement `tests/test_calc.py` with boundary values (exactly 65 / 75 / 74.99)
- [ ] Implement property tests for bunks/recovery monotonicity
- [ ] Run `pytest tests/ —cov=attendguard.calc` — ≥ 90% coverage

### M2: ingest + validate
- [ ] Implement `config.py` TOML loading (tomllib), defaults, validation
- [ ] Implement `ingest.py` streaming CSV reader:
  - Auto-detect delimiter and BOM
  - Accept UTF-8 and UTF-8-SIG
  - Configurable column mapping from attendguard.toml
- [ ] Implement `tests/test_ingest.py`:
  - Missing columns, bad dates, unknown status codes
  - Duplicate rows, students with zero rows
  - Future dates, strict vs lenient mode
  - BOM handling, delimiter auto-detection
  - OD/ML handling
- [ ] Run `pytest tests/ —cov=attendguard.ingest` — all tests pass

### M3: audit + reports
- [ ] Implement `audit` command with per-student, per-subject stats
- [ ] Compute overall % = ΣA/ΣT (weighted), NOT mean of subject percentages
- [ ] Overall risk tier = worst of overall + every subject tier
- [ ] Report safe bunks remaining and classes to recover
- [ ] Implement `reports.py` renderers: table, json, csv, html
- [ ] Sort by risk (worst first), summary counts per tier
- [ ] Implement `tests/test_reports.py` with golden-file tests
- [ ] Run full `pytest tests/` — all tests pass

### M4: analytics (streak, drop)
- [ ] Implement `analytics.py`:
  - Leave streak: consecutive working days absent for ≥ N (default 3)
  - Working day: date with at least one session; absent only if absent in ALL periods
  - Weekends/non-working dates: neither count nor break a streak
  - Active vs. past streak distinction (active reaches latest date)
  - Sudden drop: overall % latest vs. N days earlier (default 7)
  - Trigger on drop ≥ 5 percentage points OR tier downgrade
- [ ] Implement `tests/test_analytics.py`:
  - Streak across weekends/holidays
  - Active vs. past streak
  - Sudden drop on 5pct drop and tier downgrade
  - Overall weighted vs. mean of percentages
- [ ] Run full `pytest tests/` — all tests pass

### M5: alert engine + templates
- [ ] Implement `alerts.py`:
  - Alert types: LONG_LEAVE, SUDDEN_DROP, TIER_WARNING, TIER_CRITICAL
  - Priorities: CRITICAL/LONG_LEAVE = high, SUDDEN_DROP = medium, TIER_WARNING = low
  - Template messages: include safe bunks / recovery figures
  - PII masking: phone numbers masked
  - Fingerprint = HMAC-SHA256(secret, student_id + alert_type + trigger_details)
- [ ] Implement `notifiers/base.py` abstract Notifier interface
- [ ] Implement `notifiers/console.py` ConsoleNotifier (dry-run default)
- [ ] Implement `notifiers/smslog.py` SmsLogNotifier: appends to logs/sms.log (JSON lines)
- [ ] Implement `notifiers/ntfy.py` NtfyNotifier: HTTP POST with 5s timeout, retries, exponential backoff
- [ ] Implement `tests/test_alerts.py` with all alert types, fingerprints, dedupe, cooldown, templates
- [ ] Run full `pytest tests/` — all tests pass

### M6: state/dedupe/outbox
- [ ] Implement `state.py` SQLite dedupe, outbox, history
  - Tables: alerts_sent (student_id, alert_type, fingerprint, tier, sent_at, channel, status)
  - outbox: failed sends queued and flushed on next run
  - runs: run tracking
- [ ] Idempotent re-runs: zero new alerts on same CSV
- [ ] Escalation re-alert: worse tier or longer streak triggers new alert
- [ ] Cooldown: default 7 days before re-alert
- [ ] Implement `tests/test_state.py` with dedupe, escalation, cooldown, outbox flush
- [ ] Run full `pytest tests/` — all tests pass

### M7: notifiers polish
- [ ] Complete ntfy notifier with graceful degradation on network failure
- [ ] Mask phone numbers in all logs and ntfy messages
- [ ] Topic command: `attendguard topic STUDENT_ID` → unguessable topic
- [ ] Live mode refuses to start without ATTENDGUARD_SECRET
- [ ] Run full `pytest tests/` — all tests pass

### M8: CLI polish + demo + simulate
- [ ] Complete CLI with all subcommands (init, validate, audit, student, scan, alerts send/flush/history, simulate, demo)
- [ ] Implement `simulate` command: what-if projection (attend N, skip M)
- [ ] Implement `demo` command with seeded synthetic data and edge cases
- [ ] Exit codes: 0 ok, 1 validation failure, 2 defaulters found when --fail-on-critical, 3 runtime/config error
- [ ] Honor NO_COLOR environment variable
- [ ] Colors only on TTY
- [ ] Run full `pytest tests/` — all tests pass

### M9: benchmark + CI
- [ ] Implement `scripts/bench.py`: generate 300k rows, time ingest + audit, print result
- [ ] Fail CI if > 1.5 seconds
- [ ] GitHub Actions: lint, type-check, test on Python 3.11 and 3.12
- [ ] Conventional commits for all changes
- [ ] Run full `pytest tests/` with coverage ≥ 90%
- [ ] Run `ruff check attendguard/ tests/` — clean
- [ ] Run `mypy attendguard/` — clean

### M10: README + final review
- [ ] Write `README.md`: install, usage with real output samples, config reference, privacy notes, limitations
- [ ] Write `CHANGELOG.md` initial entries
- [ ] Final review: all milestones done, all tests pass, benchmark under budget
- [ ] State what was built, assumptions made, known limitations, suggested future work

### G1: Service layer **(new GUI milestone)**
- [ ] Create `attendguard/service.py` returning dataclasses/dicts:
  - `load_dataset(path, config)`, `validate(ds)`, `audit(ds, filters)`, 
  - `student_detail(ds, id)`, `scan_alerts(ds)`, `send_alerts(ds, channel, send)`,
  - `alert_history(...)`, `simulate(ds, id, attend, skip)`, `export(ds, fmt, path)`
- [ ] Refactor `cli.py` to use only these service functions
- [ ] Add service tests (`test_gui_service.py`) with valid/malformed/empty CSV
- [ ] All existing tests pass; add service test coverage ≥ 90%
- [ ] Service layer contains no printing, no argparse, no widgets

### G2: Shell and threading **(new GUI milestone)**
- [ ] Add command `attendguard gui [--file PATH] [--theme light|dark]`
- [ ] Build main window: menu bar (File: Open CSV, Recent, Export, Quit · View: Theme, Refresh · Tools: Settings, Generate Demo Data · Help: About, Shortcuts), toolbar, left navigation (Dashboard / Students / Alerts / History / Settings), status bar with progress indicator and last-load time
- [ ] Implement `jobs.py`: ThreadPool + queue bridge; cancellable; progress callbacks via `after()` polling
- [ ] Window size and last folder remembered in per-user config (JSON, not in repo)

### G3: Import and validation **(new GUI milestone)**
- [ ] Open CSV via file dialog **and** drag-and-drop (graceful fallback)
- [ ] Validation results dialog: total rows, skipped rows, errors with row numbers in sortable table
- [ ] "Continue with valid rows" / "Cancel" choice
- [ ] Column-mapping dialog when required columns missing: map them, offer to save to `attendguard.toml`

### G4: Dashboard **(new GUI milestone)**
- [ ] Summary cards: students, class average, SAFE/WARNING/CRITICAL counts, active streaks, drops this week
- [ ] Canvas charts: tier donut, overall % histogram, per-subject average bars (resize with window, text labels not color alone)
- [ ] Student table (`ttk.Treeview`): ID, name, section, overall %, worst subject, tier badge (colored row tags + text label), safe bunks, classes to recover
- [ ] Sortable columns, search box, filters (tier, subject, section, threshold)
- [ ] Virtualized/paged: 5,000+ students smooth
- [ ] Row context menu: View details, Copy ID, Preview alert
- [ ] Double-click/Enter opens student panel

### G5: Student panel **(new GUI milestone)**
- [ ] Per-subject table (attended/total, %, tier, bunks/recovery)
- [ ] Trend line chart with 75% and 65% reference lines
- [ ] Streak history
- [ ] Past alerts for this student
- [ ] What-If simulator: two spinboxes/sliders (attend N, skip M) updating projected % and tier live via `service.simulate`, debounced (300ms)

### G6: Alerts **(new GUI milestone)**
- [ ] Preview table of proposed alerts: student, type, priority, message preview, channel, "already sent" flag
- [ ] Channel selector (Console / SMS log / ntfy)
- [ ] Mode switch: **Dry run (default)** vs **Live**
- [ ] Live mode: confirmation dialog stating exact number of alerts and channel; requires typing "SEND"
- [ ] Per-alert result: sent / skipped-duplicate / queued-offline / failed
- [ ] "Flush outbox" button
- [ ] History viewer with filters (student, channel, date, tier)
- [ ] Phone masking in every view unless Settings → "Show contact details" is on

### G7: Reports and export **(new GUI milestone)**
- [ ] Export audit as CSV / JSON / HTML via save dialog
- [ ] "Print-ready HTML" opens default browser
- [ ] Optional: export a single student's report

### G8: Settings and polish **(new GUI milestone)**
- [ ] Settings dialog: thresholds (validated: 0 < warn < safe ≤ 100), streak length, drop sensitivity, ML-leave handling, ntfy server URL, alert cooldown, theme, font size
- [ ] ATTENDGUARD_SECRET read from environment only, never stored; clear warning if missing when Live mode selected
- [ ] Keyboard shortcuts (Ctrl+O, Ctrl+E, Ctrl+F, F5, Ctrl+Q, Esc)
- [ ] Tooltips, friendly empty states ("Open a CSV or generate demo data")
- [ ] Errors as readable dialogs with "Copy details" button
- [ ] Logging to file; never show raw tracebacks to user

### G9: Quality **(new GUI milestone)**
- [ ] **Testability**: all logic in `controller.py`, `models.py` and `service.py`; unit-test without display
- [ ] GUI smoke tests under `xvfb-run` (skipped if no display)
- [ ] Test cases: load/valid/malformed/empty CSV; filters and sort; simulator math equals `calc` output; dry-run vs. live gating; dedupe idempotency across CLI and GUI; worker-thread error propagation; cancel during load; closing window mid-job
- [ ] Benchmark: 300k-row load and first render under 2 s; table filter response under 150 ms
- [ ] Accessibility: logical tab order, keyboard-only operation, tier shown by text and color, minimum contrast 4.5:1, scalable fonts
- [ ] ruff, mypy and coverage gates stay green; CI runs GUI smoke tests under xvfb

### G10: Packaging and docs **(new GUI milestone)**
- [ ] `attendguard gui` and `python -m attendguard.gui` entry point
- [ ] `.desktop` launcher file for Linux
- [ ] `scripts/build_exe.sh` and `.bat` using PyInstaller (dev-only) → single-folder build
- [ ] README: install (including `sudo apt install python3-tk`), screenshots section, GUI walkthrough, keyboard shortcuts, troubleshooting (no display, missing Tk, HiDPI scaling), privacy notes
- [ ] Update CHANGELOG and architecture diagram

## GUI Milestone Dependencies
- G1 must complete before G2-G8 (service layer is foundation)
- G2 depends on G1 (import/service usage)
- G3 depends on G1-G2 (import + UI integration)
- G4 depends on G1-G3 (service data + import)
- G5 depends on G1-G4 (service + dashboard data)
- G6 depends on G1-G5 (service + student panel + alerts UI)
- G7 depends on G1-G6 (service + all UI views)
- G8 depends on G1-G7 (service + all settings)
- G9 depends on G1-G8 (all logic testable)
- G10 depends on G1-G9 (packaging needs all features)

### Legend
- `[ ]` = not started
- `[x]` = complete