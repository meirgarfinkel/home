# HomePlay: song search, song radio and saved Mixes. Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:executing-plans to implement this plan task-by-task
> (native execution, the owner's standing choice). Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Search YouTube Music for a song, play it, start its Mix as a radio from the full player, save that Mix (or
any pasted Mix link) as a playlist that never runs dry.

**Architecture:** YouTube's `WebSource` gains search, a song's radio link, and an endless reading (the songs after a
given song in a Mix). The playback service tops up an endless queue near its end; the open playlist reads more near
its end; the screens only call the source through `WebSources`. Nothing is kept between pages: more is always read
from the last song.

**Tech Stack:** Kotlin, Jetpack Compose, Media3, NewPipeExtractor v0.27.1, JUnit + Robolectric.

**Spec:** `docs/superpowers/specs/2026-12-16-homeplay-radio-design.md`

## Global Constraints

- All paths below are under `apps/homeplay/phone/android/app/src/` unless they start with `docs/`.
- Screens, the saved list and the player name no platform and no "Mix" (ADR 0037): only `YouTube.kt` knows YouTube.
- Network calls never on the main thread; they throw `IOException` when the platform can't be reached.
- Visible text, no tooltips; the suite's paper controls (`PaperButton`, `PaperField`, `Pebble`); generic names in tests.
- Search: songs only (`YoutubeSearchQueryHandlerFactory.MUSIC_SONGS`). Top-up threshold: 5 songs or fewer left.
- Version: `versionCode = 3`, `versionName = "0.3"`.
- Uncommitted until the owner approves (CLAUDE.md); "Commit" steps below are skipped, the work stays on
  `homeplay-radio`.

## Review Focus

- The screen off during a radio: the service, not the activity, must top up (Task 2 tests the rule; the owner checks
  on the phone with the screen off past the first ~25 songs).
- A reading that brings nothing new (a Mix that circles back): treated as the end, no endless re-reading
  (`newSongs` test in Task 1, the service's "ended" test in Task 2).
- A search with no results, or the network down during search, radio start or save: words, never a crash (Task 3/4
  screen tests).
- A found song's address is `music.youtube.com/watch?v=…`, a playlist song's `www.youtube.com/watch?v=…`: both give
  the same radio link (Task 1 test).
- Saving a radio already in Playlists: shows Saved, adds nothing twice (Task 4 test).

---

### Task 1: YouTube's search, radio link and endless reading

**Files:**
- Modify: `main/java/app/homeplay/WebSource.kt`, `main/java/app/homeplay/YouTube.kt`, `main/java/app/homeplay/Song.kt`
- Test: `test/java/app/homeplay/RulesTest.kt`, `test/java/app/homeplay/SongListTest.kt`,
  `test/java/app/homeplay/YouTubeLiveTest.kt`

**Interfaces:**
- Produces, in `WebSource` (defaults for other platforms):
  - `fun search(words: String): List<Song> = emptyList()` (network)
  - `fun radioLink(songUrl: String): String? = null` (no network; the standard playlist link of the song's Mix)
  - `fun endless(link: String): Boolean = false`
  - `fun more(link: String, after: Song): List<Song> = emptyList()` (network; may include songs already had)
  - `playlist(link)` of an endless link returns its first page only.
- Produces, in `WebSources`: `search(words): List<Song>` (the first source; YouTube), `radioLink(songUrl): String?`,
  `endless(link: String?): Boolean` (false for null, `PHONE` or an unknown link).
- Produces, in `Song.kt`: `fun newSongs(have: List<Song>, read: List<Song>): List<Song>`: those of `read` whose
  address is not in `have` nor earlier in `read`, in order.

- [ ] **Step 1: Write the failing tests** (`RulesTest`)
  - Rename `anything else is refused, endless mixes too` to `anything else is refused` and move the `RDAMVM` link out
    of the refused list.
  - `mixes are saved in the standard form`: `WebSources.playlistLink("https://music.youtube.com/watch?v=vmS8X64bkZM&list=RDAMVMvmS8X64bkZM")`
    == `"https://music.youtube.com/playlist?list=RDAMVMvmS8X64bkZM"`; the same for `https://www.youtube.com/watch?v=vmS8X64bkZM&list=RDvmS8X64bkZM`
    → `...playlist?list=RDvmS8X64bkZM`.
  - `a song's radio is its Mix`: `WebSources.radioLink("https://www.youtube.com/watch?v=vmS8X64bkZM")` and
    `WebSources.radioLink("https://music.youtube.com/watch?v=vmS8X64bkZM&si=x")` both ==
    `"https://music.youtube.com/playlist?list=RDAMVMvmS8X64bkZM"`; `WebSources.radioLink("content://media/1")` is null.
  - `only Mixes are endless`: `WebSources.endless` true for both Mix links above, false for
    `...playlist?list=PLabc_-123`, `...list=RDCLAK5uy_x`, `PHONE` and null.
- [ ] **Step 2: Write the failing test** (`SongListTest`) `more songs drop the ones already had`:
  have `[a, b]`, read `[b, c, c, d, a]` → `[c, d]`; read `[a]` → `[]`.
- [ ] **Step 3: Run** `./gradlew testDebugUnitTest --tests '*RulesTest' --tests '*SongListTest'` → FAIL (unresolved names).
- [ ] **Step 4: Implement** in `YouTube.kt`:
  - `playlistLink`: keep every `RD…` id except personal ones (`RDMM…`); the comment on endless Mixes goes.
  - `endless(link)`: the list id starts with `RD` and not `RDCLAK`.
  - `radioLink(songUrl)`: the `v=` id (`[A-Za-z0-9_-]{11}`) of a `youtube.com/watch` or `youtu.be/` address →
    `"https://music.youtube.com/playlist?list=RDAMVM$id"`.
  - `playlist(link)`: for an endless link, `PlaylistInfo.getInfo(...)`'s `relatedItems` only (no page loop).
  - `more(link, after)`: `PlaylistInfo.getInfo(ServiceList.YouTube, "https://www.youtube.com/watch?v=$videoId&list=$listId")`'s
    items, where `videoId` is `after`'s id: the Mix's window around that song.
  - `search(words)`: `SearchInfo.getInfo(ServiceList.YouTube, searchQHFactory.fromQuery(words, listOf(MUSIC_SONGS), ""))`
    → its `StreamInfoItem`s through `song(...)`. Wrap non-`IOException` failures in `IOException` as `audioLink` does,
    for search and `more`.
  - `newSongs` in `Song.kt`; the `WebSources` helpers.
- [ ] **Step 5: Run** the same tests → PASS.
- [ ] **Step 6: Live tests** (`YouTubeLiveTest`):
  - `a song search finds songs that play`: `YouTube.search("classical piano")` has > 3 songs; the first `downloads`.
  - `a song's radio reads a first page and goes on`: take the first search result; `YouTube.playlist(radioLink)` has
    ≥ 10 songs; `newSongs(first, YouTube.more(link, first.last()))` is not empty; `YouTube.playlistName(link)` is not
    blank.
  Run `./gradlew testDebugUnitTest -Plive --tests '*YouTubeLiveTest'` (network outside the sandbox) → PASS. If the
  `RDAMVM` form isn't read, switch `radioLink` to `RD$id` and update Step 1's expectation.

### Task 2: The service keeps an endless queue going

**Files:**
- Create: `main/java/app/homeplay/EndlessQueue.kt`
- Modify: `main/java/app/homeplay/PlaybackService.kt`
- Test: `test/java/app/homeplay/QueueTest.kt`

**Interfaces:**
- Consumes: `WebSources.endless`, `WebSource.more`, `newSongs`, `itemOf`, `playable`.
- Produces: `fun wantsMore(count: Int, index: Int): Boolean` (`count - 1 - index <= 5`), and
  `class EndlessQueue(player: Player, read: (link: String, after: Song) -> List<Song>, background: Executor, main: Executor) : Player.Listener`.

- [ ] **Step 1: Write the failing tests** (`QueueTest`, Robolectric with a real `ExoPlayer` or a `TestExoPlayerBuilder`
  as `ShuffleTest` does; executors that run at once):
  - `wants more with five songs or fewer left`: `wantsMore(30, 24)` true, `wantsMore(30, 23)` false, `wantsMore(1, 0)` true.
  - `an endless queue is topped up near its end`: 6 songs, the queue's description a Mix link, at index 1 → after the
    transition the player holds 6 + the new ones from `read`, none twice.
  - `a reading with nothing new ends it`: `read` returns songs already there → asked once, not again at the next song.
  - `an ordinary playlist is never topped up`: description a `PL…` link → `read` never called.
  - `a failed reading is tried again at the next song`: `read` throws `IOException` once, then gives songs.
- [ ] **Step 2: Run** `./gradlew testDebugUnitTest --tests '*QueueTest'` → FAIL.
- [ ] **Step 3: Implement** `EndlessQueue`: on `EVENT_MEDIA_ITEM_TRANSITION` or `EVENT_TIMELINE_CHANGED`, if
  `WebSources.endless(description)`, `wantsMore`, not reading, and the link isn't marked ended: read on `background`
  from the last item's song, then on `main` add `newSongs(...)` as `playable(itemOf(it))` (only if the queue's
  description is still that link); nothing new marks it ended; a new queue description clears the mark. In
  `PlaybackService.onCreate`, add it with `WebSource.more`, a single-thread executor and the main executor.
- [ ] **Step 4: Run** → PASS.

### Task 3: Search and endless playlists in the model and the Playlists pages

**Files:**
- Modify: `main/java/app/homeplay/PlaylistsModel.kt`, `main/java/app/homeplay/Screens.kt`
- Test: `test/java/app/homeplay/ScreensTest.kt`

**Interfaces:**
- Consumes: `WebSources.search`, `.playlistLink`, `.endless`, `WebSource.more`, `newSongs`.
- Produces:
  - `data class Found(val words: String, val songs: List<Song>? = null, val error: String? = null)`;
    `PlaylistsModel.found: Found?`, `fun submit(text: String, onAdded: () -> Unit)` (a link → `add`, else search),
    `fun clearSearch()`.
  - `OpenPlaylist` gains `val endless: Boolean = false`, `val readingMore: Boolean = false`, `val moreError: String? = null`;
    `PlaylistsModel.more()` reads `more(link, songs.last())` and appends `newSongs`; nothing new → `endless = false`.
    `PlaylistsModel.follow(songs: List<Song>)` replaces the open playlist's songs (when the player added some).
  - `PlaylistsScreen` takes `found: Found?`, `onSubmit` (replacing `onAdd`), `onClearSearch`, `onFound: (Song) -> Unit`.
  - `PlaylistScreen` takes `onMore: () -> Unit`.

- [ ] **Step 1: Write the failing tests** (`ScreensTest`):
  - Update `playlists can be added...`: the field is now "Paste a playlist link or search for a song"; typing
    `https://music.youtube.com/playlist?list=PLx` shows **Add**; `onSubmit` gets the text.
  - `words search for songs and a result plays`: typing `piano` shows **Search**; with
    `found = Found("piano", songs)` the results show instead of the playlists, under "Songs for “piano”"; tapping
    "Second" gives `found Second`; clearing the field gives `clear search`.
  - `a search says when nothing is found or YouTube can't be reached`: `Found("zzz", emptyList())` shows
    "No songs found for “zzz”"; `Found("x", error = "Can't reach YouTube...")` shows that error.
  - `an endless playlist reads more near its end`: `OpenPlaylist(quiet, 30 songs, endless = true)`, scrolled to
    the last → `more` once; `readingMore = true` shows "Reading more..."; `moreError` shows that error.
- [ ] **Step 2: Run** `./gradlew testDebugUnitTest --tests '*ScreensTest'` → FAIL.
- [ ] **Step 3: Implement** the model (search on `Dispatchers.IO`, errors through `explain`, a search error worded
  "Can't reach YouTube. Check the connection and try again." via the source's name) and the screens: the button's
  label from `WebSources.playlistLink(text) != null`; results in `SongRow`s; `Songs` calls `onMore` when the last
  visible item is within 5 of the end and `endless`.
- [ ] **Step 4: Run** → PASS.

### Task 4: Radio and Save in the full player

**Files:**
- Modify: `main/java/app/homeplay/PlayerScreens.kt`, `main/java/app/homeplay/PlaylistsModel.kt`
- Test: `test/java/app/homeplay/ScreensTest.kt`

**Interfaces:**
- Consumes: `WebSources.radioLink`, `.endless`, `WebSource.playlist`, `PlaylistsModel.add`.
- Produces:
  - `data class Radio(val link: String, val name: String, val songs: List<Song>)`; `PlaylistsModel.startingRadio: Boolean`,
    `radioMessage: String?`, `toRadio: Radio?` (waiting for the player), `fun radio(song: Song)` (name `"${song.title} radio"`).
  - `enum class RadioState { RADIO, STARTING, SAVE, SAVING, SAVED }` and `fun radioState(now: Now, saved: List<SavedPlaylist>, starting: Boolean, saving: Boolean): RadioState?`
    (null for a phone song).
  - `FullPlayer` takes `radio: RadioState?`, `radioMessage: String?`, `onRadio: () -> Unit`, `onSave: () -> Unit`.

- [ ] **Step 1: Write the failing tests**:
  - `radioState` (in `QueueTest`): web song in an ordinary playlist → RADIO (STARTING while starting); queue a Mix link
    → SAVE (SAVING while adding), SAVED when that link is in `saved`; a phone song → null.
  - `ScreensTest` `the full player starts a radio and saves it`: `RADIO` shows a **Radio** button → `radio`; `SAVE`
    → **Save** → `save`; `SAVED` shows "Saved" and does nothing; `null` shows neither; `radioMessage` shows its words.
  - Update `every control of the full player` for the new parameters.
- [ ] **Step 2: Run** `./gradlew testDebugUnitTest --tests '*ScreensTest' --tests '*QueueTest'` → FAIL.
- [ ] **Step 3: Implement**: the control as a `PaperButton` under the controls row, centred; `radio(song)` reads
  `playlist(radioLink)` on IO, errors into `radioMessage` through `explain`.
- [ ] **Step 4: Run** → PASS.

### Task 5: Wiring in the activity, docs, version

**Files:**
- Modify: `main/java/app/homeplay/MainActivity.kt`, `app/build.gradle.kts` (version),
  `docs/apps/homeplay/REQUIREMENTS.md`, `docs/adr/0037-*.md`, `docs/superpowers/specs/2026-12-14-homeplay-design.md`
  (non-goals), `docs/GLOSSARY.md` (Radio, Mix, if it lists HomePlay terms), `CLAUDE.md` status line.
- Test: the whole suite.

- [ ] **Step 1: Wire**:
  - A found song plays on its own: `play(song.address, song.title, listOf(song), 0)`.
  - `toRadio`: keep the current song playing: remove the items before and after it, add the Radio's songs
    (`newSongs(listOf(current), radio.songs)`) after it, set `playlistMetadata` to the radio's name and link.
  - `onSave`: `playlists.add(now.queue)` (its name comes from YouTube).
  - The open playlist that is playing follows the player's queue (`playlists.follow`) when the timeline grows; songs
    the page read beyond the player's are added to the player (`addMediaItems`) when it is the playing queue.
- [ ] **Step 2: Docs**: PLAY-12 (search songs), PLAY-13 (radio and Save), PLAY-14 (Mix links saved, read without end)
  as built; "searching YouTube" leaves the not-planned line; ADR 0037's Decision and Consequences say a source may
  search and have endless playlists; the old design's non-goal updated; version 0.3.
- [ ] **Step 3: Run** `(cd apps/homeplay/phone/android && ./gradlew test lintDebug assembleDebug)` → BUILD SUCCESSFUL;
  `./gradlew test -Pscreens` and look at the Playlists page (search results), the full player (Radio, Save, Saved),
  day and night.
- [ ] **Step 4: The owner's check**: install on the phone over adb (release-signed, so playlists stay); search a song,
  play it, Radio, let it pass ~25 songs with the screen off, Save, see it in Playlists, open it, scroll to read more.

### Task 6: Variety (after the owner's check)

**Files:** `main/java/app/homeplay/Song.kt`, `YouTube.kt`, `EndlessQueue.kt`, `PlaylistsModel.kt`, `MainActivity.kt`;
tests `SongListTest`, `EndlessQueueTest`, `YouTubeLiveTest`.

**Interfaces:** `fun spread(have: List<Song>, read: List<Song>, most: Int = 3, window: Int = 6): List<Song>`;
`fun nextSongs(have: List<Song>, read: List<Song>): List<Song>` (newSongs, then spread, keeping the first new song if
spread leaves none); `fun wanderFrom(queue: List<Song>): Song`. `YouTube.more(link, after)` reads `after`'s own Mix.
Every place that adds read songs uses `nextSongs`; every top-up reads after `wanderFrom(queue)`.

- [ ] Tests: `no artist more than three times in six songs`, `songs with no artist are never held back`, `a reading spread to nothing
  keeps its first new song`, `the radio wanders from the latest song by another artist`; EndlessQueueTest: the
  top-up asks after the wandered-from song, and what it adds is spread. Run → FAIL; implement; run → PASS; then
  `test lintDebug assembleDebug` and the live tests.
