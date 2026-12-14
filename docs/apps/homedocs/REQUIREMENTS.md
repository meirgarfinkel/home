# homedocs: requirements

Ask a question about your own documents, in your own words, from any of your devices, and get the answer from
the documents themselves, fast. From 0.13's requirements (`~/dev/homedocs`, `1e1c1e2`), changed by the design
(`docs/superpowers/specs/2026-12-08-homedocs-design.md`, ADR 0026): the answer is a quote, not a model's
writing; a web app on this computer and the person's other devices (Tailscale), not a Qt window; English only.

## Ground rules

1. **Read-only.** homedocs never creates, changes, moves or deletes anything in the folders it reads. What it
   writes goes in its own data folder.
2. **Offline.** No network except downloading the models once (each pinned by sha256). No telemetry, its
   libraries' included. Questions and answers never leave the computer.
3. **Only what's in the documents.** The answer is the documents' own words. When they don't hold it, it says
   so and shows the closest passages; nothing is guessed.
4. **Runs on 8 GB, CPU only.** About 3 GB in use with every model loaded.
5. **Never exposed to the internet** (ADR 0011). One shared set of folders per install; setup says everyone who
   can reach homedocs can ask about every file in them (ADR 0015).
6. **English** documents and questions.

## Folders and files

| Requirement | Priority |
|---|---|
| Add and remove folders to search; their subfolders are included | v1 (slice 2) |
| Leave out a subfolder or a file, and take it back in | v1 (slice 2) |
| PDF (with text), Word (.docx), Markdown, plain text | v1 (done) |
| Hidden files and folders, and files over a size limit, are skipped | v1 (done) |
| A folder on a disconnected drive keeps its passages, marked offline | v1 (done) |
| A file that can't be read (broken, password, no text) is listed with the reason, in plain words | v1 (done) |
| HTML, RTF, OpenDocument; scanned PDFs and images (OCR) | Later |

## Indexing

| Requirement | Priority |
|---|---|
| Text split into passages of about 100 words, 15 overlapping, each with its file, pages, headings and place in the text | v1 (done) |
| PDFs cleaned first: running headers and footers left out, sentences joined across page breaks, unmarked headings found | v1 (done) |
| The file name and headings are searched with each passage | v1 (done) |
| Unchanged files skipped (size and time, then a content hash); a copied passage reuses its vectors | v1 (done) |
| Progress saved as it goes; stopping mid-index carries on later | v1 (done) |
| Runs in the background; asking works on what's indexed so far | v1 (slice 2) |
| A typical library (15,000 passages) indexed in about 15-20 minutes | aim (measured 13-18 passages/s) |

## Asking

| Requirement | Priority |
|---|---|
| Matched by meaning: the person needn't know the documents' wording; exact words (a code, a number) help | v1 (done) |
| The answer: the marked words, their sentence and one either side, with the file and page; every character from the file | v1 (done) |
| How sure: "the answer" (sureness 0.8+), "this may answer it" (0.35-0.8), else "your documents don't say" with the 5 closest passages | v1 (done) |
| Answers from more than one place (two documents, two passages): a quote from each | v1 (done) |
| A quote's file name opens its document: a browser tab (a PDF at the quoted page); in the phone app, the phone's own app for its kind (app 0.2); a document on an unplugged drive says so | v1 (done) |
| Finding a document by its name or contents (a Documents page of its own) | held back (the owner, 2026-12-11) |
| Under 2 s from question to quote, the slowest question included, on a fully indexed library | aim (measured 1.3 s slowest; 1.7 s at 620,000 passages) |
| The Ask page, Library page and Settings, in the shared design system | v1 (slice 2) |
| A written answer after the quote, labelled, from the quoted passages only; the app does the sums; each sentence checked (one with nothing behind it marked "not found in your documents") | v1 (done, slice 3) |
| A question with several parts: each part searched and quoted, the written answer covering all of them | v1 (done, slice 3; the owner, 2026-12-12) |
| "Tell me about …": what the documents say, by document, at once; a summary above it when ready | v1 (done, slice 3; the owner, 2026-12-12) |
| Follow-up questions in the same conversation (newest at the bottom; "New conversation" starts over; not saved) | v1 (done, slice 3) |
| The written answer's first word ≤ 5 s after the question, then ≥ 10 words a second | aim (BAKEOFF.md) |

## Accuracy

| Requirement | Priority |
|---|---|
| The eval (`homedocs_server/evals`): 225 questions on household and US government documents, typed (fact, table, two passages, two documents, page break, reworded, sum, not in the documents, general), ~30% held back | v1 (done) |
| Each lost question blamed on the step that lost it (split, found, marked, quoted); each search and each part also scored alone | v1 (done) |
| FinanceBench (150 questions, 84 company filings) as the real-document check, kept out of the repo | v1 (done) |
| At least as good as 0.13 on its 57 held-back questions: 43 right with no more than 12 wrong | met: 43 right, 7 wrong |
| Every model and setting chosen by the eval; its numbers in `BAKEOFF.md` | v1 (done) |

## Not planned

Cloud or API models; GPU support; editing or organizing documents; answers from outside the documents;
syncing between computers; email or websites; a command-line tool for the app (the eval is a development tool).
