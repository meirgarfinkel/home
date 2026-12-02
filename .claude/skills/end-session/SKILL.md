---
name: end-session
description: Close a work session in this repo - update docs/TODO.md and append a docs/SESSION-LOG.md entry so the next cold session knows the exact next step. Use before ending any session that changed anything, unasked, and before /clear when switching tasks.
---

# End the session

The docs are the project's memory; the next session starts cold and reads only the last log entry.

1. `docs/TODO.md`: tick or remove what got done, add what was found, so it says what is true now.
2. Append to `docs/SESSION-LOG.md` (only the last entry is read, so it must stand alone):

   ```markdown
   ## YYYY-MM-DD — <phase/slice: what this session was about>

   **Done**
   - <what changed, with branch / PR / plan paths; the owner's words in quotes when they decided something>
   - <anything found while testing, and its fix>

   **Next step**
   - <the one exact next action, and what it waits on (the owner's check, a PR, a decision)>
   ```

   Same day and same topic: add to that entry instead of a new one.
3. Other docs this session made untrue (ARCHITECTURE, REQUIREMENTS, the status line in CLAUDE.md): fix them now.
   A real decision gets an ADR (`docs/adr/NNNN-title.md`, next number).
4. Commit the docs with the work they describe, on the work's branch.
