#!/usr/bin/env bash
# PreToolUse guard (Bash) for this repo. Enforces three rules from CLAUDE.md mechanically; exit 2 blocks.
#   1. Work on branches, never on main: no commit while on main, no push to main.
#   2. Squash-merge only once every check passes: `gh pr merge` is blocked unless `gh pr checks` is all green.
#      GitHub can't enforce this here (branch protection needs Pro on a private repo), so this hook does.
#   3. Before a merge, the status docs are looked at (the owner, 2026-12-03: "require a check if it should change",
#      not a change): when the PR leaves any of them unchanged, or one still says it's waiting, the merge is held
#      once with the list; after looking, merge again with the comment `# docs-status: checked`.
set -uo pipefail
input=$(cat)
cmd=$(jq -r '.tool_input.command // empty' <<<"$input")
cwd=$(jq -r '.cwd // empty' <<<"$input")
[[ -z "$cmd" ]] && exit 0
[[ -n "$cwd" && -d "$cwd" ]] && cd "$cwd"

block() { echo "Blocked by .claude/hooks/guard-git.sh: $1" >&2; exit 2; }
seg='(^|[;&|(] *)'
# Regexes live in variables: bash can't parse ; & | inside a literal [[ =~ ]], and a syntax error exits 2 (= block).
re_commit="${seg}git[^;&|]*[[:space:]]commit([[:space:]]|$)"
re_push="${seg}git[^;&|]*[[:space:]]push([[:space:]]|$)"
re_push_main='push[^;&|]*[[:space:]:](main|HEAD:main|refs/heads/main)([[:space:]]|$)'
re_push_named='push[^;&|]*[[:space:]]origin[[:space:]]+[^-[:space:]]'
re_merge="${seg}gh[[:space:]]+pr[[:space:]]+merge([[:space:]]|$)"

if [[ "$cmd" =~ $re_commit ]]; then
  branch=$(git branch --show-current 2>/dev/null)
  [[ "$branch" == "main" ]] && block "never commit on main; create a branch first (git switch -c <name>)."
fi

if [[ "$cmd" =~ $re_push ]]; then
  [[ "$cmd" =~ $re_push_main ]] && block "never push to main; push the branch and open a PR."
  branch=$(git branch --show-current 2>/dev/null)
  if [[ "$branch" == "main" ]] && ! [[ "$cmd" =~ $re_push_named ]]; then
    block "on main: a bare push would push main. Switch to a branch."
  fi
fi

if [[ "$cmd" =~ $re_merge ]]; then
  pr=$(grep -oE 'gh[[:space:]]+pr[[:space:]]+merge[[:space:]]+[^-[:space:]][^[:space:]]*' <<<"$cmd" | awk '{print $4}')
  if ! [[ "$cmd" == *"# docs-status: checked"* ]]; then
    status_docs=(CLAUDE.md docs/TODO.md docs/ROADMAP.md docs/SESSION-LOG.md)
    changed=$(gh pr diff ${pr:+"$pr"} --name-only 2>/dev/null)
    untouched=""
    for f in "${status_docs[@]}"; do grep -qxF "$f" <<<"$changed" || untouched+="  - $f"$'\n'; done
    grep -q '^docs/superpowers/specs/' <<<"$changed" || untouched+="  - the spec this work built (its Status: line)"$'\n'
    waiting=$(grep -nE "waiting for the owner|Status: proposed" CLAUDE.md docs/ROADMAP.md docs/superpowers/specs/*.md 2>/dev/null)
    if [[ -n "$untouched" || -n "$waiting" ]]; then
      block "look at the status docs before merging. Unchanged in this PR:
${untouched:-  (none)
}Still saying it's waiting:
${waiting:-  (none)}
If this work changes what they say, update them on the branch and push. If not (a small fix), merge again with
the comment: gh pr merge ${pr} --squash --delete-branch  # docs-status: checked"
    fi
  fi
  out=$(gh pr checks ${pr:+"$pr"} 2>&1); rc=$?
  case $rc in
    0) exit 0 ;;
    8) block "checks are still pending; wait (gh pr checks ${pr} --watch) and merge only when all pass.
$out" ;;
    *) block "checks are failing or missing; never merge unless every check passes.
$out" ;;
  esac
fi
exit 0
