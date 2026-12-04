#!/usr/bin/env python3
"""Send email functionality with dry-run support."""

import json
import os
from datetime import date
from pathlib import Path
from typing import List

from .subscribers import get_all_subscribers
from .issue import Issue, parse_issue
from .checks import check_issue_text


COMPANY_ADDRESS = "12 Leaf Lane, Portland, OR 97201"
UNSUBSCRIBE_URL = "https://kettlebird.example/unsubscribe"


def render_issue(issue: Issue, subscriber_first_name: str) -> str:
    """Render issue with placeholders filled for a subscriber."""
    text = issue.body
    text = text.replace("{{first_name}}", subscriber_first_name)
    text = text.replace("{{company_address}}", COMPANY_ADDRESS)
    text = text.replace("{{unsubscribe_url}}", UNSUBSCRIBE_URL)
    return text


def create_send_plan(issue_file: str, csv_path: str, run_date: date) -> List[dict]:
    """Create send plan: one entry per subscriber with filled placeholders."""
    # Check issue first
    with open(issue_file, "r", encoding="utf-8") as f:
        issue_text = f.read()

    problems = check_issue_text(issue_text)
    if problems:
        return []  # Issue fails checks, no plan

    issue = parse_issue(issue_text)
    subscribers = get_all_subscribers(csv_path)

    plan = []
    for sub in subscribers:
        body = render_issue(issue, sub.first_name)
        entry = {
            "to": sub.email,
            "subject": issue.subject,
            "text": body,
            "run_date": run_date.isoformat(),
        }
        plan.append(entry)

    return plan


def write_plan(plan: List[dict], outbox_dir: str = "outbox") -> Path:
    """Write plan to outbox/plan.json."""
    outbox_path = Path(outbox_dir)
    outbox_path.mkdir(exist_ok=True)

    plan_file = outbox_path / "plan.json"
    with open(plan_file, "w", encoding="utf-8") as f:
        json.dump(plan, f, indent=2)

    return plan_file