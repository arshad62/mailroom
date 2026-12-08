## What changed

Add check: preview must not repeat the subject line. Added validation in `check_preview()` to reject issues where preview equals subject. Added two tests: one for the failure case, one for the valid case.

## Why

Rule 2 in docs/email-rules.md says "An issue file must have exactly one main link". The preview should be a teaser, not a duplicate of the subject. This catches a common mistake where copy-paste duplicates the subject into preview.

## Evidence

<!-- Paste the real output of: -->
<!-- - pytest: `uv run pytest tests/` -->
<!-- - pyright: `uv run pyright` -->
<!-- - mailroom check: `uv run mailroom check issues/issue-01.md` -->

```
$ uv run pytest tests/
============================= test session starts =============================
platform win32 -- Python 3.12.10, pytest-9.2.0, pluggy-1.7.0
rootdir: D:\AI\FDE102\Mailroom\mailroom
configfile: pyproject.toml
plugins: anyio-4.16.0
collected 34 items

tests\test_subscribers.py ..................................             [100%]

============================= 34 passed in 7.29s ==============================

$ uv run pyright
0 errors, 0 warnings, 0 informations

$ uv run mailroom check issues/issue-01.md
OK
```

## Risk

Low. The check is a simple string comparison. The existing issue-01.md passes (preview differs from subject). The new test `test_check_preview_no_repeat_subject` verifies the check catches exact duplicates. The test `test_check_preview_not_repeat_subject_ok` ensures valid previews still pass. No existing functionality changed.