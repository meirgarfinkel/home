# HomePix Receiving from the Phone (slice 4) Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** A paired phone can ask which of its photos are new and send them over the tailnet into its own
import's folder, resuming a cut-off upload; slice 3's importer then brings them into the library.

**Architecture:** A phone is a row in the index (version 5) tied to an import of its own whose Comes from is a
folder HomePix keeps (`<data dir>/phones/<phone id>/`). Two routes (`have`, `file`) accept only a tailnet
visitor carrying the phone's token, from the device it was paired from; they write only inside that folder, as
a hidden part-file renamed (never over anything) once whole and its SHA-256 checks out. The gatekeeper lets
token-carrying routes skip the page-Origin check (a native app has no page). Pairing itself is part 2's: here a
Python function and a test client.

**Tech Stack:** Python 3.13, FastAPI, SQLite; React + Vite; pytest, Vitest.

**Spec:** `docs/superpowers/specs/2026-11-29-phase3-imports-design.md`, "Slice 4: receiving from the phone"
(points 16–18) and "The design" (phone receiving). Slice 3's plan
(`docs/superpowers/plans/2026-12-03-homepix-imports.md`) for the importer it feeds.

## Global Constraints

- Anti-goals, verbatim: "a file lost or overwritten, ever; the index disagreeing with the disk; anything on the
  tailnet able to write outside a paired phone's own folder; an import acting on a folder the owner didn't set
  up; hover tooltips; Claude looking at the owner's real photos (synthetic libraries only)."
- Only a paired phone can send, only into its own folder (spec 18): tailnet visitor (`kind == "tailnet"`) **and**
  `Authorization: Bearer <token>` **and** the visitor's login and device equal the pairing's. The owner's
  browser (localhost) can't send. Tokens: `secrets.token_urlsafe(32)`, stored only as their SHA-256.
- Phone import defaults (spec 16): name = the phone's name ("Meir's phone"); Goes into = a new folder
  `<first library folder>/<phone name>` (first = lowest library id); Empty that folder after importing: always
  on, not shown; Rename and organize: off; Ask first: off.
- A sent file lands at `<phone folder>/<its path on the phone>` (the path is how an edited photo is recognised
  as a new version, PIX-9.6), its time set to the phone's time; written first as
  `<phone folder>/.receiving/<sha256>.part`; renamed with `safefs.rename_noreplace`, `_1`/`_2` via
  `safefs.free_name` when the name is taken.
- Files in a phone folder need no settling (`settle=0`): they only appear when whole.
- Words in the UI: "Photos sent from <phone name>" in place of Comes from. No hover tooltips.
- No command-line tool (CLAUDE.md): the test client lives in the tests.

## Review Focus

1. A path from the phone that tries to leave its folder or hide (`../x.jpg`, `/etc/x.jpg`, `C:\x.jpg`, `a\..\b.jpg`,
   `.x.jpg`, `x.jpg.part`, an empty part, NUL, a non-media extension): refused 400, nothing written anywhere.
   Test in Task 4.
2. An upload cut mid-chunk, then resumed (also after a server restart): it continues from the bytes on disk; a
   chunk starting elsewhere is answered 409 with what's received; a whole file whose SHA-256 doesn't match is
   thrown away and never imported. Test in Task 4.
3. The same path sent again (an edit) while the first one still waits in the folder: neither is overwritten
   (`IMG_1_1.jpg`). Test in Task 4.
4. Another tailnet device with a copied token, the owner's own browser, a removed phone, a wrong token: 403,
   nothing written. Test in Task 5.
5. The computer's disk can't hold the rest of a file (free space minus 1 GiB): 507 before writing, the part kept
   for a later try. Test in Task 4.

---

### Task 1: The gatekeeper lets token routes skip the page check

**Files:**
- Modify: `packages/core/home_core/gatekeeper.py`
- Test: `packages/core/tests/test_gatekeeper.py`

**Interfaces:**
- Produces: `Gatekeeper(..., token_paths: tuple[str, ...] = ())`. A state-changing HTTP request whose path
  starts with one of them **and** carries an `Authorization: Bearer …` header skips the Origin check; the
  address, Host and secret checks are unchanged (the route checks the token). WebSockets never skip.

- [ ] **Step 1: Failing tests** `test_a_token_route_needs_no_origin` (tailnet POST to `/api/phone/have` with
  `Authorization: Bearer x`, no Origin → reaches the app), `test_a_token_route_without_a_token_still_needs_the_origin`
  (same without Authorization → 403), `test_other_routes_still_need_the_origin` (POST `/api/x` with a Bearer
  header, no Origin → 403), `test_a_token_route_still_needs_the_secret` (wrong secret → 403).
- [ ] **Step 2: Run** `uv run pytest -q packages/core/tests/test_gatekeeper.py`. Expected: the first FAILS.
- [ ] **Step 3: Implement** in `_check`; update the module docstring's last bullet.
- [ ] **Step 4: Run** `uv run pytest -q packages/core`. Expected: all pass.
- [ ] **Step 5: Commit** `core: token routes need no page Origin (for the phone app)`.

### Task 2: Phones in the index (version 5)

**Files:**
- Modify: `apps/homepix/server/homepix_server/db.py`
- Test: `apps/homepix/server/tests/test_db.py`

**Interfaces:**
- Produces (script `PHONES`, `VERSION = 5`; migrations 0–3 end with `IMPORTS` then `PHONES`, 4 with `PHONES`):
  - `ALTER TABLE imports ADD COLUMN phone INTEGER NOT NULL DEFAULT 0`
  - `phones(id INTEGER PK, name TEXT NOT NULL, login TEXT NOT NULL, device TEXT NOT NULL, token_sha256 TEXT
    NOT NULL UNIQUE, import_id INTEGER NOT NULL REFERENCES imports(id) ON DELETE CASCADE, paired TEXT NOT NULL)`
  - `ImportRow.phone: bool = False` (in `IMPORT_COLUMNS`, not in `SETTINGS`: an edit never changes it;
    `save_import` writes it on insert only).
  - `@dataclass(frozen=True) class Phone: id, name, login, device, import_id`;
    `Index.add_phone(name, login, device, token_sha256, import_id) -> int`;
    `Index.phone_by_token(token_sha256) -> Phone | None`; `Index.phone_of_import(import_id) -> Phone | None`.

- [ ] **Step 1: Failing tests** `test_a_phone_goes_with_its_import` (add import with `phone=True`, add phone,
  `phone_by_token` finds it; `remove_import` → `phone_by_token` is None), `test_version_4_index_is_migrated`
  (a v4 file with an import keeps it, `phone` False, `phones` exists).
- [ ] **Step 2: Run** `uv run pytest -q apps/homepix/server/tests/test_db.py`. Expected: both FAIL.
- [ ] **Step 3: Implement** in `db.py`; the existing migration test now asserts `VERSION == 5`.
- [ ] **Step 4: Run** `uv run pytest -q`. Expected: all pass.
- [ ] **Step 5: Commit** `homepix: phones in the index (index version 5)`.

### Task 3: Pairing makes a phone and its import

**Files:**
- Create: `apps/homepix/server/homepix_server/phones.py`
- Modify: `imports.py` (`problem`), `incoming.py` (`settled`, `looks`, `check`, `_in_library`)
- Test: `apps/homepix/server/tests/test_phones.py`

**Interfaces:**
- Consumes: Task 2's `Index` methods; `drives.identify`.
- Produces:
  - `phones.folder(data_dir: Path, phone_id: int) -> Path` (`data_dir / "phones" / str(phone_id)`).
  - `phones.pair(index, data_dir, name: str, login: str, device: str) -> tuple[int, str]` → (phone id, token).
    Refuses with `ValueError("Add a library folder first.")` when there's none. Makes the phone folder and
    `<first library>/<folder_name(name)>` (`mkdir(exist_ok=True)`), saves the import (`phone=True`,
    `empty_after=True`, Comes from by `drives.identify` of the phone folder) and the phone (token's SHA-256).
    Phone and import ids: insert the import first, then the phone, then make the folder named by the phone id,
    all before the import can be checked (it's saved paused, unpaused at the end).
  - `phones.folder_name(name: str) -> str`: `/ \ : * ? " < > |` and control characters → `_`; trimmed of
    spaces and dots; empty → `"Phone"`.
  - `phones.by_token(index, token: str) -> Phone | None`.
  - `incoming.settled(folder, now, should_stop=..., settle: float = SETTLE)`; `looks` and `check` pass
    `settle=0` for `row.phone`.
  - `incoming._in_library(index, places, fingerprint: str, size: int, sha: str) -> bool` (takes the quick
    fingerprint, not the path; `check` passes `quick_hash(path, size)`), so Task 4 can ask before a file exists.
  - `imports.problem` for a phone import checks only the name and Goes into (its Comes from is inside the data
    folder on purpose; folder imports still can't choose it).

- [ ] **Step 1: Failing tests** `test_pairing_makes_an_import_into_a_new_library_folder` (name "Meir's phone"
  → import named so, `phone` True, `empty_after` True, Goes into `<lib>/Meir's phone` exists, `problem` is None,
  `by_token(token)` finds it, `by_token("other")` None), `test_pairing_needs_a_library`,
  `test_folder_name_is_safe` (`"a/b:c"` → `"a_b_c"`, `" .. "` → `"Phone"`),
  `test_a_phones_file_is_imported_at_once` (write a photo into the phone folder with mtime now, `Importer.check`
  → it's in the library under `Meir's phone/`, gone from the phone folder, in the timeline).
- [ ] **Step 2: Run** `uv run pytest -q apps/homepix/server/tests/test_phones.py`. Expected: FAIL (no module).
- [ ] **Step 3: Implement** `phones.py` and the changes above.
- [ ] **Step 4: Run** `uv run pytest -q`. Expected: all pass (slice 3's tests unchanged).
- [ ] **Step 5: Commit** `homepix: pairing a phone makes its own import`.

### Task 4: Receiving a file

**Files:**
- Create: `apps/homepix/server/homepix_server/receive.py`
- Test: `apps/homepix/server/tests/test_receive.py`

**Interfaces:**
- Consumes: `phones.folder`, `incoming._history`, `incoming._in_library`, `incoming._arriving`, `MEDIA_EXTS`,
  `safefs.rename_noreplace`, `safefs.free_name`.
- Produces:
  - `MAX_FILE = 64 * 2**30`; `RESERVE = 2**30`; `PARTS_KEPT = 7 * 86400` (seconds an untouched part-file is
    kept); `class Refused(Exception)` with `.status: int`, `.message: str`, `.received: int | None`.
  - `safe_path(path: str) -> str | None`: the path with `/` separators when every part is non-empty, not `.`
    or `..`, has no `\`, NUL, control character or `: * ? " < > |`, doesn't start with `.`, isn't a part-file
    name (`_arriving`), is ≤ 255 bytes in UTF-8; at most 16 parts, ≤ 1024 bytes in all; the last part's
    extension in `MEDIA_EXTS`. Else None.
  - `class Receiver(index, data_dir)`, one per app, a lock per (phone id, sha256):
    - `wanted(phone: Phone, files: list[dict]) -> list[dict]`: each `{sha256, fingerprint, size, path, time}`;
      returns `[{"sha256", "received"}]` for those not wanted before (`_history` is None), not already in the
      library (`_in_library` with the fingerprint) and not already whole in the phone folder; `received` is the
      part-file's size (0 when none). Also deletes part-files untouched for `PARTS_KEPT`.
    - `write(phone, sha256: str, path: str, time: float, start: int, total: int, chunks: Iterable[bytes]) ->
      tuple[int, bool]` → (received, whole). Refuses: bad sha (not 64 lowercase hex) or `safe_path` None or
      `total` > `MAX_FILE` → 400; `start` ≠ the part's size → 409 with `received`; more bytes than `total`
      → 400 (what fitted is kept); `total - start` > free space − `RESERVE` → 507 "The computer's disk is
      full." Appends as it goes (a cut leaves what arrived), `fsync` at the end. When whole: SHA-256 checked
      (mismatch: part deleted, 422 "The file arrived damaged; send it again."), time set with `os.utime`,
      parent folders made, renamed to `free_name(parent, name)`.

- [ ] **Step 1: Failing tests** (synthetic bytes from `write_photo`; a phone from `phones.pair`):
  - `test_a_file_sent_in_two_chunks_lands_whole` (at `<phone folder>/DCIM/Camera/IMG_1.jpg`, mtime = the time
    sent, no part left, second `write` returns `(total, True)`).
  - `test_a_cut_upload_resumes` (first chunk's generator raises midway → `wanted` reports the bytes on disk; a
    new `Receiver` (a restart) accepts from there; a write from 0 → `Refused` 409 with that `received`).
  - `test_a_damaged_file_is_thrown_away` (wrong sha → 422, nothing in the folder, `wanted` says 0).
  - `test_a_path_that_leaves_the_folder_is_refused` (parametrized over Review Focus 1's paths → `Refused` 400;
    nothing written under `tmp_path` outside `.receiving`, nothing at all for `..`).
  - `test_the_same_path_again_does_not_overwrite` (two contents at `IMG_1.jpg` → `IMG_1.jpg`, `IMG_1_1.jpg`).
  - `test_a_full_disk_is_refused_before_writing` (monkeypatch `shutil.disk_usage` → 507, the earlier part kept).
  - `test_wanted_leaves_out_what_is_known` (a sha in `import_seen`, a library photo's sha and fingerprint, a
    whole file already in the folder → none wanted; an unknown one → wanted with `received` 0).
- [ ] **Step 2: Run** `uv run pytest -q apps/homepix/server/tests/test_receive.py`. Expected: FAIL (no module).
- [ ] **Step 3: Implement** `receive.py`.
- [ ] **Step 4: Run** `uv run pytest -q`. Expected: all pass.
- [ ] **Step 5: Commit** `homepix: receiving a phone's file (part-file, resume, never overwrites)`.

### Task 5: The phone's routes and a test client

**Files:**
- Create: `apps/homepix/server/homepix_server/phone_api.py`, `apps/homepix/server/tests/phone_client.py`
- Modify: `app.py` (register; `token_paths=("/api/phone/",)` to the Gatekeeper)
- Test: `apps/homepix/server/tests/test_phone_api.py`

**Interfaces:**
- Consumes: `Receiver`, `phones.by_token`, `Importer.check_now`.
- Produces:
  - `POST /api/phone/have` body `{"files": [{sha256, fingerprint, size, path, time}]}` (at most 10,000) →
    `{"want": [{"sha256", "received"}]}`.
  - `PUT /api/phone/file/{sha256}?path=…&time=…` with `Content-Range: bytes <start>-<end>/<total>`, the body
    streamed (`request.stream()`) → `{"received": n, "done": bool}`; 409 body `{"received": n}`. When done:
    `importer.check_now()`.
  - Who: `visitor.kind == "tailnet"`, the Bearer token's phone, visitor login and device equal the phone's;
    otherwise 403 "Only a paired phone can send photos." (the same words for every case).
  - `tests/phone_client.py`: `class PhoneClient(client, token, headers)` with `have(paths) -> list[dict]` and
    `send(path, phone_path, chunk=…, stop_after=None) -> dict` (computes sha256 and `quick_hash`, sends
    chunks from the `received` that `have` returned). The stand-in for part 2's app.

- [ ] **Step 1: Failing tests** (built like `test_api_imports.built`, paired as Zoe's "pixel" from `VISITOR`):
  - `test_a_phone_sends_a_photo_into_the_library` (have → wanted; send in 3 chunks; `Importer.check` → the
    photo is in `<lib>/Zoe's phone/DCIM/…`, in `/api/timeline`; have again → not wanted).
  - `test_a_cut_upload_resumes_over_http` (`stop_after=1` chunk, then `send` again → whole, sent once).
  - `test_only_the_paired_phone_can_send` (parametrized: the owner's localhost with the token; another device
    name with the token; a wrong token; no token with the page's Origin; after `remove_import` → all 403, nothing
    in the phone folder).
  - `test_have_refuses_too_many_files` (10,001 → 422).
- [ ] **Step 2: Run** `uv run pytest -q apps/homepix/server/tests/test_phone_api.py`. Expected: FAIL (404s).
- [ ] **Step 3: Implement** `phone_api.py` and register it in `app.py`.
- [ ] **Step 4: Run** `uv run pytest -q && uv run ruff check .`. Expected: all pass, ruff clean.
- [ ] **Step 5: Commit** `homepix: the phone's routes (have, file) and a test client`.

### Task 6: A phone's import in Settings

**Files:**
- Modify: `apps/homepix/server/homepix_server/imports_api.py` (`shown`, `_row`, `remove`),
  `apps/homepix/web/src/settings/imports.ts`, `Imports.tsx`, `ImportForm.tsx`
- Test: `apps/homepix/server/tests/test_api_imports.py`, `apps/homepix/web/test/settings.test.tsx`

**Interfaces:**
- Produces: `shown()` adds `"phone": bool`. Saving a phone's import keeps its Comes from, `phone` and
  `empty_after=True` whatever the body says, and is allowed from anywhere except that choosing Goes into stays
  the computer's (the existing `choose`). Removing a phone's import unpairs the phone (the cascade), deletes its
  `.receiving` part-files, and leaves whole files waiting in its folder where they are.
  Page: `Import.phone: boolean`; the list line reads `Photos sent from <name> → <goesInto>`; the form shows
  that line in place of Comes from and hides "Empty that folder after importing" and its warning.

- [ ] **Step 1: Failing tests** `test_a_phones_import_is_shown_as_one` (`phone: True` in the list; saving with
  `emptyAfter: False` and `comesFrom: null` keeps both; remove → `phones.by_token` None, no `.receiving` left);
  Vitest: the list says "Photos sent from Zoe's phone"; the form has no "Comes from" and no "Empty that folder
  after importing" for a phone's import.
- [ ] **Step 2: Run** `uv run pytest -q apps/homepix/server/tests/test_api_imports.py` and
  `pnpm --filter @home/homepix-web test`. Expected: the new ones FAIL.
- [ ] **Step 3: Implement.**
- [ ] **Step 4: Run** both suites and `pnpm --filter @home/homepix-web exec playwright test --project=e2e --project=changes`.
  Expected: all pass.
- [ ] **Step 5: Commit** `homepix: a phone's import in Settings`.

### Task 7: Docs

**Files:**
- Create: `docs/adr/0021-phone-sending.md`
- Modify: `docs/ARCHITECTURE.md`, `docs/apps/homepix/REQUIREMENTS.md` (the phone's sending, under PIX-9; remove
  "transport settled in phase 2" from "Decided, not ported yet" where it's now settled), `docs/GLOSSARY.md`
  (**paired phone**, **phone folder**), `docs/TODO.md`, `CLAUDE.md` (status line)

- [ ] **Step 1: Write ADR 0021**: a paired phone is a tailnet identity plus a token from pairing; its two
  routes skip the page-Origin check because a native app has no page and a Bearer header can't be sent
  cross-site without CORS (which homepix never allows); it writes only into its own folder in the data folder;
  the import does the rest; pairing's screens are part 2's. Alternatives: WebDAV (spec's approach C), tus
  (a resumable-upload standard; more than two routes need).
- [ ] **Step 2: Update the other docs** to say what's true now.
- [ ] **Step 3: Run** `pnpm lint`. Expected: clean.
- [ ] **Step 4: Commit** `docs: receiving from the phone (ADR 0021)`.
