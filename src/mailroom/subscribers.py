#!/usr/bin/env python3
"""Subscriber counting functions and Pydantic models."""

import csv
from datetime import date, timedelta
from typing import Dict, List, Literal

from pydantic import BaseModel, field_validator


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


def import_subscribers(csv_path: str) -> List[Subscriber]:
    """Read CSV and validate each row as a Subscriber."""
    valid: List[Subscriber] = []
    with open(csv_path, newline="", encoding="utf-8") as f:
        reader = csv.DictReader(f)
        for row in reader:
            try:
                sub = Subscriber(
                    first_name=row["first_name"],
                    last_name=row["last_name"],
                    email=row["email"],
                    group=row["group"],  # type: ignore[arg-type]
                    joined_on=date.fromisoformat(row["joined_on"]),
                    consent=row["consent"],
                )
                valid.append(sub)
            except Exception as e:
                pass  # Row will be rejected, not added to valid
    return valid