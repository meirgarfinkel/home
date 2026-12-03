---
name: merge-approved
description: Ship approved work in this repo - push the branch, open the PR, wait for every check, squash-merge. Use right after the owner approves a piece of work ("yes", "proceed", "it works" at a check) and a PR makes sense. Never before approval.
---

# Ship approved work

The owner's standing instruction (2026-11-28): approved work goes to a PR and is squash-merged once every check
passes, without asking again. `.claude/hooks/guard-git.sh` blocks `gh pr merge` unless `gh pr checks` is green.

1. Status docs: for each, decide whether this work changes what it says, and if so write the state *after* the
   merge (the PR number once step 3 gives it): the status line in `CLAUDE.md`, `docs/TODO.md`,
   `docs/ROADMAP.md`, `docs/SESSION-LOG.md`'s last entry and its next step, and the `Status:` line of the spec
   in `docs/superpowers/specs/` this work built. A small fix may change none of them (the owner, 2026-12-03:
   "require a check if it should change", not a change).
2. `git status --short` is clean; the branch is not `main`.
3. `git push -u origin HEAD`
4. If `gh pr view` finds no PR: `gh pr create --fill-first` with a title in the repo's style
   (`homepix: <what changed for the owner> (#N)` is added by GitHub) and a body of short bullets: what changed,
   what was checked, what the owner approved.
5. `gh pr checks --watch --fail-fast` (run it in the background if it will take minutes).
6. Failing check: read the log (`gh run view <id> --log-failed | tail -80`), fix on the branch, commit, push,
   back to step 5. Never merge around a failure, never skip a check.
7. All green: `gh pr merge <N> --squash --delete-branch`. The hook holds the merge once if a status doc is
   unchanged or still says it's waiting, and lists them: update what step 1 missed (commit, push, back to
   step 5), or, if none of it should change, merge with `# docs-status: checked` at the end of the command.
8. `git switch main && git pull --ff-only`.
