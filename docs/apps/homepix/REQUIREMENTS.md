# homepix: requirements

The contract for homepix on the new stack. Ported 2026-11-27 from the old repo's `REQUIREMENTS.md`
(homepix `133006e`, desktop 1.17.4), keeping what still holds for a server with a web UI. Every requirement
has a number; a requirement is done when a test shows it.

Removed in the port, because the tailnet replaces it: phone pairing over the home network. Requirements
decided but not yet written are listed at the end.

**Built so far** (phase 3): PIX-2.1 (timeline and scrubber), PIX-2.4 and PIX-7.1 (search by people, the taken
date and description, in one box; people are those the old homepix named; faces in new photos are found and recognized as them, PIX-7.3's start), PIX-2.3, 7.4 and 7.5 (the People pages: Who is this? with its follow-up, everyone named, a person's photos and faces, rename, merge, forget, all undoable), PIX-7.3 (faces in the viewer: a box on each face, a tap names or fixes it), PIX-2.8 (the viewer; a Live
Photo's motion still to come), PIX-2.9 (the info panel, with the people in the photo), PIX-G3 and PIX-4.6 (every change to files journaled, undoable,
recovered after a crash, to the system Trash, one at a time), PIX-4.4 (Delete in the computer's viewer, Undo
and Redo in the ☰ menu; on a phone, Share and Delete in a row of icons along the viewer's bottom; not yet for
several at once from the selection bar), PIX-4.1 in part (selecting in the timeline, search results and a person's
photos: Ctrl/⌘-click, Shift-click, a dragged box, a long press on a phone; the selection bar), and the parts of PIX-1.1 to 1.4,
PIX-3.3, PIX-G2, G4 and G5 that indexing a library needs; PIX-9 (import automations), and the phone's sending
on the computer's side (PIX-9.13), pairing (PIX-9.14), and the phone app on Android (PIX-10; the iPhone app is
written, to be built on the owner's Mac). Everything else here is still to build.

## Ground rules

- **PIX-G1 Private.** No photo or anything about one leaves the home machine, except to the owner's own
  devices over the tailnet. The only other internet access is the one-time model download (each file pinned
  by SHA-256), Tailscale itself, and the update check once updates are designed. ONNX Runtime's usage reports
  are off.
- **PIX-G2 Never changes files on its own.** Indexing, thumbnails and AI analysis only read. Renaming, moving,
  deleting and editing happen only when the owner starts them, after a preview. Exception: an import automation
  the owner set up and hasn't paused (section 9); every batch is journaled and undoable.
- **PIX-G3 A file is never lost.** Delete goes to the system Trash; moves never overwrite; every change is journaled,
  undoable, and recoverable after a crash.
- **PIX-G4 The index never drifts from the disk.** Every change made through the app updates the database in
  the same step. Outside changes are detected safely; an unplugged drive is never treated as deleted photos.
- **PIX-G5 Scale.** Fast at about 30,000 photos and 3,560 videos; designed for 250,000. Smooth grid scrolling
  in the browser, search under 200 ms on the server, bounded memory on both sides. The screen-by-screen
  budgets and the rules that meet them are in ADR 0008, measured on a synthetic 250,000-photo library.
- **PIX-G6 No hover tips.** Whatever the owner needs to know is visible text; an icon-only control keeps a tip
  only with the owner's approval.

## 1. Library and formats

- **PIX-1.1** Several library folders, including removable drives; a disconnected drive's photos stay
  browsable as offline.
- **PIX-1.2** Photos: JPEG, PNG, HEIC/HEIF, WebP, GIF, TIFF, BMP, DNG (via its embedded preview). Each shows in
  any supported browser: formats a browser can't show (HEIC, TIFF, DNG) are converted by the server.
- **PIX-1.3** Videos (MP4, MOV, M4V): in the timeline and folders with a thumbnail, played in the viewer
  (H.264 and HEVC, turned the way the phone held it; served in a form the browser can play), included in
  rename/organize and exact duplicates. No AI (no search, no faces).
- **PIX-1.4** Live Photos (HEIC + MOV) and sidecars (`.aae`, `.xmp`, `.json`) always kept together as one item.
- **PIX-1.5** A library folder carries what's known about its photos (faces and names, search, duplicate
  choices, folders left out) in `.homepix/`, kept up to date by itself; copied to another machine (any path),
  it's brought back in without indexing again. Photos are matched by content.

## 2. Browsing

- **PIX-2.1 Timeline** (main view): everything by date, grouped by month and year, with a scrubber.
- **PIX-2.2 Folders:** the library's real folder tree. Low priority (the owner, 2026-11-29: "just to see
  photos within a specific folder is not so important"). Folders matter as **settings**: which folders make up
  the library (PIX-1.1), which are left out of it (PIX-1.5), and which is an import automation's Comes from
  folder (PIX-9). Those choices come with the import automations; browsing by folder comes after.
- **PIX-2.3 People:** a page per person.
- **PIX-2.4 Search results.**
- **PIX-2.5** One Back control wherever there's somewhere to go back to: the viewer to the page it was opened
  from, someone's faces to their photos, their photos and Who is this? to People. The browser's own back does
  the same.
- **PIX-2.6** Face pictures are made while indexing (the photo is decoded then anyway), and after indexing for
  faces that have none yet ("Making face pictures: 120 of 4,000"), reading each photo once for all its faces;
  cut from the thumbnail when it's sharp enough, from the photo only when it isn't.
- **PIX-2.7** Face pictures load as they come: a page of faces never holds up going to another page.
- **PIX-2.8 Viewer:** full screen, zoom, previous/next. A video plays as soon as it's shown, with controls over
  its bottom that fade while it plays: play/pause, time, a bar to jump with, sound on/off (kept for the
  session). Click or Space/K/Enter plays or pauses, J and L jump 10 s, M mutes, double-click is full screen;
  it stops on leaving it. Its menu has **Share** first wherever the phone can share: the phone's own share
  menu with the photo or video (in the HomePix app, through the app; in a phone's browser, the Web Share API).
  It says "Getting the photo…" at once (the photo comes from the computer first). Settings → **Sharing from this
  phone**, kept on that phone: share photos as **Original quality** (the default) or **Smaller, quicker to send**
  (2,048 px JPEG, its date and place kept); videos are always sent as they are. The app's shared copy is deleted
  before the next Share and when the app starts.
- **PIX-2.9 Info panel:** date and where it came from, camera, size, dimensions, GPS, people, path. On the computer
  it stays open from photo to photo, also for one opened later from the library, until it's closed (remembered);
  while it's open, the day at the top of the viewer doesn't show, since the panel has the date. On a phone, a swipe
  down anywhere puts the info sheet away: on the photo, or on the sheet itself (unless it's scrolled down).

## 3. Organizing (real folders only; no virtual albums)

- **PIX-3.1** Keywords, written into the file.
- **PIX-3.2 Organizer:** rename to `YYYY_MM_DD_HH_MM_SS.ext` (then `_1`, `_2` for others in the same second) and
  sort into `<library>/<year>/`; no real date goes to `Unsorted/` with its own name. A year folder's own
  subfolders are kept (renamed in place); a Live Photo's clip and sidecars go with their photo. ☰ → **Organize
  library** organizes every library folder: a preview (how many renamed, moved to year folders, moved to
  Unsorted, and examples), then one change, undone from ☰. Organizing one folder: later (the owner chose the
  whole library, 2026-12-11).
- **PIX-3.3** Every date is the time on the clock where it was taken (local time). A video's clock and a Pixel's
  `PXL_` name are UTC and are turned into local time; a name and the file that say the same moment a time zone
  apart (a quarter hour to 14 hours, to the quarter hour) are one date, the file's; a name with only a day
  never beats a time on that day.

## 4. File operations

- **PIX-4.1 Selection:** a click opens a photo; Ctrl/⌘-click and Shift-click (a range, across months) select, as
  does dragging a box; on a phone a long press (a buzz), then taps add or remove. Once anything is selected a
  plain click adds or removes. The selection bar takes the top bar's place: ✕, "N selected", Share (where Share
  is; up to 100 at a time; the phone app from 0.5), Download (one as itself, several as one zip of the originals), Delete (one change; more than
  20 asks first), as icons beside the count. Escape, ✕, an action or leaving the page clears
  it. Still to come: Ctrl+A, the keyboard.
- **PIX-4.2** Right-click menu, a main menu, keyboard shortcuts.
- **PIX-4.3** Move into folders (and copy within the library); rename, single and batch.
- **PIX-4.4** Delete to the computer's system Trash (the Recycle Bin on Windows); undo and redo
  (Ctrl+Z / Ctrl+Shift+Z) for every operation. Delete on more than
  20 photos asks first.
- **PIX-4.5** Export: copy out, optionally resized or converted to JPEG: to a folder on the computer from
  `localhost`, or as a download on any other device.
- **PIX-4.6** One change to files at a time. One asked for while another runs starts by itself when that one
  ends (and says so), and isn't lost; an automatic import check that finds the library busy runs as soon as
  it's free. Stopping the server waits for the change under way.
- **PIX-4.7** Every file change is made by the server on its own computer, whichever device asked (ADR 0013);
  a phone gets the same previews and Undo.
- **PIX-4.8** Show in folder and open in another app (an external editor): done by the server on its computer,
  shown only on `localhost`.
- **PIX-4.9** Everyone who can reach the install shares one library; the journal records who made each change
  (their Tailscale identity, or the computer's owner on `localhost`), and the Undo history shows it (ADR 0015).

## 5. Metadata (written into the files)

- **PIX-5.1** View all metadata.
- **PIX-5.2** Edit date taken: one photo, a batch, and "shift by N hours".
- **PIX-5.3** Edit description, keywords, GPS.
- **PIX-5.4** Writing goes through ExifTool, keeps the file's modification time, journals old values for undo,
  and updates the fingerprint in the same step (so faces and names survive).
- **PIX-5.5** Faces and people stay in the app's database.
- **PIX-5.6** Naming even a group of a thousand faces takes a second or two (NumPy limited to 4 threads), and
  its follow-up waits until the naming is done.

## 6. Editing

- **PIX-6.1** Lossless **Rotate**: a quarter turn clockwise each time (four come back to the start; no flip, no
  turning the other way: the owner, 2026-12-11), written as the orientation tag only (a HEIC's rotation box).
  In the viewer's photo menu, the R key, and on a phone a button along the bottom; photos only. Undoable; its
  size, face boxes, thumbnails and previews turn with it. Only in the viewer, never on a selection (the owner,
  2026-12-11).
- **PIX-6.2** No in-app editing beyond rotate.

## 7. AI (photos only)

- **PIX-7.1** Search by description.
- **PIX-7.2 Declutter:** photos that may be junk (ads and flyers, screenshots, documents and receipts, memes,
  accidental shots), found with the search model from what every photo already has, listed by kind and selected
  as on Who is this? (shift-click ranges, a mouse drag's rectangle); selected ones are kept (not listed again) or go to the Trash like any delete, either with
  undo. Nothing goes by itself.
- **PIX-7.3 Faces:** boxes in the viewer; name, rename, merge, split, fix wrong matches; "Who is this?".
- **PIX-7.4** A group shows its sure faces first (at least 0.55 like the group's typical face, as recognizing
  asks), stepping through them from the most alike (1st, 4th, 7th…, then 2nd, 5th…) so the first rows show how
  the person varies without reaching the group's edge; then the unsure ones, most alike first. (The owner,
  2026-12-06: the old most-different-first order "messed up face selection since most of the top rows are not
  of the same person".) The follow-up ("Is this Ann?", once per name) shows up to 10 faces that
  might be them, then, in the same grid, the 5 faces just recognized as them that are least like them. All
  start unticked: Enter names the ticked ones and leaves the rest; "No pictures of Ann here" also marks the
  others as not her, unnaming those recognized as her.
- **PIX-7.5** Who is this? asks about the people in the most photos first. Background faces (smaller than a
  third of the biggest face in their photo, or under 80 px) are never asked about; they're only recognized,
  and one under 80 px only at a stricter bar (0.65 alike, 0.15 more than anyone else).

## 8. Duplicates

- **PIX-8.1** Exact duplicates (byte-identical), photos and videos.
- **PIX-8.2** Near duplicates (resized or recompressed): perceptual hash, cross-checked with search-model
  similarity; bursts never touched.
- **PIX-8.3** Keeper: the most pixels; then the original's format (a `.dng`, then HEIC, then JPEG); then the
  larger file; then one not yet in a year folder; then the shorter path. A tap keeps another copy instead
  (remembered).
- **PIX-8.4** Review screen: side-by-side groups; "Move all M extras to Trash…" sends every group's extras to
  the Trash in one go, after a preview, as one change one Undo takes back; or skip a group for later, or mark it
  "Not duplicates" (undoable); never automatic, and never a `Duplicates/` folder. A kept copy outside the year
  folders whose extra is tidy (2023/2023_10_12_03_28_39.jpg) takes its place, with its own extension, in the
  same change.
- **PIX-8.5** Before its extras go, the keeper takes what only they have: the date taken (when it has none, or
  a filler at 00:00:00 and an extra has a real time; then renamed if named by its date), the location, the
  description and their keywords; nothing else is replaced; shown in the preview and undone with the rest.

## 9. Import automations

Photos arrive in an automation's **Comes from** folder (from a phone or another app) and homepix brings them
into the library.

- **PIX-9.1** Import automations in Settings: new, edit, pause, remove; as many as wanted. "New import automation":
  numbered steps in plain words, with everything chosen already (the owner, 2026-12-03). "1. Name". "2. Which
  folder do new photos arrive in?" (Comes from): the photo-sync folders found on this computer (iCloud Photos,
  Dropbox Camera Uploads, OneDrive Camera Roll), the first chosen; none found, a new folder named after it
  (`~/HomePix imports/<name>`, made on saving). "3. Where should they go?" (Goes into): "Into a new folder:
  <library>/<name>" (chosen) or "Renamed by date, into year folders: <library>/<year>/…" (no folder to choose);
  the library is asked only when there's more than one. "Choose another folder…" in both steps. Then "Move
  photos instead of copying them" (off for a found sync folder, on otherwise) with its warning shown as one,
  and "Let me choose which photos to import each time"; "Start importing" or "Save changes".
- **PIX-9.2** Each automation: Name; **Rename and organize into year folders** (off by default; same rules as
  the organizer, into the Goes into folder's year folders; with Goes into the library folder itself, that's
  `<library>/<year>/`); **Comes from** (not a whole library folder,
  not containing one; no two automations on one folder; one inside the library is added to excluded folders
  after a confirmation, and its photos never count as already in the library or as duplicates); **Goes into**
  (any folder in the library; files keep their names); **Empty that folder after importing** (on
  by default); **Ask me before importing** (off by default); **Pause**.
- **PIX-9.3** Checked when the server starts; then the Comes from folders are listed every minute (no file
  read) and checked when something new has finished arriving, and fully every hour; a Check now button.
- **PIX-9.4** A file is only taken once it's been unchanged for 2 minutes (a future file time doesn't hold it
  back). Hidden files and sync apps' part-files (`*.part`, `*.partial`, `*.tmp`, `*.crdownload`, `~$*`) are
  ignored.
- **PIX-9.5** Already in the library (same content): not imported again. When emptying the folder, such a file
  goes to the Trash; otherwise it's left and remembered.
- **PIX-9.6** A file that comes back changed to the same place in Comes from is a new version of the photo it
  became only when it's the same picture (turned) or has the same date taken (edited); anything else at that
  place comes in as a new photo and nothing is replaced. A new version takes that photo's place, the old one
  goes to the Trash; who's in it is kept when only its orientation changed; undo puts the old version back.
- **PIX-9.7** Live Photo pairs and sidecars travel with their photo. Names never overwrite (`_1`, `_2`). Every
  batch is one journaled operation.
- **PIX-9.8** After an automatic batch, a status line ("Imported 37 photos from Dad's phone"); Undo names it.
- **PIX-9.9** An automation set to ask first shows the count of new files; Review shows them as thumbnails
  (untick to leave one for next time; a line under each says where it will go); Import or Cancel.
- **PIX-9.10** A missing or unplugged Comes from or Goes into folder: nothing happens, nothing is treated as
  deleted; Settings shows why it's waiting.
- **PIX-9.11** The automation screen warns that emptying the folder also deletes there when the app filling it
  copies deletions back (iCloud for Windows does).
- **PIX-9.12** Settings shows, per automation, when it last checked and last imported.
- **PIX-9.13** A paired phone has an automation of its own ("Photos sent from Meir's phone"; Goes into a new
  folder `<first library folder>/<phone name>`; always emptied). It asks which files are wanted (by SHA-256),
  then sends each over the tailnet, resuming a cut-off upload; a file is taken only once whole and checked.
  Only that phone (its tailnet login and device, with its token) can send, and only into its own folder
  (ADR 0021). Removing its automation unpairs it.
- **PIX-9.14 Pairing a phone** (ADR 0022): Use on your phone shows "1. Get the HomePix app" and "2. Scan this
  with the HomePix app", a QR holding the computer's tailnet address and a one-time code (good once, for 10
  minutes; a new one each time it's shown). The app, signed in to the same Tailscale, sends the code back and
  gets its token; the page then says "Paired with {name}. Its photos will arrive in your library." New import
  automation asks first "Where do new photos come from? A phone / A folder on this computer"; a phone goes to
  Use on your phone. Below the codes, "For use without the app" gives the app's tailnet
  address, for a browser on a device with Tailscale.

## 10. The phone app (ADR 0022)

- **PIX-10.1** One HomePix app for Android and iPhone, with Tailscale inside (no Tailscale app needed). Set up in
  three steps, nothing typed: "Sign in with Tailscale" (the account the computer uses), "Scan the code on your
  computer", "Send new photos to HomePix?". Then the app is the library.
- **PIX-10.2** The library in the app is the HomePix page itself, reached only through the app's own Tailscale
  (a private address on the phone that other apps can't use). The phone's Back goes back in the page; at the
  library it leaves the app (Android).
- **PIX-10.3** The viewer's Share opens the phone's own share menu with the original photo or video.
- **PIX-10.4** Sending: everything in the phone's camera folders (Android: DCIM, an SD card's under "SD <id>/";
  iPhone: the photo library, as `<year>/<name>`) is sent the first time, then each new photo soon after it's
  taken (Android) or when iOS allows and whenever the app is open (iPhone). What the library already has isn't
  sent; a file stopped halfway resumes; a file still being written or changed waits for the next run. Only on
  Wi-Fi (or another unmetered network) unless mobile data is turned on; never on low battery (Android).
- **PIX-10.5** The app only reads the phone's photos: nothing on the phone is changed or deleted. Delete in the
  app takes a photo out of the library only, and the phone's copy isn't sent again.
- **PIX-10.6** ☰ → Sending from this phone (in the app only): sending on or off, mobile data, what was sent last
  and any problem in words, Send now, Sign out of Tailscale.
- **PIX-10.7** iPhone photos kept only in iCloud are skipped, not downloaded; the app says how many.
- **PIX-10.8** The app reaches only the computer, over the tailnet: a code naming any other place is refused,
  and nothing it does goes past the tailnet.

## v2 and later (not designed now, not ruled out)

- v2: other RAW formats (CR2, NEF, ARW); burst grouping with best-shot suggestions.
- Later: automatic scene labels and filtering by them; text inside photos (OCR); offline place names from GPS.

## Not planned

Virtual albums and smart albums; per-person private libraries on one install (ADR 0015); map view; crop and image adjustments; drag-and-drop out of the app; video
search and video faces; star ratings; cloud sync; online sharing.

## Decided, not ported yet

- **Phones:** the old app's own viewer, on-phone search, library file and LAN pairing are dropped (ADR 0022);
  the phone app is section 10.
- **Installing, starting and updating** (old ground rule 6, the tray and "Keep running in the background"):
  back in scope since ADR 0010 (the apps are for anyone); the form is decided (ADR 0013: server plus tray, one
  download per system); the details are ported when phase 3 packages homepix. The old rules are the starting point: Linux (glibc 2.34 floor, .deb and AppImage), Windows 10 and 11,
  Apple-chip Macs on macOS 14+, one download per system, nothing else to install, updates checked against
  SHA-256.
