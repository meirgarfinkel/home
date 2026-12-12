# HomeDocs slice 3: the written answer and follow-ups — Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** After today's quotes, HomeDocs splits a question with several parts and quotes each part. It also lists what the documents say for "tell me about …" questions (by document, at once), streams a checked written answer or summary, and keeps follow-ups in one conversation.

**Architecture:** A local chat model runs in llama.cpp's own `llama-server`, a child process on 127.0.0.1 that the app starts on first use. `POST /api/ask` still returns the quotes in under 2 s, now with the "tell me about" list when a rule spots one, and with follow-up context. A new `POST /api/more` streams server-sent events: extra quotes per part, the list (when the model spots it), the written answer's words, then the checked answer. The written answer is 0.13's prompt, `tidy`, `fix_sums` and sentence check, ported.

**Tech Stack:** Python 3.13 / FastAPI (StreamingResponse, stdlib `http.client` to llama-server, no new Python dependency), llama.cpp release builds (pinned, sha256), React + `@home/design`, Vitest, Playwright, pytest.

**Spec:** `docs/superpowers/specs/2026-12-12-homedocs-written-answer-design.md` (with `docs/superpowers/specs/2026-12-08-homedocs-design.md` for the written answer's original terms)

## Global Constraints

- The quotes for the whole question stay under 2 s; nothing in `/api/ask` waits on the chat model.
- Written answer: first word ≤ 5 s after the question for an ordinary question, then ≥ 10 words a second; summaries measured and reported, no target.
- About 3 GB in use with every model loaded, chat model included; 8 GB computer, CPU only, no GPU.
- The written answer reads only quoted passages (and, for a follow-up, the earlier questions); no outside knowledge.
- Every sum the answer writes is worked out by the app (`fix_sums`) before it reaches the page.
- Labelled on the page as worked out from the quotes; never replaces or hides the quotes.
- llama-server listens on 127.0.0.1 only, on a free port; never reachable from other devices.
- Made-up names only in tests, docs and eval documents ("Ann Lee", "Sam Lee", "Jo Lee").
- No hover tooltips; information is visible text.
- Models pinned by commit and sha256, Apache 2.0 or MIT only (models.json's rule); llama.cpp is MIT.
- CI has no llama.cpp: tests use a fake chat model and a fake llama-server script.

## Review Focus

1. **A new question while the answer streams:** the old stream stops at once (the model told to stop, the page drops late events); the new quotes aren't held up by the old model call. Test: `test_more_stops_when_a_new_question_comes` (Task 4) and the page test `a new question drops the old stream` (Task 6).
2. **llama-server missing, crashing or slow to start:** the quotes still work; `/api/more` sends one `off` event with a plain reason and the page shows it in a line. Test: `test_more_says_off_without_a_chat_model` and `test_server_that_dies_is_off` (Tasks 1, 4).
3. **The model returns broken JSON when splitting:** treated as one part, not "tell me about"; never an error. Test: `test_understand_survives_bad_json` (Task 3).
4. **"Tell me about" a subject the documents don't mention:** the list is empty, and the page says "Your documents don't say anything about <subject>." with no summary call. Test: `test_about_nothing_found` (Task 4).
5. **A follow-up with no earlier question (history empty) or a long conversation:** only the last 3 questions are sent as context; an empty history is an ordinary question. Test: `test_history_is_cut_to_three` (Task 4).

---

### Task 1: The chat runner (llama-server as a child process)

**Files:**
- Create: `apps/homedocs/server/homedocs_server/chat.py`
- Create: `apps/homedocs/server/homedocs_server/llama.json` (the pinned llama.cpp release: tag, and per platform `ubuntu-x64`, `win-cpu-x64`, `macos-arm64`, `macos-x64` the asset URL and sha256)
- Create: `apps/homedocs/server/tools/fetch_llama.py`
- Modify: `apps/homedocs/server/homedocs_server/models.json` (a candidate `qwen3.5-2b-q4km`, role `chat`, repo `unsloth/Qwen3.5-2B-GGUF`, revision `f6d5376be1edb4d416d56da11e5397a961aca8ae`, files `{"Qwen3.5-2B-Q4_K_M.gguf": <sha256>}`, `onnx` = that file name: "the file run"; licence apache-2.0)
- Modify: `apps/homedocs/server/homedocs_server/models.py` (Role gains `"chat"`; `load()` refuses `chat`, which `chat.py` runs)
- Modify: `apps/homedocs/server/tests/fakes.py` (`FakeChat`)
- Create: `apps/homedocs/server/tests/fake_llama_server.py` (a stdlib HTTP server answering `/health` and streaming `/v1/chat/completions` from a canned reply; `--die-after N` exits mid-stream; `--slow-start S`)
- Test: `apps/homedocs/server/tests/test_chat.py`

**Interfaces:**
- Produces: `class Chat(Protocol): def stream(self, system: str, user: str, max_tokens: int, should_stop: Callable[[], bool]) -> Iterator[str]; def stop(self) -> None; def close(self) -> None`
- Produces: `class ChatOff(RuntimeError)` (its message is the plain reason shown on the page)
- Produces: `class LlamaServer(Chat)`: `__init__(self, model_file: Path, executable: Path | None = None, threads: int | None = None, context: int = 8192, start_timeout: float = 60.0)`. It starts lazily on the first `stream()`; `executable` None means `find_llama_server()`.
- Produces: `find_llama_server() -> Path | None`: the bundle's `llama/` folder beside the executable (`sys._MEIPASS`), then `$HOMEDOCS_LLAMA`, then `~/.cache/homedocs-dev/llama/<platform>/`.
- Produces: `FakeChat(replies: list[str] | Callable[[str, str], str], delay: float = 0.0)`, which yields its reply a word at a time, records `.calls` as `(system, user)` pairs, and honours `should_stop` and `stop()`.

- [ ] **Step 1: Write the failing tests** in `test_chat.py`:
  - `test_streams_the_reply_in_pieces`: a LlamaServer on `fake_llama_server.py` (run with `sys.executable` as the executable through a small wrapper argument list) with reply `"Three people."` yields pieces whose join is `"Three people."`.
  - `test_starts_once_and_reuses`: two `stream()` calls leave one child process (the fake writes its pid file once).
  - `test_stop_ends_the_stream`: `should_stop` flipping after the first piece ends the iteration within 1 s, with fewer pieces than the reply.
  - `test_server_that_dies_is_off`: `--die-after 1` raises `ChatOff` with "The written answer stopped" in its message; the next `stream()` starts a new process.
  - `test_no_executable_is_off`: `executable=None` and nothing found raises `ChatOff("The written answer isn't installed with this copy of HomeDocs.")`.
  - `test_listens_on_localhost_only`: the child's argument list holds `--host 127.0.0.1`.
  - `test_close_ends_the_process`.
- [ ] **Step 2: Run them and watch them fail.** Run: `uv run pytest -q apps/homedocs/server/tests/test_chat.py`. Expected: FAIL (no module `homedocs_server.chat`).
- [ ] **Step 3: Write `chat.py`, `fake_llama_server.py`, `FakeChat`, the models.json and models.py changes.**
  - LlamaServer runs `[exe, "-m", model, "--host", "127.0.0.1", "--port", <free port>, "-t", threads, "-c", context, "--no-webui"]`, waits for `/health` 200 up to `start_timeout`, and streams with `http.client` and `"stream": true`.
  - It sends `[{"role":"system",...},{"role":"user",...}]` with `chat_template_kwargs: {"enable_thinking": false}`.
  - `stop()` closes the open response (llama-server stops generating when the connection drops).
  - The default `threads` is `models.threads()`.
- [ ] **Step 4: Write `tools/fetch_llama.py [--platform P]`.** It downloads and unzips the pinned asset into `~/.cache/homedocs-dev/llama/<platform>/` after checking its sha256, and exits non-zero on a mismatch. Fill `llama.json` from the release b11803 (0.13's pin) or a later one, with sha256 computed by the script's `--pin`. The chat model's sha256 is filled by the existing `tools/fetch_models.py --pin qwen3.5-2b-q4km`.
- [ ] **Step 5: Run the tests.** Run: `uv run pytest -q apps/homedocs/server/tests/test_chat.py apps/homedocs/server/tests/test_models.py`. Expected: PASS.
- [ ] **Step 6: Check it for real** (outside the sandbox). Run: `uv run python apps/homedocs/server/tools/fetch_llama.py && uv run python apps/homedocs/server/tools/fetch_models.py qwen3.5-2b-q4km`, then `uv run python -c` with a LlamaServer streaming a one-line reply. Expected: words print; the process ends on close.
- [ ] **Step 7: Commit** `chat.py`, `llama.json`, `fetch_llama.py`, `models.json`, `models.py`, `fakes.py`, `fake_llama_server.py`, `test_chat.py`: "homedocs: the chat model in llama.cpp's own server".

### Task 2: The written answer (prompt, tidy, sums, sentence check)

**Files:**
- Create: `apps/homedocs/server/homedocs_server/written.py`
- Modify: `apps/homedocs/server/homedocs_server/config.py` (`ANSWER_CHARS = 6000`, `ANSWER_TOKENS = 300`, `SUMMARY_CHARS = 12000`, `SUMMARY_TOKENS = 400`, `SUPPORT_WORDS = 0.6`, `SUPPORT_MEANING = 0.8`, `UNSUPPORTED = "mark"` (or `"drop"`). Use 0.13's values where it had them (read `~/dev/homedocs/homedocs/core/config.py`); these numbers are the starting points)
- Test: `apps/homedocs/server/tests/test_written.py`

**Interfaces:**
- Consumes: `Chat`, `ChatOff` (Task 1); `search.Result`; `quote.sentences`
- Produces: `NOT_FOUND = "Not in your files."`; `fix_sums(text: str) -> str`; `tidy(text: str) -> str`; `is_not_found(text: str) -> bool` (all ported from `~/dev/homedocs/homedocs/core/answer.py`, comments kept)
- Produces: `prompt(question: str, passages: list[Result], history: list[str], parts: list[str], summary: bool) -> tuple[str, str]`, returning `(system, user)`.
  - The system text is 0.13's `INSTRUCTIONS` for an answer.
  - For a summary: "Summarise what the numbered passages say about {subject} in three to six short sentences, using only facts stated in them."
  - `parts` (more than one) adds "Answer each of these parts: …".
  - `history` adds "Earlier questions in this conversation: …".
- Produces: `@dataclass Backing: start: int; end: int; passage: int | None; span: tuple[int, int] | None; checked: bool`
- Produces: `find_sources(text: str, passages: list[Result], embedder, question: str) -> list[Backing]` (0.13's, ported)
- Produces: `write(chat: Chat, question: str, passages: list[Result], *, history: list[str] = [], parts: list[str] = [], summary: bool = False, embedder=None, should_stop=lambda: False, on_text=lambda text: None) -> Written | None` (None when stopped)
- Produces: `@dataclass Written: text: str; sentences: list[Backing]; passages: list[Result]; seconds: float; first_word: float`. With `UNSUPPORTED == "drop"`, the unbacked checked sentences are cut from `text` and `sentences`.

- [ ] **Step 1: Port the tests** for `fix_sums`, `tidy`, `is_not_found` and `find_sources` from `~/dev/homedocs/tests/test_answer.py` and `test_sources.py` (read only; copy the cases, with made-up names), and add:
  - `test_prompt_lists_the_parts`: parts `["how many people", "their ages"]` appear in the user text, numbered.
  - `test_prompt_summary_names_the_subject`.
  - `test_prompt_keeps_to_the_char_budget`: passages over `ANSWER_CHARS` are passed over as 0.13's `pick()` did; the best one is always read.
  - `test_write_fixes_the_sums_as_it_streams`: FakeChat reply `"$300 + $420 = $460."` makes `on_text`'s last call and `Written.text` read `$720`.
  - `test_write_marks_an_unbacked_sentence`: a reply of two sentences, one in a passage and one not, gives `sentences[1].passage is None and sentences[1].checked`.
  - `test_write_drops_when_set`: with `UNSUPPORTED="drop"`, the unbacked sentence is gone.
  - `test_write_stopped_returns_none`.
- [ ] **Step 2: Run them; they fail.** Run: `uv run pytest -q apps/homedocs/server/tests/test_written.py`. Expected: FAIL (no module).
- [ ] **Step 3: Write `written.py`** by porting 0.13's `answer.py` functions named above. `write()` is 0.13's `Answerer.answer` body, without the class, model loading or saving. It records `first_word` as the time of the first non-empty piece.
- [ ] **Step 4: Run them; they pass.** Same command. Expected: PASS.
- [ ] **Step 5: Commit** "homedocs: the written answer (0.13's prompt, sums and sentence check, ported)".

### Task 3: Understanding the question (parts, "tell me about")

**Files:**
- Create: `apps/homedocs/server/homedocs_server/understand.py`
- Test: `apps/homedocs/server/tests/test_understand.py`

**Interfaces:**
- Consumes: `Chat` (Task 1)
- Produces: `about_by_rule(question: str) -> str | None`. It returns the subject for "tell me about X", "what do my documents say about X", "everything about X", "what do I have on X" and "what do you know about X" (case-insensitive, trailing "?" and "." dropped), else None.
- Produces: `may_have_parts(question: str) -> bool`. True when the question has " and ", a comma, a ";", or more than one "?".
- Produces: `@dataclass Understood: parts: list[str]; about: str | None`. `parts` are standalone questions; one part means one question.
- Produces: `understand(chat: Chat, question: str, history: list[str], should_stop) -> Understood`. One model call returns JSON `{"parts": [...], "about": "..." | null}`; the parts are rewritten to stand alone using the history. The call is skipped (giving `Understood([question], about_by_rule(question))`) when there's no history and `not may_have_parts(question)` and the rule found nothing.

- [ ] **Step 1: Write the failing tests:**
  - `test_rule_finds_the_subject`: "Tell me about the Lee family?" gives "the Lee family"; "What's my rent?" gives None.
  - `test_short_question_skips_the_model`: FakeChat's `.calls` stays empty for "What's my rent?".
  - `test_splits_with_the_model`: FakeChat reply `{"parts":["How many people are in the Lee family?","What are their names?","What are their ages?"],"about":null}` gives three parts.
  - `test_followup_stands_alone`: with history `["How many people are in the Lee family?"]` and "and their ages?", the user text sent holds the history.
  - `test_understand_survives_bad_json`: the reply `"Sure! parts: ..."` gives `Understood([question], about_by_rule(question))`.
  - `test_understand_extracts_json_from_chatter`: the JSON inside other text or a ```json block is still read.
  - `test_more_than_four_parts_are_cut`: at most 4 parts are kept.
- [ ] **Step 2: Run them; they fail.** Run: `uv run pytest -q apps/homedocs/server/tests/test_understand.py`. Expected: FAIL.
- [ ] **Step 3: Write `understand.py`.** The system text asks for JSON only and gives one worked example (generic names). Use `max_tokens=200`.
- [ ] **Step 4: Run them; they pass.** Expected: PASS.
- [ ] **Step 5: Commit** "homedocs: a question's parts, and spotting tell me about".

### Task 4: The engine (about list, follow-ups, the streamed rest)

**Files:**
- Modify: `apps/homedocs/server/homedocs_server/search.py` (`Searcher.search(question, keep: int | None = None)`: re-rank `keep` candidates instead of `config.RERANK_CANDIDATES` when given)
- Modify: `apps/homedocs/server/homedocs_server/engine.py`
- Modify: `apps/homedocs/server/homedocs_server/config.py` (`ABOUT_PASSAGES = 30`, `HISTORY = 3`, `FOLLOWUP = "join"` (or `"keep"`), `CHOSEN["chat"] = "qwen3.5-2b-q4km"`)
- Test: `apps/homedocs/server/tests/test_engine.py` (added to)

**Interfaces:**
- Consumes: Tasks 1–3
- Produces: `@dataclass AboutList: subject: str; files: list[AboutFile]`. `@dataclass AboutFile: result: Result; lines: list[Piece]` holds a file's passages, best first, each line the passage's best sentence (marked by the marker against the subject; with no mark, the passage's first sentence). Files are ordered by their best passage's rank.
- Produces: `Engine.ask(question: str, history: list[Turn] | None = None) -> QuotedAnswer`.
  - `QuotedAnswer` gains `about: AboutList | None`. When `about_by_rule` matches, the list comes in the same call, and the status is "answered" when the list isn't empty.
  - `@dataclass Turn: question: str; passage_ids: list[int]`. Only the last `config.HISTORY` turns are used. With `FOLLOWUP == "join"`, the search question is the earlier questions joined with the new one. With `"keep"`, the earlier turns' passages join the candidates before re-ranking.
- Produces: `Engine.more(question: str, history: list[Turn], quoted: list[int], should_stop: Callable[[], bool]) -> Iterator[dict]`. It yields events in this order (a dict each):
  - `{"type": "part", "part": str, "pieces": [Piece...]}` for each part whose search's best passage isn't in `quoted`.
  - `{"type": "about", "list": AboutList}` when the model spotted "tell me about" and the rule didn't.
  - `{"type": "text", "text": str}` repeatedly as words arrive.
  - finally `{"type": "done", "written": Written}`, or `{"type": "off", "why": str}`, or `{"type": "nothing", "subject": str}` (an about list with no passages).
- Produces: `Engine.stop_writing() -> None`. It stops the stream in flight; `ask()` and `more()` call it first.
- Locking: `more()` takes `self._lock` only around each search and marking, never while the model writes.
- `Engine.chat` is created lazily from `CHOSEN["chat"]`'s spec when it's downloaded. `models={"chat": FakeChat(...)}` in tests uses the fake.

- [ ] **Step 1: Write the failing tests** (FakeEmbedder, FakeReranker, FakeMarker, FakeChat; the existing `samples.py` library plus one new sample document, `lee-family-emergency-card.txt`, which names Ann, Sam and Jo Lee with birth years):
  - `test_ask_spots_tell_me_about_by_rule`: `ask("Tell me about the Lee family")` gives `about.files`, with the emergency card first.
  - `test_about_nothing_found`: `more()` for "tell me about the Marsh boat" (FakeChat's understand reply gives about "the Marsh boat") yields `nothing` and no `text`, and FakeChat has only the understand call.
  - `test_more_quotes_each_missing_part`: three parts, one already quoted, gives two `part` events.
  - `test_more_streams_then_done`: the `text` events grow; `done.written.text` equals the last `text`.
  - `test_more_says_off_without_a_chat_model`: the engine has no chat, so the one event is `{"type": "off", "why": "The written answer isn't set up yet."}`.
  - `test_more_stops_when_a_new_question_comes`: FakeChat with `delay=0.05`, and `ask()` called from another thread mid-stream, ends the first `more()` without `done`; `ask()` returns within 2 s.
  - `test_history_is_cut_to_three`: five turns send only the last three questions (seen in FakeChat's calls).
  - `test_followup_join_searches_with_the_earlier_question` and `test_followup_keep_adds_the_earlier_passages`.
  - `test_search_keep_reranks_more` in `test_search.py`.
- [ ] **Step 2: Run them; they fail.** Run: `uv run pytest -q apps/homedocs/server/tests/test_engine.py apps/homedocs/server/tests/test_search.py`. Expected: FAIL.
- [ ] **Step 3: Implement** the `search.py` and `engine.py` changes. The written answer reads the quoted passages: the first answer's pieces plus every part's, in order. A summary reads the about list's passages within `SUMMARY_CHARS`.
- [ ] **Step 4: Run the homedocs suite.** Run: `uv run pytest -q apps/homedocs/server`. Expected: all pass.
- [ ] **Step 5: Commit** "homedocs: parts quoted, tell me about listed, and the written answer streamed (engine)".

### Task 5: The API (`/api/ask` with history, `/api/more` streamed)

**Files:**
- Modify: `apps/homedocs/server/homedocs_server/api.py`
- Test: `apps/homedocs/server/tests/test_routes.py` (added to)

**Interfaces:**
- Consumes: Task 4
- Produces: `POST /api/ask {question, history?: [{question, passage_ids}]}` → `{status, pieces, closest, about: {subject, files: [{file, file_id, page, offline, where, lines: [piece]}]} | null, passage_ids: [int], timings}`. `passage_ids` are the pieces' passages, for the next turn's history. Pieces gain `passage_id`.
- Produces: `POST /api/more {question, history, quoted: [int]}` → `text/event-stream`. Each event is `data: <json>\n\n` with the Task 4 event dicts serialised: a part's pieces as `_piece`; `done` as `{"type": "done", "text", "sentences": [{start, end, backed, checked, passage_id}], "seconds", "first_word"}`; the about list as above.
- Disconnect or a new request stops the model: the route runs `engine.more` on a worker thread feeding an `asyncio.Queue`, and stops when `await request.is_disconnected()` turns true.

- [ ] **Step 1: Write the failing tests:**
  - `test_ask_returns_about_and_passage_ids`.
  - `test_more_streams_events`: TestClient `stream("POST", "/api/more", ...)` reads `part`, then `text`, then `done`, in order.
  - `test_more_off_without_chat`.
  - `test_history_too_long_is_refused`: more than 20 turns or a question over 2000 characters gives 422.
- [ ] **Step 2: Run them; they fail.** Run: `uv run pytest -q apps/homedocs/server/tests/test_routes.py`. Expected: FAIL.
- [ ] **Step 3: Implement** in `api.py`, with pydantic models `Turn` and `More`.
- [ ] **Step 4: Run them; they pass.** Same command, then `uv run pytest -q apps/homedocs/server && uv run ruff check .`. Expected: PASS, clean.
- [ ] **Step 5: Commit** "homedocs: /api/more streams the rest of the answer".

### Task 6: The page (conversation, parts, list, written answer)

**Files:**
- Modify: `apps/homedocs/web/src/api.ts` (types: `About`, `Turn`, `MoreEvent`; `ask(question, history)`; `more(body, onEvent, signal): Promise<void>`, which reads the fetch body stream and splits on blank lines)
- Modify: `apps/homedocs/web/src/Ask.tsx`
- Create: `apps/homedocs/web/src/Written.tsx` (the written answer: label, text, each unbacked sentence marked)
- Create: `apps/homedocs/web/src/AboutList.tsx`
- Modify: `apps/homedocs/web/src/app.css`
- Test: `apps/homedocs/web/test/conversation.test.tsx`; `apps/homedocs/web/e2e/homedocs.spec.ts` (added to)

**Interfaces:**
- Consumes: Task 5's JSON.
- On the page:
  - The conversation is a list of turns, newest at the bottom, scrolled into view; the field stays under them.
  - "New conversation" (a plain text button, shown once there's a turn) empties it.
  - Each turn shows, in order:
    - the question;
    - the quotes as today;
    - each extra part's quotes under a small heading (the part's text);
    - the about list (each file's name as its `Source`, its lines under it);
    - "Your documents don't say anything about {subject}." for `nothing`;
    - the written answer under the label "Worked out from the quotes above" (for a summary: "Summary, worked out from the quotes below", placed above the list).
  - While the model works: "Writing…" as a muted status line. For `off`: the reason, as a muted line.
  - An unbacked sentence: in muted text, followed by " (not found in your documents)" as visible text (no tooltip).
  - The written answer is plain text (no Markdown).
  - A new question aborts the old stream (AbortController); events after abort are ignored.

- [ ] **Step 1: Write the failing Vitest tests** (a mocked `fetch` streaming canned events):
  - `shows the quotes, then the parts, then the written answer`.
  - `a summary sits above the list`.
  - `marks a sentence with nothing behind it`.
  - `shows the reason when the written answer is off`.
  - `a new question drops the old stream`.
  - `new conversation empties the page`.
  - `follow-up sends the earlier turns`: the second `ask` body holds the first question and its `passage_ids`.
- [ ] **Step 2: Run them; they fail.** Run: `pnpm --filter @home/homedocs-web test`. Expected: FAIL.
- [ ] **Step 3: Implement** `api.ts`, `Ask.tsx`, `Written.tsx`, `AboutList.tsx` and the CSS, using `@home/design` tokens only.
- [ ] **Step 4: Run them; they pass,** then `pnpm --filter @home/homedocs-web typecheck` and `pnpm lint`. Expected: PASS, clean.
- [ ] **Step 5: Browser test.** `serve_for_e2e.py` gets a FakeChat with canned replies. The e2e test asks a two-part question and sees both parts' quotes and the written answer. Run: `pnpm --filter @home/homedocs-web exec playwright test` (with `E2E_SKIP_BUILD=1` if a build watch runs). Expected: PASS. Take screenshots on desktop and phone sizes and look at them.
- [ ] **Step 6: Commit** "homedocs: the conversation page: parts, tell me about, the written answer".

### Task 7: The eval for written answers

**Files:**
- Create: `apps/homedocs/server/homedocs_server/evals/household/lee-family-emergency-card.txt`, `.../lee-family-school-form.txt`, `.../lee-family-dental-plan.txt` (made-up family facts spread over three documents: names, birth dates, school, dentist, allergies)
- Modify: `apps/homedocs/server/homedocs_server/evals/questions.jsonl` (new types: `parts`, with `needs` per part; `about`, with `"subject"` and the `needs` the list must hold; `followup`, with `"after": <id>`. About 12 each, a third held back)
- Modify: `apps/homedocs/server/homedocs_server/evals/run.py`, `report.py`, `__main__.py` (`--written`: runs `more()` after each `ask()`; scores right (every `facts` in the text), wrong-as-answer, sentences with a source, first word and words a second; for `about`, the list's recall of `needs` and the summary's sentences with a source)
- Test: `apps/homedocs/server/tests/test_evals.py` (added to)

**Interfaces:**
- Consumes: Tasks 4–5 (`Engine.more` events).
- Produces: `Outcome` gains `written: str`, `written_right: bool`, `written_wrong: bool`, `backed_share: float`, `first_word: float | None`, `words_per_second: float | None`, `about_recall: float | None`.

- [ ] **Step 1: Write the failing test** `test_written_plumbing_with_fakes`: `run(..., written=True, models=fakes with FakeChat)` on three questions (one per new type) gives an Outcome with those fields filled in. The report has "Written answer" and "Tell me about" sections.
- [ ] **Step 2: Run it; it fails.** Run: `uv run pytest -q apps/homedocs/server/tests/test_evals.py`. Expected: FAIL.
- [ ] **Step 3: Implement** the scoring and add the documents and questions. `check_quotes` must pass for every new `needs` quote.
- [ ] **Step 4: Run it; it passes,** and `uv run python -m homedocs_server.evals --fake --written`. Expected: PASS; a report prints.
- [ ] **Step 5: Commit** "homedocs: the eval scores written answers, parts, tell me about and follow-ups".

### Task 8: The bake-off (real models, measured)

**Files:**
- Modify: `apps/homedocs/server/homedocs_server/config.py` (the measured picks)
- Modify: `apps/homedocs/server/homedocs_server/models.json` (many `chat` candidates. The owner, 2026-12-12: "Don't be afraid to test a lot of models, look for accuracy and speed and size, I want a good fit for this and I don't want to just settle". Qwen3.5-2B Q4_K_M is the start. Then every small open chat model of the day under Apache 2.0/MIT that fits the 3 GB budget with the other models: several families (Qwen, Granite, SmolLM, Phi, Gemma if its licence allows, others found on the Hub), sizes from ~0.5B to ~4B, and more than one quantisation of the leaders (Q4_K_M, Q5_K_M, Q8_0). Expect 10 or more)
- Modify: `docs/apps/homedocs/BAKEOFF.md` (a "Written answer" section: the table)

- [ ] **Step 1:** For each chat candidate, run `uv run python -m homedocs_server.evals --written --choose chat=<key> --name <key>` on the tuning set. Record right, wrong, backed share, first word (median, slowest), words a second and peak memory (`/usr/bin/time -v` max RSS of the server plus llama-server).
- [ ] **Step 2:** On the best model, measure `--set UNSUPPORTED=drop` against `mark`, `--set FOLLOWUP=keep` against `join`, and `ABOUT_PASSAGES` at 20, 30 and 40. The pick is the quickest setting at the best accuracy. When a slower option is more accurate, put the trade-off to the owner with the table (the 2026-12-08 rule).
- [ ] **Step 3:** Run the held-back set once with the picks: `--held-back --written`. Report it against 0.13's 43 right and 12 wrong.
- [ ] **Step 4:** Check the first-word ≤ 5 s target and ≥ 10 words a second on this computer, and the quote time still under 2 s with an answer streaming (`ask()` back to back).
- [ ] **Step 5: Commit** config, models.json and BAKEOFF.md: "homedocs: the chat model and settings, chosen by the eval".

### Task 9: Packaging, first run, docs

**Files:**
- Modify: `apps/packaging/apps.json` (homedocs gains `"binaries": ["llama"]`), `apps/packaging/pyinstall.sh` (adds `~/.cache/homedocs-dev/llama/<platform>/` as `llama/` when the app lists it), `apps/packaging/build-bundle.sh`, `build-in-container.sh`, `build-mac.sh`, `build-windows.ps1` (run `fetch_llama.py --platform …` first), the CI release workflow if it calls these differently
- Modify: `apps/homedocs/server/homedocs_server/engine.py` (`chosen_specs()` includes the chat model, so the first run downloads it; nothing else changes in the download)
- Create: `docs/adr/0034-homedocs-chat-in-llama-server.md` (llama-server as a child process over 0.13's ctypes bindings: ready-made builds, streaming and stopping built in, a crash leaves the app up; 127.0.0.1 only)
- Modify: `docs/apps/homedocs/REQUIREMENTS.md` (slice 3 rows: done; new rows: several parts, tell me about), `docs/ARCHITECTURE.md` (the chat process), `docs/GLOSSARY.md` ("written answer", "tell me about list", "conversation"), `CLAUDE.md` (the running notes: `fetch_llama.py`; status), `docs/TODO.md`, `docs/SESSION-LOG.md`
- Test: `apps/homedocs/server/tests/test_engine.py` (`test_first_run_downloads_the_chat_model`)

- [ ] **Step 1: Write the failing test** `test_first_run_downloads_the_chat_model`: `chosen_specs()` keys include `CHOSEN["chat"]`. Run it: FAIL.
- [ ] **Step 2: Implement it; it passes.** Run: `uv run pytest -q apps/homedocs/server`. Expected: PASS.
- [ ] **Step 3: Build the bundle here.** Run: `apps/packaging/build-bundle.sh homedocs`. Start `apps/packaging/dist/homedocs/homedocs/homedocs` and ask a two-part question. Expected: the written answer streams, with llama-server running from the bundle's `llama/` folder. Quit; no llama-server is left running (`pgrep llama-server` is empty).
- [ ] **Step 4: Write the ADR and doc updates** listed above.
- [ ] **Step 5: Commit** "homedocs: the chat model's runner in the downloads, ADR 0034, docs".
- [ ] **Step 6:** Restart the owner's running HomeDocs from source (port 47260) with the new code and models, ready for the owner's check on the computer and the phone.
