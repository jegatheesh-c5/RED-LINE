# Red Line (attendguard) Architecture Document

## Module Diagram
```
attendguard/
├── cli.py                  # argparse wiring only; delegates to service
├── config.py               # TOML loading (tomllib), defaults, validation
├── ingest.py               # streaming CSV reader, column mapping, validation
├── models.py               # dataclasses: Session, Record, Student, SubjectStats, Alert
├── calc.py                 # pure Fraction math: pct, tier, bunks, recovery
├── analytics.py            # aggregation, streaks, drops, trends
├── alerts.py               # alert generation, templates, priorities
├── state.py                # SQLite dedupe, outbox, history
├── notifiers/              # base.py, console.py, smslog.py, ntfy.py
├── reports.py              # table/json/csv/html renderers
├── demo.py                 # synthetic data generator
├── service.py              # **NEW**: facade of pure functions, no printing/argparse
├── gui/                    # **NEW**: Model-View-Presenter GUI (Tkinter)
│   ├── app.py              # entry: attendguard gui
│   ├── controller.py       # MVP presenter: events, jobs, owns app state (NO widgets)
│   ├── jobs.py             # ThreadPool + queue bridge; cancellable; progress callbacks
│   ├── models.py           # view-models (dataclasses) built from service results
│   ├── views/              # main_window, dashboard, student_panel, alerts_panel,
│   │                     history_panel, settings_dialog, widgets
│   ├── charts.py           # Canvas-drawn donut/bar/trend charts (no matplotlib)
│   ├── theme.py            # light/dark palettes, tier colors, fonts, spacing
│   └── i18n.py             # string table (English now; structure ready for Tamil/other)
├── scripts/                # benchmark script
└── pyproject.toml
```

```
gui/
  app.py            # entry: attendguard gui
  controller.py     # MVP presenter: handles events, runs jobs, owns app state (NO widgets)
  jobs.py           # ThreadPool + queue bridge; cancellable; progress callbacks
  models.py         # view-models (dataclasses) built from service results
  views/            # main_window, dashboard, student_panel, alerts_panel, history_panel, settings_dialog, widgets
  charts.py         # Canvas-drawn donut/bar/trend charts (no matplotlib)
  theme.py          # light/dark palettes, tier colors, fonts, spacing
  i18n.py           # string table (English now; structure ready for Tamil/other)
```

## Data Flow

### 1. CLI (unchanged)
- `cli.py` uses `argparse` and delegates to `attendguard.service` pure functions.
- All existing subcommands (init, validate, audit, student, scan, alerts send/flush/history,
  simulate, demo) remain fully functional.
- **New**: `attendguard gui [--file PATH] [--theme light|dark]` launches the GUI.

### 2. Service Layer (new)
- `attendguard.service` returns **dataclasses/dicts only** — no printing, no printing,
  no argparse, no widgets.
- Functions: `load_dataset`, `validate`, `audit`, `student_detail`, `scan_alerts`,
  `send_alerts`, `alert_history`, `simulate`, `export`.
- All domain logic (Fraction math, tier decisions, bunks/recovery, streak analysis,
  sudden drop detection, fingerprint dedupe) lives here.
- **Rule**: GUI code never reimplements domain logic; it calls `attendguard.service` only.

### 3. GUI (new)
- Model-View-Presenter pattern:
  - **Model**: `attendguard.gui.models` — view-modals built from service results
  - **Presenter (Controller)**: `attendguard.gui.controller` — owns app state, handles events,
    runs jobs on worker thread, communicates via queue + `after()`, no widgets directly
  - **View**: `attendguard.gui.views` — thin/dumb: layout, display data, forward events to
    presenter; no business logic
- GUI never touches domain logic; all computation goes through `attendguard.service`.
- Threading: `attendguard.jobs` — `ThreadPool` + queue bridge; cancellable; progress callbacks
  via `after()` polling; UI never freezes.

### 4. Notifiers (unchanged)
- `notifiers/base.py` abstract Notifier interface
- `notifiers/console.py` ConsoleNotifier (dry-run default)
- `notifiers/smslog.py` SmsLogNotifier: appends to logs/sms.log (JSON lines)
- `notifiers/ntfy.py` NtfyNotifier: HTTP POST with 5s timeout, retries, exponential backoff
- **Rule**: GUI uses service.send_alerts(); notifier choice is a UI parameter, not domain logic.

### 5. Reports (unchanged)
- `reports.py` renderers: table/json/csv/html
- "Print-ready HTML" opens default browser
- Optional: single student report export

### 6. State (unchanged)
- SQLite dedupe, outbox, history in `.attendguard/state.db`
- Fingerprint = HMAC-SHA256(ATTENDGUARD_SECRET, f"{student_id}|{alert_type}|{trigger_details}")
- Idempotent re-runs; escalation re-alert; cooldown 7 days default.

## Key Decisions & Rationale

### 1. Fraction Math Over Floats (unchanged)
- All tier comparisons and boundary decisions use `fractions.Fraction` or integer math.
- Round only for display (1 decimal place). Never use floats for tier decisions.
- Rationale: Prevents precision bugs where 74.999... could round to 75.0 and incorrectly
  classify a student as SAFE.

### 2. GUI: Model-View-Presenter (new)
- **Why**: Separation of concerns — presenter is fully unit-testable without a display;
  views are thin and dumb; GUI can be redesigned without touching domain logic.
- **Rule**: GUI code contains no domain logic; it calls `attendguard.service` only.

### 3. Threading + Queue (new)
- File loading, auditing, and alert sending run on a worker thread.
- Progress and results communicated to UI thread via queue + `after()` polling.
- **Rationale**: UI never freezes; user can cancel mid-operation; smooth UX on large files.

### 4. Offline-First, Dry-Run Default (unchanged)
- Console notifier default; live sending requires explicit confirmation.
- ntfy notifier requires `ATTENDGUARD_SECRET` env var.
- **Rationale**: Safe default; live sending is opt-in with explicit consent.

### 5. PII Minimization (unchanged)
- Phone numbers masked in all views unless Settings → "Show contact details" is on.
- Topics are unguessable: `attendguard-` + first 16 hex of HMAC-SHA256(secret, student_id).
- Rationale: Compliance with privacy principles.

### 6. Tier Shown by Text and Color (new)
- Tier badges always have both a colored background AND a text label (SAFE/WARNING/CRITICAL).
- **Rationale**: Accessibility — color blindness, projected screens, printed reports may not
  convey color information correctly.

### 7. Drag-and-Drop + File Dialog (new)
- CSV files can be dropped onto the "Open" area; graceful fallback to file dialog.
- **Rationale**: Modern UI convenience while maintaining robustness.

## CLI ↔ GUI Integration

### CLI Commands (unchanged behavior)
- All 11 CLI subcommands remain fully functional.
- `attendguard gui` is a **new** command that launches the GUI.
- The GUI uses the same `attendguard.service` functions that the CLI uses,
  ensuring identical behavior.

### New CLI Command
- `attendguard gui [--file PATH] [--theme light|dark]`: launches the GUI window.
- `--file`: automatically loads the specified CSV file on startup.
- `--theme`: sets the initial color theme (light/dark).

## Architecture Diagram (text)
```
cli.py                        GUI (Tkinter)
  │                           │
  ├──► attendguard.service    │──► attendguard.gui.service (same functions)
  │                           │
  ├──► presents results       │──► gui/controller.py (MVP presenter)
  │                           │   │──► gui/models.py (view-models)
  │                           │   │──► gui/views/ (thin/dumb)
  │                           │   │──► gui/charts.py (Canvas)
  │                           │   │──► gui/theme.py (palettes)
  │                           │   └──► gui/jobs.py (threading + queue)
  │                           │
  └──► exits                  │──► gui/app.py (entry point)
```

## Data Flow Diagram (text)
```
CSV File
  │
  │   load_dataset()
  ▼
attendguard.service
  │
  │   validate(), audit(), etc.
  ▼
dataclasses/dicts
  │
  │   service → controller → views
  ▼
Tkinter Window
  │   (progress bar during load)
  │   (table, charts, panels)
  │   (user interacts)
  │   (queue callbacks from worker thread)
  □
attendguard.service   (e.g., scan_alerts, simulate, send_alerts)
  │
  │   results → UI update
  ▼
User sees results
```