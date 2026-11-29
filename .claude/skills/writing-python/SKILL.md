---
name: writing-python
description: Writing or changing Python in scripts/ or tests/.
---

# Writing Python

- Every new function or behavior change in `scripts/` gets a new or updated test in `tests/`.
- Tests make no real network or API calls to Medium, Dev.to or anywhere else. Mock HTTP with `monkeypatch` or fakes so the suite is deterministic and offline.
- After any change touching `scripts/`, run `make test-scripts` before declaring the work complete.
