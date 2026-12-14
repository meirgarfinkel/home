# HomeDocs multi-document baseline Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:executing-plans (native, the owner's standing choice). Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Measure how HomeDocs answers questions needing several documents, before any fix.

**Architecture:** Four made-up household documents and eight questions in the eval; one more measure on each
question whose needed passages span several files (the share the written answer read); one run, reported.

**Tech Stack:** Python 3.13, the eval (`homedocs_server.evals`), pytest.

**Spec:** `docs/superpowers/specs/2026-12-14-homedocs-multi-doc-baseline-design.md`

## Global Constraints

- Made-up names only (the Porters: Daniel 43, Grace 41; children Nora 13, Eli 10, June 4). No traps.
- No change to search or the written answer.

## Review Focus

- A question whose needs are all in one file gets no `read_covered` (None), so it doesn't dilute the measure.
- A written answer that never came (chat model off, nothing quoted) counts as read 0, not skipped.

---

### Task 1: The documents and the questions

**Files:**
- Create: `apps/homedocs/server/homedocs_server/evals/household/porter-camp-{nora,eli,june}.txt`,
  `porter-gym-membership.txt` (`title:` header: printed as PDFs)
- Modify: `apps/homedocs/server/homedocs_server/evals/questions.jsonl` (ids 262-269, type `multi-doc`)
- Test: `apps/homedocs/server/tests/test_evals.py`

- [ ] Test `test_the_multi_doc_questions_quote_their_documents`: the `multi-doc` questions number at least 8,
  each needs at least two files, and `run.check_quotes` finds every quote.
- [ ] Run it: fails (none yet).
- [ ] Write the files and the questions:
  262 the Porters' ages added up (111); 263 how many children (3); 264 which children have an allergy
  (Nora, June; held back); 265 the children's average age (9); 266 insurance a year for car, renters, cabin
  (4,007.60); 267 rent, internet and pet rent a month (1,950; held back); 268 cabin insurance against renters
  insurance, by how much (1,242); 269 the oldest Porter child and age (Nora, 13).
- [ ] Run the eval tests: pass. Commit.

### Task 2: What the written answer read

**Files:** `evals/run.py` (`Outcome.read_covered`, `score_written`), `evals/report.py`, `evals/__main__.py`
(saved), `tests/test_evals.py`.

- [ ] Test (in `test_written_plumbing_with_fakes`, with a two-docs question added to `picked`): its
  `read_covered` is a float in 0-1; a one-file question's is None; the report has "Across files:".
- [ ] Run: fails.
- [ ] `read_covered = _covered(passages, q, ids of Written.passages)` when `len({n["file"] for n in q.needs}) > 1`
  (0.0 when nothing was written); report line "Across files: n questions, every needed passage read in a,
  written right in b"; saved in the results JSON.
- [ ] Tests pass; ruff. Commit.

### Task 3: The run

- [ ] `uv run python -m homedocs_server.evals --written --name multidoc-baseline` and `--held-back`.
- [ ] Table for the owner from the saved JSON: each multi-file question, read all / written right; the change
  in the other questions' totals against `results-20261213-224506-set-followup-keep.json` and
  `results-20261214-000314-heldback-written.json`.
- [ ] Results into `docs/apps/homedocs/BAKEOFF.md` (a short "Across files" section). Commit.
