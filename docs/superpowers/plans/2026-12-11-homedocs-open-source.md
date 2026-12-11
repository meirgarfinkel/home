# homedocs: open a quote's source — Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: superpowers:executing-plans (native, the owner's standing choice).

**Goal:** each quote's file name opens its document (browser tab; the phone app hands it to the phone's own app).

**Architecture:** `GET /api/file/{id}` serves an indexed file by its index number; the page links to it (PDFs
with `#page=N`); the HomeDocs app's bridge `open(id)` has the shared phone core fetch it, then `ACTION_VIEW`.

**Tech Stack:** FastAPI; React; Go core (gomobile); Kotlin.

**Spec:** `docs/superpowers/specs/2026-12-11-homedocs-open-source-design.md`

## Global Constraints

- Served only by index id, only files with a row in `files` that exist on disk and aren't offline; never by path.
- `inline` with the file's name; type from the suffix (`.pdf` application/pdf, `.docx` the Word type, `.md`
  text/markdown; charset=utf-8, `.txt` text/plain; charset=utf-8).
- Missing/offline: 404 "This document isn't here now."
- Offline place: the name is plain text with " (on a drive that isn't connected)".
- App: "Getting the document…"; no app for the kind: "No app on this phone opens this kind of document."
- HomeDocs app versionCode 2, "0.2"; not released.

## Review Focus

- A file renamed or deleted since indexing: 404, not a crash.
- A PDF link from a quote with no page: no `#page`.
- The phone app's older version (no bridge): the link still works as a download.
- Two quotes from one document: both link to it.
- A Word file in the browser: downloaded with its own name.

---

### Task 1: Server — `GET /api/file/{id}`

Files: `apps/homedocs/server/homedocs_server/routes.py` (register in `register_documents`), `api.py` (`_place`
gains `file_id`); test `tests/test_routes.py`.
Tests: `test_a_document_opens_by_its_number` (bytes, inline, name, PDF type; from the phone too),
`test_a_missing_or_unplugged_document_isnt_sent` (404 for unknown id, deleted file, offline row).

### Task 2: Page — the name is a link

Files: `apps/homedocs/web/src/Ask.tsx`, `api.ts` (`file_id`, `page`, `offline` on places), `app.css`; test
`apps/homedocs/web/test/ask.test.tsx`.
Interfaces: `sourceHref(place): string` (`/api/file/<id>` + `#page=N` for a PDF with a page); in the app
(`window.HomeDocsApp?.open`) a click calls `open(String(id))` instead.
Tests: link href with and without page; offline shows the words and no link; the app's bridge is called.

### Task 3: Phone — open in the phone's app (0.2)

Files: `apps/homepix/phone/core/share.go` (`FetchDocument(fileID string) (string, error)`, reusing `fetchAll`
with a path), `share_test.go` (`TestFetchDocumentAsksForTheDocument`); HomeDocs app: `MainActivity.kt` bridge
`HomeDocsApp.open`, a FileProvider (manifest + `res/xml`), versionCode 2 / "0.2". Build core, test, lint,
assemble, release APK.

### Task 4: Docs and checks

REQUIREMENTS (homedocs), TODO, SESSION-LOG, CLAUDE.md status; full test runs.
