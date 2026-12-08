# homedocs slice 1: the engine and its proof. Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** homedocs' server package that indexes a folder of documents and answers a question with quotes from
them (the exact phrase and its sentences, or "your documents don't say" with the closest passages), plus the
eval that proves which models and settings give the best accuracy at the quickest speed.

**Architecture:** A new workspace member `apps/homedocs/server` (`homedocs_server`). Reading, splitting and the
indexer are ported from `~/dev/homedocs` (0.13) with explicit paths instead of module-global settings. Three
searches (FTS5 keyword, dense vectors in numpy, learned-sparse terms in an in-memory inverted index) are fused
by weighted reciprocal rank fusion, re-ranked by a cross-encoder, and a span-marking model marks the answering
words in the top passages. Every model sits behind a small interface with a fake for tests; candidates are
described by `ModelSpec`s so the eval can swap them with `--set`.

**Tech Stack:** Python 3.13, SQLite (FTS5), numpy, ONNX Runtime, `tokenizers` (Hugging Face's Rust tokenizer,
reads each model's `tokenizer.json`), pypdfium2, FastAPI (one route), pytest.

**Spec:** `docs/superpowers/specs/2026-12-08-homedocs-design.md`

## Global Constraints

- English only; FTS5 with Porter stemming.
- Every quoted phrase and sentence is a slice of the file's stored text (`text[start:end]`), never retyped.
- Read-only on document folders; offline at run time (models are read from a local folder; this slice has no
  in-app download).
- Models: Apache 2.0 or MIT only; each file pinned by Hugging Face revision and sha256.
- Speed: under 2 s from question to quote for the slowest eval question is the aim, not a gate; the quickest
  setup at the best accuracy wins; a slower, more accurate option is put to the owner with the table.
- Speed is measured on a fully indexed library, questions back to back after one warm-up question.
- Memory: about 3 GB in use with every model loaded (8 GB computers).
- Licence header `# SPDX-License-Identifier: AGPL-3.0-or-later` on every file under `apps/`.
- Generic names only in tests, docs and eval questions ("Ann Lee", "Sam Porter").
- FinanceBench lives in `~/.cache/homedocs-dev/financebench`, never in the repo; the scale fixture and model
  files in `~/.cache/homedocs-dev/` too.
- No command-line tool for the app; `python -m homedocs_server.evals` is a development tool, as in 0.13.
- Formatting by the pre-commit hook (ruff); `uv run ruff check .` clean.

## Review Focus

1. A question whose words appear nowhere and whose meaning matches nothing (empty keyword results, low scores):
   expect `not_found` with closest passages, never an exception or an empty answer.
2. A document with no text (scanned PDF) or a password: listed as failed with a reason, indexing goes on.
3. A marked span that crosses two passages' overlap, or offsets from the tokenizer that fall inside a
   multi-byte character: the phrase must still equal `text[start:end]` of the file.
4. The same passage in two files (a copy): shown once, its vector and sparse terms computed once.
5. An empty library, or models not yet present: `ask` answers keyword-only or says there's nothing indexed,
   never crashes.

Each has its test in the task that owns the code: 1 and 3 in Task 6, 2 in Task 2, 4 in Tasks 4 and 5, 5 in
Tasks 5 and 7.

---

## File structure

```
apps/homedocs/server/
  pyproject.toml
  homedocs_server/
    __init__.py
    config.py        tunables (passage sizes, candidates, weights, cutoffs), one place, `--set` changes them
    db.py            the schema (fresh, version 1) and `Library` (opens the database in a data folder)
    parsers.py       ported: file → Doc(text, page starts, headings)
    pdf_layout.py    ported: a PDF page's text in reading order
    passages.py      ported: Doc → passages with offsets
    store.py         passages + FTS rows, dense vectors, sparse terms; their queries
    indexer.py       ported: scan, changes, moves, offline, read, save; then the vector and sparse passes
    models.py        ModelSpec, the registry of candidates, ONNX loaders: Embedder, SparseEncoder, Reranker, Marker
    search.py        keyword + dense + sparse → fuse → re-rank → Found
    quote.py         Found → QuotedAnswer (marking, sentences, not-found)
    engine.py        Engine: the library, models and searcher together; ask()
    api.py           FastAPI: POST /api/ask
    evals/
      __init__.py, __main__.py, run.py, report.py, financebench.py, scale.py
      questions.jsonl, sources.json, household/*.txt, make_docs.py   (copied from 0.13, then extended)
  tests/
    conftest.py, fakes.py, samples.py
    test_parsers.py, test_passages.py, test_db.py, test_indexer.py, test_models.py,
    test_search.py, test_quote.py, test_engine.py, test_evals.py
apps/homedocs/server/tools/
  fetch_models.py    downloads pinned model files into ~/.cache/homedocs-dev/models
    export_onnx.py   exports a model without an ONNX file (run in a throwaway env with torch)
```

---

### Task 1: The package, and reading files (ported)

**Files:**
- Create: `apps/homedocs/server/pyproject.toml`, `homedocs_server/__init__.py`, `config.py`, `parsers.py`,
  `pdf_layout.py`, `passages.py`
- Create: `apps/homedocs/server/tests/conftest.py`, `samples.py`, `test_parsers.py`, `test_passages.py`
- Modify: `pyproject.toml` (root): workspace member, `testpaths`, isort `known-first-party`

**Interfaces:**
- Produces: `parsers.read(path: Path) -> Doc`, `parsers.ReadError`; `Doc(text: str, pages: list[int],
  headings: list[tuple[int, int, str]])` as in 0.13; `passages.split(doc: Doc) -> list[Passage]` with
  `Passage(text, start, end, page_from, page_to, heading)` as 0.13; `config.FILE_TYPES`, `MAX_FILE_MB`,
  `PASSAGE_WORDS=60`, `OVERLAP_WORDS=15`, `MIN_PASSAGE_WORDS=30`, `MIN_SECTION_WORDS=20`, `MAX_PASSAGE_CHARS=3000`.

- [ ] **Step 1:** Copy 0.13's `tests/samples.py`, `tests/test_parsers.py`, `tests/test_passages.py` from
  `~/dev/homedocs` (commit `1e1c1e2`) into `apps/homedocs/server/tests/`, imports changed to `homedocs_server`.
  `conftest.py` starts with only a `docs` fixture (the sample files in `tmp_path`, as 0.13's).
- [ ] **Step 2:** Run `uv run pytest apps/homedocs/server/tests -q`. Expected: FAIL, `homedocs_server` missing.
- [ ] **Step 3:** Create `pyproject.toml` (name `homedocs-server`, AGPL-3.0-or-later, Python ≥3.13; deps
  `home-core`, `fastapi>=0.115`, `numpy==2.5.4`, `onnxruntime==1.32.0` (as homepix), `pypdfium2`, `tokenizers`,
  each pinned to today's release with a comment saying why). Copy `parsers.py`, `pdf_layout.py`, `passages.py`
  unchanged apart from imports; `config.py` holds only the reading and splitting values above for now. Add
  the member to the root workspace and `testpaths`, then `uv sync`.
- [ ] **Step 4:** Run `uv run pytest apps/homedocs/server/tests -q && uv run ruff check .`. Expected: PASS.
- [ ] **Step 5:** Commit: `homedocs: the server package, reading and splitting files (from 0.13)`.

### Task 2: The database and the indexer (ported, explicit paths)

**Files:**
- Create: `homedocs_server/db.py`, `store.py` (passages and FTS part), `indexer.py`
- Test: `tests/test_db.py`, `tests/test_indexer.py` (0.13's indexer tests, adapted)

**Interfaces:**
- Produces: `Library(data_dir: Path)` with `.db: sqlite3.Connection` (WAL, `row_factory=sqlite3.Row`,
  `user_version=1`) and `.close()`; tables `files`, `chunks`, `chunks_fts` (+ view `chunk_search`) as 0.13,
  plus `dense(chunk_id, model, digest, vec BLOB)`, `sparse_terms(chunk_id, model, digest, terms BLOB)`
  (terms: packed `uint32` token ids then `float16` weights). A database with a newer `user_version` raises
  `DatabaseVersionError`.
- Produces: `store.save_passages(db, file_id, passages)`, `drop_file`, `rename_file`, `passages_of`,
  `keyword_search(db, text, limit) -> list[Row]` (rows: `id, file_id, text, heading, page_from, rank`),
  `query_words(text) -> list[str]`, `digest(text) -> bytes` (as 0.13).
- Produces: `indexer.index_pass(lib: Library, folders: list[str], left_out: list[str], should_stop=…,
  report=…) -> dict` (counts: `added, changed, moved, removed, failed, skipped`), behaviour as 0.13
  (ARCHITECTURE.md "Indexing" steps 0–7, offline folders kept).

- [ ] **Step 1:** Write `test_db.py`: a new library has every table and `user_version == 1`; one with
  `user_version = 2` raises `DatabaseVersionError`. Port 0.13's `test_indexer.py` to `index_pass(lib, [folder], [])`,
  keeping its cases (unchanged skipped, touched-identical restored, a move keeps its passages, removed file
  dropped, unplugged folder marked offline, scanned PDF failed with a reason, over-size skipped, hidden and `~$`
  files ignored, left-out ignored). Add: **a password-protected PDF and an empty-text PDF are both `failed`
  with a reason and the pass still indexes the next file** (Review Focus 2).
- [ ] **Step 2:** Run them. Expected: FAIL (no module).
- [ ] **Step 3:** Port `db.py` as `Library` (fresh schema only: no `UPGRADES`, no backups, no 0.13 data),
  `store.py`'s passage half and `indexer.py`'s `scan`, `file_hash`, `index_pass`, with the folders and
  left-out list as arguments and the database from `lib`. The lock file goes in `lib`'s data folder.
- [ ] **Step 4:** Run the tests and ruff. Expected: PASS.
- [ ] **Step 5:** Commit: `homedocs: the library database and the indexer (from 0.13)`.

### Task 3: The models: specs, loaders and fakes

**Files:**
- Create: `homedocs_server/models.py`, `tests/fakes.py`, `tests/test_models.py`
- Create: `apps/homedocs/server/tools/fetch_models.py`, `apps/homedocs/server/tools/export_onnx.py`

**Interfaces:**
- Produces: `ModelSpec(key: str, role: Literal["dense","sparse","rerank","marker"], repo: str, revision: str,
  files: dict[str, str]  # path → sha256, onnx: str, query_prefix: str = "", pooling: Literal["cls","mean","last"]
  = "cls", max_tokens: int = 512, licence: str)`; `CANDIDATES: dict[str, ModelSpec]`; `models_dir() -> Path`
  (`$HOMEDOCS_MODELS` or `~/.cache/homedocs-dev/models`); `threads(share: float) -> int`.
- Produces the four interfaces the rest uses (and the fakes implement):
  - `Embedder.embed(texts: list[str]) -> np.ndarray` (n × dim, float32, normalized); `.embed_question(q) ->
    np.ndarray`; `.key: str`; `.dim: int`
  - `SparseEncoder.encode(texts: list[str]) -> list[dict[int, float]]` (passage side); `.query(q: str) ->
    dict[int, float]` (tokenizer lookup with the model's idf weights, no model run); `.key`
  - `Reranker.score(question: str, passages: list[str]) -> list[float]`
  - `Marker.mark(question: str, passages: list[str]) -> list[list[tuple[int, int, float]]]` (per passage,
    character spans with a score)
- `load(spec: ModelSpec)` returns the right class; loads `onnx` with ONNX Runtime and `tokenizer.json` with
  `tokenizers`.

Starting candidates in `CANDIDATES` (revision and sha256 filled in by `fetch_models.py --pin` from the Hub):
dense `arctic-xs` (0.13's), `arctic-s`, `arctic-m-v2`, `gte-modernbert`, `qwen3-emb-0.6b` (onnx-community),
`granite-r2-small`, `granite-r2`; sparse `os-doc-v3-gte`, `os-doc-v3-distill`; rerank `minilm-l6` (0.13's),
`gte-reranker-modernbert`, `granite-reranker-r2`; marker `verbatim-modernbert-v2`. Each `int8` ONNX where the
repo has one, plus full precision for comparison. Repos without ONNX (granite, opensearch sparse, verbatim)
are exported by `export_onnx.py` (`uv run --no-project --with torch --with transformers --with
optimum[onnxruntime] apps/homedocs/server/tools/export_onnx.py <key>`, into `models_dir()`), their sha256 recorded.

- [ ] **Step 1:** Write `test_models.py`: each fake satisfies its interface (shapes, normalized rows, spans
  inside the passage); `ModelSpec` for every candidate has a licence in `{"apache-2.0", "mit"}`; `load()` of a
  spec whose files are missing raises `ModelMissing`; a real-model test per role (`pytest.mark.skipif` the
  files aren't in `models_dir()`): `arctic-xs` gives cosine > 0.5 for "monthly rent" vs "Rent is due each
  month", < 0.3 vs "The dishwasher's filter"; the sparse encoder gives "wages" a weight when encoding "Wages,
  tips, other compensation" and gives the query "income" a nonzero overlap with it; the marker's span for
  "How much is my monthly rent?" over "Monthly rent is $1,850, due on the 1st." contains `$1,850`.
- [ ] **Step 2:** Run it. Expected: FAIL.
- [ ] **Step 3:** Write `models.py` and the fakes (`FakeEmbedder`, `FakeReranker` from 0.13; `FakeSparse`:
  each word's crc32 as its id, weight 1, plus the words of a small synonym table, e.g. `income→wages`;
  `FakeMarker`: the span of the passage sentence sharing most words with the question). Pooling and
  prefixes follow each model card; the sparse encoder's passage side is `max over tokens of log(1 + relu(logits))`
  over the vocabulary, keeping weights ≥ `SPARSE_MIN_WEIGHT` (config, start 0.05); the marker's input format
  and label mapping follow its model card. Write `fetch_models.py` (download a spec's files with `urllib`,
  resumable, sha256-checked; `--pin` records revision and sha256) and `export_onnx.py`.
- [ ] **Step 4:** Run `fetch_models.py` for every candidate and `export_onnx.py` for the ones without ONNX, then
  the tests (the real-model ones now run). Expected: PASS. If a candidate won't export or load, drop it from
  `CANDIDATES` with a one-line comment saying why.
- [ ] **Step 5:** Commit: `homedocs: model specs, ONNX loaders and fakes; the candidates pinned`.

### Task 4: Vectors and sparse terms at indexing time

**Files:**
- Modify: `homedocs_server/store.py`, `indexer.py`, `config.py`
- Test: `tests/test_indexer.py`

**Interfaces:**
- Consumes: `Embedder`, `SparseEncoder` (Task 3); `Library` (Task 2).
- Produces: `indexer.dense_pass(lib, embedder, should_stop=…, report=…) -> int` and
  `indexer.sparse_pass(lib, encoder, …) -> int` (passages done); each passage's model text is
  `store.model_text(name, heading, text)` (`file name > heading` then the text, as 0.13's `embed_text`);
  a passage whose `digest(model_text)` already has a row for that model reuses it; rows of other models are
  kept (the eval switches between them). `config.EMBED_BATCH=8`, `FETCH=512`.
- Produces: `store.DenseIndex.load(db, model, dim, int8: bool)` with `.search(vec, k) -> list[tuple[int, float]]`
  (one matrix product; `int8` stores rows scaled per row, scored in float32 per block), `.append(ids, vecs)`;
  `store.SparseIndex.load(db, model)` with `.search(query: dict[int, float], k) -> list[tuple[int, float]]`
  (dot product over an inverted index: term id → `(chunk ids: np.int32, weights: np.float16)` arrays).

- [ ] **Step 1:** Tests: after `index_pass` + `dense_pass` with the fake, every passage has a vector; two
  files with the same text get **one** model run (count the fake's calls) and the same vector (Review Focus 4);
  `sparse_pass` the same; `DenseIndex` int8 gives the same top 5 as float32 on 200 fake vectors;
  `SparseIndex.search({id("income")})` finds the W-2 sample passage through the fake's synonym.
- [ ] **Step 2:** Run. Expected: FAIL.
- [ ] **Step 3:** Implement as the interfaces say.
- [ ] **Step 4:** Run tests and ruff. Expected: PASS.
- [ ] **Step 5:** Commit: `homedocs: vectors and expanded words while indexing, reused for copies`.

### Task 5: Search: three searches, fused and re-ranked

**Files:**
- Create: `homedocs_server/search.py`; Modify: `config.py`
- Test: `tests/test_search.py`

**Interfaces:**
- Consumes: `keyword_search`, `DenseIndex`, `SparseIndex`, the models.
- Produces: `Searcher(lib, embedder|None, sparse|None, reranker|None)`, `.refresh()` (reloads the indexes),
  `.search(question: str) -> Found`; `Found(question, results: list[Result], timings: dict[str, float])`;
  `Result(chunk_id, file_id, path, name, text, start, end, page_from, heading, score: float, rerank: float|None)`.
- Config (starting values, tuned by the eval): `KEYWORD_CANDIDATES=50`, `DENSE_CANDIDATES=50`,
  `SPARSE_CANDIDATES=50`, `RRF_K=60`, `WEIGHT_KEYWORD=1.0`, `WEIGHT_DENSE=1.0`, `WEIGHT_SPARSE=1.0`,
  `RERANK_CANDIDATES=20` (N), `RERANK_BLEND=1.0`, `RERANK_MAX_TOKENS=256`.
- Fusion: `score(c) = Σ_list weight_list / (RRF_K + place_list(c))`; re-rank blend as 0.13
  (`fuse(reranked, merged·RERANK_BLEND)`); identical passage text shown once (Review Focus 4).

- [ ] **Step 1:** Port 0.13's `test_search.py` cases, plus: "What did I make last year?" over the sample
  W-2 and lease finds the W-2 first **only through the sparse list** (keyword finds nothing; with
  `WEIGHT_SPARSE=0` it isn't first); with no models at all, search is keyword-only and still returns results;
  an empty library returns `Found` with no results (Review Focus 5); `timings` has `keyword, dense, sparse,
  rerank`.
- [ ] **Step 2:** Run. Expected: FAIL.
- [ ] **Step 3:** Implement. The three searches run one after another (each is milliseconds; threads are
  for the re-ranker, whose ONNX session uses `threads(1.0)` at question time).
- [ ] **Step 4:** Run tests and ruff. Expected: PASS.
- [ ] **Step 5:** Commit: `homedocs: keyword, meaning and expanded-word search, fused and re-ranked`.

### Task 6: The quoted answer

**Files:**
- Create: `homedocs_server/quote.py`; Modify: `config.py`
- Test: `tests/test_quote.py`

**Interfaces:**
- Consumes: `Found` (Task 5), `Marker` (Task 3).
- Produces: `answer(found: Found, marker: Marker|None) -> QuotedAnswer`;
  `QuotedAnswer(status: Literal["answered","not_found","empty"], pieces: list[Piece], closest: list[Result],
  timings: dict[str, float])`; `Piece(result: Result, phrase: tuple[int, int], sentence: tuple[int, int],
  score: float)`, offsets in the **file's** text (passage `start` + offset in the passage).
- Config: `MARK_PASSAGES=5` (K), `MARK_MIN=0.5` (a span's score to count), `NOT_FOUND_RERANK` (start: none;
  tuned by the eval), `MAX_PIECES=3`, `SHOW_CLOSEST=3`.
- Rules: mark the top K; keep spans ≥ `MARK_MIN`, best first, at most `MAX_PIECES`, one per passage, from
  different sentences; a piece's sentence is the passage sentence(s) the span lies in (0.13's sentence
  splitting); no span kept, or the best re-rank score under `NOT_FOUND_RERANK` → `not_found` with the top
  `SHOW_CLOSEST` as `closest`; no results at all → `empty`. Without a marker (baseline) the piece is the top
  passage's sentence with the most question words, phrase = sentence.

- [ ] **Step 1:** Tests: the rent sample gives `answered` with `text[phrase] == "$1,850"` (with `FakeMarker`
  marking it); every piece satisfies `file_text[p.phrase[0]:p.phrase[1]]` is inside
  `file_text[p.sentence[0]:p.sentence[1]]`; a span the marker returns across the passage's end is clipped to
  the passage (Review Focus 3); a span starting inside a multi-byte character (a passage with "café — $5")
  still slices to whole characters; a question with no matching words and low scores gives `not_found` with
  3 closest (Review Focus 1); an empty `Found` gives `empty`; two answering passages from two files give two
  pieces.
- [ ] **Step 2:** Run. Expected: FAIL.
- [ ] **Step 3:** Implement.
- [ ] **Step 4:** Run tests and ruff. Expected: PASS.
- [ ] **Step 5:** Commit: `homedocs: the quoted answer, and "your documents don't say"`.

### Task 7: The engine and its one route

**Files:**
- Create: `homedocs_server/engine.py`, `api.py`
- Test: `tests/test_engine.py`

**Interfaces:**
- Produces: `Engine(data_dir: Path, folders: list[str], left_out: list[str] = [], choice: dict[str, str] | None
  = None)` (role → candidate key; `None` = the defaults in `config.CHOSEN`), `.index() -> dict` (index, dense,
  sparse passes), `.ask(question: str) -> QuotedAnswer` (thread-safe; models loaded once), `.close()`.
  Missing model files → that role is `None` and `ask` still answers (keyword-only at worst).
- Produces: `api.create_app(engine) -> FastAPI` with `POST /api/ask {question}` → `{status, pieces: [{file,
  path, page, heading, phrase, sentence, passage, phrase_at: [s,e], sentence_at: [s,e]}], closest: [...],
  timings}` (`phrase`, `sentence`, `passage` are the text slices).

- [ ] **Step 1:** Tests with fakes and the sample folder: `index()` then `ask("How much is my monthly
  rent?")` answers with "$1,850"; the route returns the same as JSON and `phrase` equals the file's slice;
  an Engine whose models dir is empty answers keyword-only (Review Focus 5); two threads asking at once both
  get answers.
- [ ] **Step 2:** Run. Expected: FAIL.
- [ ] **Step 3:** Implement.
- [ ] **Step 4:** Run tests and ruff. Expected: PASS.
- [ ] **Step 5:** Commit: `homedocs: the engine, and POST /api/ask`.

### Task 8: The eval, ported and rescored

**Files:**
- Create: `homedocs_server/evals/` (`__main__.py`, `run.py`, `report.py`), copy `questions.jsonl`,
  `sources.json`, `household/`, `make_docs.py` from 0.13
- Test: `tests/test_evals.py`

**Interfaces:**
- Consumes: `Engine`.
- Produces: `python -m homedocs_server.evals [--held-back] [--only TYPE] [--set NAME=VALUE ...]
  [--choose ROLE=KEY ...] [--fake] [--set-name NAME]`; documents built into `~/.cache/homedocs-dev/evals/docs`
  (government PDFs fetched and sha256-checked as 0.13), the index into
  `~/.cache/homedocs-dev/evals/index-<key>` (key: documents + splitting config + the chosen models), results to
  `~/.cache/homedocs-dev/evals/results-<time>.json`.
- Per question, blamed on the first step that loses it: **split** (each needed quote whole in one passage),
  **found** (every needed passage among the N re-ranked), **marked** (among the K marked), **quoted right**
  (the pieces' phrases + sentences state every `facts` pattern, 0.13's `right_answer` over the joined text),
  and for `notfound` questions: right when status is `not_found`.
- Report: right / wrong-as-answer (an `answered` status that isn't right) / not-found right, per type and per
  step; time to quote median and slowest (after one warm-up question); search, rerank and mark time; indexing
  passages per second per role; memory (peak RSS). Calc and two-document questions are scored on whether
  their pieces hold every fact needed for the sum (the total is slice 3's).
- **Comparison with 0.13:** on the 57 held-back questions that exist today, against 0.13's published 43 right
  and 12 wrong (README of `~/dev/homedocs`); questions added later are reported apart.

- [ ] **Step 1:** Tests (`--fake`, a few household questions): a run produces every report line; a quote
  missing from its document fails `check_quotes` before any question runs; a question whose needed passage
  isn't found is blamed on `found`; the not-found scoring counts `not_found` as right for a `notfound` question
  and `answered` as wrong.
- [ ] **Step 2:** Run. Expected: FAIL.
- [ ] **Step 3:** Port 0.13's `evals.py` into the three files, rescored as above.
- [ ] **Step 4:** Run the tests, then the real eval with 0.13's model pair (`--choose dense=arctic-xs
  rerank=minilm-l6`, no sparse, no marker) on the tuning set. Expected: it runs to the end; save the numbers
  as the baseline row.
- [ ] **Step 5:** Commit: `homedocs: the eval, scoring quotes, steps and time`.

### Task 9: More questions, FinanceBench, and the scale fixture

**Files:**
- Modify: `evals/questions.jsonl`; Create: `evals/financebench.py`, `evals/scale.py`
- Test: `tests/test_evals.py`

**Interfaces:**
- Produces: `python -m homedocs_server.evals --financebench` (indexes `~/.cache/homedocs-dev/financebench/pdfs`,
  asks its 150 questions; **found** = a piece or one of the N passages is on an evidence page of the evidence
  document; reports found, time to quote, indexing speed; answers aren't scored: most are computed);
  `python -m homedocs_server.evals --scale` (builds once into `~/.cache/homedocs-dev/scale`: 620,000 synthetic
  passages of generated English (a fixed word list and templates, seeded), with dense vectors and sparse terms
  from fast synthetic generators at the chosen models' dims and term counts; then times keyword, dense
  (float32 and int8), sparse searches and the whole `ask` with the real re-ranker and marker over 20 eval
  questions, and reports peak memory).
- New questions (generic names; each with `needs` quotes checked against the documents): **20 `notfound`**
  questions with a look-alike nearby (another appliance's warranty, a policy the household doesn't have),
  **20 `general`** (everyday words: "Who do I call when my car won't start on the highway?"), about 30% of
  each `held_back: true`. Written into new household text where a document must change, never altering an
  existing quote.

- [ ] **Step 1:** Tests: `financebench.load()` reads the jsonl's `question`, `doc_name`, `evidence[].evidence_page_num`
  on a two-line fixture; `scale.build(n=2000)` makes a library the Engine can ask in under a second with
  fakes.
- [ ] **Step 2:** Run. Expected: FAIL.
- [ ] **Step 3:** Implement; write the 40 questions; run `check_quotes`.
- [ ] **Step 4:** Run the tests; run `--financebench` and `--scale` once with the baseline models. Expected:
  both finish; numbers saved.
- [ ] **Step 5:** Commit: `homedocs: 40 more questions, FinanceBench and a 620,000-passage speed fixture`.

### Task 10: The bake-off

Not test-first: this task is measurement. Each run's numbers go in `docs/apps/homedocs/BAKEOFF.md` (a table
per role: candidate, tuning right / wrong, found, time to quote median / slowest, indexing passages/s, memory).

- [ ] **Step 1: Dense.** With the baseline re-ranker and no sparse/marker, run every dense candidate (int8 and
  full) on the tuning set with `--search` (search steps only) and on FinanceBench found. Keep the quickest
  among those with the best found; note any slower-but-better one for the owner.
- [ ] **Step 2: Sparse.** With the chosen dense, add each sparse candidate; tune `WEIGHT_SPARSE`
  (0, 0.5, 1, 2) and `SPARSE_MIN_WEIGHT`. Kept only if found improves, above all on `general` questions.
- [ ] **Step 3: Re-ranker.** Each candidate × `RERANK_CANDIDATES` ∈ {10, 20, 30} × `RERANK_MAX_TOKENS`.
- [ ] **Step 4: Passages.** `PASSAGE_WORDS` ∈ {60, 100, 150} with the chosen models (re-index each).
- [ ] **Step 5: Marker.** The marker against the baseline (best sentence, no marker); `MARK_PASSAGES` ∈
  {1, 3, 5}; `MARK_MIN`; then `NOT_FOUND_RERANK` swept for the best right − wrong − missed not-found.
- [ ] **Step 6: Scale.** `--scale` with the winners: int8 vs float32 dense, and an approximate index only if
  exact search at 620,000 takes more than 100 ms.
- [ ] **Step 7:** Set `config.CHOSEN` and the tuned values; run the **held-back** set once. Record it in
  `BAKEOFF.md` and compare with 0.13's 43/57 right, 12 wrong.
- [ ] **Step 8:** Commit: `homedocs: the bake-off; the chosen models and settings`.

### Task 11: The docs

**Files:**
- Create: `docs/adr/0026-homedocs-quoted-answers.md` (the answer is the documents' own words; the written answer
  second; three searches; models chosen by the eval; the bake-off's result)
- Modify: `docs/ARCHITECTURE.md` (homedocs' engine and data), `docs/apps/homedocs/REQUIREMENTS.md` (from 0.13's,
  updated to the design: quotes, speed aim, English only), `docs/GLOSSARY.md` (quote, piece, marker, expanded
  words, bake-off), `CLAUDE.md` (running and testing homedocs: `uv run python -m homedocs_server.evals …`,
  `apps/homedocs/server/tools/fetch_models.py`), `docs/TODO.md`, `docs/SESSION-LOG.md`, `docs/ROADMAP.md`

- [ ] **Step 1:** Write them; the numbers from `BAKEOFF.md`.
- [ ] **Step 2:** `uv run pytest -q && uv run ruff check . && pnpm lint`. Expected: PASS.
- [ ] **Step 3:** Commit: `homedocs: docs for the engine`.

Then the owner looks at the bake-off table (and any slower-but-more-accurate trade-off) before the PR.
