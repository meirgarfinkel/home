# 0025. Writing details into photos through ExifTool

- Status: accepted
- Date: 2026-12-07

## Context

Duplicates carry the extras' details (date taken, location, description, keywords) into the kept copy before the
extras go to the Trash (PIX-8.5), which needs writing into the photo's own file: the first use of PIX-5.4. The
old homepix did this through ExifTool. The design is `docs/superpowers/specs/2026-12-07-homepix-duplicates-design.md`.

## Decision

- **ExifTool**, run once and kept open (`-stay_open`), one request at a time (`media/exiftool.py`, ported).
- Found as `HOMEPIX_EXIFTOOL`, or `exiftool` on the PATH (on Debian or Ubuntu: `libimage-exiftool-perl`).
  The downloads carry their own (ADR 0026: `exiftool/` beside the program, pinned and checksummed; on Linux
  with a Perl of its own), found first when built (`homepix_server/bundle.py`).
- Each write is a `meta` step in the journal: the old values are kept, so Undo writes them back; the file's
  modification time is kept (`-P`). Writing changes the file's bytes and so its fingerprint: what the index keeps
  by fingerprint (faces, the faces-read mark, the search reading, the perceptual hash, "not duplicates" pairs)
  follows it, copied rather than moved while another copy still has the old fingerprint.
- Without ExifTool, nothing breaks: details aren't written, and Duplicates says so in visible text.

## Alternatives

- Python libraries (piexif, pyexiv2): weak on HEIC and videos; PIX-5.4 names ExifTool.

## Consequences

- An outside program to install when running from source (CI installs it); the downloads bundle it.
