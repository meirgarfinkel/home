---
name: merge-approved
description: Ship approved work in this repo - push the branch, open the PR, wait for every check, squash-merge. Use right after the owner approves a piece of work ("yes", "proceed", "it works" at a check) and a PR makes sense. Never before approval.
---

# Ship approved work

The owner's standing instruction (2026-11-28): approved work goes to a PR and is squash-merged once every check
passes, without asking again. `.claude/hooks/guard-git.sh` blocks `gh pr merge` unless `gh pr checks` is green.

1. `git status --short` is clean (the docs, TODO and SESSION-LOG updated in the same branch; see `end-session`).
   The branch is not `main`.
2. `git push -u origin HEAD`
3. If `gh pr view` finds no PR: `gh pr create --fill-first` with a title in the repo's style
   (`homepix: <what changed for the owner> (#N)` is added by GitHub) and a body of short bullets: what changed,
   what was checked, what the owner approved.
4. `gh pr checks --watch --fail-fast` (run it in the background if it will take minutes).
5. Failing check: read the log (`gh run view <id> --log-failed | tail -80`), fix on the branch, commit, push,
   back to step 4. Never merge around a failure, never skip a check.
6. All green: `gh pr merge --squash --delete-branch`.
7. `git switch main && git pull --ff-only`; note the PR number in the SESSION-LOG's next entry.
