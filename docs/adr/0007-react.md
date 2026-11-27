# 0007. React with Vite for every app's web UI

- Status: accepted
- Date: 2026-11-27

## Context

ADR 0002 chose a web UI and left the framework open between SvelteKit (leaning, for its built-in springs and
transitions) and React with Vite. The tactile style depends most on press behaviour: a control that presses
in the same way for touch, mouse and keyboard, springs back when a finger slides off, and exposes rest, hover,
pressed, disabled and focus as states the design system can style. homeview's existing web UI is React 19.
The owner also wants React experience because more job applications ask for it, and values its maturity.

## Options

1. **SvelteKit.** Less code, built-in springs. Its server-side rendering is unused (FastAPI is the server), and
   its accessible component libraries (Bits UI, Melt UI) are younger.
2. **React with Vite.** The most mature ecosystem: React Aria Components for press, focus and keyboard
   behaviour with state attributes on every control; Motion for springs and gestures; TanStack Virtual for
   huge grids. Needs more care to stay fast (re-renders).

## Decision

Option 2: React and TypeScript, built with Vite into static files each app's server serves.

- **React Aria Components** for interactive behaviour (press, focus, keyboard, accessibility); the look is
  ours.
- **Motion** for springs and gestures, driven by the motion tokens.
- **TanStack Virtual** (or a hand-written windowing layer if it can't meet the budgets in ADR 0008) for the
  photo grids.
- Router, data fetching and state libraries are chosen in phase 1, against ADR 0008.

## Consequences

- Speed is designed in from the start (ADR 0008), not tuned later.
- homeview's React pieces (the stream player, sound meter, pan-and-tilt logic) can be ported; its look isn't.
