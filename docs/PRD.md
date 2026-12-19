# Red Line (attendguard) Product Requirements Document

## Problem
Institutional ERPs (e.g., DigiCampus) provide attendance exports, but lack automated
defaulter detection, pre-exam audit capabilities, and early-warning alerts. Faculty and
administrators must manually comb through CSV data to identify at-risk students, which
is time-consuming, error-prone, and often done after the fact.

## Users
- **Class Advisor**: Needs quick overview of class risk, per-student breakdowns, and
  safe-bunks/recovery figures to advise students.
- **HOD (Head of Department)**: Needs class-wide summaries (counts per tier), and
  alerts when multiple students cross thresholds.
- **Student**: Receives minimal PII in alerts; can look up their subscription topic;
  sees safe bunks remaining and classes to recover.

## Scope

### Functional Requirements
- Ingest long-format CSV attendance exports with configurable column mapping.
- Validate data: missing columns, bad dates, unknown status codes, duplicate rows,
  students with zero rows, future dates.
- Compute per-student, per-subject attendance percentage using integer/Fraction math.
- Determine risk tier: SAFE (≥75%), WARNING (≥65% and <75%), CRITICAL (<65%).
- Configurable threshold (default 75%).
- Calculate safe bunks remaining: `max(0, floor(A/p − T))` i.e. at 75%: `floor((4A-3T)/3)`.
- Calculate classes to recover (consecutive attended): at 75%: `3T−4A`.
- Overall percentage = ΣA / ΣT across subjects (weighted mean), NOT mean of subject percentages.
- Student's overall risk tier = worst of overall tier and every subject tier.
- Report which subjects caused the overall tier downgrade.
- Alert engine with three alert types: LONG_LEAVE, SUDDEN_DROP, TIER_WARNING,
  TIER_CRITICAL. Each has priority (CRITICAL/LONG_LEAVE = high).
- Leave streak: consecutive working days absent for ≥ N (default 3). A working day
  is any date on which the class section had at least one session. A day counts absent
  only if absent in all periods held that day. Weekends and non-working dates neither
  count nor break a streak. Emit active vs. past streaks.
- Sudden drop: compare overall % as of latest date vs. N days earlier (default 7).
  Trigger on drop ≥ 5 percentage points OR tier downgrade.
- Idempotent alert sending via SQLite deduplication (fingerprint = hash of student_id,
  alert_type, trigger details). Re-alert only on escalation or after configurable cooldown
  (default 7 days).
- CLI with subcommands: init, validate, audit, student, scan, alerts send/flush/history,
  simulate, demo.
- Offline-first: console notifier by default. Live sending requires `--send`.
- Optional ntfy notifier with graceful degradation on network failure.
- Synthetic data demo generator with edge cases.

### Non-Functional Requirements
- Python 3.11+ standard library only at runtime (argparse, csv, sqlite3, fractions,
  datetime, json, logging, urllib). Dev deps: pytest, ruff, mypy, pytest-cov.
- Fully offline; network only used by optional ntfy notifier and degrades gracefully.
- ~300k rows completes in under 1 second on a laptop (report measured time with benchmark).
- Deterministic, idempotent, no global state, type-annotated, modular.
- Pure logic (calc, analytics) has no I/O; I/O sits at edges for testability.
- Exit codes: 0 ok, 1 validation failure, 2 defaulters found when `--fail-on-critical`,
  3 runtime/config error. Colors only on TTY; honor `NO_COLOR`.

### Out-of-Scope
- Web dashboard or GUI (CLI-only).
- ERP API connector (beyond column mapping).
- WhatsApp/Email channels (beyond optional ntfy SMS).
- Real-time attendance tracking.
- Integration with institutional ERPs beyond CSV column remapping.

## Assumptions
- CSV input uses date format YYYY-MM-DD unless otherwise configured.
- Student IDs are unique strings; phone numbers can be masked for output.
- The default threshold for "at risk" is 75% (3/4 classes attended).
- Status codes: P=present, A=absent, OD=on-duty (counts present), ML=medical leave
  (default excluded from total T).
- "Working day" for streak analysis: a date on which at least one class period is
  held for the student's section. A day counts as absent only if the student is absent
  in ALL periods held that day.
- Mock phone masking: last 4 digits visible, first 6 masked (e.g., +91-XXXX-1234).
- ntfy secret from env var `ATTENDGUARD_SECRET`; live mode refuses to start without it.

## Non-Functional Requirements (detailed)
- Performance: 300k rows < 1s ingest + audit on a laptop.
- Offline-first: console notifier default; `--send` flag required for live mode.
- Deterministic: same input → same output, no global state, idempotent re-runs.
- Type-annotated throughout; mypy clean.
- Ruff clean (pre-commit style).
- Test coverage ≥ 90% on calc, analytics, alerts, state modules.