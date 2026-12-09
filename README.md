# Mailroom

A Python command-line tool for managing a newsletter mailroom. It processes issue files, validates them against business rules, and sends emails to a practice mail server.

## Project Overview

Mailroom is a Python command-line tool for managing a newsletter mailroom. It processes issue files, validates them against business rules, and sends emails to a practice mail server.

### Project Structure

```
mailroom/
├── .github/                # GitHub Actions and PR templates
├── .github/workflows/     # CI/CD workflows
├── .github/CODEOWNERS    # Code ownership rules
├── .gitignore
-README.md
├── .gitignore
├── pyproject.toml
- src/
- .github/
- tests/
- notes/
├── src/
│   └── mailroom/
│   ├── __init__.py
│   ├── checks.py
│   ├── commands.py
│   ├── send.py
│   ├── issue.py
│   ├── contact.py
│   └── subscribers.py
├── tests/
│   └── test_subscribers.py
- .gitignore
- pyproject.toml
- README.md
```

## Features

### Available Commands

- `mailroom subscribers` - Count subscribers and groups
- `mailroom next-send --run-date YYYY-MM-DD` - Calculate next send date
- `mailroom check <issue file>` - Validate an issue file
- `mailroom send <issue file> --dry-run` - Check an issue without sending
- `mailroom send <issue file> --dry-run --from-plan` - Re-validate through model
- `mailroom send-one <issue file> --to <email>` - Send one email
- `mailroom import <file>` - Import and validate CSV data

### Key Features

- **Subscriber management**: Count and categorize subscribers by group
- **Date handling**: Calculate send dates based on run dates
- **Issue checking**: Validate issue files against business rules
- **Send emails**: Send emails to practice email addresses
- **Report generation**: Generate reports of send results
- **Code owner reviews**: Require code owner approval for high-risk changes

## Quick Start

```bash
# Install dependencies
uv sync

# Run tests
uv run pytest

# Run the CLI
uv run mailroom --version
uv run mailroom subscribers
uv run mailroom next-send --run-date 2026-12-07
uv room check issues/issue-01.md
```

### Available Commands

- `mailroom subscribers` - Count subscribers and groups
- `mailroom next-send --run-date YYYY-MM-DD` - Calculate next send date
- `mailroom check <issue file>` - Validate an issue file
- `mailroom send <issue file> --dry-run` - Check an issue without sending
- `mailroom send <issue file> --dry-run --from-plan` - Re-validate through model
- `mailroom send-one <issue file> --to <email>` - Send one email
- `mailroom import <file>` - Import and validate CSV data

### Testing

Run all tests:

```bash
uv run pytest
```

### Pyright Type Checking

```bash
uv run pyright
```

### Release History

- **v1.0**: Initial release with basic functionality
- **v1.0.1**: Fixed bad merge with revert, added test that would have caught it
- **v1.1**: Added import command with validation rules

## Steps Completed

- Steps 0-21: Full project setup through The AI Agent Factory
- 34 pytest tests passing
- Pyright: 0 errors, 0 warnings
- All CLI commands verified
- GitHub repository: https://github.com/arshad62/mailroom
- All steps documented in AGENTS.md and REVIEW.md