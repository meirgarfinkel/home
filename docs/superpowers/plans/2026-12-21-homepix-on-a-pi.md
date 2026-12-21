# HomePix on a Pi: plan

Spec: `docs/superpowers/specs/2026-12-21-homepix-on-a-pi-design.md`. Tests first for each step.

1. `launch.headless()` and the headless run in `run_app` (no browser, no tray, waits for a signal or
   `stop_app`); tests in `packages/core/tests/test_launch.py`.
2. Auto start as a systemd user service on headless Linux; tests in `test_autostart.py` (commands recorded).
3. Updates: architecture in `asset_name` and `sums_name`; a headless .deb offers the command (`by_hand` in the
   status); tests in `test_update.py`, `test_update_api.py`; `UpdateOffer` shows it (`update.test.tsx`).
4. Packaging: `make-linux.sh` and `build-in-container.sh` by architecture, `SHA256SUMS.arm64`, `deb_depends`;
   `release-linux.yml`'s ARM job for apps marked `arm64`. Checked by running `make-linux.sh` logic locally on x86
   (unchanged names) and by the workflow's trial build on the PR.
5. Docs: ARCHITECTURE (headless, the ARM downloads), the installers spec, README's downloads, TODO, SESSION-LOG.
