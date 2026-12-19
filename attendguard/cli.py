"""CLI entry point for attendguard.

Delegates to attendguard.service for all domain logic.
"""

from __future__ import annotations

import argparse
import sys
import os
from fractions import Fraction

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
from attendguard.config import load_config, init_config


def main() -> None:
    """Main CLI entry point."""
    parser = argparse.ArgumentParser(
        prog="attendguard",
        description="Red Line: Offline-first Smart Attendance & Defaulter Alert Engine",
        epilog="Works fully offline. Network used only by optional ntfy notifier.",
    )
    parser.add_argument("--version", action="version", version="attendguard 0.1.0")

    subparsers = parser.add_subparsers(dest="command", help="Available commands")

    # ────────────────────────────────────────────────────────────
    # init command
    # ────────────────────────────────────────────────────────────
    init_parser = subparsers.add_parser("init", help="Create config and sample templates")
    init_parser.add_argument("--path", default=None, help="Path to attendguard.toml")

    # ────────────────────────────────────────────────────────────
    # validate command
    # ────────────────────────────────────────────────────────────
    validate_parser = subparsers.add_parser("validate", help="Validate CSV attendance export")
    validate_parser.add_argument("file", help="Path to CSV file")
    validate_parser.add_argument("--strict", action="store_true", help="Fail on any validation error")
    validate_parser.add_argument("--od-counts-as", choices=["present", "excluded", "absent"], default="excluded")
    validate_parser.add_argument("--ml-counts-as", choices=["present", "excluded", "absent"], default="excluded")

    # ────────────────────────────────────────────────────────────
    # audit command
    # ────────────────────────────────────────────────────────────
    audit_parser = subparsers.add_parser("audit", help="Class-wide attendance audit table")
    audit_parser.add_argument("file", help="Path to CSV file")
    audit_parser.add_argument("--subject", default=None, help="Filter by subject code")
    audit_parser.add_argument("--tier", default=None, choices=["SAFE", "WARNING", "CRITICAL"], help="Filter by tier")
    audit_parser.add_argument("--threshold", type=float, default=75.0, help="Attendance threshold percentage")
    audit_parser.add_argument("--format", choices=["table", "json", "csv", "html"], default="table")
    audit_parser.add_argument("--out", default=None, help="Output file path")

    # ────────────────────────────────────────────────────────────
    # student command
    # ────────────────────────────────────────────────────────────
    student_parser = subparsers.add_parser("student", help="Per-student attendance breakdown")
    student_parser.add_argument("file", help="Path to CSV file")
    student_parser.add_argument("student_id", help="Student ID")

    # ────────────────────────────────────────────────────────────
    # scan command
    # ────────────────────────────────────────────────────────────
    scan_parser = subparsers.add_parser("scan", help="Run alert engine (proposed alerts only)")
    scan_parser.add_argument("file", help="Path to CSV file")

    # ────────────────────────────────────────────────────────────
    # alerts command and subcommands
    # ────────────────────────────────────────────────────────────
    alerts_parser = subparsers.add_parser("alerts", help="Alert sending and history")
    alerts_sub = alerts_parser.add_subparsers(dest="alerts_command")

    # alerts send subcommand
    send_parser = alerts_sub.add_parser("send", help="Send pending alerts")
    send_parser.add_argument("file", help="Path to CSV file")
    send_parser.add_argument("--channel", choices=["console", "sms-log", "ntfy"], default="console")
    send_parser.add_argument("--send", action="store_true", help="Actually send notifications")

    # alerts flush subcommand
    alerts_sub.add_parser("flush", help="Flush outbox of failed sends")

    # alerts history subcommand
    history_parser = alerts_sub.add_parser("history", help="Show sent alerts history")
    history_parser.add_argument("--student", default=None, help="Filter by student ID")

    # ────────────────────────────────────────────────────────────
    # simulate command
    # ────────────────────────────────────────────────────────────
    simulate_parser = subparsers.add_parser("simulate", help="What-if attendance projection")
    simulate_parser.add_argument("file", help="Path to CSV file")
    simulate_parser.add_argument("student_id", help="Student ID")
    simulate_parser.add_argument("--attend", type=int, required=True, help="Number of additional classes to attend")
    simulate_parser.add_argument("--skip", type=int, required=True, help="Number of additional classes to skip")

    # ────────────────────────────────────────────────────────────
    # demo command
    # ────────────────────────────────────────────────────────────
    demo_parser = subparsers.add_parser("demo", help="Generate seeded synthetic data")
    demo_parser.add_argument("--seed", type=int, default=42, help="Random seed")
    demo_parser.add_argument("--students", type=int, default=20, help="Number of students")
    demo_parser.add_argument("--days", type=int, default=60, help="Number of days of data")

    args = parser.parse_args()

    if args.command is None:
        parser.print_help()
        sys.exit(0)

    # Dispatch to command handlers
    command = args.command

    # Initialize state and config
    config_path = getattr(args, "path", None) or "attendguard.toml"
    config = load_config(config_path=config_path)

    if command == "init":
        init_config(config_path=config_path)
        print(f"Config initialized at {config_path or 'attendguard.toml'}")

    elif command == "validate":
        from attendguard.ingest import stream_csv
        valid, errors = stream_csv(
            args.file,
            od_counts_as=args.od_counts_as,
            ml_counts_as=args.ml_counts_as,
        )
        if errors and args.strict:
            print(f"Validation failed with {len(errors)} error(s):")
            for e in errors:
                print(f"  Row {e['row_number']}: {e['message']}")
            sys.exit(1)
        elif errors:
            print(f"Validation completed with {len(errors)} issue(s) (lenient mode):")
            for e in errors:
                print(f"  Row {e['row_number']}: {e['message']}")
        else:
            print(f"Validation passed: {len(valid)} valid row(s)")

    elif command == "audit":
        ds = load_dataset(args.file, config_path=config_path)
        result = audit(ds, filters={})
        if args.subject:
            result["table"] = [r for r in result["table"] if r.get("subject_code") == args.subject]
        if args.tier:
            result["table"] = [r for r in result["table"] if r.get("tier") == args.tier]

        fmt = args.format
        out_path = args.out
        # Render based on format
        if fmt == "table":
            _render_audit_table(result, out_path)
        elif fmt == "json":
            import json
            if out_path:
                with open(out_path, "w") as f:
                    json.dump(result, f, default=lambda o: o.numerator / o.denominator if isinstance(o, Fraction) else o)
            else:
                print(json.dumps(result, default=lambda o: o.numerator / o.denominator if isinstance(o, Fraction) else o))
        elif fmt == "csv":
            export(ds, "csv", out_path or None)
            if out_path:
                print(f"Exported to {out_path}")
        elif fmt == "html":
            export_path = export(ds, "html", out_path or None)
            if out_path:
                print(f"Exported to {export_path}")
            else:
                import webbrowser
                webbrowser.open(f"file://{export_path}")

    elif command == "student":
        ds = load_dataset(args.file, config_path=config_path)
        detail = student_detail(ds, args.student_id)
        if not detail["subjects"]:
            print(f"No data found for student ID: {args.student_id}")
            return
        s = detail
        print(f"Student: {s['student_name']} ({s['student_id']})")
        print(f"Overall: {s['overall_pct']} ({s['overall_tier']})")
        for subj_code, sstats in s["subjects"].items():
            print(f"  {subj_code}: {sstats['attended']}/{sstats['total']} = {sstats['pct']} ({sstats['tier']}) - Bunks: {sstats['bunks']}, Recovery: {sstats['recovery']}")

    elif command == "scan":
        ds = load_dataset(args.file, config_path=config_path)
        alerts = scan_alerts(ds)
        if alerts:
            print(f"\n{len(alerts)} alert(s) would be generated:")
            for a in alerts:
                print(f"  - {a['alert_type']}: {a['tier']} (priority: {a['priority']}) for {a['student_id']}")
                print(f"    Fingerprint: {a['fingerprint'][:16]}...")
        else:
            print("\nNo alerts would be generated.")

    elif command == "alerts":
        alerts_sub_cmd = args.alerts_command
        if alerts_sub_cmd == "send":
            ds = load_dataset(args.file, config_path=config_path)
            result = send_alerts(ds, channel=args.channel, send=args.send)
            if not args.send:
                print(f"Dry-run mode: {result['sent']} alert(s) would be sent (channel: {args.channel})")
                for r in result["results"]:
                    print(f"  - {r['alert_type']}: {r['result']} for {r['student_id']}")
            else:
                print(f"Sending {result['sent']}/{len(result['results'])} alert(s) (channel: {args.channel})")
                for r in result["results"]:
                    print(f"  - {r['alert_type']}: {r['result']} for {r['student_id']}")
        elif alerts_sub_cmd == "flush":
            from attendguard.state import State
            state = State()
            state.flush_outbox()
            print("Flushed outbox of failed sends")
        elif alerts_sub_cmd == "history":
            student_filter = args.student
            history = alert_history(student_filter) if student_filter else []
            if history:
                print(f"Sent alerts history{' for student ' + student_filter if student_filter else ''}:")
                for h in history:
                    print(f"  - {h['alert_type']} ({h['tier']}) on {h['sent_at']} via {h['channel']}")
            else:
                print(f"No sent alerts{' for student ' + student_filter if student_filter else ''}")

    elif command == "simulate":
        ds = load_dataset(args.file, config_path=config_path)
        result = simulate(ds, args.student_id, args.attend, args.skip)
        print(f"Simulating for student {args.student_id}: attend +{args.attend}, skip +{args.skip}")
        print(f"Current: {result['current_pct']} ({result['current_tier']})")
        print(f"Projected: {result['projected_pct']} ({result['projected_tier']}) (change: {result['adjustment']})")

    elif command == "demo":
        from attendguard.demo import generate_demo_data
        generate_demo_data(
            seed=args.seed,
            students=args.students,
            days=args.days,
        )
        print(f"Generated synthetic data: seed={args.seed}, students={args.students}, days={args.days}")


def _render_audit_table(result: dict[str, Any], out_path: str | None) -> None:
    """Render audit table as ASCII table."""
    table_rows = result.get("table", [])
    summary = result.get("summary", {})
    overall = result.get("overall", {})

    lines: list[str] = []
    lines.append("Attendance Audit Report")
    lines.append("=" * 40)
    lines.append(f"Overall: {float(overall.get('overall_pct', Fraction(0, 1)) * 100):.1f}% ({summary.get('overall_tier', 'SAFE')})")
    lines.append(f"Students: {summary.get('total_students', 0)}  |  Rows: {summary.get('total_rows', 0)}")
    lines.append(f"SAFE: {summary.get('tier_counts', {}).get('SAFE', 0)}  |  WARNING: {summary.get('tier_counts', {}).get('WARNING', 0)}  |  CRITICAL: {summary.get('tier_counts', {}).get('CRITICAL', 0)}")
    lines.append("")

    # Table header
    lines.append("Subject   Attended/Total   %     Tier   Bunks   Recovery")
    lines.append("-" * 50)
    for row in table_rows:
        pct_display = float(row.get("pct", Fraction(0, 1))) * 100
        lines.append(f"{row.get('subject_code', ''):10} {row.get('attended', 0)}/{row.get('total', 0):4}   {pct_display:.1f}%   {row.get('tier', 'SAFE'):8}   {row.get('bunks', 0):5}   {row.get('recovery', 0):8}")

    lines.append("")
    if out_path:
        with open(out_path, "w") as f:
            f.write("\n".join(lines))
    else:
        print("\n".join(lines))


if __name__ == "__main__":
    main()