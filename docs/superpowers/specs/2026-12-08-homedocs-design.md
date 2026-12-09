# homedocs: quoted answers in under 2 seconds

Date: 2026-12-08. Status: approved by the owner, 2026-12-08; slice 1 merged (PR #30).

## Intent

Ask a question about your own documents, in your own words, from any of your devices, and get the answer
**from the documents themselves, fast enough to feel instant**. The owner's words: "absolute breakneck speed
with answers in under 2 seconds … accurate and only with what's in the docs. Absolutely nothing should be
guessed, generated, it can only come from the documents … never guess results, must be proven results. If no
results exist in the documents for the question, state that and then give the closest thing that does exist
there." And: "the user obviously does not know the exact wording in the documents so the matching documents
all have to be matched on semantic meaning instead of exact wording."

The old homedocs (0.13, `~/dev/homedocs`) had a small model write every answer: 4.9 s to the first word on a
2021 laptop, 76% right on its held-back eval, and its own notes say 2 s isn't reachable that way on a CPU.
This design turns it around: **the answer is the documents' own words**, found and marked by small, fast
models; a written answer comes after it, clearly labelled, for people who expect one.

## What the person sees (agreed in the conversation)

1. **Under 2 seconds: the quoted answer.** The exact phrase that answers the question (e.g. "$500 per claim"),
   above the sentence or two around it, highlighted inside its passage, with the file and page. Every word on
   it is copied from the documents. This is the answer of record.
2. **Not in the documents:** it says so plainly ("Your documents don't say") and shows the closest passages
   that do exist.
3. **A few seconds later, on its own: the written answer** (the owner chose "on its own" over "on request"),
   streamed under the quote and labelled as worked out from the quotes above. It reads only the quoted
   passages. The app, not the model, does arithmetic and shows the working. Every sentence is checked against
   the quotes; one with nothing behind it is marked (or dropped, see "Left to the builder"). A new question
   stops it at once.
4. **Answers that need more than one place** (two documents, two passages, a sum): several marked phrases,
   each with its own quote and source, in the order found. For a sum the quote shows the parts; the total is
   the written answer's (the app's arithmetic). Claude's call, following the agreed split: quotes are only
   the documents' words.
5. **Follow-up questions** ("and for the house?") in the same conversation.
6. **Matching is by meaning.** The person never has to know the documents' wording: "What did I make last
   year?" must find a W-2's "Wages, tips, other compensation". Exact words still count, as a help (an error
   code "E4", a policy number), never as a requirement.

## Goals

- **As fast as possible**, aiming at question to quoted answer on screen in **under 2 s on this computer** (Intel i7-8700, 6 cores, no usable
  GPU), measured: every eval question, the slowest included, not only the typical one; asked back to back on
  a fully indexed library (the owner: speed while indexing doesn't matter), with a written answer still
  streaming from the question before (a new question cancels it). Under 2 s is the owner's ultimate wish, not
  a gate: "dont automatically nix an option because its slower than that, just try to get the quickest setup
  possible".
- **At least as accurate as 0.13** (VISION.md), measured on the ported eval's held-back questions, and better
  on questions in everyday words. Claude's call on what that means: the quote is right (states every fact
  needed) at least as often as 0.13's written answer was right, with no more wrong answers, on the same
  questions: the 57 held-back questions that exist today, against 0.13's published 43 right and 12 wrong (its
  README); questions added later are reported apart (0.13's models and llama.cpp build aren't on this
  computer, and its published numbers are on exactly those questions).
- **Proven, not assumed:** every model and setting is chosen by the eval, with its numbers in the PR and the
  README. Nothing is kept because a paper or leaderboard says it's good.
- Runs locally on an 8 GB computer, CPU only, for anyone (ADR 0010): about 3 GB in use with every model
  loaded, chat model included (Claude's call: 0.13's 2 GB cap would rule out the stronger candidates before
  they're measured; 3 GB still leaves an 8 GB computer room).
- **Scale** (Claude's call): the speed is measured, and the 2 s aim pursued, for a library of 620,000 passages (the largest real library
  0.13 measured), proven on a synthetic fixture of that size, as homepix's 250,000-photo one. A first index of
  a typical library (15,000 passages) within about 15 minutes, a 620,000-passage one overnight are the aims;
  a model's indexing time is reported next to its accuracy like its question time.

## Non-goals

- A model writing the main answer. The written answer is a second layer, never the answer of record.
- Answers from outside the documents, from the model's general knowledge, or from the web.
- GPU support (later, if ever; nothing here may need one).
- OCR of scanned PDFs and images, HTML, RTF, .odt (still "Later", as in the old requirements).

## Anti-goals (a failure even if it works)

- A quoted answer that isn't, character for character, in the file.
- A written sentence passed off as from the documents when nothing in the quotes supports it.
- A wrong sum shown, even for a moment.
- "Your documents don't say" hiding an answer that was found, or a confident quote for a question the
  documents don't answer (look-alike facts: another appliance's warranty).
- Speed claimed from a typical case while the slowest questions take longer.

## Constraints

- The monorepo's shape (ADRs 0001-0005, 0007, 0009): `apps/homedocs/server` (FastAPI, Python 3.13, uv
  workspace) and `apps/homedocs/web` (React, Vite, the shared design system), a separate app with its own
  port, data folder, Tailscale helper (ADR 0017), tray and start-up (`packages/core`). Never exposed to the
  internet (ADR 0011). One shared set of folders per install; setup says everyone who can reach HomeDocs can
  ask about every file in them (ADR 0015).
- Read-only on the owner's folders; offline except downloading the models once (pinned by sha256).
- Code is copied in from `~/dev/homedocs` where it still fits (parsers, PDF layout, passages, indexer, store,
  evals); the old repo is never changed. No migration code for the old app's data (fresh index).
- Model licences: permissive ones that allow use and redistribution (Apache 2.0, MIT). Models under custom
  terms (Gemma's licence for EmbeddingGemma) are left out unless the owner says otherwise.
- The eval's documents and questions stay out of the app; the questions use generic names only.
- **English only** (the owner): documents and questions. English models and FTS5's Porter stemming are fine.
- The owner's real documents aren't used for testing. Besides the eval and the synthetic scale fixture, a
  public set of real long PDFs is the real-document check: FinanceBench's 368 company filings (10-K, 10-Q,
  earnings) with 150 public questions and their evidence pages (`github.com/patronus-ai/financebench`), kept
  in `~/.cache/homedocs-dev`, never in the repo (it declares no licence).
- No command-line tool for the app (the eval is a development tool, as before).

## Approaches considered

1. **The old pipeline with newer models:** keyword + meaning search, a newer re-ranker, then a model that marks
   the answering words. Least risk, but meets everyday wording only through a better meaning model.
2. **As 1, plus learned word expansion (the owner's choice).** At indexing time a model adds related words to
   each passage ("income, earn, pay" for "Wages"); a question then costs a word lookup. Aimed straight at the
   everyday-wording misses; indexing is slower.
3. **Word-by-word matching (ColBERT-style)** in place of the meaning search and re-ranker. Strong, but it
   stores a vector per word: many GB for a 620,000-passage library. Run at most as a comparison in the
   bake-off.

Chosen: **2**, with every model in it a candidate until the eval keeps it.

## The design

### The pipeline (per question)

```
question ──► keyword (SQLite FTS5)          ─┐
         ──► meaning (dense vectors, numpy)  ─┼─► fuse ─► re-rank top N ─► mark the answer span ─► quoted answer
         ──► expanded words (sparse lookup)  ─┘                         (top K passages)          │
                                                                                                   ▼
                                                          written answer (chat model, streamed, checked)
```

- **Keyword:** FTS5 as in 0.13 (Porter stemming, file name and headings searched with the text).
- **Meaning:** a dense embedder over each passage (`file name > headings` + text, as 0.13), vectors in one
  numpy matrix in memory. Candidates to measure: snowflake-arctic-embed-xs (0.13's, the baseline),
  arctic-embed-s/m v2, Qwen3-Embedding-0.6B, gte-modernbert-base, granite-embedding-r2.
- **Expanded words:** a learned sparse model applied to passages at indexing time only (inference-free on the
  question). First candidate: opensearch-neural-sparse-encoding-doc-v3-gte (Apache 2.0); also doc-v3-distill.
  Stored as weighted terms in SQLite, scored at question time from an in-memory inverted index.
- **Fuse:** reciprocal rank fusion (as 0.13), weights tuned by the eval.
- **Re-rank:** a cross-encoder over the top N. Candidates: ms-marco-MiniLM-L6 (0.13's baseline),
  gte-reranker-modernbert-base, granite-embedding-reranker-r2, small LLM-based rerankers if they fit the time.
- **Mark the answer:** a token-classification model reads the question with the top K passages and marks the
  answering words (character spans, so the quote is a slice of the file's own text). First candidate:
  KRLabsOrg/verbatim-rag-modern-bert-v2 (ModernBERT, from the VerbatimRAG paper); baseline: the re-ranker's
  best passage with its best-scoring sentence. The span becomes the phrase on top; its sentence(s) and passage
  the quote below.
- **"Your documents don't say":** decided from the marker's and re-ranker's scores against a cutoff tuned on
  the eval's not-in-the-files questions; then the closest passages are shown as "closest".
- Models run under ONNX Runtime (already in the workspace), 8-bit where the eval shows no loss, sharing the
  CPU's cores; loaded once at start and kept.
- At 620,000 passages a float32 matrix of 1,024-dimension vectors is 2.5 GB: vectors are kept 8-bit (or the
  candidate's own smaller dimensions), or searched through an approximate index, whichever the scale fixture
  shows fits the memory and the time.

### The speed budget (this computer; each row measured by the eval)

| Step | Target |
|---|---|
| Embed the question | < 60 ms |
| Keyword + meaning + expanded-word search | < 50 ms |
| Re-rank the top N | < 700 ms |
| Mark the answer in the top K | < 500 ms |
| Question to quoted answer on screen, slowest eval question | **< 2 s** aimed at (typical well under 1 s) |
| Written answer, first word | ≤ 5 s after the question (as 0.13), then ≥ 10 words a second |

The step targets are aims, not gates. Every candidate and setting is reported with its accuracy, its typical
and slowest time to the quote, and its indexing speed. The pick is the quickest setup that gives the best
accuracy: a faster option that's as accurate always wins, and nothing is dropped only for being over 2 s. When
a slower option is measurably more accurate, the trade-off (how many more right, how much slower) is put to
the owner with the bake-off table, rather than decided silently.

### The written answer

- The chat model is chosen by the eval among small open models of the day (Qwen3.5-2B is 0.13's and the
  starting point); it reads only the quoted passages and the question.
- The app works out every sum the answer writes (0.13's `fix_sums`, ported) before it reaches the page.
- Each sentence is checked against the quotes (0.13's word and meaning check, ported and re-tuned).
- It runs after the quote is on screen, so it never delays it; a new question cancels it.
- Follow-ups search with the earlier question as context (how exactly is measured: see below).

### The eval (the proof)

Ported from `~/dev/homedocs/homedocs/core/evals.py` and `tests/evals/` (185 questions, 17 documents: 12
household, 5 US government PDFs pinned by URL and sha256; ~30% held back). Changes:

- New scores for the quoted answer: **found** (the needed passage among the top N), **quoted right** (the marked
  phrase and its sentence state every fact the question's patterns need), **not in the files** (said when it
  should be and only then), and **time to the quote** (median and slowest).
- The written answer keeps 0.13's scores (right, wrong-as-answer, sentences with a source, first word).
- More questions where they're thin: not-in-the-files with a look-alike nearby, everyday words, and
  follow-up pairs. Added to the tuning set; the held-back set is extended once and then only run at the end.
- Each candidate model and setting is a run with its numbers saved; the bake-off table goes in the PR.
- A synthetic scale fixture (620,000 passages, generated text, built once into `~/.cache/homedocs-dev`)
  times search and memory at size; the eval's documents alone are too few to say anything about scale.
- CI runs the eval's plumbing on a few questions with fake models, as before.

### The app around it

Ported from 0.13's requirements into the new stack, with the look from the shared design system (not 0.13's
Paper look): first run (pick folders, download the models with progress, resumable and sha256-checked,
indexing starts), background indexing (PDF, .docx, Markdown, text; unchanged files skipped; moves noticed;
unreadable files listed with the reason; offline drives kept), the Ask page, the Library page, Settings
(folders, left out), recent questions. The screens get their own short design when that slice starts.

### Slices (each its own plan and PR)

1. **The engine and the proof:** `apps/homedocs/server` with indexing, the three searches, re-ranking, the
   answer marker and "your documents don't say", and the eval with the bake-off. Done when the held-back
   numbers beat 0.13 and the setup is the quickest the bake-off found at that accuracy (under 2 s for the
   slowest question is the aim). A plain API, no screens yet.
2. **The app:** the server's start-up, tray and helper, the first-run flow, and the web pages (Ask with the
   quoted answer, Library, Settings). Its own short design, with mockups, first.
3. **The written answer and follow-ups:** the chat model, sums, the sentence check, streaming, cancelling.
4. The downloads join homepix's (Linux AppImage, Windows installer), phase 3's next step.

## Decided in the conversation

- Answer form B: the exact phrase on top of the quoted sentences, nothing written by a model.
- The written answer comes on its own after the quote, labelled; the app does the sums.
- Follow-up questions in the same conversation.
- Matching by meaning; exact words only help.
- Approach 2 (word expansion added), every model measured before it's kept.

## Left to the builder (Claude's calls, to be measured)

- Which models win each step; passage length (60 words in 0.13; longer contexts of the newer models may
  favour longer passages); N and K; fusion weights; the "don't say" cutoff.
- How a follow-up is searched (the earlier question joined to the new one, or the earlier quotes kept as
  candidates), chosen by the follow-up pairs.
- Whether an unsupported written sentence is marked or dropped (0.13 marked; the eval's wrong-sentence counts
  decide).
- How the chat model runs (0.13's own llama.cpp build through `ctypes`, or llama.cpp's server as a child
  process), weighed with packaging in slice 3.
- Where the sparse index lives (SQLite rows loaded into memory at start is the starting point).
