# SPDX-License-Identifier: AGPL-3.0-or-later
# Adapted from homepix's core/config.py (GPL-3.0, same author): its face numbers, unchanged (tuned on this
# library).
"""The numbers faces are found, recognized and asked about by."""

FACE_SCORE = 0.85  # face detector confidence needed
MIN_FACE_PX = 36  # ignore tiny background faces (in WORK_SIZE pixels)
FACE_READ_PX = 112  # a face smaller than this in the WORK_SIZE photo is read again from a bigger decode
FACE_READ_MAX = 4096  # ...of at most this many pixels on its long side
CLUSTER_SIM = 0.40  # how alike two faces must be to group them
ASSIGN_SIM = 0.55  # how alike a face must be to the faces someone was named on (the 3 most alike, on average)
ASSIGN_MARGIN = 0.08  # ...and how much more than to anyone else's
MAYBE_SIM = 0.40  # a face this alike to someone (but not enough to be recognized) might be them: asked about
FOLLOW_UP_FACES = 10  # ...at most this many at a time
FOLLOW_UP_UNSURE = 5  # ...and after them, the faces just recognized as them that are least like them
ASSIGN_MIN_PX = 80  # faces smaller than this (in the pixels they were read from) are never asked about
SMALL_ASSIGN_SIM = 0.65  # ...a smaller one (a background face) is recognized only when it's this alike
SMALL_ASSIGN_MARGIN = 0.15  # ...and this much more than to anyone else
BACKGROUND_SHARE = 1 / 3  # a face less than this size of the biggest face in its photo is in the background
RECOGNIZE_K = 3  # a face is compared with the 3 most like it of someone's named faces
NOT_THEM_OTHERS = 200  # the other people's named faces most like someone, as more examples of not them


def unit_vectors(v):
    """Rows (or one vector) scaled to length 1."""
    import numpy as np

    v = np.asarray(v, np.float32)
    n = np.linalg.norm(v, axis=-1, keepdims=True)
    return v / np.maximum(n, 1e-12)
