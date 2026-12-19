# Red Line (attendguard) Test Plan

## Coverage Requirements
- ≥ 90% coverage on `calc`, `analytics`, `alerts`, `state` modules.
- Full boundary coverage at exactly 65, 75, and 74.99 percentages.
- T=0 edge case (student with no attended classes).
- Property tests for bunks/recovery formulas.
- Streak across weekends/holidays.
- Active vs. past streak distinction.
- Dedupe idempotency and escalation re-alert.
- Outbox flush after simulated network failure (mock urllib).
- Malformed CSV, BOM handling, column remapping.
- OD/ML handling.
- Golden-file report tests.

## Test Modules Mapping

### `tests/test_calc.py` — Pure Fraction Math
- `test_pct`: percentage = A/T×100 using Fraction, display rounded to 1 decimal.
- `test_tier`: SAFE ≥ 75%, WARNING ≥ 65 and < 75, CRITICAL < 65.
- `test_bunks_safe`: floor((4A-3T)/3) at 75% threshold.
- `test_bunks_warning`: integer math for 65% threshold.
- `test_recovery_safe`: 3T-4A at 75% (should be 0 when A/T ≥ 75%).
- `test_recovery_warning`: classes to recover below 75%.
- `test_property_bunks_monotonic`: attending one more class never increases bunks.
- `test_property_recovery_monotonic`: skipping a class never decreases recovery needed.

### `tests/test_analytics.py` — Streaks, Drops, Trends
- `test_streak_no_data`: T=0 → no streak.
- `test_streak_basic`: consecutive absent days meet minimum length.
- `test_streak_weekends`: weekends neither count nor break a streak.
- `test_streak_active_past`: active (reaches latest date) vs. past streak.
- `test_sudden_drop_drop_5pct`: exactly 5 percentage point drop triggers.
- `test_sudden_drop_tier_downgrade`: tier downgrade triggers even if < 5pct drop.
- `test_sudden_drop_7day_window`: configurable 7-day default window.
- `test_overall_weighted`: overall % = ΣA/ΣT, not mean of subject percentages.
- `test_overall_tier_worst`: overall tier = worst of overall and all subject tiers.

### `tests/test_alerts.py` — Alert Generation, Templates, Priorities
- `test_alert_tier_warning`: triggers when entering WARNING tier.
- `test_alert_tier_critical`: triggers when entering CRITICAL tier.
- `test_alert_long_leave`: LONG_LEAVE streak meets minimum length.
- `test_alert_sudden_drop`: SUDDEN_DROP triggers on 5pct drop or tier downgrade.
- `test_alert_priority_ordering`: CRITICAL/LONG_LEAVE > SUDDEN_DROP > TIER_WARNING.
- `test_alert_fingerprint_dedupe`: same fingerprint never sent twice.
- `test_alert_escalation_re_alert`: worse tier or longer streak triggers re-alert.
- `test_alert_cooldown`: re-alert only after cooldown (default 7 days).
- `test_alert_template_content`: message includes safe bunks / recovery figures.
- `test_alert_pii_masking`: phone numbers masked in output.

### `tests/test_state.py` — SQLite Dedupe, Outbox, History
- `test_state_init`: fresh state DB creation.
- `test_state_fingerprint`: fingerprint computation and storage.
- `test_state_dedupe_idempotent`: re-running same CSV produces zero new alerts.
- `test_state_escalation_re_alert`: escalation (worse tier) triggers new alert.
- `test_state_cooldown`: cooldown period before re-alert.
- `test_state_outbox_flush`: failed sends queued and flushed on next run.
- `test_state_history`: history listing filterable by student ID.

### `tests/test_ingest.py` — CSV Validation, Mapping, BOM
- `test_validate_missing_columns`: reports missing required columns.
- `test_validate_bad_dates`: reports invalid date formats.
- `test_validate_unknown_status`: unknown status codes reported.
- `test_validate_duplicates`: duplicate (date, period, subject, student) rows reported.
- `test_validate_zero_rows`: students with zero rows reported.
- `test_validate_future_dates`: future dates reported.
- `test_validate_strict`: --strict mode fails on errors.
- `test_validate_lenient`: lenient mode skips bad rows, counts them.
- `test_validate_bom`: UTF-8 BOM auto-detected and handled.
- `test_validate_delimiter`: delimiter auto-detected.
- `test_validate_od_ml`: OD counts present, ML default excluded from T.

### `tests/test_reports.py` — Renderers, Formats
- `test_report_table_format`: table output format.
- `test_report_json_format`: json output format.
- `test_report_csv_format`: csv output format.
- `test_report_html_format`: html output format.
- `test_report_golden_files`: compare output to golden files for edge cases.

### `tests/test_demo.py` — Synthetic Data Generator
- `test_demo_edge_cases`: exact-75% student, 3-day streak, sudden drop, zero-class subject, OD/ML rows, duplicates.
- `test_demo_seed_reproducibility`: same seed produces identical output.
- `test_demo_student_count`: correct number of students generated.
- `test_demo_days_range`: generated dates span correct range.

## Running Tests
```bash
pytest tests/ -v --tb=short
pytest tests/ --cov=attendguard.calc --cov=attendguard.analytics --cov=attendguard.alerts --cov=attendguard.state
pytest tests/ -k "bunk or recovery or streak or drop" -v --tb=short
```