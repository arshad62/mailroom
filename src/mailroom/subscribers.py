#!/usr/bin/env python3
"""Subscriber counting functions and Pydantic models."""

import csv
from datetime import date, timedelta
from typing import Dict, List, Literal, Tuple

from pydantic import BaseModel, field_validator, ValidationError


class Subscriber(BaseModel):
    """A newsletter subscriber."""
    first_name: str
    last_name: str
    email: str
    group: Literal["tea-curious", "gift-buyers", "daily-drinkers"]
    joined_on: date
    consent: str

    @property
    def full_name(self) -> str:
        """Return the full name as 'First Last'."""
        return f"{self.first_name} {self.last_name}"

    @field_validator("email")
    @classmethod
    def validate_email_not_empty(cls, v: str) -> str:
        if not v:
            raise ValueError("email is required")
        return v

    @field_validator("consent")
    @classmethod
    def validate_consent_not_empty(cls, v: str) -> str:
        if not v:
            raise ValueError("consent is required")
        return v


def count_subscribers(csv_path: str) -> int:
    """Count total subscribers in CSV file."""
    with open(csv_path, newline="", encoding="utf-8") as f:
        reader = csv.DictReader(f)
        return sum(1 for _ in reader)


def count_by_group(csv_path: str) -> Dict[str, int]:
    """Count subscribers by group."""
    counts: Dict[str, int] = {}
    with open(csv_path, newline="", encoding="utf-8") as f:
        reader = csv.DictReader(f)
        for row in reader:
            group = row["group"]
            counts[group] = counts.get(group, 0) + 1
    return counts


def count_since_days(csv_path: str, days: int, run_date: date) -> int:
    """Count subscribers who joined in the last N days before run_date."""
    cutoff = run_date - timedelta(days=days)
    count = 0
    with open(csv_path, newline="", encoding="utf-8") as f:
        reader = csv.DictReader(f)
        for row in reader:
            joined = date.fromisoformat(row["joined_on"])
            if joined >= cutoff:
                count += 1
    return count


def get_all_subscribers(csv_path: str) -> List[Subscriber]:
    """Get all subscribers from CSV (no validation, for sending)."""
    subs: List[Subscriber] = []
    with open(csv_path, newline="", encoding="utf-8") as f:
        reader = csv.DictReader(f)
        for row in reader:
            sub = Subscriber(
                first_name=row["first_name"],
                last_name=row["last_name"],
                email=row["email"],
                group=row["group"],  # type: ignore[arg-type]
                joined_on=date.fromisoformat(row["joined_on"]),
                consent=row["consent"],
            )
            subs.append(sub)
    return subs


def import_subscribers(csv_path: str, run_date: date | None = None) -> Tuple[List[Subscriber], List[dict]]:
    """Read CSV and validate each row as a Subscriber.

    Returns (valid_subscribers, problems) where problems is a list of
    dicts with: row (1-indexed), field, message.
    """
    valid: List[Subscriber] = []
    problems: List[dict] = []
    required_fields = ["first_name", "last_name", "email", "group", "joined_on", "consent"]

    try:
        with open(csv_path, newline="", encoding="utf-8") as f:
            reader = csv.DictReader(f)
            # Check columns
            if reader.fieldnames is None:
                problems.append({"row": 0, "field": "columns", "message": "no columns found"})
                return [], problems

            missing_cols = [c for c in required_fields if c not in reader.fieldnames]
            if missing_cols:
                problems.append({"row": 0, "field": "columns", "message": f"missing columns: {', '.join(missing_cols)}"})
                return [], problems

            for row_num, row in enumerate(reader, start=1):
                try:
                    sub = Subscriber(
                        first_name=row["first_name"],
                        last_name=row["last_name"],
                        email=row["email"],
                        group=row["group"],  # type: ignore[arg-type]
                        joined_on=date.fromisoformat(row["joined_on"]),
                        consent=row["consent"],
                    )
                    row_problems: List[str] = []
                    # Custom validation: email must be practice domain
                    if not (sub.email.endswith("@example.com") or sub.email.endswith("@resend.dev")):
                        row_problems.append("real email (not practice)")
                    # Custom validation: joined_on must not be after run date
                    if run_date is not None and sub.joined_on > run_date:
                        row_problems.append(f"joined after run date ({sub.joined_on.isoformat()})")

                    if row_problems:
                        for msg in row_problems:
                            problems.append({"row": row_num, "field": "email" if "email" in msg else "joined_on", "message": msg})
                    else:
                        valid.append(sub)
                except ValidationError as e:
                    for err in e.errors():
                        field = err["loc"][0] if err["loc"] else "unknown"
                        msg = err["msg"]
                        problems.append({"row": row_num, "field": field, "message": f"{field}: {msg}"})
                except ValueError as e:
                    problems.append({"row": row_num, "field": "joined_on", "message": f"joined_on: {e}"})
                except Exception as e:
                    problems.append({"row": row_num, "field": "unknown", "message": str(e)})
    except FileNotFoundError:
        raise FileNotFoundError(f"file not found: {csv_path}")
    except Exception as e:
        raise RuntimeError(f"unexpected error: {e}")

    return valid, problems