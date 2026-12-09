# 0026. homedocs: the answer is the documents' own words, found by models the eval chose

- Status: accepted
- Date: 2026-12-09

## Context

The old homedocs (0.13) had a small model write every answer: 4.9 s to the first word on a 2021 laptop, 43
of 57 held-back questions right and 12 wrong, and its own notes say 2 s isn't reachable that way on a CPU.
The owner wants answers "in under 2 seconds … only with what's in the docs … never guess results", matched
on meaning, not the documents' exact wording. The design is
`docs/superpowers/specs/2026-12-08-homedocs-design.md`; the measurements are in
`docs/apps/homedocs/BAKEOFF.md`.

## Decision

- **The answer of record is a quote**: the words a marker model picks out of a passage, with the sentence
  they're in and one sentence either side, every character a slice of the file's own text. A written answer
  comes later (slice 3), labelled as worked out from the quotes, never instead of them.
- **Three levels, by the marker's sureness**: 0.8 or more is the answer; 0.35 to 0.8 "this may answer it";
  below that, "your documents don't say" with the 5 closest passages. Sureness orders trust (about 9 in 10 of
  the surest quotes held the answer on the tuning set, 84% on the held-back one) without guaranteeing it, so
  the less sure answers say so rather than being hidden.
- **Two searches, merged by rank (RRF)**: by meaning (arctic-embed-m-v2, 8-bit, vectors float32 in one numpy
  matrix) and by keywords (SQLite FTS5, at a quarter weight). The third the design planned, expanded words
  (a learned sparse model), never beat leaving it out and would halve indexing speed: the code stays, off.
- **The best 20 are re-ranked** by ms-marco-MiniLM-L6 (8-bit); the marker, verbatim-rag-modern-bert-v2 (full
  precision), reads the best 5. Larger re-rankers put the right passage first more often but, since the
  marker reads 5, gained nothing over the whole pipeline; gte-reranker is the slower-but-more-accurate option
  (6 more FinanceBench answers in the top 5, about 3.3 s a question).
- **Passages of about 100 words**, 15 overlapping, from PDFs cleaned first: lines repeated at the top or
  bottom of the pages left out, sentences joined across page breaks, short standalone title lines taken for
  headings.
- **Every model and setting is chosen by the eval** (tuning questions, FinanceBench's 150 on 84 company
  filings, a 620,000-passage synthetic library), each part also measured on fixed inputs so a gain is put
  down to the right part. Models run under ONNX Runtime, each pinned by revision and sha256; ONNX Runtime's
  own telemetry is turned off (`ORT_DISABLE_TELEMETRY`).

## Consequences

- Held back: 46 of 69 right at the bake-off's end (on 0.13's 57: 43 right, 7 wrong); on the shipped code,
  after the final review's correctness fixes moved a few passage boundaries, 43 of 69 (on 0.13's 57: 40
  right, 9 wrong; 0.13: 43 and 12). Fewer wrong than 0.13, 3 fewer right. Time to the quote 1.25 s median,
  1.71 s slowest; 1.21 s and 1.73 s at 620,000 passages.
- Indexing is slow with the chosen meaning model: about 13-18 passages a second (a typical 15,000-passage
  library in 15-20 minutes; a very large one, days). arctic-embed-xs indexes 8 times faster for 10 fewer
  found of 135; the owner's call: m-v2 now, xs as a fast first pass if indexing speed draws complaints.
- Memory at 620,000 passages is 3.5 GB, over the design's ~3 GB aim; 8-bit vectors would fit but search 3
  times slower.
- A quote can be wrong while sure: look-alikes from the wrong thing (another appliance's hoses, another
  house's wifi) are the main kind, which is why each quote shows its file and the sentences around it.
- Questions that need two documents or a sum are answered only in part by quotes; the written answer (slice
  3) is where they're put together.
