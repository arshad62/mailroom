#!/usr/bin/env python3
"""Command-line interface for Mailroom."""

import sys
import json
import asyncio
import time
import os
import tomllib
from datetime import date
from pathlib import Path

from .subscribers import count_subscribers, count_by_group, count_since_days, import_subscribers
from .send import create_send_plan, write_plan, send_email, send_plan_async, report, get_resend_config, is_localhost
from .dates import next_send_date
from .checks import check_issue_text


def parse_run_date(arg: str | None) -> date:
    """Parse run date from command line, default to today."""
    if arg:
        return date.fromisoformat(arg)
    return date.today()


def get_version() -> str:
    """Read version from pyproject.toml."""
    pyproject_path = Path(__file__).parent.parent.parent / "pyproject.toml"
    with open(pyproject_path, "rb") as f:
        data = tomllib.load(f)
    return data["project"]["version"]


def main() -> None:
    if len(sys.argv) < 2:
        print("Usage: mailroom <command> [options]")
        sys.exit(1)

    # Handle --version before other commands
    if sys.argv[1] == "--version":
        print(get_version())
        sys.exit(0)

    command = sys.argv[1]
    args = sys.argv[2:]

    command = sys.argv[1]
    args = sys.argv[2:]

    # Parse common options
    run_date = date.today()
    since_days = None

    i = 0
    while i < len(args):
        if args[i] == "--run-date" and i + 1 < len(args):
            run_date = date.fromisoformat(args[i + 1])
            i += 2
        elif args[i] == "--since-days" and i + 1 < len(args):
            since_days = int(args[i + 1])
            i += 2
        else:
            i += 1

    if command == "subscribers":
        csv_path = "data/subscribers.csv"

        if since_days is not None:
            recent = count_since_days(csv_path, since_days, run_date)
            print(f"Joined in last {since_days} days: {recent}")
        else:
            total = count_subscribers(csv_path)
            groups = count_by_group(csv_path)

            print(f"Total: {total}")
            for group, count in sorted(groups.items()):
                print(f"{group}: {count}")

    elif command == "next-send":
        send_date = next_send_date(run_date)
        print(send_date.isoformat())

    elif command == "check":
        if len(args) < 1:
            print("Usage: mailroom check <issue file>")
            sys.exit(1)
        issue_file = args[0]
        with open(issue_file, "r", encoding="utf-8") as f:
            issue_text = f.read()
        problems = check_issue_text(issue_text)
        if problems:
            for p in problems:
                print(p)
            sys.exit(1)
        else:
            print("OK")

    elif command == "send":
        if len(args) < 1:
            print("Usage: mailroom send <issue file> [--dry-run] [--from-plan] [--latency N] [--at-once N]")
            sys.exit(1)
        issue_file = args[0]
        dry_run = "--dry-run" in args
        from_plan = "--from-plan" in args

        if from_plan:
            # Read plan back through model and re-check
            try:
                with open(issue_file, "r", encoding="utf-8") as f:
                    plan = json.load(f)
            except FileNotFoundError as e:
                print(f"file not found: {e.filename}")
                sys.exit(2)
            except json.JSONDecodeError as e:
                print(f"invalid JSON: {e}")
                sys.exit(2)

            # Validate each entry has required fields
            required_fields = ["to", "subject", "text", "run_date"]
            problems = []
            for i, entry in enumerate(plan):
                for field in required_fields:
                    if field not in entry:
                        problems.append({"row": i + 1, "field": field, "message": f"missing field: {field}"})
                    elif not entry[field]:
                        problems.append({"row": i + 1, "field": field, "message": f"empty field: {field}"})
                # Re-apply issue checks to the plan entries
                if "subject" in entry and len(entry["subject"].strip()) > 50:
                    problems.append({"row": i + 1, "field": "subject", "message": f"subject: too long ({len(entry['subject'].strip())} chars)"})
                if "subject" in entry and not entry["subject"].strip():
                    problems.append({"row": i + 1, "field": "subject", "message": "subject: empty"})

            if problems:
                for prob in problems:
                    print(f"REJECTED entry {prob['row']}: {prob['field']}: {prob['message']}")
                sys.exit(1)

            print(f"Plan valid: {len(plan)} entries")
            sys.exit(0)

        # Parse --latency and --at-once
        latency = 0.0
        at_once = 1
        i = 0
        while i < len(args):
            if args[i] == "--latency" and i + 1 < len(args):
                latency = float(args[i + 1])
                i += 2
            elif args[i] == "--at-once" and i + 1 < len(args):
                at_once = int(args[i + 1])
                i += 2
            else:
                i += 1

        try:
            plan = create_send_plan(issue_file, "data/subscribers.csv", run_date)
        except FileNotFoundError as e:
            print(f"file not found: {e.filename}")
            sys.exit(2)
        except Exception as e:
            print(f"error: {e}")
            sys.exit(2)

        if not plan:
            print("Issue failed checks, no plan written")
            sys.exit(1)

        if at_once > 1:
            # Async mode with concurrency limit
            api_url, api_key = get_resend_config()
            if not is_localhost(api_url):
                print(f"Refusing to send: API URL must be localhost, got {api_url}")
                sys.exit(2)

            start = time.time()
            results = asyncio.run(send_plan_async(plan, api_url, api_key, at_once, latency))
            elapsed = time.time() - start

            for r in results:
                print(f"Status: {r['status_code']} ID: {r['id']} Status: {r['email_status']}")

            print(f"Sent {len(results)} emails in {elapsed:.2f}s (at once: {at_once}, latency: {latency})")
            sys.exit(0)
        else:
            # Sequential mode (at_once = 1)
            if latency > 0 and not dry_run:
                # Actual sending with latency (not dry-run)
                start = time.time()
                results = []
                for entry in plan:
                    if latency > 0:
                        time.sleep(latency)
                    result = send_email(issue_file, entry["to"], run_date)
                    results.append(result)
                elapsed = time.time() - start

                for r in results:
                    print(f"Status: {r['status_code']} ID: {r['id']} Status: {r['email_status']}")

                print(f"Sent {len(results)} emails in {elapsed:.2f}s (sequential, latency: {latency})")
                sys.exit(0)

            # Dry-run mode (default)
            plan_file = write_plan(plan)
            print(f"Wrote plan to {plan_file} with {len(plan)} entries")

    elif command == "report":
        if len(args) < 2:
            print("Usage: mailroom report <sent.json> <subscribers.csv>")
            sys.exit(1)
        sent_file = args[0]
        csv_path = args[1]
        report(sent_file, csv_path)

    elif command == "send-one":
        if len(args) < 3 or args[1] != "--to":
            print("Usage: mailroom send-one <issue file> --to <email>")
            sys.exit(1)
        issue_file = args[0]
        to_email = args[2]

        try:
            result = send_email(issue_file, to_email, run_date)
        except FileNotFoundError as e:
            print(f"file not found: {e.filename}")
            sys.exit(2)
        except ValueError as e:
            print(f"refused: {e}")
            sys.exit(2)
        except Exception as e:
            print(f"error: {e}")
            sys.exit(2)

        print(f"Status: {result['status_code']}")
        print(f"ID: {result['id']}")
        print(f"Email status: {result['email_status']}")
        if result['status_code'] == 201 or result['email_status'] == 'created':
            print("Email created")
        elif result['email_status'] == 'delivered':
            print("Email delivered")

    elif command == "import":
        if len(args) < 1:
            print("Usage: mailroom import <file>")
            sys.exit(1)
        csv_path = args[0]
        run_date_str = None
        strict = False
        i = 0
        while i < len(args):
            if args[i] == "--run-date" and i + 1 < len(args):
                run_date_str = args[i + 1]
                i += 2
            elif args[i] == "--strict":
                strict = True
                i += 1
            else:
                i += 1
        run_date = date.fromisoformat(run_date_str) if run_date_str else None

        try:
            valid, problems = import_subscribers(csv_path, run_date)
        except FileNotFoundError as e:
            print(f"file not found: {csv_path}")
            sys.exit(2)
        except Exception as e:
            print(f"error: {e}")
            sys.exit(2)

        if strict and problems:
            prob = problems[0]
            print(f"REJECTED row {prob['row']}: {prob['field']}: {prob['message']}")
            sys.exit(1)

        for sub in valid:
            print(f"ACCEPTED: {sub.first_name} {sub.last_name} ({sub.email})")
        for prob in problems:
            print(f"REJECTED row {prob['row']}: {prob['field']}: {prob['message']}")

        if problems:
            sys.exit(1)

    else:
        print(f"Unknown command: {command}")
        sys.exit(1)


if __name__ == "__main__":
    main()