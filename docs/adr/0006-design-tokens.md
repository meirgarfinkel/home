# 0006. Design tokens in one JSON source, motion included

- Status: accepted for one JSON source and motion as tokens; **proposed** for Style Dictionary as the tool
- Date: 2026-11-27 (agreed in an earlier session)

## Context

Three apps must look and move the same. homepix and homedocs keep their colours in Python dicts (`ui/theme.py`,
the "Paper" look); homeview keeps its own in CSS variables. Neither is the tactile direction.

## Decision

- One source file of tokens, in JSON, in `packages/design`.
- A generator (Style Dictionary is the candidate) turns it into CSS variables, and into whatever else needs
  them.
- Motion is specified as tokens too: press depth, durations, spring stiffness and damping.

## Consequences

- No colour, shadow or timing value is written by hand in an app's CSS; it comes from a token.
- The token list and the motion spec live in `docs/DESIGN-SYSTEM.md` and are kept in step with the JSON.
