# homedocs, slice 2: the app's pages, as homepix (design)

Status: approved (2026-12-10) and built: merged with the HomeDocs phone app (PR #33) (ADR 0028, 0029).

## Intent

Ask a question about your own documents from this computer or your phone, get the documents' own words back
fast, and add or remove documents from the phone when you need to. The app should feel like homepix: open it,
it's there, nothing to configure after the first run.

## Goals

- One app, like homepix: a tray icon, a start with this computer (optional), a browser page at `localhost`, and
  the same page on your phone at the tailnet address (ADR 0011). The phone's page is opened from a QR code on
  the computer's start page, as homepix does.
- Ask on any device; the three answer levels (the answer, "this may answer it", "your documents don't say" with the
  5 closest) and each quote with its sentences either side.
- Phone: search, and add documents by picking them from the phone's files (browser upload). Added documents are
  indexed on the computer and become searchable at once.
- First run: pick folders, download the models with progress (resumable, sha256-checked), indexing starts.
- Library: the folders, what's indexed, what couldn't be read and why, and an offline mark for a drive that
  isn't connected.
- Settings: folders (add, remove), leave out a subfolder or file, and take it back in; start with this computer.
- Recent questions, one tap to ask again.
- Easy: few screens, one main action per screen, big touch targets on the phone, plain words, no hover tooltips
  (CLAUDE.md), the shared design system's look (`packages/design`).

## Non-goals (slice 2)

- A phone app and background sending (approach B, later).
- The written answer and follow-up questions (slice 3).
- The update check and the downloads (slice 4).
- Multi-user accounts. Everyone who can reach homedocs can ask about every file in its folders (ADR 0015).
- Changing or deleting the owner's documents. Read-only (requirements, ground rule 1).

## Anti-goals (failures even if they work)

- The phone needs a setup step or an account to use the search.
- A screen with more than one main action, or a page that needs scrolling to find the search box.
- A question or a document leaving the computer (ground rule 2).
- The start page's QR code or tailnet address being hard to find on a small screen.

## Constraints

- Same structure as homepix: `packages/core` for start-up, the tray, the Tailscale helper (`run_app`), the
  gatekeeper (owner or tailnet visitor), and the instance claim. No copy of that code in `apps/`.
- Licences: `apps/homedocs` AGPL-3.0; nothing app-specific goes into `packages/`.
- 8 GB, CPU only; the engine's memory and speed are slice 1's proof and are not reopened here.
- Never copy homeview's `.env`; never touch `~/dev/homedocs`.
- No hover tooltips. Information is visible text.

## Approaches considered

1. **Browser-only, as homepix's Settings and Library** (chosen, see Decisions): one web app, responsive, used on the
   computer and the phone. Smallest surface, no second codebase, works on any phone with a browser.
2. A phone app that pairs with the computer (homepix's model): background sending and folder watching, but a
   second app to build and release on Android and iPhone. Later.
3. A separate phone web app on its own address: duplicates the pages, and nothing gained over the responsive
   page on the tailnet address.

Chosen: 1. The owner picked the browser route ("start with a", 2026-12-10).

## The design

### Start-up and access

- `apps/homedocs/server/homedocs_server/__main__.py`, started with `run_app("homedocs", PORT, make_server,
  icon, display_name="HomeDocs")` from `home_core.launch`. The same claim, helper, gatekeeper, tray and
  autostart as homepix. The tray menu: Open HomeDocs, Quit.
- Port: a fixed port chosen when the app is built (to be set with homepix's ports in mind, see Left to the builder).
- Start page (`/`): the tailnet address and a QR code (for the phone), as homepix's Phone page. Phone pages
  need no login: the tailnet visitor is the gatekeeper's check.

### Pages (web UI, `apps/homedocs/web/`, the shared design system)

- **Ask** (the home page). One large search box with "Ask about your documents" above it; the answer below it
  at three levels: the answer (highlighted quote, its source file and page), "this may answer it", or "your
  documents don't say" with the 5 closest passages. Each quote shows the sentences either side. A "Recent
  questions" list under the box; a tap asks again.
- **Add** (phone-first, reachable from Ask as one button, "Add documents"): a large file picker; the upload
  sends the files to the computer's folder that holds new documents (the "Added" folder, created at first run
  and listed in Settings). Each file shows a progress bar and "Ready to search" when indexed. Files that
  can't be read are listed with the reason.
- **Library**: the folders with their file counts and status (indexing, ready, offline, unreadable files with
  the reason in plain words). One button: "Add a folder" on the computer; "Add documents" on the phone.
- **Settings**: folders (add, remove), a list of left-out subfolders and files (take back in), "Start with this
  computer" (on/off), and the model download status.
- **First run**: three steps on one screen-by-screen flow: 1) "Which folders hold your documents?" (pick, or
  "Skip, I'll add later"); 2) "Getting the models" with progress and a resume after a dropped connection;
  3) "Reading your documents" with a count, then the Ask page opens (searchable as soon as the first file is in).

### Upload (phone)

- Browser upload of files to `POST /api/documents`, in chunks, with the same checks the indexer already applies
  (type, size limit, hidden files). Each file lands in the Added folder, then goes through the indexer. A file
  already in the index (same content hash) is skipped and reported as "Already here".
- The Added folder is inside homedocs' data folder, so the read-only rule holds: homedocs writes only there.

### Access rules

- The gatekeeper's owner and tailnet rules apply to every page and route. No new login. Upload routes are
  accepted from the owner and the tailnet, nothing else.

### Look

- The shared design system (`packages/design`, tokens and components): one main button per screen, large
  touch targets (at least 44 px), the same tactile style as homepix. Phone and computer use the same layout,
  stacked on narrow screens.

## Decided in the conversation

- Phone access by browser over Tailscale, with the same tailnet address and QR code as homepix (2026-12-10).
- Search and add documents from the phone (2026-12-10).
- Approach A (browser-only) for slice 2; the phone app is a later approach (2026-12-10).
- Same structure, design language and ease of use as homepix (2026-12-10).

## Left to the builder (Claude's calls, to be checked)

- Homedocs' port: a value not used by homepix (47250) or other apps on the owner's list; check `docs/` ports
  table before choosing.
- The Added folder's name ("Added documents"), created at first run.
- The file size limit for upload (chunks of 4 MB; a per-file cap of 500 MB; over that, the file is listed as
  too large).
- How the QR code is shown (the same component as homepix's Phone page).
- Test plan: unit tests for the upload and the access rules; Playwright tests for First run, Ask and Add on a
  narrow viewport, against the synthetic test documents only.
