# SPDX-License-Identifier: AGPL-3.0-or-later
"""Settings you might want to tune, in one place; the eval changes them with --set."""

# The kinds of file read, by extension
FILE_TYPES = {".pdf": "PDF", ".docx": "Word", ".md": "Markdown", ".markdown": "Markdown", ".txt": "Text"}
MAX_FILE_MB = 100  # bigger files are listed as skipped, not read

# Passages: counted in words, not a model's tokens, so changing models never means splitting again.
# 100 words won the bake-off once PDF passages were cleaned up (running headers and footers out, sentences joined
# across page breaks): 4 more right of 156 than 60 words, and 10 more of them sure, for 0.26 s more per question.
PASSAGE_WORDS = 100
OVERLAP_WORDS = 15  # the end of each passage starts the next, so a sentence near the cut is in both
MIN_PASSAGE_WORDS = 30  # a full passage ends at the last paragraph's end past this many words, if any
MIN_SECTION_WORDS = 20  # a heading starts a new passage once the current one has at least this many
MAX_PASSAGE_CHARS = 3000  # text without spaces (a long URL, a table dump) is cut at this length

# Expanded words: a passage keeps the vocabulary tokens the sparse model weights at least this much
SPARSE_MIN_WEIGHT = 0.05

# The marker: a token counts as part of the answer at this probability; spans this close (characters) join
MARK_THRESHOLD = 0.2
MARK_MERGE_GAP = 20

# Indexing's model passes: passages fetched from the database at a time, and given to a model at a time
FETCH = 512
EMBED_BATCH = 8

# Search: the best *_CANDIDATES of each search are fused (weighted reciprocal rank fusion, RRF_K), the best
# RERANK_CANDIDATES (N) of those re-ranked, reading each passage's first RERANK_MAX_TOKENS (set per model in
# models.json) with RERANK_BLEND of the fused order kept. Starting values: the eval tunes them.
KEYWORD_CANDIDATES = 50
DENSE_CANDIDATES = 50
SPARSE_CANDIDATES = 50
RRF_K = 60
FUSION = "rrf"  # rrf: by each search's ranks; score: each search's scores scaled to 0-1, weighted, summed
KEYWORD_WEIGHTS = (1.0, 1.0, 1.0)  # BM25's weight for a word in the file name, the heading, the text
WEIGHT_KEYWORD = 0.25  # (the bake-off: meaning finds far more; keywords at a quarter still add a few)
WEIGHT_DENSE = 1.0
WEIGHT_SPARSE = 1.0
RERANK_CANDIDATES = 20
RERANK_BLEND = 1.0
RERANK2_TOP = 5  # a second re-ranker (role rerank2, if chosen) re-orders the first one's best RERANK2_TOP
DENSE_INT8 = False  # passage vectors kept 8-bit in memory (a quarter of the memory)

# The quoted answer: the best MARK_PASSAGES (K) passages are marked; a mark counts at MARK_MIN; at most
# MAX_PIECES pieces (one per passage). How sure decides what's said: a mark at SURE_MIN or more is "the answer"
# (about 9 in 10 right in the bake-off); one at MARK_MIN to SURE_MIN "this may answer it" (about 5-7 in 10);
# nothing counting is "your documents don't say", as is a best re-rank score under NOT_FOUND_RERANK (None: not
# used), and then the best SHOW_CLOSEST passages are shown as the closest. Each quote comes with
# CONTEXT_SENTENCES sentences before and after it, from its passage.
MARK_PASSAGES = 5
MARK_MIN = 0.35
SURE_MIN = 0.8
MAX_PIECES = 3
NOT_FOUND_RERANK = None
SHOW_CLOSEST = 5
CONTEXT_SENTENCES = 1

# The models used, by role (candidate keys in models.json); the bake-off chooses them
CHOSEN = {  # the bake-off's (docs/apps/homedocs/BAKEOFF.md)
    "dense": "arctic-m-v2-int8",
    "sparse": None,
    "rerank": "minilm-l6-int8",
    "marker": "verbatim-v2",
    "chat": "qwen3.5-2b-q5km",
}

# The written answer (slice 3). The chat model reads the best quoted passages that fit in ANSWER_CHARS (a
# summary: SUMMARY_CHARS) and writes at most ANSWER_TOKENS (SUMMARY_TOKENS). The characters are the speed
# budget: measured in BAKEOFF.md. A sentence
# of it counts as backed by a passage sentence holding SUPPORT_WORDS of its words, or this close in meaning
# (SUPPORT_MEANING, the cosine of their vectors): 0.13's measured values, the start. UNSUPPORTED: a sentence
# nothing backs is "mark"ed on the page, or "drop"ped.
ANSWER_CHARS = 3000
WRITE_TOP = 5  # a question about several things (understand.gathers(), or in parts) has the written answer read
# the search's best this many besides the quotes: the marker may quote one file's passage (BAKEOFF "Across files")
GATHER_RULES = True  # such a question gets written.GATHER_INSTRUCTIONS (list each, the period of each amount, the sum)
ANSWER_TOKENS = 300
SUMMARY_CHARS = 9000
SUMMARY_TOKENS = 400
SUPPORT_WORDS = 0.6
SUPPORT_MEANING = 0.80
UNSUPPORTED = "mark"

# "Tell me about": the subject's best ABOUT_PASSAGES passages are re-ranked; those scoring above ABOUT_MIN
# are listed, by file. A follow-up searches with the conversation's last HISTORY questions: joined to the new
# one (FOLLOWUP "join"), or their quoted passages kept among the candidates ("keep"). The eval chooses.
ABOUT_PASSAGES = 30
ABOUT_MIN = 0.0
HISTORY = 3
FOLLOWUP = "join"
