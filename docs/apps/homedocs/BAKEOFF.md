# homedocs: the bake-off

How homedocs' models and settings were chosen: each candidate measured on the same questions, each part also
measured on its own, so a gain or loss is put down to the right part. Run on one ordinary laptop's CPU.

## The test sets

- **Tuning**: 156 questions about made-up household documents (a lease, a car policy, a health plan, appliance
  manuals, a cabin's notes) and real government ones (IRS publications 501, 523, 530, 936; Medicare & You).
  135 have answers in the documents, 21 don't ("your documents don't say" is the right answer). Every choice
  below was made on these.
- **Held back**: 69 more of the same kind (57 of them 0.13's), run once at the end with the choices fixed.
- **FinanceBench**: 150 questions on 84 company filings (141,000 passages), scored by whether the passage
  found is on the page the answer is on. Harder and longer documents than a household's; kept out of the
  repo.

"Right" means the quote holds the answer's facts (all of them, for a question that needs two passages); a
"wrong" quote is one given that doesn't; "missed" means "your documents don't say" when they do.

## The pipeline

A question is searched two ways, by keywords (BM25) and by meaning (a dense embedding), the two lists merged
by rank (RRF), the best 20 re-ranked, and the marker reads the best 5 and marks the words that answer it.

## Meaning search (dense), alone: the answer's passage in its top 20

| Model | Tuning (of 135) | FinanceBench (of 150) | Indexing (passages/s) |
|---|---|---|---|
| **arctic-m-v2-int8** | **131** | **104** | 18 |
| arctic-xs-int8 | 121 | 103 | 150 |
| modernbert-embed-int8 | 125 | 91 | 15 |
| gte-modernbert | 125 | – | – |
| qwen3-embedding | 122 | – | (0.19 s a question) |
| keywords alone (BM25) | 112 | 42 | – |

Chosen: **arctic-m-v2-int8**, the most found on both sets. arctic-xs indexes 8 times faster for 10 fewer
found on tuning; the owner's call: m-v2 for now, xs as a fast first pass later if indexing speed draws
complaints. Not added: EmbeddingGemma (Gemma licence), Jina v5 nano (non-commercial licence), Nomic v2 MoE
(multilingual, runs remote code).

## Merging keywords and meaning (found in the 20 re-ranked / marked in the top 5)

| Fusion | Tuning | FinanceBench |
|---|---|---|
| rank (RRF), keywords weight 1 | 128 / 115 | 94 / 62 |
| rank, keywords 0.5 | 130 / 115 | 106 / 65 |
| **rank, keywords 0.25** | **131 / 118** | **106 / 66** |
| rank, keywords 0 (meaning alone) | 131 / 118 | 104 / 66 |
| score, keywords 0.5 | 131 / 121 | 99 / 64 |
| score, keywords 0.25 | 131 / 120 | 102 / 66 |

Chosen: **rank fusion, keywords at 0.25**. At equal weight keywords pushed meaning's finds out (12 fewer on
FinanceBench); at a quarter they still add two.

## Expanded-words search (sparse, os-doc-v3-distill)

Alone it finds 122 of 135 (between keywords' 112 and meaning's 131); merged in at any weight it never beat
leaving it out (131 / 118 at best, the same as without), and it would halve indexing speed. **Not used.**

## Re-ranker

| Re-ranker | Given fixed candidates: right first / in top 5 (of 135) | Whole pipeline: right / wrong / missed (of 156) | Time to the quote |
|---|---|---|---|
| **minilm-l6-int8** | 82 / 122 | **104 / 13 / 39** | **0.80 s** |
| gte-reranker (full) | 89 / 124 | – | re-rank alone 2.35 s |
| gte-reranker-int8 | 84 / 122 | – | re-rank 1.83 s |
| granite-reranker-int8 | 83 / 124 | – | re-rank 1.77 s |
| mxbai-xsmall-int8 | 92 / 121 | 102 / 17 / 37 | 1.10 s |
| mxbai-base | 92 / 126 | 104 / 15 / 37 | 2.29 s |
| minilm, then gte-int8 on its top 10 | – | 104 / 14 / 38 | 1.57 s |

(Whole pipeline with 60-word passages and the marker at 0.65, before the passage clean-up.) On FinanceBench,
answers in the top 5: minilm 66, gte-reranker 72 (3.3 s to the quote), granite-int8 69, gte-int8 68.

Chosen: **minilm-l6-int8**, 20 candidates (10 lose 8 at found; 30 gain nothing). Better re-rankers put the
right passage first more often, but the marker reads the top 5 anyway, so the whole pipeline gains nothing.
The slower-but-more-accurate option, for the owner: gte-reranker keeps 6 more FinanceBench answers in the
top 5, at about 3.3 s a question.

## Marker

Given the right passage on its own (of 135), and given look-alike passages for the 21 questions with no
answer (quoted something anyway):

| How sure a mark must be | 0.2 | 0.35 | 0.5 | 0.65 | 0.8 |
|---|---|---|---|---|---|
| verbatim-v2 (full) | 109 / 11 | 101 / 9 | 89 / 8 | 82 / 4 | 56 / 3 |
| verbatim-v2-int8 | 107 / 13 | 99 / 10 | 85 / 6 | 71 / 4 | 54 / 3 |
| no marker (best sentence by shared words) | 37 / 8 | | | | |

Chosen: **verbatim-v2 (full)**. A cut-off on the re-ranker's score for "your documents don't say"
(NOT_FOUND_RERANK) lowered right − wrong − missed at every setting tried, so it isn't used.

### How sure: three levels

The marker's sureness orders trust: how often the surest quote holds the answer (tuning, 100-word passages,
per question):

| Sureness | 0.2–0.35 | 0.35–0.5 | 0.5–0.65 | 0.65–0.8 | 0.8–0.9 | 0.9–1 |
|---|---|---|---|---|---|---|
| Right | 36% | 25% | 56% | 75% | 80% | 95% |
| Questions | 14 | 8 | 18 | 20 | 35 | 38 |

So a quote at **0.8 or more is the answer**, one at **0.35 to 0.8 "this may answer it"**, and below that
**"your documents don't say"** with the 5 closest passages; each quote comes with the sentence before and
after it. The owner chose this over one cut-off: more answers reach the person, and the less sure ones say
so.

## Passages

| Words a passage | Right / wrong / missed (of 156) | As the answer: right / wrong | Time to the quote |
|---|---|---|---|
| 60 | 113 / 27 / 16 | 65 / 9 | 0.80 s |
| **100** | **117 / 25 / 14** | **75 / 7** | 1.06 s |

(Chosen models, the three levels, after the PDF clean-up below.) Before the clean-up 60 words won (40, 100,
150 tried); a fifth of PDF passages then ended mid-thought: a page's running header or footer, or the next
section's heading, sat inside them. With running lines dropped, sentences joined across page breaks, and
unmarked headings starting a passage, 11% end without punctuation (mostly tables and index pages), and 100
words wins. Chosen: **100 words**, 15 overlapping.

## At size

620,000 made-up passages (a large library), the chosen models: time to the quote median 1.21 s, slowest
1.73 s (keywords 0.26, meaning 0.10, re-rank 0.28, marker 0.53); indexes load in 5.4 s; memory at most
3.5 GB. Meaning's vectors stay float32: int8 ones are a quarter of the size but searched 3 times slower.

## The result

| | Tuning (156) | Held back (69) | FinanceBench (150) |
|---|---|---|---|
| Right | 117 (75%) | 46 (67%) | – |
| Wrong, given as the answer | 7 | 5 | – |
| Wrong, given as "this may answer it" | 18 | 9 | – |
| Missed | 14 | 9 | – |
| Answer's page found / in the 5 marked / quoted | – | – | 108 / 73 / 39 (before the passage changes: 106 / 66 / 36) |
| Time to the quote, median / slowest | 1.06 / 1.43 s | 1.05 / 1.30 s | 1.35 / 1.89 s |

After the final review's fixes (a file saved over another, amounts kept on every page of a statement, PDF
headings never inside a sentence, a long question): tuning unchanged at 117 right; held back, run again on
the shipped code, 43 right (62%), 16 wrong (6 as the answer, 10 as "this may answer it"), 10 missed, 1.25 s
median and 1.71 s slowest; on 0.13's 57, 40 right and 9 wrong. The 3 to 4 questions that moved did so with
passage boundaries (an IRS passage out of the 5 marked, a look-alike quoted for a question with no answer, a
tax form's line), not with any model or setting. The held-back set is spent: nothing was tuned on it.

0.13 (homedocs' last version, its own eval's held-back set of 57): 43 right, 12 wrong. The same 57 here
(before the review's fixes):
43 right, 7 wrong (as many right, 5 fewer wrong).

On the held-back set the sureness levels held, a little lower than on tuning: the surest quote (0.8 or more)
was right for 84% of 25 questions (91% on tuning), 0.35 to 0.8 for 72% of 25, below 0.35 for 40% of 10. Of
the 5 quotes wrongly given as the answer, 2 were half of an answer that needs two documents, 1 an older rule
from the right IRS page, and 2 a near miss from the wrong thing: the washer's inlet hoses for the
dishwasher's, the home's wifi for the cabin's. "Your documents don't say" was right for 5 of the 10 questions
without an answer. Those near misses are why each quote shows its file and the sentences around it.

## Written answer (the chat model)

Each chat model wrote the answer from the same quoted passages, on the tuning set's 180 questions (159 with an
answer), with the picks above. Right and wrong count the written answers; backed is the share of their
sentences that a quoted sentence backs. First word is from the question; words a second while writing; memory
is llama-server's peak. Every model is 4-bit (Q4_K_M) unless named.

| Chat model | Right | Wrong | Backed | First word, median / slowest | Words a second | Memory |
|---|---|---|---|---|---|---|
| **Qwen3.5 2B, 5-bit (chosen)** | 143 | 18 | 76% | 4.0 / 18.7 s | 11.7 | 1.7 GB |
| Qwen3.5 2B | 140 | 21 | 80% | 4.5 / 20.3 s | 10.7 | 2.1 GB |
| Qwen3.5 2B, 8-bit | 142 | 16 | 78% | 5.2 / 26.7 s | 8.8 | 2.3 GB |
| Gemma 4 E2B | 143 | 18 | 91% | 2.9 / 13.3 s | 10.6 | 4.3 GB |
| Qwen3.5 4B | 145 | 14 | 79% | 9.0 / 47.9 s | 4.8 | 4.6 GB |
| Qwen3 4B Instruct 2507 | 143 | 11 | 72% | 8.5 / 35.8 s | 5.0 | 5.4 GB |
| Granite 4.2 3B | 132 | 14 | 83% | 7.3 / 31.9 s | 5.6 | 4.4 GB |
| Ministral 3 3B | 138 | 20 | 72% | 7.5 / 46.7 s | 4.4 | 4.4 GB |
| SmolLM3 3B | 137 | 13 | 76% | 7.2 / 48.2 s | 5.3 | 3.9 GB |
| Phi-4 mini | 113 | 15 | 81% | 7.1 / 78.8 s | 4.3 | 4.8 GB |
| Qwen3.5 0.8B, 8-bit | 118 | 26 | 74% | 3.7 s median | 8.2 | 1.1 GB |

The 0.8B's last questions ran alongside the next eval, so its slowest first word (250 s) and words a second
are not comparable; its accuracy is, and leaves it out.

The owner chose Qwen3.5 2B at 5 bits (2026-12-13): the only model to meet both targets (first word in 5 s,
10 words a second) inside the 3 GB budget, and as many right as any but the 4B ones, which are twice as slow
to start and half as quick to write. Gemma 4 E2B starts sooner and backs more of what it writes, but needs
4.3 GB. The 8-bit Qwen is as accurate and slower.

### The written answer's settings (Qwen3.5 2B, 5-bit)

| Setting | Written right / wrong | Follow-ups right (of 8) | Tell me about: files found |
|---|---|---|---|
| **Unbacked sentences marked, follow-ups joined, 30 passages about a subject (chosen)** | 143 / 18 | 8 | 75% |
| Unbacked sentences dropped | 121 / 20 | 6 | 75% |
| A follow-up keeps the last questions' quotes | 142 / 19 | 8 | 75% |
| 20 passages about a subject | 142 / 19 | 8 | 75% |
| 40 passages about a subject | 142 / 19 | 8 | 75% |

Dropping the sentences nothing backs loses 22 right answers: a sentence that puts the quote in other words is
often right and backed by nothing word for word. Keeping a follow-up's earlier quotes, and 20 or 40 passages
about a subject, change one answer and nothing else, so the simpler and middle settings stay. The settings runs
were measured while the computer was in other use (about 6 words a second against the chosen run's 11.7), so
their speeds are left out.

### Held back, with the picks

Run once, nothing tuned on it: of 81 questions (71 with an answer), the written answer was right for 55 and
wrong for 11; 76% of its sentences backed; first word 4.2 s median, 26 s slowest; 1.7 GB for llama-server.
On 0.13's 57: 39 right and 7 wrong, against 0.13's 43 right and 12 wrong (4 fewer right, 5 fewer wrong).
Follow-ups: 2 of 4 (one found nothing to quote; one read "Blood types: Ann O positive, Sam A positive" as
both "positive"). Tell me about: 92% of the files found.

Its 7.6 words a second, like the settings runs', was measured with the computer in other use; the chosen
model's 11.7 was on a quiet computer.

## Across files (the baseline, 2026-12-14)

Before any fix for questions needing several documents: 8 more questions of type `multi-doc` (6 tuning, 2 held
back), with four new household files: the Porters' three camp forms (each child's age and allergies) and their
gym membership (the parents' ages); and sums across the policies and the lease. The eval now also reports, for
each question whose needed passages are in more than one file, the share of them the written answer read.

Of the 22 questions needing more than one file (14 tuning, 8 held back), the written answer read every needed
passage for 7 and was right for 11. Of the 8 new ones it was right for 1 (the cabin's insurance against the
renters'). Search wasn't what lost them: for 6 of the 8 every needed passage was among the 5 marked. The
marker quoted only one file's passage (or none), and the written answer reads only what's quoted, so it added
up the parents' ages without the children's, said the children's ages weren't there, or wrote nothing (no
quote). The other two: the car's premium (a table) wasn't among the marked, and the internet bill wasn't found
(the work handbook's internet allowance was used instead).

The new files moved the rest little: tuning 143 written right of 186 (142 of 180 before), held back 55 of 83
(55 of 81); 4 and 3 other questions changed, each way.

Then the written answer was given the search's best 5 besides the quotes (`WRITE_TOP`), three ways, on the same
eval (question 269's check now needs the oldest named, rescored in each):

| Tuning (186) | Quotes only | Best 5 always | Best 5 when quoted | Best 5 for several things (kept) |
|---|---|---|---|---|
| Written right / wrong | 143 / 21 | 147 / 31 | 142 / 24 | 143 / 24 |
| Multi-doc (6), right | 1 | 3 | 2 | 3 |
| No answer in the files (21), wrong | 3 | 8 | 6 | 3 |
| First word, median | 4.2 s | 7.1 s | 7.6 s | 4.8 s |

Always, it wrote from look-alikes for questions without an answer (the home wifi's password for another
network, a phone number as the propane account) and lost single facts to the extra text. Kept: only a question
about several things (`understand.gathers()`: how many, total, together, average, oldest, costs more, all my,
which of the; or one the chat model splits into parts) reads them, even with nothing quoted. Held back: 57
right, 12 wrong (55, 12 before; the Porters' allergies now right). Still wrong: the chat model counts the
parents as children for the average, takes the car's six-month premium for a year's, and names a parent the
oldest child; the trigger catches "How many unused PTO days carry over?", a single fact.

Then counting instructions for such a question (list each thing asked about with its number, leave out what
isn't asked about, put each amount in the period asked, write the sum out): tuning 144 right, 23 wrong; held
back 56, 12; the same three still wrong, the same ways. Not kept: the chat model reads them and makes the same
mistakes, and the first word came later.

### A blind set (2026-12-14)

To check that this holds for documents unlike the eval's, 12 questions of type `blind` (all held back, never
tuned on) were written before any run, on 11 new files of new kinds: three months' electric bills (each with the
last month's balance), this year's and last year's pet insurance, three appliance receipts, three medical
receipts. Several are about several things without the trigger's words ("highest", "go up or down", "over July,
August and September").

| Blind (12) | Quotes only | Best 5 for several things (kept) | And the counting instructions |
|---|---|---|---|
| Written right / wrong | 1 / 3 | 5 / 5 | 5 / 4 |
| First word, median | 4.5 s | 6.1 s | 14.5 s |

The search's best helps on files it wasn't tuned on (the three months' total, the change from July to August,
the pet insurance's difference); the instructions don't. Still lost: "highest" and "higher or lower" aren't
caught by the trigger's words, so only the quotes are read; and "medical visits this year" doesn't find the
medical receipts (the tax and Medicare booklets come first). Two checks were too strict and were fixed after
this run (the fridge's 5-year sealed system made "longest warranty" ambiguous: now "longest for both parts and
labor"; listing the three appliance prices now counts as well as their total); the counts above are before.
