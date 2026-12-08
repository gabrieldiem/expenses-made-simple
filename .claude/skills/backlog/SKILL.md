---
name: backlog
description: Add, pick up, triage or close expense-simple backlog items in BACKLOG.md (EXS-N). Use when you notice a bug, debt or idea outside the current task, when the user says "add to backlog", "later", "tech debt", or "pick something from the backlog / work on the backlog".
---

# Backlog

The backlog is `BACKLOG.md` at the repo root. Items have ids `EXS-N`, numbered in order of creation (take the highest id in the file plus one). Whether to mirror it to Plane, like gymbros does, is open (`EXS-1`).

## How items are written

```markdown
- [ ] `EXS-N` **Short title** (area, size S/M/L): why it matters / what done looks like. _Added YYYY-MM-DD_
```

- Section: **Decide** (an open product or technical decision), **Later** (features and improvements), **Tech debt**.
- Area: `api`, `web`, `product`, `infra`, `i18n`, `docs`, `design` (`api+web` means both).
- Size: S ≤ 1 hour, M ≤ 1 day, L > 1 day.
- Point to the file or line when it helps.

## Adding an item (while working on something else)

1. Don't fix it now unless it blocks the current task.
2. Add the line under the right section with the next id.
3. Commit it with the current work, or alone as `chore(backlog): add <title>`.
4. Mention the new item (with its id) in your end-of-step summary.

## Picking up work ("work on the backlog")

1. Skip `Decide` items unless the user has answered them.
2. Pick in this order: the item the user named → anything blocking a current feature → tech debt sized S → the oldest Later item.
3. Say which item you're taking and why, in one line. Branch (`fix/…`, `chore/…`, `feat/…`) and work normally. Mention `EXS-N` in the commit body.
4. When it's done, move the line to **Done** with `- [x]` and the commit or PR.
