# 0001. One fresh monorepo, code copied in from the old repos

- Status: accepted
- Date: 2026-11-27

## Context

The three apps live in separate repos, each with its own history: homepix (169 commits), homedocs (31) and
homeview (90, itself a pnpm monorepo). The rewrite moves every file to a new place, replaces every UI and
drops the packaging, installers and update code. The old repos must not be deleted or rewritten.

## Options

1. **Fresh repo, copy code in.** Clean history from day one. Old history stays readable in the old repos.
2. **`git subtree add` each repo.** Keeps history, but imports about 290 commits of Qt, Electron, packaging
   and Android work under paths that won't exist, so `git log` gets noisier and `blame` gains little after a
   rewrite.

## Decision

Option 1. The repo is `~/dev/home`. When code is copied in, the commit message (and the ADR or doc for that
part, where it matters) names the source repo and commit. The old repos stay untouched, at these commits when
this was decided:

| Repo | Commit |
|---|---|
| homepix | `133006e` (desktop 1.17.4, phone 0.9) |
| homedocs | `1e1c1e2` (0.13.0) |
| homeview | `7601e4f` (0.1.2) |

## Consequences

- Why a line of ported code is the way it is means looking in the old repo's history.
- The old repos are reference material only; nothing is fixed there.
