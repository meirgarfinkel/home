#!/usr/bin/env bash
# SessionStart (startup, clear, compact): puts the state a cold session needs into context, so Claude doesn't
# spend tokens reading the whole SESSION-LOG to find its last entry. Plain stdout becomes context.
set -uo pipefail
cd "${CLAUDE_PROJECT_DIR:-$(git rev-parse --show-toplevel 2>/dev/null || pwd)}" || exit 0

echo "## Repo state (from .claude/hooks/session-context.sh)"
echo "Branch: $(git branch --show-current 2>/dev/null)"
changes=$(git status --short 2>/dev/null | head -20)
echo "Uncommitted: ${changes:-none}"
echo "Ahead of origin/main: $(git log --oneline origin/main..HEAD 2>/dev/null | wc -l) commit(s)"
wt=$(git worktree list 2>/dev/null | wc -l)
((wt > 1)) && echo "Worktrees: $wt (git worktree list)"
echo
echo "## Last entry of docs/SESSION-LOG.md (reading-order step 1 is done; don't reread the file)"
awk '/^## /{buf=""} {buf=buf $0 "\n"} END{printf "%s", buf}' docs/SESSION-LOG.md 2>/dev/null | head -c 8000
