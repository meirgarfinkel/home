# 0020. Claude Code setup: language servers, a few hooks, two skills, nothing else

- Status: accepted
- Date: 2026-12-02

## Context

The owner asked for a production-ready, token-efficient Claude Code setup and gathered four AI answers, which
disagreed. Checked against Anthropic's current docs (best practices, costs, memory, hooks, skills) and this
repo: the project already has its memory in `docs/` with a reading order, ADRs, a formatting pre-commit hook,
CI on every push, and the superpowers workflow (brainstorm, spec, plan, test-first execution) in use. The
repo is private on a free plan, so GitHub can't protect `main` or require checks before a merge.

## Decision

- **Code intelligence: the official language-server plugins** (`pyright-lsp`, `typescript-lsp`, `gopls-lsp`),
  enabled in `.claude/settings.json`. Claude jumps to definitions and references and sees type errors after
  each edit, instead of grep-then-read. The servers are installed per machine (`npm i -g pyright
  typescript-language-server typescript`, `go install golang.org/x/tools/gopls@latest`).
- **Hooks, only where a rule must hold every time:**
  - `SessionStart` puts the branch, git status and the SESSION-LOG's last entry into context (reading-order
    step 1 without reading the whole log).
  - `PreToolUse` on git/gh (`guard-git.sh`): no commit or push on main; `gh pr merge` only when
    `gh pr checks` is all green (stands in for branch protection); and before a merge, the status docs
    (CLAUDE.md, TODO, ROADMAP, SESSION-LOG, the spec's `Status:` line) are looked at: if the PR leaves one
    unchanged or one still says it's waiting, the merge is held once with the list, and goes ahead with
    `# docs-status: checked` once they've been looked at. A small fix needn't change them (the owner,
    2026-12-03: "require a check if it should change").
  - The owner's machine-wide rules (the private folder, the old repos, homeview's `.env`) are enforced by a
    user-level hook and deny rules in `~/.claude/`, so they also hold in sessions started outside this repo.
- **Two project skills:** `merge-approved` and `end-session`, the two procedures repeated every session.
- **Planning stays with superpowers**; specs and plans in `docs/superpowers/`.

Rejected:
- Serena, jCodeMunch, a code graph (Graphify, Neo4j): the language servers cover symbol navigation for these
  three languages; another index is more tool definitions and more to keep in sync, for a repo this size.
- GitHub Spec Kit, BMAD, OpenSpec: a second planning workflow next to superpowers.
- Formatting on every edit (PostToolUse): the pre-commit hook already formats, and rewriting a file under
  Claude makes it reread files.
- Tests in a Stop hook: pytest alone takes ~18 s and Playwright minutes, run at the end of every turn, even a
  question. Tests run when the work calls for them; CI runs all of them on every PR.
- Many custom subagents: the built-in Explore and superpowers' reviewers cover it.
- The security-guidance plugin: an Opus diff review at the end of every turn costs tokens each turn; run
  `/security-review` on a branch before its PR instead, when it touches the gatekeeper, file paths or the
  tailnet.
