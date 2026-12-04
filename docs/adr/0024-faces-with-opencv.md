# 0024. Faces: the old homepix's models, through OpenCV

- Status: accepted
- Date: 2026-12-04

## Context

People search already uses the old homepix's 75,115 faces (ADR 0023). New photos need their faces found and
read the same way, or their face prints won't compare with the old ones. The owner: "Let's just port in what
exists, it was 90% of what I wanted." The design is `docs/superpowers/specs/2026-12-04-homepix-people-design.md`.

## Decision

- **The same two models as the old app**: YuNet to find faces, SFace to read each into 128 numbers, pinned to
  the same files and checksums, run through **OpenCV** (`opencv-python-headless`, its `FaceDetectorYN` and
  `FaceRecognizerSF`, which also align each face from its five landmarks).
- **The same rules and numbers** (`people/rules.py`), ported unchanged.

## Alternatives

- The models through onnxruntime alone (already a dependency): YuNet's output decoding and SFace's alignment
  would have to be rewritten, and any difference makes new face prints drift from the old ones.
- Newer models (InsightFace): better on paper, but every face would need reading again and every number tuning
  again; the old prints wouldn't compare.

## Consequences

- A new dependency of about 50 MB (headless: no GUI libraries).
- Faces are read from the original photo (at 1,024 px, a small face again bigger), so the library's drives are
  read once more for photos the old app never read.
