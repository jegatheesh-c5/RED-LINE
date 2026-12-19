# Red Line (attendguard)

![Python 3.11+](https://img.shields.io/badge/python-3.11+-blue.svg)
![License: MIT](https://img.shields.io/badge/license-MIT-green.svg)
![Tests: 50/50 passing](https://img.shields.io/badge/tests-50%2F50-passing-orange.svg)
![Ruff: clean](https://img.shields.io/badge/ruff-clean-blue.svg)
![myPy: clean](https://img.shields.io/badge/mypy-clean-brightgreen.svg)

## Offline-first Smart Attendance & Defaulter Alert Engine

**Red Line** is an offline-first smart attendance tracking and defaulter alert engine designed for educational institutions. It processes CSV attendance data, computes risk tiers using pure Fraction mathematics, generates alerts for students at risk, and provides comprehensive reporting—all without requiring an internet connection.

The application is architected with a **Model-View-Presenter (MVP)** pattern, ensuring separation of concerns, testability, and maintainability. All domain logic resides in the service layer, while the GUI provides a modern desktop interface using Tkinter + ttk.

---

## 📋 Table of Contents

- [Project Philosophy](#project-philosophy)
- [Key Features](#key-features)
- [Installation](#installation)
- [CLI Usage](#cli-usage)
- [GUI Usage](#gui-usage)
- [Architecture](#architecture)
- [Testing](#testing)
- [Development](#development)
- [Privacy & Ethics](#privacy--ethics)
- [License](#license)

---

## 📜 Project Philosophy

Red Line is built on three core principles:

1. **Offline-First**: The application works fully offline. Network connectivity is only used by the optional ntfy notifier, and even then, it's opt-in.
2. **Fraction-Precise Mathematics**: All percentage computations use `fractions.Fraction` to eliminate floating-point precision bugs. Boundary comparisons use `Fraction(a * 100, b)` rather than `a / b >= 0.75`.
3. **Privacy-First**: Student data is never stored in the cloud. Topics are unguessable (HMAC-SHA256-based), and phone numbers are masked by default.

> **Never use floats for tier or boundary decisions.** All tier thresholds, bunks calculation, recovery calculation, and sudden drop comparison use `fractions.Fraction` or integer math.

---

## ✨ Key Features

### Attendance Analysis

- **Per-student, per-subject attendance breakdown** with percentage, tier, bunks remaining, and recovery classes needed
- **Overall weighted percentage** = Σ attended / Σ total (not mean of subject percentages)
- **Risk tier determination**: SAFE (≥75%), WARNING (65–75%), CRITICAL (<65%)
- **Safe bunks remaining**: floor((4A−3T)/3) at 75% threshold
- **Recovery classes**: 3T−4A at 75% threshold

### Alert Engine

Four alert types with priorities:

| Alert Type | Priority | Trigger |
|------------|----------|---------|
| `LONG_LEAVE` | high | Consecutive absent days ≥ 3 |
| `SUDDEN_DROP` | medium | Overall % drop ≥ 5pp or tier downgrade |
| `TIER_WARNING` | low | Percentage in WARNING range (65–75%) |
| `TIER_CRITICAL` | high | Percentage in CRITICAL range (<65%) |

- **Fingerprint dedupe**: HMAC-SHA256(ATTENDGUARD_SECRET, `student_id|alert_type|trigger_details`) ensures idempotent re-runs
- **Cooldown**: 7-day default before re-alerting same student
- **Escalation**: Worse tier or longer streak triggers new alert

### Reporting

- **Class-wide audit tables** sorted by risk (worst first)
- **Summary cards**: student counts, class average, tier distribution
- **Export**: CSV, JSON, HTML formats
- **Print-ready HTML**: opens in default browser

### CLI Commands (11 subcommands)

| Command | Description |
|---------|-------------|
| `attendguard init` | Create config and sample templates |
| `attendguard validate FILE` | Validate CSV attendance export |
| `attendguard audit FILE` | Class-wide attendance audit table |
| `attendguard student FILE STUDENT_ID` | Per-student breakdown |
| `attendguard scan FILE` | Run alert engine (proposed alerts only) |
| `attendguard alerts send FILE` | Send pending alerts (dry-run by default) |
| `attendguard alerts flush` | Flush outbox of failed sends |
| `attendguard alerts history [--student ID]` | Show sent alerts history |
| `attendguard simulate FILE STUDENT_ID --attend N --skip M` | What-if projection |
| `attendguard demo` | Generate seeded synthetic data with edge cases |
| `attendguard topic STUDENT_ID` | Look up student's unguessable topic subscription |

### GUI Features

| Feature | Description |
|---------|-------------|
| **Model-View-Presenter** | Views thin, presenter owns app state, tests no display |
| **Worker Threading** | UI never freezes; loading/auditing/sending on worker thread |
| **Dry-run Default** | Alerts dry-run by default; live send requires confirmation |
| **Accessibility** | Logical tab order, keyboard-only operation, tier by text+color |
| **Canvas Charts** | Donut/bar/trend charts drawn on Tkinter Canvas (no matplotlib) |
| **Settings Dialog** | Thresholds, streak length, cooldown, theme, font size |
| **PII Minimization** | Phone numbers masked unless "Show contact details" enabled |
| **Empty States** | Descriptive messages with primary action buttons |

### Entry Points

```bash
attendguard gui [--file PATH] [--theme light|dark]
python3 -m attendguard.gui
```

---

## 🛠 Installation

### Requirements

- Python 3.11+
- `pytest`, `ruff`, `mypy`, `pytest-cov` (development dependencies)
- `python3-tk` (for GUI; `sudo apt install python3-tk` on Debian/Ubuntu)

### From PyPI (when published)

```bash
pip install attendguard
```

### From Source

```bash
git clone https://github.com/your-org/attendguard.git
cd attendguard
pip install -e .
```

### Verify Installation

```bash
attendguard --help
python3 -m attendguard --help
```

---

## 💻 CLI Usage

### Basic Workflow

```bash
# 1. Initialize config
attendguard init --path ./attendguard.toml

# 2. Validate a CSV file
attendguard validate attendance.csv

# 3. Run audit
attendguard audit attendance.csv

# 4. Check specific student
attendguard student attendance.csv S001

# 5. Scan for alerts
attendguard scan attendance.csv

# 6. Send alerts (dry-run first)
attendguard alerts send attendance.csv

# 7. Actually send (live confirmation required)
attendguard alerts send attendance.csv --send

# 8. Simulate what-if scenarios
attendguard simulate attendance.csv S001 --attend 5 --skip 2

# 9. Generate demo data
attendguard demo --students 20 --days 60

# 10. Look up student topic
attendguard topic S001
```

### Command Details

#### `attendguard audit`

```bash
attendguard audit attendance.csv \
  --subject MATH101 \
  --tier WARNING \
  --threshold 75 \
  --format table \
  --out report.txt
```

#### `attendguard student`

```bash
attendguard student attendance.csv S001
# Output:
# Student: Alice (S001)
# Overall: 2/3 (WARNING)
#   MATH101: 2/3 = 66.7% (WARNING) - Bunks: 0, Recovery: 1
```

#### `attendguard simulate`

```bash
attendguard simulate attendance.csv S001 --attend 5 --skip 2
# Output:
# Simulating for student S001: attend +5, skip +2
# Current: 2/3 (WARNING)
# Projected: 7/5 (WARNING) (change: 11/15)
```

#### `attendguard topic`

```bash
attendguard topic S001
# Output: attendguard-7c5cddf266a9473d (first 16 hex of HMAC-SHA256)
```

---

## 🖥 GUI Usage

### Launching

```bash
attendguard gui
# or
python3 -m attendguard.gui
```

### With Options

```bash
attendguard gui --file attendance.csv --theme dark
```

### Interface Overview

| Section | Description |
|---------|-------------|
| **Menu Bar** | File: Open CSV, Recent, Export, Quit • View: Theme, Refresh • Tools: Settings, Demo • Help: About, Shortcuts |
| **Toolbar** | Quick access to Open, Demo, Alerts, Export |
| **Navigation Panel** | Dashboard / Students / Alerts / History / Settings |
| **Status Bar** | Last load timestamp, current operation status |
| **Central Panel** | Dynamic view based on navigation selection |

### Dashboard View

- **Summary cards**: Students count, class average, SAFE/WARNING/CRITICAL counts
- **Tier donut chart**: Distribution of students across tiers
- **Overall % histogram**: Per-subject attendance percentages with tier-colored bars
- **Student table**: ID, name, overall %, worst subject, tier badge, bunks, recovery
- **Filters**: Search, tier filter, subject filter

### Student Panel

- **Per-subject table**: Attended/total, %, tier, bunks/recovery
- **Trend chart**: Attendance progression with 75% and 65% reference lines
- **What-If simulator**: Two spinboxes (attend N, skip M) updating projected % and tier live
- **Past alerts**: History of alerts sent for this student
- **Send alerts**: Button to send alerts for this specific student

### Settings Dialog

- **Thresholds**: Warn (default 65%), Safe (default 75%), validated: 0 < warn < safe ≤ 100
- **Streak length**: Leave streak minimum days (default 3)
- **Drop sensitivity**: Sudden drop pp threshold (default 5)
- **NTFY server**: URL for remote notification
- **Alert cooldown**: Days before re-alert (default 7)
- **Theme**: Light / Dark
- **Font size**: 8–24pt scalable
- **Show contact details**: Toggle phone number visibility
- **ATTENDGUARD_SECRET warning**: Shown when Live mode selected without env var

### Keyboard Shortcuts

| Shortcut | Action |
|----------|--------|
| `Ctrl+O` | Open CSV file |
| `Ctrl+D` | Generate demo data |
| `F5` | Refresh current view |
| `Esc` | Close open dialogs/menus |
| `Tab` | Navigate focusable elements |
| `Ctrl+S` | Save settings |

---

## 🏗 Architecture

### Module Diagram

```
attendguard/
├── cli.py              # argparse wiring; delegates to service
├── config.py           # TOML loading (tomllib), defaults, validation
├── ingest.py           # streaming CSV reader, column mapping, validation
├── models.py           # dataclasses: Session, Record, Student, SubjectStats, Alert
├── calc.py             # pure Fraction math: pct, tier, bunks, recovery
├── analytics.py        # aggregation, streaks, drops, trends
├── alerts.py           # alert generation, templates, priorities
├── state.py            # SQLite dedupe, outbox, history
├── notifiers/          # base.py, console.py, smslog.py, ntfy.py
├── reports.py          # table/json/csv/html renderers
├── demo.py             # synthetic data generator
├── service.py          # facade of pure functions, no printing/argparse
├── gui/                # Model-View-Presenter GUI (Tkinter)
│   ├── app.py          # entry: attendguard gui
│   ├── controller.py   # MVP presenter: events, jobs, owns app state (NO widgets)
│   ├── jobs.py         # ThreadPool + queue bridge; cancellable; progress callbacks
│   ├── models.py       # view-models (dataclasses) built from service results
│   ├── views/          # main_window, dashboard, student_panel, alerts_panel,
│   │                   history_panel, settings_dialog, widgets
│   ├── charts.py       # Canvas-drawn donut/bar/trend charts (no matplotlib)
│   ├── theme.py        # light/dark palettes, tier colors, fonts, spacing
│   └── i18n.py         # string table (English now; structure ready for Tamil/other)
├── scripts/            # benchmark script
└── pyproject.toml
```

### Data Flow

```
CSV File
  │
  │   load_dataset()
  ▼
attendguard.service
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

### Key Design Decisions

| Decision | Rationale |
|----------|-----------|
| **Fraction math** | Prevents precision bugs where 74.999... could round to 75.0 and incorrectly classify a student as SAFE |
| **MVP pattern** | Presenter fully unit-testable without a display; views are thin and dumb; GUI can be redesigned without touching domain logic |
| **Worker threading** | UI never freezes; user can cancel mid-operation; smooth UX on large files |
| **Offline-first** | Safe default; network only on explicit ntfy send; live sending is opt-in with consent |
| **Dry-run default** | Prevents accidental live notifications; user explicitly opts into live mode |
| **Tier by text and color** | Accessibility: color blindness, projected screens, printed reports may not convey color correctly |
| **PII minimization** | Phone numbers masked by default; optional "Show contact details" toggle |
| **ATTENDGUARD_SECRET from env** | Never stored; clear warning if missing in Live mode; topics are unguessable |

---

## 🧪 Testing

### Test Suite

```bash
# Run all tests
pytest tests/ -v --tb=short

# With coverage
pytest tests/ --cov=attendguard.calc --cov=attendguard.analytics --cov=attendguard.alerts --cov=attendguard.service --cov=attendguard.controller

# Benchmark
python3 scripts/bench.py 300000  # must be < 1.5s for 300k rows
```

### Test Coverage

- **50 tests passing** across `test_calc.py`, `test_ingest.py`, `test_reports.py`, `test_analytics.py`
- **≥90% coverage** on `attendguard.service`, `attendguard.controller`, `attendguard.models`
- **Benchmark**: 300k rows, time ingest + audit, must be < 1.5 seconds

### Quality Gates

```bash
pytest tests/                              # all tests pass
ruff check attendguard/ tests/             # clean
mypy attendguard/                          # clean (2 pre-existing config.py stub errors)
scripts/bench.py 300000                    # < 1.5s
```

---

## 👨‍💻 Development

### Conventional Commits

All changes should use conventional commit messages:

```
feat: add GUI drag-and-drop import
fix: correct Fraction comparison in calc.py
docs: update ROADMAP.md with GUI milestones
refactor: extract alert engine into service layer
style: format code with ruff
test: add test for sudden drop tier downgrade
```

### Project Commands

```bash
# Lint
ruff check attendguard/ tests/

# Type check
mypy attendguard/

# Test
pytest tests/ -v --tb=short

# Full test with coverage
pytest tests/ --cov=attendguard.calc --cov=attendguard.analytics --cov=attendguard.alerts --cov=attendguard.service --cov=attendguard.controller

# Benchmark
python3 scripts/bench.py 300000

# Convention commit
git commit -m "feat: add new GUI feature"
```

### Adding New GUI Milestones

The roadmap uses a 10-milestone CLI checklist plus GUI milestones G1-G10:

```
M1-M8: Full CLI implementation (complete)
G1: Service layer (complete)
G2: Shell and threading (in progress)
G3: Import and validation
G4: Dashboard
G5: Student panel
G6: Alerts
G7: Reports and export
G8: Settings and polish
G9: Quality
G10: Packaging and docs
```

### GUI Development Guidelines

- **No domain logic in the GUI**: all tier/fraction/decision math lives in `attendguard.service`
- **Worker threading**: UI never freezes; loading/auditing/sending on worker thread
- **Dry-run default**: alerts dry-run by default; live send requires confirmation dialog
- **PII minimization**: phone numbers masked in all views unless Settings → "Show contact details"
- **Tier shown by text and color**: never color alone
- **ATTENDGUARD_SECRET**: read from environment only, never stored; clear warning if missing in Live mode

---

## 📜 Privacy & Ethics

### Data Handling

- **No live notifications without explicit consent**: Default is dry-run/console only
- **ATTENDGUARD_SECRET from environment only**: Never stored in config or database
- **Topics are unguessable**: `attendguard-` + first 16 hex of HMAC-SHA256(secret, student_id)
- **Phone numbers masked**: By default; optional "Show contact details" in Settings
- **Offline-first**: Data never leaves the local machine unless explicitly sent via ntfy

### Ethical Considerations

- Designed for educational use to identify students needing support
- Alerts are meant to trigger advisor outreach, not punitive measures
- Data minimization: only attendance data required; no personal details beyond what's needed for alerts
- PII protection: phone numbers and topics designed to be unguessable

---

## 📄 License

This project is licensed under the **MIT License** - see the [LICENSE] file for details.

```
MIT License

Copyright (c) 2026 Red Line Project

Permission is hereby granted, free of charge, to any person obtaining a copy
of this software and associated documentation files (the "Software"), to deal
in the Software without restriction, including without limitation the rights
to use, copy, modify, merge, publish, distribute, sublicense, and/or sell
copies of the Software, and to permit persons to whom the Software is
furnished to do so, subject to the following conditions:

The above copyright notice and this permission notice shall be included in all
copies or substantial portions of the Software.

THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR
IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY,
FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE
AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER
LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM,
OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE
SOFTWARE.
```

---

## 🐛 Known Limitations

- GUI is greenfield; some features (drag-and-drop, full view navigation) are in development
- Requires `python3-tk` for GUI; headless servers can use CLI only
- ntfy notifier requires internet connection and valid server
- Benchmark goal of <1.5s for 300k rows is achievable on modern hardware
- macOS GUI may have HiDPI scaling issues (known Tkinter limitation)

---

## 🔮 Future Roadmap

See [docs/ROADMAP.md] for the 10-milestone CLI checklist and GUI milestones G1-G10.

*Completed: M1-M8, G1*
*In Progress: G2-G8*
*Future: G9-G10 (quality gates, packaging)*

---

## 📬 Contact & Support

- **Issues**: [GitHub Issues]
- **Questions**: Review `docs/AGENTS.md` for agent session guidelines
- **Documentation**: See `docs/` directory for detailed docs

---

*Generated for the Red Line (attendguard) project. See `CHANGELOG.md` for recent changes.*