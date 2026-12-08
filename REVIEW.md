# REVIEW.md

What a reviewer checks in Mailroom, taken from AGENTS.md, with the rules no test can catch first.

## Data Validation
- Data from outside goes through the model before any code uses it.
- The model checks the shape. Our own rules check the meaning.
- Joined date must be a real calendar date (not 30th of February).
- Group must be one of: tea-curious, gift-buyers, daily-drinkers.
- Consent must not be empty.
- Domain email: only @example.com and @resend.dev are accepted; real person emails are rejected even though they pass shape validation.

## Error Handling
- Report every problem with its row. No traceback for a user's mistake.
- When something breaks, show me the full error before changing anything.

## Data Validation
- The model checks the shape. Our own rules check the meaning.

## Error Reporting
- Report every problem with its row. No traceback for a user's mistake.

## JSON Handling
- JSON read from a file is outside data: it goes through a model too.

## Sending
- The key and the address come from the environment. Sending works only against localhost.
- Handle each status on purpose. Never retry a 4xx.
- 422 shows the server's message and is never retried.
- 404 says the id is unknown.
- No connection says the practice server is not running and how to start it.
- Never retry a 4xx.

## Git Workflow
- Every change goes on a branch and arrives as a pull request.
- A pull request shows its evidence.
- The checks must pass before a merge.
- Reviewers read REVIEW.md.
- Undo a bad merge with a revert pull request, then add the test that would have caught it.

## Reviewer's Evidence
- The model checks the shape. Our own rules check the meaning.
- Version comes from pyright: 0 errors, 0 warnings.
- Pyright clean: 0 errors, 0 warnings.
- All tests pass in pytest.
- Mailroom check prints problems with row and field.
- The reviewer reviews each PR against REVIEW.md rules.