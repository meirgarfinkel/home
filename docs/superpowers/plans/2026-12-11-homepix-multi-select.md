# homepix: multi-select and the selection bar — Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: superpowers:executing-plans (native, the owner's standing choice).

**Goal:** select photos in the timeline grid (Ctrl/Shift-click, box drag, long press on a phone) and act on them
from a bar that takes the top bar's place.

**Architecture:** a selection context in the page (ids → the fingerprint each showed), filled by the grid with
`useSweep` (its box from the timeline's arithmetic layout); a `SelectionBar` that App shows while the selection
isn't empty; list endpoints on the server so each action is one change with one Undo; Share of several through
the browser's Web Share or the phone app's `shareMany` (app 0.5).

**Tech Stack:** FastAPI, zipfile; React, TanStack Virtual, `@home/design`; Go core (gomobile); Kotlin.

**Spec:** `docs/superpowers/specs/2026-12-11-homepix-multi-select-design.md`

## Global Constraints

- Choice A: a plain click opens the photo while nothing is selected; Ctrl/⌘-click, Shift-click, box drag select;
  once anything is selected a plain click toggles. Phone: long press 550 ms selects (with `buzz`), then taps toggle.
- Bar: `✕`, "N selected", Share (where `canShare()`), Rotate (exactly one selected, `canRotate`), Download, Delete
  (> 20 asks "Move N photos to the Trash?").
- Share at most 100 at a time ("Share up to 100 photos at a time"). Zip name `HomePix N photos.zip`, stored
  (no recompression), streamed.
- Each selected photo is sent with the fingerprint it showed; a mismatch is skipped.
- No hover tooltips; visible text. Generic names; synthetic images only.

## Review Focus

- Shift-click across months not loaded yet: those months are fetched, then the whole range is selected.
- A selected photo deleted elsewhere: it leaves the selection on the next refresh (the bar's count drops).
- A Live Photo in a delete: its clip goes too; Undo brings both.
- A plain click while nothing is selected still opens the viewer (no regression), and Ctrl-click never opens it.
- Escape with the viewer closed clears the selection; Escape in the viewer still closes the viewer only.

---

### Task 1: Server — delete and download for a list

**Files:** Create `apps/homepix/server/homepix_server/picked.py` (the `Picked` model moved from
`declutter/api.py`, which imports it); Create `apps/homepix/server/homepix_server/items_api.py`; Modify `app.py`
(register it); Test `apps/homepix/server/tests/test_items_api.py`.

**Interfaces:** `POST /api/items/delete` body `{ids, fingerprints}` → `{ok, done, unplugged}`, summary "Deleted
IMG_1.jpg" / "Deleted N photos", one change. `POST /api/items/download` body `{ids, fingerprints}` → one photo: the
file (`filename` its name); several: `application/zip` streamed, `HomePix N photos.zip`, members by file name
(a repeat name gets ` (2)`), ZIP_STORED.

- [ ] Tests: `test_delete_many_is_one_change_and_one_undo` (2 photos + a sidecar to the Trash; Undo restores all),
  `test_delete_skips_a_stale_fingerprint`, `test_download_one_is_the_file`, `test_download_many_is_a_zip`
  (names, bytes equal the originals, repeat name ` (2)`).
- [ ] FAIL → implement → PASS; ruff. Commit.

### Task 2: Page — the selection and its arithmetic

**Files:** Create `apps/homepix/web/src/timeline/selection.tsx`; Test `apps/homepix/web/test/selection.test.tsx`.

**Interfaces:**
- `type Picked = Map<number, string>` (id → fingerprint).
- `tilesInBox(rows: Row[], cols: number, tile: number, gap: number, items, box: Box): number[]` (ids of loaded
  tiles the box touches; x = col × (tile + gap)).
- `rangeOf(months: string[], items, from: number, to: number): {ids: number[]} | {missing: string[]}` (in timeline
  order, inclusive; months between without items → missing).
- `SelectionProvider`, `useSelection(): {picked, set(next: Picked), clear()}`.

- [ ] Tests: box over two rows across a month heading; a range within a month, across months, and with a month
  not loaded (→ missing).
- [ ] FAIL → implement → PASS. Commit.

### Task 3: Page — selecting in the grid

**Files:** Modify `timeline/Timeline.tsx` (Grid, RowView), `timeline/timeline.css`; Test
`apps/homepix/web/test/timeline-select.test.tsx`.

- Ctrl/⌘-click toggles (never opens); Shift-click selects the range from the last clicked (missing months: `want`
  them, apply when they arrive); a plain click opens while nothing is selected, toggles otherwise; mouse box drag
  through `useSweep(order, …, scroller, tilesIn)` (its tile attribute `data-tick-id` on tiles); touch: long press
  550 ms selects with `buzz()`, the tile's `contextmenu` prevented; after the selection empties, taps open again.
- Selected look: `.hp-tile.is-picked` (dimmed, tick in the corner, inset outline), `aria-pressed` on tiles while
  selecting.
- On a refresh, selected ids no longer in the loaded months whose lists came back are dropped.

- [ ] Tests: plain click opens; Ctrl-click selects and doesn't open; then a plain click toggles; Shift-click range;
  long press selects (fake timers); deselecting the last one makes clicks open again.
- [ ] FAIL → implement → PASS. Commit.

### Task 4: Page — the bar

**Files:** Create `apps/homepix/web/src/timeline/SelectionBar.tsx`; Modify `App.tsx` (provider; the bar in the top
bar's place; cleared on route change; Escape clears when no dialog or viewer), `api.ts` (`deleteItems`,
`downloadItems` via a form POST so the browser saves the file); Test `apps/homepix/web/test/selection-bar.test.tsx`.

- [ ] Tests: "3 selected" and ✕ clears; Rotate only with one (and `canRotate` from item info); Delete of 3 calls
  the endpoint and clears; Delete of 21 asks first; Share absent where `canShare()` is false; Share of 101 says the
  limit.
- [ ] FAIL → implement → PASS; typecheck. Commit.

### Task 5: Share several

**Files:** Modify `viewer/share.ts` (`shareMany(items)`; the bridge's `shareMany(idsJson, smaller)` when present);
`apps/homepix/phone/core/share.go` (`FetchMany(idsJSON string, smaller bool) (string, error)` → JSON
`[{path,type}]`, one share folder holding all); `apps/homepix/phone/android/.../Page.kt` (`shareMany`,
`ACTION_SEND_MULTIPLE`, "Getting N photos…"); version 0.5. Tests: `share.test.ts`, `share_test.go`.

- [ ] Tests: browser fetches each and shares the files together; the app gets `shareMany`; an older app → Share
  absent for several. Go: `TestFetchManyKeepsAllOfThem`.
- [ ] FAIL → implement → PASS; build core + debug app + release APK. Commit.

### Task 6: Browser check and docs

- e2e `apps/homepix/web/e2e/select-changes.spec.ts` (project after `organize-changes`): Ctrl-click two, the bar
  shows "2 selected", Delete, Undo; a phone long press shows the bar. Screenshots looked at.
- REQUIREMENTS PIX-4.1/4.2, TODO, SESSION-LOG, CLAUDE.md status.
- [ ] Full runs (pytest, ruff, vitest, tsc, biome, go test, e2e). Commit.
