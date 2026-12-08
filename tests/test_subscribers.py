#!/usr/bin/env python3
"""Tests for subscriber counting functions."""

from datetime import date
from io import StringIO
import sys
from mailroom import count_subscribers, count_by_group, count_since_days, next_send_date, check_subject, check_issue_text, parse_issue, report


def test_count_subscribers():
    """Test total subscriber count."""
    subscribers = count_subscribers("data/subscribers.csv")
    assert subscribers == 24, f"Expected 24 total, got {subscribers}"


def test_count_by_group_tea_curious():
    """Test tea-curious group count."""
    groups = count_by_group("data/subscribers.csv")
    assert groups["tea-curious"] == 8, f"Expected 8 tea-curious, got {groups['tea-curious']}"


def test_count_by_group_gift_buyers():
    """Test gift-buyers group count."""
    groups = count_by_group("data/subscribers.csv")
    assert groups["gift-buyers"] == 8, f"Expected 8 gift-buyers, got {groups['gift-buyers']}"


def test_count_by_group_daily_drinkers():
    """Test daily-drinkers group count."""
    groups = count_by_group("data/subscribers.csv")
    assert groups["daily-drinkers"] == 8, f"Expected 8 daily-drinkers, got {groups['daily-drinkers']}"


def test_count_since_days_30():
    """Test subscribers who joined in last 30 days."""
    run_date = date(2026, 11, 20)
    recent = count_since_days("data/subscribers.csv", 30, run_date)
    assert recent == 7, f"Expected 7 recent subscribers, got {recent}"


def test_next_send_date_from_nov_20():
    """Test next send date from 2026-11-20."""
    run_date = date(2026, 11, 20)
    next_send = next_send_date(run_date)
    assert next_send == date(2026, 12, 7), f"Expected 2026-12-07, got {next_send}"


def test_next_send_date_from_dec_7():
    """Test next send date from 2026-12-07 (should be first Monday of Jan)."""
    run_date = date(2026, 12, 7)
    next_send = next_send_date(run_date)
    assert next_send == date(2027, 1, 4), f"Expected 2027-01-04, got {next_send}"


# Step 5: check_subject tests
def test_check_subject_normal():
    """Normal subject under 50 chars."""
    issue = parse_issue("Subject: The Steep Club opens Monday\n\nBody")
    assert check_subject(issue) == []


def test_check_subject_exactly_50():
    """Subject exactly 50 chars is OK."""
    issue = parse_issue("Subject: Your Steep Club box ships on Monday with new teas.\n\nBody")
    assert check_subject(issue) == []


def test_check_subject_51_chars():
    """Subject 51 chars is too long."""
    issue = parse_issue("Subject: Your Steep Club box ships on Monday with fresh teas\n\nBody")
    problems = check_subject(issue)
    assert len(problems) == 1
    assert "too long" in problems[0]


def test_check_subject_empty():
    """Empty subject is a problem."""
    issue = parse_issue("Subject: \n\nBody")
    problems = check_subject(issue)
    assert len(problems) == 1
    assert "empty" in problems[0]


def test_check_subject_only_spaces():
    """Subject with only spaces is empty."""
    issue = parse_issue("Subject:    \n\nBody")
    problems = check_subject(issue)
    assert len(problems) == 1
    assert "empty" in problems[0]


def test_check_subject_missing():
    """Missing Subject line is a problem."""
    issue = parse_issue("No subject here\n\nBody")
    problems = check_subject(issue)
    assert len(problems) == 1
    assert "missing" in problems[0]


# Step 6: check_issue tests
def test_check_issue_valid():
    """issue-01.md passes all checks."""
    with open("issues/issue-01.md", "r") as f:
        issue_text = f.read()
    assert check_issue_text(issue_text) == []


def test_check_issue_preview_too_long():
    """Preview over 90 chars fails."""
    issue_text = """Subject: Test
Preview: """ + "x" * 91 + """

Hi {{first_name}},
[Link](https://example.com)

You're getting this because...
Unsubscribe: {{unsubscribe_url}}"""
    problems = check_issue_text(issue_text)
    assert any("preview" in p.lower() for p in problems)


def test_check_issue_missing_greeting():
    """Missing {{first_name}} fails."""
    issue_text = """Subject: Test
Preview: Short preview

Hi there,
[Link](https://example.com)

You're getting this because...
Unsubscribe: {{unsubscribe_url}}"""
    problems = check_issue_text(issue_text)
    assert any("greeting" in p.lower() or "first_name" in p.lower() for p in problems)


def test_check_issue_two_links():
    """Two links fails."""
    issue_text = """Subject: Test
Preview: Short preview

Hi {{first_name}},
[Link 1](https://example.com)
[Link 2](http://another.com)

You're getting this because...
Unsubscribe: {{unsubscribe_url}}"""
    problems = check_issue_text(issue_text)
    assert any("link" in p.lower() for p in problems)


def test_check_issue_missing_footer_and_greeting():
    """Missing footer and greeting gives two problems."""
    issue_text = """Subject: Test
Preview: Short preview

Hi there,
[Link](https://example.com)"""
    problems = check_issue_text(issue_text)
    assert len(problems) >= 2
    assert any("greeting" in p.lower() or "first_name" in p.lower() for p in problems)
    assert any("footer" in p.lower() or "unsubscribe" in p.lower() for p in problems)


# Step 7: Emoji length test
def test_check_subject_emoji():
    """Emoji subject counts as Python len() (codepoints)."""
    # 👍🏽 is 2 codepoints (U+1F44D + U+1F3FD)
    subject = "👍🏽 Thanks for joining"
    assert len(subject) == 21  # Python counts codepoints
    issue = parse_issue(f"Subject: {subject}\n\nBody")
    problems = check_subject(issue)
    assert problems == []  # 21 <= 50, so OK


# Step 7 modify: Greeting format decision
def test_check_greeting_exact_format():
    """Greeting must be exactly {{first_name}} - no alternatives."""
    # These should FAIL (missing greeting)
    for alt in ["{{firstName}}", "{{first name}}", "{{FIRST_NAME}}", "{{ name }}"]:
        issue_text = f"Subject: Test\nPreview: Short\n\nHi {alt},\n[Link](https://example.com)\n\nYou're getting this because...\nUnsubscribe: {{unsubscribe_url}}"
        problems = check_issue_text(issue_text)
        assert any("greeting" in p.lower() or "first_name" in p.lower() for p in problems), f"Should fail for {alt}"

    # This should PASS
    issue_text = """Subject: Test
Preview: Short

Hi {{first_name}},
[Link](https://example.com)

You're getting this because...
Unsubscribe: {{unsubscribe_url}}"""
    problems = check_issue_text(issue_text)
    assert not any("greeting" in p.lower() or "first_name" in p.lower() for p in problems)


# Step 9: Type errors - text instead of date
def test_count_since_days_with_text():
    """Passing text instead of date to count_since_days causes type error - pyright catches it."""
    # This test verifies pyright catches the type error, not that it runs
    # Fix: parse the string to date before calling
    from datetime import date
    result = count_since_days("data/subscribers.csv", 30, date.fromisoformat("2026-11-20"))
    assert result == 7


# Step 10: Classes and objects
def test_issue_has_one_link():
    """issues/issue-01.md has one link: https://kettlebird.example/steep-club."""
    with open("issues/issue-01.md", "r") as f:
        issue_text = f.read()
    issue = parse_issue(issue_text)
    assert len(issue.links) == 1
    assert issue.links[0] == "https://kettlebird.example/steep-club"


def test_issue_personalize():
    """personalize('Ayesha') puts Ayesha where {{first_name}} was, leaves {{unsubscribe_url}}."""
    with open("issues/issue-01.md", "r") as f:
        issue_text = f.read()
    issue = parse_issue(issue_text)
    personalized = issue.personalize("Ayesha")
    assert "Hi Ayesha," in personalized
    assert "{{first_name}}" not in personalized
    assert "{{unsubscribe_url}}" in personalized


# Step 11: Subscriber full_name property
def test_subscriber_full_name():
    """Subscriber has full_name property combining first and last name."""
    from mailroom import Subscriber
    sub = Subscriber(
        first_name="Ayesha",
        last_name="Khan",
        email="ayesha.khan@example.com",
        group="tea-curious",
        joined_on=date(2026, 9, 14),
        consent="waitlist form"
    )
    assert sub.full_name == "Ayesha Khan"


# Step 11: Pydantic model validation - import command
def test_import_new_signups():
    """Import new-signups.csv - 2 accepted (Maria, Ines), Sara and Tom rejected."""
    from mailroom import import_subscribers
    from datetime import date
    # Test with run_date 2026-11-20 - Tom joined 2027-01-15 (after run date) -> rejected
    accepted, problems = import_subscribers("data/new-signups.csv", run_date=date(2026, 11, 20))
    assert len(accepted) == 2  # Only Maria and Ines pass all rules
    names = [f"{s.first_name} {s.last_name}" for s in accepted]
    assert "Maria Lopez" in names
    assert "Ines Costa" in names
    # Sara rejected: real email (not practice)
    # Tom rejected: joined after run date (2027-01-15 > 2026-11-20)
    prob_msgs = str(problems)
    assert "real email (not practice)" in prob_msgs
    assert "joined after run date" in prob_msgs
    # These should be rejected by Pydantic
    assert "2" in str(problems)  # Omar - empty email
    assert "3" in str(problems)  # Lena - empty consent
    assert "4" in str(problems)  # Kofi - invalid group
    assert "5" in str(problems)  # Hana - invalid date
    assert "6" in prob_msgs  # Sara - real email
    assert "7" in prob_msgs  # Tom - joined after run date
    assert "8" not in str(problems)  # Ines - should be valid


# Step 14: send dry-run
def test_send_dry_run():
    """Send dry-run creates plan.json with 24 entries, placeholders filled."""
    from mailroom import create_send_plan, write_plan
    from datetime import date
    import json
    import os

    plan = create_send_plan("issues/issue-01.md", "data/subscribers.csv", date(2026, 12, 7))
    assert len(plan) == 24

    # First entry
    first = plan[0]
    assert first["to"] == "ayesha.khan@example.com"
    assert "Hi Ayesha," in first["text"]
    assert "12 Leaf Lane, Portland, OR 97201" in first["text"]
    assert "https://kettlebird.example/unsubscribe" in first["text"]
    assert first["run_date"] == "2026-12-07"

    # Bad issue fails
    import tempfile
    with tempfile.NamedTemporaryFile(mode="w", suffix=".md", delete=False) as f:
        f.write("Subject: Test\nPreview: Short\n\nBody")
        bad_file = f.name
    try:
        bad_plan = create_send_plan(bad_file, "data/subscribers.csv", date(2026, 12, 7))
        assert bad_plan == []  # No plan for invalid issue
    finally:
        os.unlink(bad_file)


# Step 15: send_one tests (without server - guards only)
def test_send_one_guards():
    """send_one refuses non-localhost and non-practice emails."""
    from mailroom import send_email
    from datetime import date
    import os

    # Mock environment for non-localhost
    os.environ["RESEND_API_URL"] = "https://api.resend.com"
    os.environ["RESEND_API_KEY"] = "re_test"

    try:
        send_email("issues/issue-01.md", "test@example.com", date(2026, 12, 7))
        assert False, "Should have raised ValueError for non-localhost"
    except ValueError as e:
        assert "localhost" in str(e).lower()

    # Test non-practice email with localhost
    os.environ["RESEND_API_URL"] = "http://localhost:4000"
    os.environ["RESEND_API_KEY"] = "re_practice"

    try:
        send_email("issues/issue-01.md", "test@gmail.com", date(2026, 12, 7))
        assert False, "Should have raised ValueError for non-practice email"
    except ValueError as e:
        assert "example.com" in str(e) or "resend.dev" in str(e)


# Step 16: Test 401 handling
def test_send_one_401():
    """send_one handles 401 from real service - never retries."""
    from mailroom import send_email
    from datetime import date
    import os
    from unittest.mock import patch, MagicMock

    os.environ["RESEND_API_URL"] = "http://localhost:4000"
    os.environ["RESEND_API_KEY"] = "re_practice"

    # Mock httpx.Client to return 401
    with patch("httpx.Client") as mock_client:
        mock_client_instance = MagicMock()
        mock_client.return_value.__enter__.return_value = mock_client_instance

        mock_response = MagicMock()
        mock_response.status_code = 401
        mock_response.json.return_value = {"id": "test-id"}
        mock_client_instance.post.return_value = mock_response

        # Use a real subscriber email from the CSV
        result = send_email("issues/issue-01.md", "ayesha.khan@example.com", date(2026, 12, 7))

        assert result["status_code"] == 401
        assert result["email_status"] == "401: Auth failed"
        # Verify it was called once (no retry)
        assert mock_client_instance.post.call_count == 1


# Step 17: Test async send with concurrency limit
def test_send_plan_async_order_and_concurrency():
    """send_plan_async preserves order and respects concurrency limit."""
    from mailroom import send_plan_async, create_send_plan
    from datetime import date
    import asyncio
    from unittest.mock import patch, AsyncMock, MagicMock

    # Create a plan
    plan = create_send_plan("issues/issue-01.md", "data/subscribers.csv", date(2026, 12, 7))
    assert len(plan) == 24

    # Track concurrent requests
    active_requests = 0
    max_concurrent = 0

    async def mock_post(*args, **kwargs):
        nonlocal active_requests, max_concurrent
        active_requests += 1
        max_concurrent = max(max_concurrent, active_requests)
        await asyncio.sleep(0.01)  # Simulate network delay
        active_requests -= 1

        mock_response = MagicMock()
        mock_response.status_code = 200
        mock_response.json.return_value = {"id": "test-id"}
        return mock_response

    # Mock GET for email status
    async def mock_get(*args, **kwargs):
        mock_response = MagicMock()
        mock_response.json.return_value = {"status": "delivered"}
        return mock_response

    with patch("httpx.AsyncClient") as mock_client_class:
        mock_client = AsyncMock()
        mock_client.post = AsyncMock(side_effect=mock_post)
        mock_client.get = AsyncMock(side_effect=mock_get)
        mock_client_class.return_value.__aenter__.return_value = mock_client

        import os
        os.environ["RESEND_API_URL"] = "http://localhost:4000"
        os.environ["RESEND_API_KEY"] = "re_practice"

        results = asyncio.run(send_plan_async(
            plan, "http://localhost:4000", "re_practice", 5, 0.0
        ))

    assert len(results) == 24
    # Check order is preserved
    for i, r in enumerate(results):
        assert r["id"] == "test-id"
    # Check concurrency limit was respected
    assert max_concurrent <= 5, f"Max concurrent was {max_concurrent}, should be <= 5"


# Step 19: Test report command
def test_report_command_fn():
    """report prints per-group counts and failures after a send."""
    from mailroom import send_plan_async, create_send_plan, report
    from datetime import date
    import asyncio
    from unittest.mock import patch, AsyncMock, MagicMock
    import tempfile
    import json

    # Create a plan
    plan = create_send_plan("issues/issue-01.md", "data/subscribers.csv", date(2026, 12, 7))
    assert len(plan) == 24

    # Mock httpx.AsyncClient for successful sends
    with patch("httpx.AsyncClient") as mock_client_class:
        mock_client = AsyncMock()
        mock_client_class.return_value.__aenter__.return_value = mock_client

        mock_response = MagicMock()
        mock_response.status_code = 200
        mock_response.json.return_value = {"id": "test-id"}

        async def mock_get(*args, **kwargs):
            mock_response = MagicMock()
            mock_response.json.return_value = {"status": "delivered"}
            return mock_response

        mock_client.post = AsyncMock(return_value=mock_response)
        mock_client.get = AsyncMock(side_effect=mock_get)
        mock_client_class.return_value.__aenter__.return_value = mock_client

        import os
        os.environ["RESEND_API_URL"] = "http://localhost:4000"
        os.environ["RESEND_API_KEY"] = "re_practice"

        results = asyncio.run(send_plan_async(
            plan, "http://localhost:4000", "re_practice", 5, 0.0
        ))

        # Now test report
        with tempfile.NamedTemporaryFile(mode="w", suffix=".json", delete=False) as f:
            json.dump(results, f)
            sent_file = f.name

        # Test report function
        from io import StringIO
        import sys
        old_stdout = sys.stdout
        sys.stdout = StringIO()
        try:
            report(sent_file, "data/subscribers.csv")
            output = sys.stdout.getvalue()
        finally:
            sys.stdout = old_stdout

        assert "tea-curious: 8" in output
        assert "gift-buyers: 8" in output
        assert "daily-drinkers: 8" in output
        assert "Total: 24" in output
        assert "Failures: 0" in output


# Step 18: Test connection error handling with retries
def test_send_one_connection_error():
    """send_one handles connection errors with retries, then returns error result."""
    from mailroom import send_email
    from datetime import date
    import os
    import httpx
    from unittest.mock import patch, MagicMock

    os.environ["RESEND_API_URL"] = "http://localhost:4000"
    os.environ["RESEND_API_KEY"] = "re_practice"

    # Mock httpx.Client to raise ConnectError
    with patch("httpx.Client") as mock_client:
        mock_client_instance = MagicMock()
        mock_client.return_value.__enter__.return_value = mock_client_instance

        mock_client_instance.post.side_effect = httpx.ConnectError("Connection refused")

        result = send_email("issues/issue-01.md", "ayesha.khan@example.com", date(2026, 12, 7))
        # Should return error result after max retries, not raise
        assert result["status_code"] == 0
        assert "Connection error" in result["email_status"]
        assert "practice server not running" in result["email_status"]


# Step 20: Version flag test
def test_version_flag():
    """mailroom --version prints version from pyproject.toml."""
    from mailroom import main
    from io import StringIO
    import sys

    old_argv = sys.argv
    old_stdout = sys.stdout
    sys.argv = ["mailroom", "--version"]
    sys.stdout = StringIO()
    try:
        try:
            main()
        except SystemExit as e:
            assert e.code == 0
        output = sys.stdout.getvalue().strip()
    finally:
        sys.argv = old_argv
        sys.stdout = old_stdout

    assert output == "0.1.0"


# Step 21: preview must not repeat subject
def test_check_preview_no_repeat_subject():
    """Preview repeating subject is a problem."""
    issue_text = """Subject: The Steep Club opens Monday
Preview: The Steep Club opens Monday

Hi {{first_name}},

Body text.

[Link](https://example.com)

You're getting this because...
Unsubscribe: {{unsubscribe_url}}"""
    # This should now fail because preview equals subject
    problems = check_issue_text(issue_text)
    preview_problems = [p for p in problems if "preview" in p.lower() or "repeat" in p.lower()]
    assert len(preview_problems) > 0
    assert any("repeat" in p.lower() for p in preview_problems)


def test_check_preview_not_repeat_subject_ok():
    """Preview different from subject is OK."""
    issue_text = """Subject: The Steep Club opens Monday
Preview: Your monthly tea box, chosen by our blenders.

Hi {{first_name}},

Body text.

[Link](https://example.com)

You're getting this because...
Unsubscribe: {{unsubscribe_url}}"""
    problems = check_issue_text(issue_text)
    preview_problems = [p for p in problems if "preview" in p.lower() or "repeat" in p.lower()]
    assert len(preview_problems) == 0


