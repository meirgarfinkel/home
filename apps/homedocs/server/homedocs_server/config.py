# SPDX-License-Identifier: AGPL-3.0-or-later
"""Settings you might want to tune, in one place; the eval changes them with --set."""

# The kinds of file read, by extension
FILE_TYPES = {".pdf": "PDF", ".docx": "Word", ".md": "Markdown", ".markdown": "Markdown", ".txt": "Text"}
MAX_FILE_MB = 100  # bigger files are listed as skipped, not read

# Passages: counted in words, not a model's tokens, so changing models never means splitting again.
# 60 words won 0.13's eval; the bake-off measures again with the new models.
PASSAGE_WORDS = 60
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
