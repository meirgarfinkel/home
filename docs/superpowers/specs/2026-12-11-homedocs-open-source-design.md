# homedocs: open a quote's source

Status: approved by the owner (2026-12-11); built on branch `homedocs-open-source`, waiting for the owner's check.

## Why

The owner wants HomeDocs to be "a better file system": getting to one's documents, not only answers. The first
step is that every quote leads to its document. Finding a document by its name or contents (a Documents page of
its own) is held back: "I'm not ready to build that" (the owner, 2026-12-11).

## What

- Above each quote (an answer's and "the closest passages"), the file name is a link. It opens the document.
- On the computer and in a phone's browser: the document opens in a new tab. A PDF opens at the quoted page
  (`#page=N`); text and Markdown show as they are; a Word file is downloaded and opens in the computer's or
  phone's own app.
- In the HomeDocs phone app: Android's web view can't show a PDF, so the app fetches the document and opens it in
  the phone's own app for its kind (a PDF viewer, Word, ...), at its start. "Getting the document…" shows at once;
  if no app on the phone opens that kind, it says so. This is HomeDocs app 0.2; an older app opens nothing (the
  link is then a plain download, as in a browser).
- A document on a drive that isn't connected: its name isn't a link, and "(on a drive that isn't connected)" is
  written after it.

## How

- Server: `GET /api/file/{id}` sends a document by its number in HomeDocs' index, never by a path from the page,
  so only files HomeDocs has read can be sent, and only to the devices the gatekeeper lets in. Shown in the
  browser (`inline`, with its name and kind); 404 "This document isn't here now." when it's gone or unplugged.
  Each quote's place gains `file_id`.
- Phone core (shared by both apps): `FetchDocument(fileID)` fetches `/api/file/<id>` into its share folder, as
  HomePix's `FetchSized` does (the last one kept; cleared when the app starts), and returns `{path, type}`.
- HomeDocs' Android app: a `HomeDocsApp.open(id)` bridge in the web view; `ACTION_VIEW` through a FileProvider.

## Approaches

- **A, chosen:** serve the document to the browser; the phone app hands it to the phone's own app.
- B: open it in the computer's own app (the server starts it). Only useful at that computer, nothing for the
  phone; could come later as "Open on this computer".

## Not now

- Finding documents by name or contents, a Documents page, dates (held back by the owner).
- Opening the phone app's viewer at the quoted page (Android has no common way to ask for one).
- Releasing HomeDocs app 0.2 (public: asked first).
