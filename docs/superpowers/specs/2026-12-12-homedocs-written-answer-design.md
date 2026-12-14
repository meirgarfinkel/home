# HomeDocs slice 3: the written answer and follow-ups

Status: merged (PR #42, 2026-12-14), checked on the owner's computer and phone; plan in `docs/superpowers/plans/2026-12-12-homedocs-written-answer.md`.

Builds on `2026-12-08-homedocs-design.md` (the written answer and follow-ups, agreed then) and ADR 0026 (quotes
are the answer of record). This spec adds what the owner asked for on 2026-12-12: questions with several parts,
and "tell me about …" questions.

## Why

HomeDocs is meant to be "a better file system" (the owner): ask in your own words and get what your documents
say. Today one question gets at most 3 quotes from the 5 best passages, each picked against the whole question.
So:

- A question with several parts ("how many people are in the Lee family, what are their names and ages") gets
  one part quoted, usually not the others, and nothing counts.
- "Tell me about the Lee family" has no single answer to mark, so it gets "maybe" quotes or "your documents
  don't say", even when many documents mention them.

## What the person sees

1. **Under 2 s, as today: quotes for the whole question.** Unchanged: the answer of record, every word copied
   from the documents.
2. **Then, filling in over a few seconds (approach A, the owner's pick):**
   - **A question with several parts:** the chat model splits it. Each part not already answered by a quote is
     searched and quoted on its own; its quotes are added under the first ones, each under the part it answers.
   - **A written answer** streams in under the quotes, labelled as worked out from them. It covers every part.
     The app, not the model, does counting and sums and shows the working (0.13's `fix_sums`, ported). Each
     sentence is checked against the quotes.
3. **"Tell me about …"** (the owner's pick C, list A):
   - Right away: **what your documents say, grouped by document** (passport.pdf, lease.docx …): every passage
     that mentions the subject, best first, each line a quote you can open. No model needed for it.
   - Above it, streamed when ready: **a short summary**, each fact linked to its quote. Expected 20–40 s to
     its first word on the owner's computer (it reads ~30 passages, not 3); the list is there meanwhile.
4. **Follow-ups** ("and their ages?") continue the conversation: the earlier question is context for the
   search and for the written answer. The conversation lasts while the page is open; a new conversation button
   starts over.
5. A new question stops the written answer at once.

```
How many people are in the Lee family, and their names and ages?
  "…the Lee household: Ann, Sam and Jo…"          family-plan.pdf  ← under 2 s
  Ages
  "Ann Lee, born 1983"                              passport.pdf     ← a few seconds later
  Worked out from the quotes above
  Three people: Ann (43), Sam (45), Jo (12).                         ← streams in
```

## Goals

- The quotes for the whole question stay under 2 s; nothing in this slice delays them.
- Written answer, first word ≤ 5 s after the question for an ordinary question, then ≥ 10 words a second (the
  2026-12-08 targets); "tell me about" summaries are measured and reported, no target.
- The written answer is right at least as often as 0.13's on the held-back questions, with no more wrong
  answers (2026-12-08 spec), plus new questions: several parts, "tell me about", follow-up pairs.
- Within the 3 GB memory budget with every model loaded, on an 8 GB computer, CPU only.

## Non-goals

- Answers from outside the documents or the model's own knowledge.
- A model sorting the "tell me about" list into topics (the owner chose by document, for speed).
- Saved conversations or a history page (the conversation lasts while the page is open).
- Finding documents by name (held back: a Documents page later).

## Anti-goals

- The written answer replacing or hiding the quotes.
- A number in the written answer the app didn't work out from the quotes.
- The page waiting on the model before it shows anything.

## Approaches (for splitting a question)

- **A. Quotes first, then split** (chosen by the owner): today's quotes at once; the model then splits the
  question and spots "tell me about"; the missing parts are searched and quoted; then the written answer. Keeps
  today's speed and still answers every part.
- B. Split first: every part's quotes together and in order, but nothing on screen for 2–4 s.
- C. Split by rules (question marks, "and how many", commas): instant, but misses "names and ages" and can't
  spot "tell me about".

## The how (Claude's calls)

- **The chat model runs in llama.cpp's own server**, started by the app in the background on a local port,
  only for the app (bound to 127.0.0.1, never through the request gatekeeper to other devices). Its ready-made
  builds cover Linux, Windows and Mac; streaming and stopping are built in; a crash leaves the app working and
  the written answer off, with a plain line saying so. The packaging (ADR 0027, 0030, 0031) bundles it. A new ADR
  records this over 0.13's own `ctypes` bindings.
- **The model** is chosen by the eval, starting with Qwen3.5-2B (0.13's), downloaded with the others on the
  first run (models.json, sha256-checked).
- **One model call to understand the question:** it returns the parts and whether it's a "tell me about"
  question (with its subject), as JSON. A short question with no "and", comma or second question mark skips it.
- **Spotting "tell me about" at once:** common phrasings ("tell me about", "what do my documents say about",
  "everything about") are spotted by a rule, so the list comes in the first 2 s; other phrasings are spotted
  by the model, and then the list replaces a "your documents don't say" shown meanwhile.
- **The conversation on the page:** each question and its answers stack, newest at the bottom, scrolled into
  view; the field stays under them.
- **"Tell me about" list:** the subject searched as today, more passages kept (the number measured, ~30 to
  start), grouped by file in the order of each file's best passage; each line the passage's best sentence.
- **Streaming to the page:** `POST /api/ask` stays as is (the quotes); a second call streams the rest as
  server-sent events: extra quotes for each part, the "tell me about" list, the written answer's words, then
  the checked answer (the sums fixed and each sentence's support). A new question closes the stream, and the
  server stops the model.
- **Follow-ups:** the page sends the conversation's earlier questions (and their quotes' passage ids) with the
  new one; how they're used in the search (joined questions, or the earlier passages kept as candidates) is
  chosen by the follow-up pairs.
- **The phone app** shows the same page, so it gets all of this with no app change.

## Left to the builder (measured)

- The chat model and its settings; how many passages a summary reads; the list's length.
- Whether an unsupported sentence is marked or dropped (0.13 marked; the wrong-sentence counts decide).
- How a follow-up is searched.
- The prompt wording, and the check's thresholds (0.13's word and meaning check, re-tuned).

## The eval

- New tuning questions, with made-up names: several parts (each part's facts must be quoted and in the
  answer), "tell me about" (the list must include the passages that mention the subject; the summary's
  sentences must each have a source), follow-up pairs. The held-back set is extended once.
- The written answer's scores from 0.13: right, wrong-as-answer, sentences with a source, first word.
- CI runs the plumbing with a fake chat model (no llama.cpp in CI).
