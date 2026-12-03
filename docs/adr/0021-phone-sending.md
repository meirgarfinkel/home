# 0021. A paired phone sends through two routes of its own, with a token

- Status: accepted
- Date: 2026-12-03

## Context

The phone app (ADR 0012; the imports design, part 2) sends new photos to homepix in the background over the
tailnet. homepix's routes so far are for its own page: the gatekeeper (`packages/core`) refuses any
state-changing request whose `Origin` isn't the page's, which stops other sites from acting through a
visitor's browser. A native app has no page and sends no such `Origin`. The anti-goal: nothing on the tailnet
may write outside a paired phone's own folder.

## Decision

- **A paired phone** is a tailnet identity (the login and device the helper vouches for, ADR 0017) plus a
  token given at pairing; homepix keeps only the token's SHA-256 (`phones` in the index). Every request must
  come through the helper, carry `Authorization: Bearer <token>`, and come from the login and device it was
  paired from. Anything else gets the same 403.
- **Two routes**, `POST /api/phone/have` (which of these files, by SHA-256 and quick fingerprint, are wanted,
  and how much of each has arrived) and `PUT /api/phone/file/<sha256>?path=&time=` with `Content-Range`
  (a chunk; resumes from the bytes on disk).
- **No page check for them.** The gatekeeper's `token_paths` lets a request to `/api/phone/` that carries a
  Bearer header skip the `Origin` check (the address, Host and helper secret are still checked). A browser
  can't send that header to another site without CORS, which homepix never allows, so this doesn't open a
  way for other sites to act through a browser.
- **Only into its own folder.** Each phone has an import of its own whose Comes from is a folder in homepix's
  data folder (`phones/<id>/`). A file is written as `.receiving/<sha256>.part`, checked against its SHA-256
  when whole, given the phone's time, and renamed (never over anything) to its path on the phone, which is
  checked part by part (no `..`, no hidden or part-file names, no characters another system can't hold). The
  import then brings it into the library like any other, at once (no settling: it only appears when whole).
- Pairing's screens and how the phone learns its token are part 2's; for now pairing is a function on the
  server, used by the tests and their test client.

## Alternatives

- **WebDAV** (the design's approach C): other apps could send too, but it's far more to expose and secure.
- **tus**, the resumable-upload standard: more than two routes need; the phone app is ours.
- **No token, the tailnet identity alone**: any app on the paired phone, or a browser on it, could send.
