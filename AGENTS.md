# Red Line (attendguard) Agent Rules

## Stack
- Python 3.11+ with standard library at runtime (argparse, csv, sqlite3, fractions, datetime, json, logging, urllib).
- Dev dependencies: pytest, ruff, mypy, pytest-cov.
- Project layout: see directory structure in PRD.
- Config: `attendguard.toml` in project root or `~/.attendguard/`.
- State: `.attendguard/state.db` relative to project root.
- **New**: `attendguard/gui/` — Tkinter-based desktop application (stdlib-only).
- Output: `--out PATH` for audit reports; console is default for scan/scan.

## Commands (run from project root)
- `attendguard init` — create config, sample templates, `.attendguard/`.
- `attendguard validate FILE` — validate CSV export
- `attendguard audit FILE [--subject CODE] [--tier CRITICAL] [--section X] [--threshold 75] [--format table|json|csv|html] [--out PATH]` — class-wide table, sorted by risk.
- `attendguard student FILE STUDENT_ID` — per-subject breakdown plus trend.
- `attendguard scan FILE` — run alert engine, show proposed alerts (no sending).
- `attendguard alerts send FILE [--channel sms-log|ntfy|console] [--send]` — send pending alerts.
- `attendguard alerts flush` — flush outbox.
- `attendguard alerts history [--student ID]` — show sent alerts history.
- `attendguard simulate FILE STUDENT_ID --attend N --skip M` — what-if projection.
- `attendguard demo` — generate seeded synthetic data with edge cases.
- `attendguard gui [--file PATH] [--theme light|dark]` — launch desktop GUI.

## Conventions
- **Never use floats for tier or boundary decisions.** Use `fractions.Fraction` or integer math.
- **Never send live notifications without `--send`.** Default is dry-run/console only.
- **Never commit secrets or real student data.** Environment variables for secrets (ATTENDGUARD_SECRET).
- **GUI rule**: GUI code contains no domain logic; it calls `attendguard.service` only. All tier/fraction/decision math lives in `calc.py`, `analytics.py`, `alerts.py`, `state.py`.
- Commit after each milestone with a clear conventional commit message.
- Code must be type-annotated (mypy clean) and pass ruff linting.
- Tests must pass before finishing any milestone (run `pytest tests/ -v --tb=short`).
- Deterministic: same input → same output, no global state, idempotent re-runs.
- PII minimization: mask phone numbers in all logs and output; topics are unguessable.

## Project Commands
- `pytest tests/ -v --tb=short` — run all tests.
- `pytest tests/ --cov=attendguard.calc --cov=attendguard.analytics --cov=attendguard.alerts --cov=attendguard.service --cov=attendguard.controller` — run with coverage.
- `ruff check attendguard/ tests/` — lint check.
- `mypy attendguard/` — type check.
- `scripts/bench.py` — benchmark: 300k rows, time ingest + audit, must be < 1.5s.
- `python3 -m attendguard.gui` — launch GUI (new).
- `attendguard gui [--file PATH] [--theme light|dark]` — launch GUI with options.

## "Never Use Floats for Tier Decisions"
- All percentage computations use `fractions.Fraction(numerator, denominator)`.
- Boundary comparisons: `Fraction(a * 100, b)` rather than `a / b >= 0.75`.
- Display rounding: `f"{float(pct):.1f}%"` only after the Fraction comparison is done.
- This applies to: tier thresholds, bunks calculation, recovery calculation, sudden drop comparison.
- **GUI addition**: the GUI never reimplements fraction math; it receives pre-computed results from `attendguard.service`.

## Project Commands (GUI)
- `python3 -m attendguard.gui` — launch GUI (new).
- `attendguard gui [--file PATH] [--theme light|dark]` — launch GUI with options.

## "Never Use Floats for Tier Decisions" (GUI)
- The GUI receives pre-computed tier results from `attendguard.service`.
- Never performs its own tier comparisons using floats.
- Tier labels always shown by text + color (accessibility).

## Project Structure (updated)
```
attendguard/
  cli.py          # argparse wiring only; delegates to service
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
  service.py      # **NEW**: facade of pure functions, no printing/argparse
  gui/            # **NEW**: Tkinter GUI (Model-View-Presenter)
    ├── app.py            # entry: attendguard gui
    ├── controller.py     # MVP presenter: events, jobs, owns app state (NO widgets)
    ├── jobs.py           # ThreadPool + queue bridge; cancellable; progress callbacks
    ├── models.py         # view-models (dataclasses) built from service results
    ├── views/            # main_window, dashboard, student_panel, alerts_panel,
    │                     history_panel, settings_dialog, widgets
    ├── charts.py         # Canvas-drawn donut/bar/trend charts (no matplotlib)
    ├── theme.py          # light/dark palettes, tier colors, fonts, spacing
    └── i18n.py           # string table (English now; structure ready for Tamil/other)
tests/
  test_calc.py
  test_ingest.py
  test_reports.py
  test_analytics.py
  test_gui_service.py     # pure unit tests, no display (new)
  test_gui_controller.py  # controller logic, no display (new)
  test_gui_smoke.py       # xvfb-run only (new, conditional)
  test_demo.py
docs/
  PRD.md: problem, users, requirements, out-of-scope
  ARCHITECTURE.md: module diagram, data flow, key decisions
  TEST_PLAN.md: test matrix mapped to requirements
  ROADMAP.md: 10-milestone checklist plus GUI milestones G1-G10
  AGENTS.md: project rules for future agent sessions
  GUI_PRD.md: GUI product requirements
  GUI_DESIGN.md: screen map, wireframes, navigation, state diagram, tokens
  GUI_TEST_PLAN.md: GUI test plan
AGENTS.md: project rules for future agent sessions
pyproject.toml
README.md
CHANGELOG.md
```

## Topic Subscription
- Topic = `attendguard-` + first 16 hex of HMAC-SHA256(secret, student_id).
- Secret from env var `ATTENDGUARD_SECRET`.
- Provide `attendguard topic STUDENT_ID` command so student can look up their topic.
- Live mode refuses to start without `ATTENDGUARD_SECRET`.

## GUI Commands
- `attendguard gui [--file PATH] [--theme light|dark]` — launch desktop GUI
- `python3 -m attendguard.gui` — equivalent entry point
- The GUI uses the same `attendguard.service` functions as the CLI, ensuring identical behavior.

## GUI Rules (added)
- **No domain logic in the GUI**: all tier/fraction/decision math lives in `attendguard.service`
- **Worker threading**: UI never freezes; loading/auditing/sending on worker thread
- **Dry-run default**: alerts dry-run by default; live send requires confirmation dialog
- **PII minimization**: phone numbers masked in all views unless Settings → "Show contact details"
- **Tier shown by text and color**: never color alone
- **ATTENDGUARD_SECRET**: read from environment only, never stored; clear warning if missing in live mode