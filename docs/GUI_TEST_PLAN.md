# Red Line GUI Test Plan

## Test Philosophy
- **All logic lives in `service.py`, `controller.py`, `models.py`** — unit-testable without a display
- **GUI smoke tests** under `xvfb-run` (skipped automatically if no display available)
- **CLI tests must remain green** — GUI changes must not break any existing test
- **Dry-run vs. live gating**: live mode requires confirmation; dry-run is default and testable

## Unit Tests (no display required)

### Service Layer Tests
- `test_service_load_dataset`: valid CSV, malformed CSV, empty CSV, missing config
- `test_service_validate`: valid rows, skipped errors, row numbers, missing columns
- `test_service_audit`: sorted by risk, summary counts, tier filters, subject filters
- `test_service_student_detail`: per-subject breakdown, overall %, worst subject, safe bunks
- `test_service_scan_alerts`: all 4 alert types, priorities, fingerprints, dedupe
- `test_service_send_alerts`: dry-run (no sends), live with confirmation, fingerprint dedupe
- `test_service_alert_history`: sent alerts by student, by channel, by tier
- `test_service_simulate`: what-if projection math equals `calc` output exactly
- `test_service_export`: CSV/JSON/HTML export correctness

### Controller Tests
- `test_controller_open_csv`: file dialog mock, validation results
- `test_controller_column_mapping`: mapping dialog, save to toml
- `test_controller_dashboard_load`: summary cards, charts data, table population
- `test_controller_student_panel`: per-subject table, trend chart, simulator math
- `test_controller_alerts_preview`: proposed alerts table, channel selector, mode switch
- `test_controller_settings`: threshold validation, secret warning, theme/font changes
- `test_controller_import`: validation dialog, continue/cancel choice

### GUI Smoke Tests (xvfb-run)
- `test_gui_smoke_main_window`: create and destroy main window
- `test_gui_smoke_open_csv`: load valid CSV, progress bar disappears
- `test_gui_smoke_malformed_csv`: errors shown, continue/cancel choices
- `test_gui_smoke_empty_csv`: empty state message shown
- `test_gui_smoke_dry_run`: dry-run mode, no alerts sent
- `test_gui_smoke_live_confirmation`: live mode shows confirmation dialog
- `test_gui_smoke_filter_sort`: table filters and sortable columns work
- `test_gui_smoke_simulator`: what-if simulator math matches service.simulate
- `test_gui_smoke_dedupe`: across CLI and GUI, zero duplicates on re-run
- `test_gui_smoke_worker`: UI remains responsive during load (no freeze)
- `test_gui_smoke_cancel`: cancel during load, UI returns to idle

## Test Structure
```
tests/
  test_gui_service.py     # pure unit tests, no display
  test_gui_controller.py  # controller logic, no display
  test_gui_smoke.py       # xvfb-run only (imported conditionally)
```

## Test Execution
```bash
# Pure unit tests (always run)
python3 -m pytest tests/test_gui_service.py tests/test_gui_controller.py -v --tb=short

# GUI smoke tests (xvfb-run, skipped if no display)
python3 -m pytest tests/test_gui_smoke.py -v --tb=short -k "xvfb"

# Full test suite
python3 -m pytest tests/ -v --tb=short

# Benchmark
python3 scripts/bench.py 300000  # must be < 2s for load + first render
```

## Accessibility Tests
- Tab order traversal: all interactive elements reachable via Tab/Shift-Tab
- Tier text labels present on all colored elements (verify no color-only information)
- Contrast check: minimum 4.5:1 for all text/background combinations
- Font scalability: Ctrl+/- adjusts all sizes, no layout breakage

## Failure Handling Tests
- Worker-thread error propagation: error dialog shows, no traceback to user
- Cancel during load: operation aborts, UI returns to idle
- Closing window mid-job: cleanup, no hanging processes
- Missing Tk: graceful message "Tk not available; install python3-tk"
- Missing ATTENDGUARD_SECRET: warning dialog in live mode

## Coverage Gates
- `pytest tests/` — all pass
- `ruff check attendguard/ tests/` — clean
- `mypy attendguard/` — clean (or pre-existing errors only)
- Coverage ≥ 90% on `attendguard.service`, `attendguard.controller`, `attendguard.models`