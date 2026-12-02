#!/usr/bin/env bash
# PreToolUse guard (Bash) for this repo. Enforces two hard rules from CLAUDE.md mechanically; exit 2 blocks.
#   1. Work on branches, never on main: no commit while on main, no push to main.
#   2. Squash-merge only once every check passes: `gh pr merge` is blocked unless `gh pr checks` is all green.
#      GitHub can't enforce this here (branch protection needs Pro on a private repo), so this hook does.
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
