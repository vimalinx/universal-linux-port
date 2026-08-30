# Contributing

Thank you for helping improve Universal Linux Port.

## Before opening a change

- Keep the established human GUI unchanged unless the change has explicit, scoped authorization.
- Keep Agent controls, review, approval, diagnostics, and logs out of the human GUI by default.
- Add or update tests for behavioral, contract, or tooling changes.
- Do not commit proprietary application material, credentials, personal data, or generated runtime state.

## Local verification

Use Python 3.11 or newer:

```bash
python -m pip install -r requirements-validation.txt
python scripts/run_closed_loop.py
```

The full check validates the Skill and HAI-App contract, exercises GUI-continuity guardrails, runs the reference application's tests, builds and installs its wheel, verifies CLI and MCP parity, and regenerates review artifacts.

## Pull requests

Keep each pull request focused. Explain the user-visible behavior, compatibility impact, validation performed, and any known limitation. By submitting a contribution, you agree that it is licensed under the repository's Apache-2.0 license.
