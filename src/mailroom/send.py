#!/usr/bin/env python3
"""Send email functionality with httpx."""

import asyncio
import hashlib
import json
import os
import random
import time
import uuid
from datetime import date
from pathlib import Path
from typing import List, Optional

import httpx

# Retry configuration
MAX_RETRIES = 3
BASE_DELAY = 1.0  # seconds
MAX_DELAY = 10.0  # seconds
JITTER = 0.1  # 10% jitter

# Test change for CODEOWNERS verification

RETRYABLE_STATUS_CODES = {429, 500, 502, 503, 504}
RETRYABLE_EXCEPTIONS = (httpx.ConnectError, httpx.TimeoutException, httpx.RequestError)


def generate_idempotency_key(to_email: str, subject: str, text: str) -> str:
    """Generate a deterministic idempotency key from email content."""
    content = f"{to_email}|{subject}|{text}"
    return hashlib.sha256(content.encode()).hexdigest()[:32]


def calculate_retry_delay(attempt: int) -> float:
    """Calculate exponential backoff delay with jitter."""
    delay = min(BASE_DELAY * (2 ** attempt), MAX_DELAY)
    jitter = random.uniform(-JITTER, JITTER) * delay
    return max(0, delay + jitter)


def is_retryable_error(exception: Exception) -> bool:
    """Check if an exception is retryable."""
    return isinstance(exception, RETRYABLE_EXCEPTIONS)


def is_retryable_status(status_code: int) -> bool:
    """Check if a status code is retryable."""
    return status_code in RETRYABLE_STATUS_CODES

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


def get_resend_config() -> tuple[str, str]:
    """Get Resend API URL and key from environment, with defaults."""
    api_url = os.getenv("RESEND_API_URL", "http://localhost:4000")
    api_key = os.getenv("RESEND_API_KEY", "re_practice")
    return api_url, api_key


def is_localhost(url: str) -> bool:
    """Check if URL points to localhost."""
    return url.startswith("http://localhost:") or url.startswith("http://127.0.0.1:")


def is_practice_email(email: str) -> bool:
    """Check if email is a practice email (@example.com or @resend.dev)."""
    return email.endswith("@example.com") or email.endswith("@resend.dev")


def send_email(
    issue_file: str,
    to_email: str,
    run_date: date,
    csv_path: str = "data/subscribers.csv",
    max_retries: int = MAX_RETRIES,
) -> dict:
    """Send one email to the practice server with retries and idempotency."""
    api_url, api_key = get_resend_config()

    # Guard 1: only send to localhost
    if not is_localhost(api_url):
        raise ValueError(f"Refusing to send: API URL must be localhost, got {api_url}")

    # Guard 2: only send to practice emails
    if not is_practice_email(to_email):
        raise ValueError(f"Refusing to send: recipient must be @example.com or @resend.dev, got {to_email}")

    # Read and check issue
    with open(issue_file, "r", encoding="utf-8") as f:
        issue_text = f.read()

    problems = check_issue_text(issue_text)
    if problems:
        raise ValueError(f"Issue failed checks: {problems}")

    issue = parse_issue(issue_text)

    # Get all subscribers to find the one matching to_email
    subscribers = get_all_subscribers(csv_path)
    subscriber = next((s for s in subscribers if s.email == to_email), None)
    if not subscriber:
        raise ValueError(f"Subscriber not found: {to_email}")

    # Render the email
    body = render_issue(issue, subscriber.first_name)

    # Generate idempotency key from email content
    idempotency_key = generate_idempotency_key(to_email, issue.subject, body)

    # Send to practice server with retries
    with httpx.Client() as client:
        for attempt in range(max_retries + 1):
            try:
                response = client.post(
                    f"{api_url}/emails",
                    json={
                        "from": "onboarding@resend.dev",
                        "to": to_email,
                        "subject": issue.subject,
                        "text": body,
                    },
                    headers={
                        "Authorization": f"Bearer {api_key}",
                        "Idempotency-Key": idempotency_key,
                    },
                )

                email_id = response.json().get("id", "")

                # Handle each status on purpose - never retry a 4xx (except 429)
                if response.status_code == 422:
                    return {
                        "status_code": response.status_code,
                        "id": response.json().get("id", ""),
                        "email_status": f"422: {response.json().get('message', '')}",
                        "server_message": response.json().get('message', '')
                    }
                elif response.status_code == 404:
                    return {
                        "status_code": response.status_code,
                        "id": response.json().get("id", ""),
                        "email_status": "404: ID unknown",
                        "server_message": "ID unknown"
                    }
                elif response.status_code == 401:
                    return {
                        "status_code": response.status_code,
                        "id": response.json().get("id", ""),
                        "email_status": "401: Auth failed"
                    }
                elif response.status_code == 429:
                    # Rate limited - retry with backoff
                    if attempt < max_retries:
                        delay = calculate_retry_delay(attempt)
                        print(f"  Retry {attempt + 1}/{max_retries} after {delay:.2f}s (429 rate limited)")
                        time.sleep(delay)
                        continue
                    return {
                        "status_code": 429,
                        "id": "",
                        "email_status": "429: Rate limited after retries"
                    }
                elif response.status_code >= 500:
                    # Server error - retry with backoff
                    if attempt < max_retries:
                        delay = calculate_retry_delay(attempt)
                        print(f"  Retry {attempt + 1}/{max_retries} after {delay:.2f}s (server error {response.status_code})")
                        time.sleep(delay)
                        continue
                    return {
                        "status_code": response.status_code,
                        "id": "",
                        "email_status": f"{response.status_code}: Server error after retries"
                    }
                elif response.status_code >= 400:
                    # Other 4xx errors - never retry
                    return {
                        "status_code": response.status_code,
                        "id": response.json().get("id", ""),
                        "email_status": f"{response.status_code}: {response.text[:100]}"
                    }

                # Success - get the email back
                get_response = client.get(f"{api_url}/emails/{email_id}", headers={"Authorization": f"Bearer {api_key}"})
                email_status = get_response.json().get("status", "unknown")

                return {
                    "status_code": response.status_code,
                    "id": email_id,
                    "email_status": email_status,
                }

            except httpx.ConnectError as e:
                if attempt < max_retries:
                    delay = calculate_retry_delay(attempt)
                    print(f"  Retry {attempt + 1}/{max_retries} after {delay:.2f}s (connection error)")
                    time.sleep(delay)
                    continue
                return {
                    "status_code": 0,
                    "id": "",
                    "email_status": "Connection error: practice server not running. Start with: npx emulate@0.12.3 start --service resend",
                }
            except httpx.TimeoutException as e:
                if attempt < max_retries:
                    delay = calculate_retry_delay(attempt)
                    print(f"  Retry {attempt + 1}/{max_retries} after {delay:.2f}s (timeout)")
                    time.sleep(delay)
                    continue
                return {
                    "status_code": 0,
                    "id": "",
                    "email_status": "Timeout: practice server did not respond in time",
                }
            except httpx.RequestError as e:
                if attempt < max_retries:
                    delay = calculate_retry_delay(attempt)
                    print(f"  Retry {attempt + 1}/{max_retries} after {delay:.2f}s (request error: {e})")
                    time.sleep(delay)
                    continue
                return {
                    "status_code": 0,
                    "id": "",
                    "email_status": f"Request error: {e}",
                }

        # Max retries exceeded
        return {
            "status_code": 0,
            "id": "",
            "email_status": f"Max retries ({max_retries}) exceeded",
        }


async def send_one_async(
    client: httpx.AsyncClient,
    api_url: str,
    api_key: str,
    to_email: str,
    subject: str,
    text: str,
    latency: float = 0.0,
    max_retries: int = MAX_RETRIES,
    idempotency_key: Optional[str] = None,
) -> dict:
    """Send one email asynchronously with retries and idempotency."""
    if latency > 0:
        await asyncio.sleep(latency)

    # Generate idempotency key if not provided
    if idempotency_key is None:
        content = f"{to_email}|{subject}|{text}"
        idempotency_key = hashlib.sha256(content.encode()).hexdigest()[:32]

    headers = {
        "Authorization": f"Bearer {api_key}",
        "Idempotency-Key": idempotency_key,
    }

    for attempt in range(max_retries + 1):
        try:
            response = await client.post(
                f"{api_url}/emails",
                json={
                    "from": "onboarding@resend.dev",
                    "to": to_email,
                    "subject": subject,
                    "text": text,
                },
                headers=headers,
            )

            email_id = response.json().get("id", "")

            # Handle each status on purpose - never retry a 4xx (except 429)
            if response.status_code == 422:
                return {
                    "status_code": response.status_code,
                    "id": response.json().get("id", ""),
                    "email_status": f"422: {response.json().get('message', '')}",
                    "to": to_email,
                }
            elif response.status_code == 404:
                return {
                    "status_code": response.status_code,
                    "id": response.json().get("id", ""),
                    "email_status": "404: ID unknown",
                    "to": to_email,
                }
            elif response.status_code == 401:
                return {
                    "status_code": response.status_code,
                    "id": response.json().get("id", ""),
                    "email_status": "401: Auth failed",
                    "to": to_email,
                }
            elif response.status_code == 429:
                # Rate limited - retry with backoff
                if attempt < max_retries:
                    delay = calculate_retry_delay(attempt)
                    print(f"  [Retry {attempt + 1}/{max_retries}] 429 rate limited, waiting {delay:.2f}s")
                    await asyncio.sleep(delay)
                    continue
                return {
                    "status_code": 429,
                    "id": "",
                    "email_status": "429: Rate limited after retries",
                    "to": to_email,
                }
            elif response.status_code >= 500:
                # Server error - retry with backoff
                if attempt < max_retries:
                    delay = calculate_retry_delay(attempt)
                    print(f"  [Retry {attempt + 1}/{max_retries}] Server error {response.status_code}, waiting {delay:.2f}s")
                    await asyncio.sleep(delay)
                    continue
                return {
                    "status_code": response.status_code,
                    "id": "",
                    "email_status": f"{response.status_code}: Server error after retries",
                    "to": to_email,
                }
            elif response.status_code >= 400:
                # Other 4xx errors - never retry
                return {
                    "status_code": response.status_code,
                    "id": response.json().get("id", ""),
                    "email_status": f"{response.status_code}: {response.text[:100]}",
                    "to": to_email,
                }

            # Success - get the email back
            get_response = await client.get(
                f"{api_url}/emails/{response.json().get('id', '')}",
                headers={"Authorization": f"Bearer {api_key}"}
            )
            email_status = get_response.json().get("status", "unknown")

            return {
                "status_code": response.status_code,
                "id": response.json().get("id", ""),
                "email_status": get_response.json().get("status", "unknown"),
                "to": to_email,
            }

        except httpx.ConnectError:
            if attempt < max_retries:
                delay = calculate_retry_delay(attempt)
                print(f"  [Retry {attempt + 1}/{max_retries}] Connection error, waiting {delay:.2f}s")
                await asyncio.sleep(delay)
                continue
            return {
                "status_code": 0,
                "id": "",
                "email_status": "Connection error: practice server not running. Start with: npx emulate@0.12.3 start --service resend",
            }
        except httpx.TimeoutException:
            if attempt < max_retries:
                delay = calculate_retry_delay(attempt)
                print(f"  [Retry {attempt + 1}/{max_retries}] Timeout, waiting {delay:.2f}s")
                await asyncio.sleep(delay)
                continue
            return {
                "status_code": 0,
                "id": "",
                "email_status": "Timeout: practice server did not respond in time",
            }
        except httpx.RequestError as e:
            if attempt < max_retries:
                delay = calculate_retry_delay(attempt)
                print(f"  [Retry {attempt + 1}/{max_retries}] Request error: {e}, waiting {delay:.2f}s")
                await asyncio.sleep(delay)
                continue
            return {
                "status_code": 0,
                "id": "",
                "email_status": f"Request error: {e}",
            }

    # Max retries exceeded
    return {
        "status_code": 0,
        "id": "",
        "email_status": f"Max retries ({max_retries}) exceeded",
    }


async def send_plan_async(
    plan: List[dict],
    api_url: str,
    api_key: str,
    at_once: int,
    latency: float,
    max_retries: int = MAX_RETRIES,
) -> List[dict]:
    """Send plan asynchronously with concurrency limit and retries."""
    semaphore = asyncio.Semaphore(at_once)

    async def send_with_semaphore(client: httpx.AsyncClient, entry: dict) -> dict:
        async with semaphore:
            # Generate idempotency key from email content
            content = f"{entry['to']}|{entry['subject']}|{entry['text']}"
            idempotency_key = hashlib.sha256(content.encode()).hexdigest()[:32]
            return await send_one_async(
                client,
                api_url,
                api_key,
                entry["to"],
                entry["subject"],
                entry["text"],
                latency,
                max_retries,
                idempotency_key,
            )

    async with httpx.AsyncClient() as client:
        tasks = [send_with_semaphore(client, entry) for entry in plan]
        results = await asyncio.gather(*tasks)

    # Preserve order by returning results in plan order
    return results


def report(sent_file: str, csv_path: str) -> None:
    """Print report of send results grouped by subscriber group."""
    import csv
    import json

    # Load sent results
    with open(sent_file, "r", encoding="utf-8") as f:
        sent = json.load(f)

    # Load subscribers to get group info
    subscribers = {}
    with open(csv_path, newline="", encoding="utf-8") as f:
        reader = csv.DictReader(f)
        for row in reader:
            subscribers[row["email"]] = row["group"]

    # Count by group
    group_counts = {}
    failures = 0
    total = len(sent)

    for entry in sent:
        email = entry.get("to", "")
        status = entry.get("email_status", "")
        group = subscribers.get(email, "unknown")

        if group not in group_counts:
            group_counts[group] = {"sent": 0, "failed": 0}

        group_counts[group]["sent"] += 1
        if "delivered" not in status.lower() and "created" not in status.lower():
            group_counts[group]["failed"] += 1
            failures += 1

    # Print report
    for group in sorted(group_counts.keys()):
        counts = group_counts[group]
        print(f"{group}: {counts['sent']} sent, {counts['failed']} failed")

    print(f"Total: {total} sent, {failures} failed")
    print(f"Failures: {failures}")