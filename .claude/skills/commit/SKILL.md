---
name: commit
description: Committing staged changes. Use only when the user asked for a commit this turn.
---

# Commit

Commit only when the user asked for a commit this turn. Earlier approval does not carry over.

## Sequence

Run immediately before the commit.

1. `git status --short`
2. `git diff`
3. Read every modified file from disk, not from memory of the edit.
4. Confirm only intended changes remain: nothing accidental, incomplete or unrelated.
5. Run a plain `git commit`. It signs automatically.

- Commit everything staged as one commit. Never ask about splitting it.
- A failing hook: report its output and stop.
- Do not push.

## Message

```text
type: imperative subject under 50 chars

- Describe the functional change.
- Add another bullet when needed.
```

- Types: `feat`, `fix`, `docs`, `style`, `refactor`, `perf`, `test`, `chore`, `ci`, `build`. Pick the one matching the primary change.
- Lowercase after the colon, imperative mood, no trailing period.
- The body is always present and describes the functional change, not which files changed. "Add password validation" is right, "Update user controller" is wrong.
