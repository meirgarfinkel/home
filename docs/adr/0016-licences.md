# 0016. Licences: AGPL-3.0 for the apps, Apache-2.0 for the shared packages

- Status: accepted
- Date: 2026-11-27

## Context

The old repos were GPL-3.0 (homepix, homedocs) and MIT (homeview), all written by the owner alone, so the
copied code can take any licence. The apps are now servers that anyone installs (ADR 0010). Under the GPL,
someone can run a modified server for others without sharing their changes, since they never hand anyone a
copy; the AGPL closes that. The shared packages are the parts most useful to reuse, and the most visible as a
portfolio.

## Options

1. AGPL-3.0 for everything.
2. GPL-3.0 for everything (the server loophole stays open).
3. MIT or Apache-2.0 for everything.
4. Dual AGPL-3.0 or Apache-2.0 for everything: in practice Apache-2.0, since anyone can choose it.
5. **A split by folder.**

## Decision

Option 5.

- **`apps/`** (homepix, homedocs, homeview, including the Android sender): **AGPL-3.0**.
- **`packages/`** (`design`, `core`): **Apache-2.0**.
- Each of `apps/` and `packages/` gets its licence file when the folder is created; each source file's header
  names its licence (an SPDX line).
- A `LICENSE` at the repo's root says which folder is under which licence; anything outside the two folders
  (docs, configuration, build files) is Apache-2.0.

## Consequences

- The apps may use the packages (Apache-2.0 code can go into AGPL-3.0 work); AGPL code may never be copied into
  `packages/`. This fits ADR 0005: features start in their app.
- Code copied from homepix and homedocs (GPL-3.0) or homeview (MIT) is relicensed by its sole author when it's
  copied in.
- The owner can still relicense their own code or sell a separate licence, as long as outside contributions
  come in on the same terms; a CONTRIBUTING note says so before any are accepted.
- The models keep their own licences (MobileCLIP's Apple sample code licence, YuNet MIT, SFace Apache-2.0,
  Qwen3.5-2B Apache-2.0, ...) and are downloaded separately, not shipped in the repo.
