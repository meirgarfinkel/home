# TODO

Updated 2026-12-21.

## Now

- The setup (a fresh install's first screens, shared by HomePix, HomeDocs and HomeView): merged (PR #66), released
  (`homepix-0.4.0`, `homedocs-0.3.0`, `homeview-0.3.0`). A stand-in Pi for trying things:
  `~/.cache/homepix-dev/pi-vm/pi-vm.sh` (emulated ARM Debian 13; `reset` for a fresh one). Next: the friend's Pi
  gets 0.4.0 and its setup.
- HomePix on a computer with no screen and on Linux ARM (a friend's Raspberry Pi 4 over SSH; ADR 0040; the owner:
  "Build a", then "Publish with a release and update the readme with new setup for pi"): merged (PR #65), released
  `homepix-0.3.0` with `homepix_0.3.0_arm64.deb` and `HomePix-0.3.0-aarch64.AppImage`; the README's "HomePix on a
  Raspberry Pi" has the steps. No tray or browser without a display, Auto start as a systemd user service with
  linger, folders typed where no folder window shows ("Type the path"), a headless .deb's update shown as the
  command to type, the .deb depending on ExifTool. Next: the friend tries it (install, tunnel, typed folder, Auto
  start, the first index's time and memory). Known: a `$` in a service's command path isn't quoted the systemd
  way (`$$`); linger may be refused on some systems (then it starts at login).
- HomePlay on iPhone and Android from one code base (ADR 0039): merged (PR #54), released (`homeplay-android-0.4`,
  `homeplay-ios-0.1`; the owner: "Merge and publish"). The shared module (rules, YouTube Music through InnerTubeX,
  playlists, every screen), the paper in Compose Multiplatform, the iPhone app (`apps/homeplay/phone/ios`, built by
  `phone-ios-homeplay.yml`). With it: Liked songs (the heart beside the song), one search field (a link opens and plays
  unsaved), saving as an icon at the top, a radio from any song inside a radio, the keyboard no longer opening over
  the full player. Android 0.4 checked on the owner's phone ("Everything looks fantastic"). Next: the owner installs
  `HomePlay.ipa` with iloader (Import IPA, on homeserver, `~/Applications/iloader.AppImage`) and tries it on an iPhone.
  It played on the owner's iPhone, with each song shown twice its length; fixed on `homeplay-iphone-install` (the
  song's own length from YouTube Music), installed through SideStore (signed in after #1790's anisette settings).
  Songs once stopped ("YouTube isn't sending the songs"): the full player now says why; with 0.2 installed they play
  ("the music is playing great"); if it comes back, the "Why:" line names the cause. Released `homeplay-ios-0.2` and
  `homeplay-ios-0.3` (the next song right at a song's end, no second of silence; PR #57), added to the SideStore source (`apps/homeplay/phone/ios/sidestore-source.json`, read from main). SideStore signs
  in on the owner's iPhone with #1790's anisette settings; LocalDevVPN isn't in Israel's App Store, WireGuard with
  SideStore.conf and EMProxy on reaches the device. HomePix for iPhone has its own source too (`homepix-ios-0.3`: Share for a selection, PR #67; its
  version now set in `project.yml`; one script for both, `apps/phone-shell/sidestore_source.py`; PR #58). Next: the lock screen's controls and the screen off. The old Android
  app is in `~/dev/homeplay-old`. Known: InnerTubeX's range-chunked streams aren't handled (none seen yet); the iPhone
  app has no Updates page; with shuffle on, songs added to a radio may repeat heard songs (Android). Playing YouTube
  this way breaks YouTube's terms (the owner was told). Every song stopped (MalformedURLException) once YouTube gave a
  phone set to Hebrew a `sabr://` address; InnerTubeX allows SABR and HLS unless told not, so only plain audio is asked
  for now (PR #69, released `homeplay-android-0.6`). Next: release HomePlay 0.5 for iPhone (CI's .ipa, then its
  SideStore source). The shared module's own tests (`:shared:desktopTest`) aren't run by `./gradlew test` or CI, and
  need Java 21 (InnerTubeX is built for it), as does the live YouTube check (`-Plive`, which also calls Android's Log).
- Approved (2026-12-16), merged (PR #51):
  - The phone apps update themselves (ADR 0038). HomePlay has ☰ → Updates; in HomePix, HomeDocs and HomeView, the
    page's Settings shows Updates (the app's version, Check now and Update).
  - HomeDocs' and HomeView's bar titles are centred, as HomePix's are. HomePlay's page headings (a playlist, Music
    folders, Updates) are centred too.
  - The phone core follows a computer renamed on the tailnet. It keeps the computer's node and finds its new name
    when the page can't reach it. A pairing made before this finds the one online device named as the app. This is the
    owner's HomeView app after `homeview-1` was renamed `homeview`: "Webpage not available,
    ERR_HTTP_RESPONSE_CODE_FAILURE". When the computer doesn't answer, the page now says so in words and tries again.
    The phone already had `homeview` saved, so the rename wasn't that failure's cause; after the update over adb it
    shows the camera. Watch for it coming back.
  - A computer app run from source shows Updates: it runs from source, and Check now gives the newest release.
  - Released (2026-12-16, from 0b612ce): `homepix-android-0.6`, `homedocs-android-0.3`, `homeview-android-0.2`,
    `homeplay-android-0.2`. On the owner's phone: HomePix, HomeDocs and HomeView are debug builds, which a release
    can't install over. To get updates from the app, uninstall each once and install its release. The computer apps
    are tagged 0.2.1 (the centred bars, the phone apps' Updates section, Updates in a source copy). The README's
    computer buttons still point at 0.2.0.
- Released on 2026-12-16 from main (91482b1): `homepix-0.2.0`, `homedocs-0.2.0` and `homeview-0.2.0` (CI's
  downloads), and `homepix-android-0.5` and `homedocs-android-0.2`. HomePlay and HomeView's phone app had nothing
  new to release. The README's buttons point at these releases. Still to do: a real update from 0.1.0 to 0.2.0 on an
  installed copy, the first test of that path.
- The web page is anodized aluminium, with see-through, blurring bar, cards and menu: merged (PR #50). Possible
  later: the phone apps' native page (`Paper.kt`) still has the old paper colour, grain and fibre.
- HomePlay (ADR 0037): merged (PR #43, #45) and released (`homeplay-android-0.1`), checked by the owner on their phone.
  The test build on their phone is uninstalled before the release is installed, as it is signed with another key;
  playlist links are then pasted again. Possible later: the four Android apps' `app/build.gradle.kts` repeat the signing
  and Java settings, which one shared Gradle plugin could hold.
- HomeView (ADR 0035, 0036): merged (PR #40); the owner checked it on their Kasa camera in Firefox ("everything
  works": picture, sound, the joystick, the sound and Full buttons). Released: `homeview-android-0.1` and the
  `homeview-0.1.0` downloads. Next: the phone app over Tailscale on the owner's phone (a development build is
  installed). Unchecked: unplugging the camera, setting up a reset Kasa camera, the Windows and Mac downloads,
  ONVIF and RTSP cameras on real hardware, nmcli Wi-Fi switching. Firefox's own picture-in-picture window keeps
  its play/pause, speed and subtitles buttons (a page can't change it; the owner may want a HomeView
  picture-in-picture button for Chrome).
- The owner's list of 2026-12-11, in order: installers (PR #34, Mac #35), updates on the app's page (#36), the
  portable copy in each library folder (PIX-1.5, ADR 0033, #37): all merged. Rotate, Organize library, Share size and
  multi-select: merged (PR #38); phone app 0.5 installed on the owner's phone as a development build (the phone
  had 0.3's development build; a release build needs one uninstall and pairing again). Not released.
  HomeDocs: opening a quote's source and Ask as a send button merged (PR #39; HomeDocs app 0.2 installed on the
  owner's phone as a development build, not released); finding a document by name or contents held back (the
  owner: a Documents page later). Then slice 3. The
  portable copy is untested with a real second computer: copy a library folder to another one and add it there.
- One page layout for the three apps, and HomePix's address for another computer: merged (PR #46). The owner renamed
  `homeview-1` to `homeview` (2026-12-16).
- The three apps' pages: "For use without the app" on Use on your phone, the bar as wide as its card on every page,
  Settings on one card, Theme and Auto start in each app, HomeView's Full and joystick in their new corners: merged
  (PR #47). The owner's to do: turn Auto start off and on once in HomePix and HomeView (their old entries point at a
  Python that's gone).
- First computer releases: `homepix-0.1.0` and `homedocs-0.1.0` tagged (the owner, 2026-12-13); the README's
  download buttons point at them and at each phone release, by version: update its links with each release.
- HomeDocs, questions needing several documents (the owner, 2026-12-14): merged (PR #44, #48). The eval's 8 multi-doc
  questions (the Porters' camp forms and gym membership, sums across the policies); a question about several
  things reads the search's best 5 besides the quotes (tuning 143 right, 24 wrong; held back 57, 12; BAKEOFF
  "Across files"). Counting instructions to the chat model were tried and dropped (no gain on tuning, held back
  or a blind set; slower). A blind set of 12 held-back questions on new kinds of files (BAKEOFF "A blind set"):
  quotes only 1 right, with the search's best 5 right. Left, if taken up: the trigger's words miss "highest" and "higher
  or lower"; "medical visits" doesn't find the medical receipts; the 2B model counts parents as children and
  takes a six-month premium for a year's.
- homedocs, slice 3 (the written answer, several parts, tell me about, follow-ups): merged (PR #42; ADR 0034),
  checked on the owner's computer and phone ("Perfect"). The chat model: Qwen3.5 2B at 5 bits (the owner's pick,
  BAKEOFF.md). Left: a speed check on an otherwise idle computer (the settings and held-back runs wrote 6 to 7.6
  words a second with the computer in use, against the 10 target; the chosen run 11.7 when idle); held-back
  follow-ups 2 of 4 (one misread "Ann O positive, Sam A positive"); a new HomeDocs release (computer and phone)
  carrying it. The owner's running HomeDocs runs from source; its start-with-the-computer entry runs the main
  folder's code. Slice 2 is merged (PR #33; ADR 0028, 0029), checked on the owner's computer and Pixel. Left from it:
  ask() its own read connection (the background indexer shares one today); the HomeDocs iPhone app; the app's
  release APK (`homedocs-android-0.1`; the download QR points at the releases page); a start-menu entry comes
  with homedocs' installer (slice 4; a local one is in `~/.local/share/applications` for now). Slice 1 is
  merged (PR #30; ADR 0026, `docs/apps/homedocs/BAKEOFF.md`):
  held back 43 of 69 right; on 0.13's 57, 40 right and 9 wrong (0.13: 43, 12). Open options: gte-reranker
  (+6 FinanceBench answers in the top 5, ~3.3 s); 3.5 GB at 620,000 passages (over the ~3 GB aim); indexing at
  13-18 passages/s (arctic-embed-xs 8 times faster). Deferred minors: identical passages in two files show
  one; the dense index is rebuilt after every indexing run; quotes cut to 3 by passage order, not sureness;
  pages joined with a space after any lowercase ending. FinanceBench in `~/.cache/homedocs-dev/financebench`
  (never in the repo).
- homedocs' engine, after slice 2: answers needing two documents (each document the question names gets a
  passage among the 5 marked); look-alikes told apart (the thing the question names against the passage's file
  and headings: the washer's hoses for the dishwasher's); table rows kept whole with their column headings.
- The apps' downloads (AppImage, .deb, Windows installer; spec `docs/superpowers/specs/2026-12-09-homepix-installers-design.md`,
  ADR 0027, 0030) are built by `.github/workflows/release-linux.yml` and `release-windows.yml` on a tag
  `<app>-<version>`, from the shared `apps/packaging/`. The update check offers newer releases in the tray and
  in each app's Settings (ADR 0032; Check now, Update and restart). Not
  yet tried: a real update from one release to the next; the Windows installer on Windows 10 and 11 (install,
  tray, Auto start, the update from the tray and from the page). Mac downloads (ADR 0031, `release-mac.yml`, Apple-chip, signed ad
  hoc): built and started in CI only; to try on a Mac: allowing it once, the menu-bar icon, Add folder's window,
  Auto start, the Trash, Show in Finder, an update. Notarizing needs an Apple developer account.
  The three release workflows each make the release if it isn't there yet: two at once could both try.
- Release APK for homepix's phone app: the buzz (haptics) needs the VIBRATE permission in a signed release; the
  debug build on the owner's phone has it. Built with `apps/homepix/phone/android/release.sh` (needs the key).
- Declutter (PIX-7.2; spec `docs/superpowers/specs/2026-12-07-homepix-declutter-design.md`, plan
  `docs/superpowers/plans/2026-12-07-homepix-declutter.md`) is merged (PR #28) after the owner tried it
  ("perfect"); real index version 10. Open with the owner: the old app's 0.6 bar lists 15,961 of 60,724 photos
  (11,900 at 0.9, 7,100 at 0.99): keep it, or list only the surer ones. Deferred minors: Undo of a Keep doesn't
  un-keep a photo whose details were written after it (as apart); "Kept N" counts the ids sent; a failed Move to
  Trash says nothing on the page (as Duplicates).
- Duplicates (spec `docs/superpowers/specs/2026-12-07-homepix-duplicates-design.md`, plan
  `docs/superpowers/plans/2026-12-07-homepix-duplicates.md`, ADR 0025 ExifTool) is merged (PR #27) after the
  owner's check on the phone, with the ☰ menu's redesign the owner asked for (roomier, a line between sections,
  plainer words; no "files couldn't be read" line). Photos' own pixel sizes are kept since index version 9. The old app's perceptual hashes aren't brought
  in (measured up to 12 bits from the new ones): the reader hashes every photo again, which takes a while on the
  real library.
  Deferred from the final review: a date rename runs before its write (if ExifTool then fails, the new name
  without the date); the ExifTool-missing line's wording differs from the spec's; no timeout on a hung ExifTool
  (it would block every change); recovery without ExifTool marks a written step skipped; plugging or unplugging
  a drive doesn't refresh the groups; the first groups request hashes whole files while holding its lock;
  numeric-looking text (1.50) comes back from ExifTool as a number; Not duplicates on a vanished group answers
  ok; a preview's rename may pick another free name when it runs; the menu note keys lines by text; /duplicates
  shows the timeline until the timeline's data arrives; old thumbnails stay on disk after details are written.
- People (spec `docs/superpowers/specs/2026-12-04-homepix-people-design.md`, ADR 0024). Slice 1, faces in new
  photos (plan `docs/superpowers/plans/2026-12-04-homepix-people-1-faces.md`), is merged (PR #24) and ran on the
  real library (all new photos read; 1,103 more faces recognized). Slice 2, the People pages (plan
  `docs/superpowers/plans/2026-12-04-homepix-people-2-pages.md`), is merged (PR #25), restyled after the owner's
  first look on the iPhone (short design `docs/superpowers/specs/2026-12-06-homepix-people-pages-look-design.md`)
  and checked by the owner on the phone ("All good"). Slice 3, faces in the viewer (plan
  `docs/superpowers/plans/2026-12-06-homepix-people-3-viewer.md`; the owner: no note when a photo has no faces), is
  merged (PR #26) after the owner's check on the phone ("All good"). Its deferred minors: i and + − 0 1 still act
  behind a face's dialog; N on a video flips the remembered setting; the Faces control doesn't show on/off; boxes
  over a photo that failed to load; a failed face change says nothing. Open with the owner: the Faces button on
  photos without faces; Undo inside the viewer.
  Deferred from slice 1's final review: faces are decoded with `load_photo`'s 0.95 draft (slightly unlike the old
  app's decode); recognizing's one-person-per-photo check is read before its write; "Not them" marks are read
  without ORDER BY (needless retraining); an old database without `faces_done`/`px` is retried and warned about at
  every pass and its folder never read for faces; a corrupt model file raises `cv2.error`, not `ModelMissing`; no
  test upgrades a v6 index that already has faces.
- The page no longer zooms as a whole on a phone (the owner, on the iPhone); still to confirm on the iPhone.

- Search is merged (PR #23). Deferred from its final review: date phrasings not read ("dec 2025 to 2026", day
  ranges "may 4 to may 10 2026", "may-july 2026"; "kids may play" read as every May, "2001 space odyssey" as the
  year 2001); the search route reads items on the event loop (make it a plain `def`); a missing image model shows
  as "No photos of …" rather than its problem; results group by month, the spec says day; a reloaded viewer's
  photo may have moved group. "beach" gives 2,845 clear matches: the match bar may be too generous (watch the
  owner's searches). Description results have no scrubber (not in date order); a plain drag handle is an option.

- The owner: back up the release key (`~/.config/homepix/release.keystore` and `release.properties`): without it
  no later release can update the app on a phone. Installing the release over the debug app needs the debug app
  uninstalled first (different keys).
- The phone app is merged (PR #19). Checked by the owner on a Pixel 7: setup, the library, Share and Delete in
  the viewer's bottom row, the first sending run. Still to check: a new photo arriving within minutes, sending
  surviving airplane mode; on the iPhone, sending in the background.
- The phone app, deferred from the final review (2026-12-03): the pairing refusal tests don't check that no
  phone was made; a non-ASCII Bearer code answers 500 (not 403); a pairing that fails (no library folder yet)
  still uses up the code; every load of the pairing QR replaces the code, so two open tabs (or a cross-site
  image) make the shown one stale until it renews.
- The phone app, deferred from the second review (2026-12-03): both web views treat any 127.0.0.1 port as the
  page (compare the whole origin; check frames on iPhone); the iPhone copies each file to tmp twice a run (to
  fingerprint, then to send) and a killed app leaves its copies; the iPhone may skip a run on a cold start (the
  network monitor not yet updated); Android photos taken during a run wait for the next trigger; Android shows a
  bare "HomePix" when the page address fails, and the iPhone's scanner closes silently without the camera; CI
  installs gomobile@latest though go.mod pins x/mobile; the core accepts any 100.64/10 address, not only peers.
- The phone app, not done yet: the debug APK is ~75 MB (both CPU types; a release keeps arm64 only); Android 14's "Select
  photos" sends only those chosen (as the iPhone's limited access).
- Receiving from the phone, deferred from the final review (2026-12-03): removing a phone's import leaves whole
  files still waiting in its phone folder, where nothing shows them (and an upload under way can still land one
  just after); a failed pairing leaves its two empty folders; the free-space check isn't reserved across
  parallel uploads (a disk filling midway answers 500, the part is kept); each upload holds one of the 40 worker
  threads the other routes share for its whole length; a Content-Range end that doesn't match the body is
  accepted (the SHA-256 decides). For the owner: photos from the phone go straight into Goes into, not into the
  phone's own folders (DCIM/Camera…), as with every import; a phone path this computer can't make lands as
  `<sha256 start>.jpg`.
- Imports, deferred from the final review (2026-12-03): with ask-first and "Empty that folder" on, files already
  in the library go to the Trash only when a Review batch runs, and Review doesn't say so (nor that an update
  replaces a photo); the old app's rules and their done marker aren't one transaction; the old database's
  `file:` URI isn't escaped; settling trusts this computer's clock (a network share's may be slow); no test of a
  part-file renamed at the end with an old time; drive lookups aren't cached across a batch; Review's alt text
  splits paths on "/".
- Folder settings, deferred from the final review (2026-12-03): Leave out and Bring back rewrite every row of
  the library under the index lock, and each upsert applies left-out folders row by row even with none (slow on
  250,000 photos); Settings shows nothing when the folder list can't load; Leave out a folder… is offered for
  an unplugged folder; the Remove dialog's count leaves out the left-out photos it also forgets; a second Bring
  back (or one from another device first) shows an error though the folder is back; no route test that Remove
  and Bring back refuse a foreign Origin; no migration test from index versions 0 or 1 with rows. For the
  owner: the phone's Settings shows each folder's full path on the computer.
- Safe file changes, deferred from the final review (2026-11-29): undo marks the original "undone" in a separate
  transaction (a crash between offers Undo again, harmlessly); "drive unplugged" said when only the file is gone;
  a new `.Trash-<uid>` folder gets default permissions (not 0700); an orphan `.trashinfo` after a crash between
  reserving and recording; two quick Undos both labelled after the newest; `Changes._jobs` never pruned; the
  viewer's Delete ignores `done: false` and shows nothing on a network error; a restored Live Photo can point
  at the wrong movie if its name was taken meanwhile.
- Delete for many photos at once.

- The viewer's deferred minors (final review, 2026-11-29): a photo that can't be decoded answers 500; double-tap may toggle
  twice on phones (check on the device); a paused video's controls stay while the bar fades; a tap that
  brings back a video's controls also pauses it; Download waits for the item's info; the bar can fade with
  ☰ open; a direct link to an undated item does nothing; Windows "Show in folder" with spaces in the path;
  `useTouch` re-subscribes each render.
- Phase 3, after the viewer: folders, people (faces), a Live Photo's motion, the downloads for Linux and
  Windows.
- The owner's `vite build --watch` stalled on 2026-11-29 (rebuilt nothing after 01:37); restart it.
- Month headings say "photos" even when they include videos ("23 photos"); the owner may prefer another
  word.

Settled: Svelte or React → React with Vite ([ADR 0007](adr/0007-react.md)); speed designed in, photo grid
unstyled, speed judged by feel with the budgets as starting targets ([ADR 0008](adr/0008-speed-from-the-start.md)); portal or separate apps →
three fully separate apps ([ADR 0009](adr/0009-three-separate-apps.md)); who installs them → anyone, on
their own machines ([ADR 0010](adr/0010-for-anyone.md)); reaching an app → localhost on its computer, the
tailnet everywhere else, never Funnel ([ADR 0011](adr/0011-access-localhost-and-tailnet.md)); homepix on
phones → the browser shows the library, a small Android app only sends ([ADR 0012](adr/0012-homepix-phone.md)); desktop part → one program per
app, server plus tray, opened in the normal browser, file actions done by the server
([ADR 0013](adr/0013-server-with-tray.md)); homeview's old code → keep the camera work, drop Electron,
Funnel and the password; Python if clean ([ADR 0014](adr/0014-homeview-carry-over.md)); households → one install, one shared
library, Tailscale decides who gets in ([ADR 0015](adr/0015-one-shared-library-per-install.md)); licences → AGPL-3.0 for `apps/`, Apache-2.0
for `packages/` ([ADR 0016](adr/0016-licences.md)).

## From phase 3 (timeline) final review (minor, deferred)

- Motion pairing checks each short clip with its own query; fine for thousands of clips, slow for very many.
- A thumbnail that can't be written (data disk full) marks the photo unreadable; tell disk errors apart.
- Two quick Add folders could race (caught now, answered "already"); two folder windows can open at once.
- A library containing a mount point, plus a separate library on that mounted drive, indexes files twice.
- With two libraries the progress line restarts for each; add the totals up or name the library.
- The scrubber's year labels look up each month's place one by one (fine at 180 months).
- Thumbnails of removed photos are never cleaned up.
- The speed test's "fast scroll" mostly measures blanks just after the scroll stops; describe it so.
- `/api/libraries` (labels and counts) is open to tailnet visitors; decide if they should see it.
- The test runner (Node 24 + Playwright 1.65) crashes now and then on this machine; one retry is allowed.
  Possibly this machine's memory: on 2026-12-02 a Playwright file in the pnpm store had two flipped bits, and
  `pnpm store status` named a different damaged package on different runs. The kernel's start-up memory
  test then found bad RAM (2026-12-02): the old computer's board failed with more than two sticks, whichever
  sticks; moved to another OptiPlex 7060, whose test is clean. Rerun the flaky tests there.
- The speed fixture is kept in `~/.cache/homepix-dev` (~106 MB); delete it to free the space.

## From phase 2's final review (minor, deferred)

- Windows (for phase 3's Windows check): from source, autostart runs `python.exe` (a console window); the
  helper needs `CREATE_NO_WINDOW` so a built app shows no console.
- The helper says nothing on tailnets that need device approval (`NeedsMachineAuth`); the page keeps showing
  Sign in. Should say "approve homepix in the Tailscale admin console".
- After "keeps stopping" the only cure is quitting; add a slow retry or a Try again button.
- `Helper._watch` can start a helper just after `stop()` (race); take the lock around check-and-spawn.
- The second-start health probe honours `HTTP_PROXY`; use an opener without proxies.
- `.desktop` Exec quoting doesn't escape `%` or the second backslash layer.
- `pnpm dev` for homepix's page gets 403 (the Vite proxy needs `changeOrigin`).
- A blank page if `/api/me` fails; show a plain message.
- Unknown `/api/*` paths return the page instead of 404; no HEAD on the page route.
- Check the Tailscale sign-in link is `https:` before opening it.
- Before release: tsnet sends diagnostic logs to Tailscale by default, as the Tailscale app does; decide
  whether to turn that off.

## Next

- Pyright (basic) finds 63 type errors in the Python (20 argument types, 17 attribute access, 14 possibly-None
  access; a few per file, tests included). Some may be real bugs. Fix them, then add `pyright` to CI so the
  language server Claude Code uses stays quiet (ADR 0020).
- The owner's shell: mise only activates in interactive shells, so non-interactive ones (Claude Code's Bash
  tool) don't see node, go or npm. The owner's call: add `export PATH="$HOME/.local/share/mise/shims:$PATH"`
  to `~/.profile` and run `mise use -g node@24 go@1.27`.

- Port the rest of homepix's requirements, now decided but not written: the Android sender (after phase 2
  settles the transport) and installing, starting and updating (phase 3). Listed under "Decided, not ported
  yet" in `docs/apps/homepix/REQUIREMENTS.md`.
- Tune `spring.crisp` when the Motion library is first needed (phase 1 used CSS transitions only).
- Choose the router, data-fetching and state libraries against ADR 0008 (phase 3, with the first app).

## Later

- Add the AGPL-3.0 and Apache-2.0 licence files and SPDX headers when `apps/` and `packages/` are created
  (ADR 0016).

- Phase 2: measure the grid over the home network through the app's Tailscale helper and at `localhost`
  (ADR 0011, 0017).
- A generator for a synthetic 250,000-photo library and the performance tests (phase 2 or early phase 3,
  before homepix's screens; ADR 0008).
- homedocs: look at **Semantica** (the owner's note), an MIT-licensed Python framework for knowledge graphs
  and GraphRAG (vector search plus graph traversal); several GitHub repos carry the name, Hawksight-AI/semantica
  looks like the main one. Judge it against homedocs' rules (8 GB, CPU only, few dependencies) and its eval
  (phase 4).
- The Android sender (ADR 0012), after phase 2 settles the transport.

## Blocked

