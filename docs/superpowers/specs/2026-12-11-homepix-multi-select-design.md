# homepix: selecting photos in the library, and the bar for what's selected

Status: approved (the owner, 2026-12-11); merged (PR #38) after the owner's check. Rotate was left out of the
selection bar (the owner: only from the viewer), and its actions are icons in the top bar.

Requirements: PIX-4.1 (selection), PIX-4.2 (a bar of actions), PIX-4.4 (Delete asks first above 20).

## Why

The owner: "Now multiselect, and there has to be an action bar that pops up after an image from library is
selected." Today a tap or click on a tile opens the viewer and every action (Delete, Rotate, Share, Download) is
one photo at a time, from the viewer.

## Goals

**Selecting** (the owner chose "A": opening a photo stays one click)

- **Computer:** a click opens the photo, as now. **Ctrl-click** (⌘ on a Mac) selects a photo; **Shift-click**
  selects everything from the last one clicked to it; **dragging a box** over tiles selects them (the Declutter
  page's light blue box; starting on a selected tile unselects). Once anything is selected, a plain click adds or
  removes a photo instead of opening it.
- **Phone:** a **long press** selects a photo (with the phone's buzz); after that each tap adds or removes one. A
  drag still scrolls.
- A selected tile shows it: dimmed slightly, a tick in its corner, an inset outline (the design system's selected
  look, as on Declutter).
- The selection stays while scrolling, and goes when the bar's ✕ is pressed, Escape on the computer, an action
  finishes, or the page is left.

**The bar** (takes the top bar's place while anything is selected)

```
 ✕  12 selected                 Share   Rotate   Download   Delete
```

- **✕** clears the selection. **"12 selected"** in plain text.
- **Share:** where Share is (the HomePix app, a phone's browser): all the selected photos in one share menu, each
  at the size Settings → Sharing from this phone says. "Getting 12 photos…" shows at once.
- **Rotate:** only when exactly one photo is selected (the owner: "I don't think ppl want to rotate many photos at
  once"); a quarter turn clockwise, as in the viewer.
- **Download:** one photo as itself; several as one zip file (`HomePix 12 photos.zip`), originals.
- **Delete:** to the Trash as one change (a Live Photo's clip and sidecars too); more than 20 asks first ("Move 43
  photos to the Trash?"). Undo in ☰ brings them all back.
- Each action is one change with one Undo; what it couldn't do is said in plain words ("2 couldn't be deleted:
  their drive is unplugged").

## Non-goals

- Ctrl+A (select all) and moving the selection with the keyboard: later.
- Move into a folder, copy, rename, edit date: their own features, later; the bar gains them then.
- Rotating several at once (the owner).
- Selection in the viewer.

## Anti-goals

- A tap meant to open a photo selecting it instead, or the other way round, while nothing is selected.
- Photos deleted that weren't selected (an id that now means another photo, after a change elsewhere, is skipped:
  each selected photo is sent with the fingerprint it showed, as Declutter does).
- The grid getting slow: selecting a tile redraws that tile only.

## Approaches

1. **Reuse what's there** (chosen): the timeline gets Declutter's selection code (`useSweep`: Shift-click ranges,
   the box, from the timeline's own layout) changed for choice A; the server gets one endpoint per action that
   takes a list, so each is one change with one Undo.
2. Calling the one-photo endpoints once per photo: 40 Undo steps for one delete, each waiting its turn. Rejected.
3. A separate checkbox mode on every tile: a second way of selecting, unlike the app's other pages. Rejected.

## How

- **Page:** the selection is a set of item ids (with each one's fingerprint) held by the timeline view; the bar is
  a new component that App shows in the top bar's place while the set isn't empty. It lives in the timeline grid
  component, so a search's results and a person's photos (the same grid) get it too.
- **Server:** `POST /api/items/delete` and `POST /api/items/download` (a zip, streamed) take
  `{ids, fingerprints}`; Rotate keeps `POST /api/item/{id}/rotate`. Share of several: the browser fetches each
  (`/media/{id}/download`, with `?size=2048` when Smaller) and shares them as files together; the HomePix app gets
  `HomePixApp.shareMany(ids, smaller)` (an older app without it: Share isn't offered for several).
- **Phone app 0.5:** the core's `FetchMany(ids, smaller)` puts them in its share folder; Android's
  `ACTION_SEND_MULTIPLE`.

## Calls made for the builder (the owner can overrule)

- Shift-click across months not loaded yet loads them first, then selects the whole range.
- Download from a phone: the zip too (Share is the better way there, and is first in the bar).
- Selected photos that are videos: Share and Download send them as they are; Rotate is absent for a video.
- A selected photo that leaves the timeline (deleted elsewhere, moved out) leaves the selection.
- Share takes up to 100 photos at a time (past that, it says "Share up to 100 photos at a time"): every one is
  downloaded to the phone first. Download's zip has no limit; it's streamed and stored without recompressing.
- The box drag starts only on the tiles, never on the month headings' scrubber or the fast-scroll handle.
- The phone's long press is held 0.5 s (the Declutter page's 550 ms); the page's own long-press menu (save
  image) is kept from showing on tiles.
