# 0018. Code is formatted automatically: ruff, Biome and gofmt

- Status: accepted
- Date: 2026-11-28

## Context

The owner asked for an automatic linter and formatter. Python already used ruff, but only as a check in CI;
the TypeScript, CSS and JSON had no formatter; Go has gofmt.

## Decision

- **Python: ruff** (lint with fixes, and format), settings in the root `pyproject.toml`.
- **TypeScript, CSS, JSON: Biome** (`biome.json`), the same kind of tool as ruff: one fast program that lints
  and formats. Line width 120, double quotes, imports organised. Markdown is left alone (docs are written
  by hand). `noNonNullAssertion` is off: the TypeScript settings make indexed reads possibly undefined
  (`noUncheckedIndexedAccess`), and `!` is how the code says "this one exists".
- **Go: gofmt.**
- **Automatic:** a git pre-commit hook (`.githooks/pre-commit`, switched on by `pnpm install`) formats and
  fixes the files being committed and adds them back. `pnpm format` does the whole repo; `pnpm lint` checks
  it, and CI runs `pnpm lint` on every pull request and push to main (`format.yml`), so nothing unformatted is merged.

Rejected: Prettier plus ESLint (two tools, slower, more configuration) and the `pre-commit` framework (another
tool to install, where a short hook script does the job).

## Consequences

- A file that was only partly staged is added back whole by the hook.
- Editors can format on save with the same tools (the ruff and Biome extensions), but nothing depends on it.
