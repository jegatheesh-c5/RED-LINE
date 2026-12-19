# RED-LINE
# 🛡️ AttendGuard

**Offline-first Smart Attendance & Defaulter Alert Engine**

AttendGuard complements institutional ERPs (such as DigiCampus) by automating pre-exam attendance audits and early-warning interventions. It ingests date-stamped attendance CSV exports, classifies every student into a risk tier, computes exactly how many classes they can still skip (or must attend to recover), detects long-leave streaks and sudden drops, and sends deduplicated alerts via simulated SMS logs or live push notifications through [ntfy.sh](https://ntfy.sh).

It ships with both a **CLI** and a **desktop GUI**, and both use the same core logic.

> Built as a team project for the Value Added Course on agent harnesses, opencode and SDLC.

---

## ✨ Features

- **Fast audits**: aggregates overall and subject-wise attendance for ~300k rows in about a second, using only the standard library.
- **Risk tiers** (configurable):

  | Tier | Attendance |
  |---|---|
  | 🟢 `SAFE` | ≥ 75% |
  | 🟡 `WARNING` | ≥ 65% and < 75% |
  | 🔴 `CRITICAL` | < 65% |

- **Exact recovery math**: "safe bunks remaining" and "consecutive classes needed to reach 75%".
- **Early-warning detection**
  - Long-leave streaks of **≥ 3 consecutive working days** absent
  - Sudden drops (percentage-point drop or tier downgrade over a rolling window)
- **Deduplicated alerts**: the same alert is never sent twice, and a re-run of the same CSV creates no duplicates. Escalations and cooldowns re-alert.
- **Pluggable notifiers**: console (dry run), simulated SMS log, live `ntfy.sh` push.
- **Offline-first**: failed sends are queued in an outbox and flushed later.
- **What-if simulator**: project the percentage if a student attends N and skips M classes.
- **Reports**: table, JSON, CSV and HTML.
- **Desktop GUI** (Tkinter): dashboard, charts, student drill-down, alert preview, export, light/dark theme.
- **Zero runtime dependencies**: Python standard library only.

---

## 📐 How the numbers work

Let **A** = classes attended, **T** = classes held, **p** = threshold (default 0.75).

| Quantity | Formula | At p = 75% |
|---|---|---|
| Percentage | `A / T × 100` | |
| Safe bunks remaining | `max(0, floor(A/p − T))` | `floor((4A − 3T) / 3)` |
| Classes to recover | `ceil((pT − A) / (1 − p))` if below p, else 0 | `3T − 4A` |
| Overall % | `ΣA / ΣT` across subjects | not the average of subject %s |

Worked examples:
- A = 45, T = 56 → 80.36% → **4 safe bunks** (45/60 = 75.0%)
- A = 30, T = 42 → 71.43% → attend **6 consecutive classes** (36/48 = 75.0%)

Design decisions:
- All tier and boundary decisions use exact `Fraction` arithmetic, never floats, so a student at 74.96% is never shown as "75.0%" and classed SAFE. Rounding is for display only.
- A student's tier is the worst of their overall tier and every subject tier.
- `T = 0` yields `NO_DATA`, never a division error.
- Status codes: `P` present, `A` absent, `OD` on-duty (counts as present), `ML` medical leave (configurable, excluded by default).

---

## 🚀 Quick start

**Requirements:** Python 3.11+. For the GUI on Linux, you may need Tkinter:

```bash
sudo apt install python3-tk
```

```bash
git clone <your-repo-url>
cd attendguard

# optional: install as a command
pip install -e .

# generate fake demo data (safe to share, includes planted edge cases)
python3 -m attendguard demo --out sample.csv

# run the audit
python3 -m attendguard audit sample.csv
```

---

## 💻 CLI usage

```bash
python3 -m attendguard --help
```

| Command | Purpose |
|---|---|
| `init` | Create config, sample templates and the `.attendguard/` state folder |
| `validate FILE` | Check a CSV for missing columns, bad dates, unknown status codes, duplicates |
| `audit FILE` | Class-wide table sorted by risk, with bunks and recovery numbers |
| `student FILE ID` | Per-subject breakdown and trend for one student |
| `scan FILE` | Show the alerts that would fire (sends nothing) |
| `alerts send FILE` | Dispatch alerts (dry run by default) |
| `alerts flush` | Resend queued alerts from the offline outbox |
| `alerts history` | View past alerts |
| `simulate FILE ID --attend N --skip M` | What-if projection |
| `demo --out FILE` | Generate synthetic data |
| `gui` | Launch the desktop GUI |

Examples:

```bash
# audit only critical students, export as HTML
python3 -m attendguard audit sample.csv --tier CRITICAL --format html --out report.html

# preview alerts, then write simulated SMS to logs/sms.log
python3 -m attendguard scan sample.csv
python3 -m attendguard alerts send sample.csv --channel sms-log --send

# run the same command again: zero new alerts (deduplication)
python3 -m attendguard alerts send sample.csv --channel sms-log --send
```

**Exit codes:** `0` ok · `1` validation failure · `2` defaulters found (with `--fail-on-critical`) · `3` runtime or config error.

---

## 🖥️ GUI

```bash
python3 -m attendguard gui --file sample.csv
```

- **Dashboard**: tier cards, donut and histogram charts, searchable and sortable student table
- **Student panel**: subject breakdown, trend chart with 75% and 65% reference lines, what-if simulator
- **Alerts**: preview, dry run by default, live send requires typing `SEND`
- **History**, **export**, **settings**, light/dark theme, keyboard shortcuts

All heavy work runs on background threads, so the UI never freezes.

---

## 📄 Input format

Long-format CSV, one row per student per class period:

| Column | Required | Example |
|---|---|---|
| `date` | ✅ | `2026-11-03` |
| `period` | ✅ | `3` |
| `subject_code` | ✅ | `CS3401` |
| `subject_name` | ✅ | `Data Structures` |
| `student_id` | ✅ | `22AD014` |
| `student_name` | ✅ | `Student Name` |
| `status` | ✅ | `P` / `A` / `OD` / `ML` |
| `phone`, `class_section`, `advisor_name`, `advisor_contact` | optional | |

ERP exports use different column names and date formats. Map them in `attendguard.toml` instead of changing code:

```toml
[columns]
date = "Att_Date"
student_id = "Reg No"
status = "Attendance"
# ...

[thresholds]
safe = 75
warning = 65

[alerts]
leave_streak_days = 3
drop_points = 5
cooldown_days = 7
```

Run `validate` before `audit`. Bad rows are reported with row numbers and never silently dropped.

---

## 🔔 Alerts and notifiers

| Alert type | Trigger |
|---|---|
| `LONG_LEAVE` | ≥ 3 consecutive working days absent (weekends and holidays don't break or count) |
| `SUDDEN_DROP` | Overall % falls ≥ 5 points over 7 days, or tier downgrade |
| `TIER_WARNING` / `TIER_CRITICAL` | Student enters that tier |

| Channel | Behavior |
|---|---|
| `console` | Prints alerts (default dry run) |
| `sms-log` | Appends simulated SMS to `logs/sms.log` (phone numbers masked) |
| `ntfy` | HTTP push to `ntfy.sh` or a self-hosted server, with timeout and retry |

**Safety defaults**
- Nothing is sent live unless you pass `--send` (CLI) or confirm in the GUI.
- If the network is down, alerts go to the outbox and are flushed later.
- Deduplication state lives in SQLite (`.attendguard/state.db`).

### ntfy setup

```bash
export ATTENDGUARD_SECRET="a-long-random-string"   # never commit this
python3 -m attendguard alerts send sample.csv --channel ntfy --send
```

Each student gets an unguessable topic derived with HMAC-SHA256 from their ID and your secret. Anyone who knows a public ntfy topic name can read it, so the messages carry minimal personal data, and you can point to a self-hosted ntfy server instead.

---

## 🧱 Architecture

```
cli.py ─────┐
            ├──► service.py  (pure facade, no printing/argparse)
gui/ ───────┘        │
                     ▼
     calc · ingest · analytics · alerts · state · notifiers
```

```
attendguard/
  cli.py          # argparse wiring; delegates to service
  config.py       # TOML loading (tomllib), defaults, validation
  ingest.py       # streaming CSV reader, column mapping, validation
  models.py       # dataclasses: Session, Record, Student, SubjectStats, Alert
  calc.py         # pure Fraction math: pct, tier, bunks, recovery
  analytics.py    # aggregation, streaks, drops, trends
  alerts.py       # alert generation, templates, priorities
  state.py        # SQLite dedupe, outbox, history
  notifiers/      # base.py, console.py, smslog.py, ntfy.py
  reports.py      # table/json/csv/html renderers
  demo.py         # synthetic data generator
  service.py      # facade of pure functions, no printing/argparse
  gui/            # Model-View-Presenter GUI (Tkinter)
    app.py        # entry: attendguard gui
    controller.py # presenter: events, jobs, app state (no widgets)
    jobs.py       # thread pool + queue bridge; cancellable; progress
    models.py     # view-models built from service results
    views/        # main_window, dashboard, student_panel, alerts_panel,
                  # history_panel, settings_dialog, widgets
    charts.py     # Canvas-drawn donut/bar/trend charts (no matplotlib)
    theme.py      # light/dark palettes, tier colors, fonts, spacing
    i18n.py       # string table (English now; ready for Tamil/other)
tests/            # test_calc, test_ingest, test_reports, test_analytics
docs/             # PRD, ARCHITECTURE, TEST_PLAN, ROADMAP, GUI_* docs
AGENTS.md         # project rules for future agent sessions
pyproject.toml  README.md  CHANGELOG.md
```

**Key rules:** pure logic (`calc`, `analytics`) does no I/O; the GUI contains no domain logic and calls only `service.py`; the CLI and GUI share the same dedupe state.

---

## ✅ Testing and quality

```bash
pip install pytest pytest-cov ruff mypy

pytest -q                       # unit tests
pytest --cov=attendguard        # coverage
ruff check .                    # lint
mypy attendguard                # type check
python3 scripts/bench.py        # performance benchmark
```

Test highlights: exact boundaries (65 / 75 / 74.99), `T = 0`, property tests (after attending `y` classes the student is ≥ 75%, after `y−1` they are not), streaks across weekends and holidays, dedupe idempotency, outbox flush after a simulated network failure, malformed CSV, BOM handling, and column remapping.

---

## 🔒 Privacy and security

- Use **synthetic data** for demos and development. Never commit real student data.
- Phone numbers are masked in logs and views.
- Secrets (`ATTENDGUARD_SECRET`) come from environment variables only.
- Suggested `.gitignore` entries: `sample.csv`, `*.csv`, `logs/`, `.attendguard/`, `report.html`, `__pycache__/`.
- Live alerts are opt-in. Dry run is always the default.
- If used with real data, get institutional approval and follow your college's data-protection rules.

---

## ⚠️ Limitations

- Assumes a long-format CSV; other export shapes need a column mapping or an adapter.
- Alerts reach students only if they subscribe to their ntfy topic. SMS is simulated, not a real gateway.
- Condonation, medical-certificate and university-specific attendance rules are not modeled.
- Single-department scale tested (~300k rows), not a full-university data warehouse.

## 🗺️ Roadmap

- Web dashboard and ERP API connector
- Email and WhatsApp channels
- Faculty-wise and subject-wise reports
- Tamil and other language message templates

---

## 👥 Team

| Name | Role / Module |
|---|---|
| `<Member 1>` | Core math and models |
| `<Member 2>` | Ingestion and validation |
| `<Member 3>` | Analytics, alerts and state |
| `<Member 4>` | Notifiers, CLI/GUI and docs |

Built with [opencode](https://opencode.ai) as an agentic development workflow (plan → build → test → document). See `AGENTS.md` and `docs/` for the SDLC artifacts.

## 📜 License

`<MIT or as required by your institution>`
