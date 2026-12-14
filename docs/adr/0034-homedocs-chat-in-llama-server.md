# 0034. HomeDocs' chat model runs in llama.cpp's own server

## Status
Accepted (2026-12-12).

## Context
Slice 3 (spec `docs/superpowers/specs/2026-12-12-homedocs-written-answer-design.md`) needs a chat model to write
the answer after the quotes, split a question with several parts, and summarise for "tell me about". 0.13 ran
it through its own `ctypes` bindings to a llama.cpp it built itself (`packaging/build_llama.sh` with a C shim)
on every platform. The 2026-12-08 design left the choice open: those bindings, or llama.cpp's server as a child
process, weighed with packaging.

## Decision
- **llama.cpp's `llama-server`, run by the app as a child process** (`homedocs_server/chat.py`, `LlamaServer`):
  started on the first written answer, kept running, stopped when the app closes (and, on Linux, when the app
  dies). It listens on 127.0.0.1 on a free port only, never through the request gatekeeper, never reachable from
  other devices (ADR 0011).
- **llama.cpp's own ready-made builds**, one release pinned with each file's sha256 (`homedocs_server/llama.json`,
  `tools/fetch_llama.py`): Linux x64, Windows x64 (CPU), Mac arm64 and x64. The packaging puts the build in the
  bundle's `llama/` folder (`apps.json`'s `llama`); from source it's in `~/.cache/homedocs-dev/llama/`.
- **The chat model is a GGUF file** in models.json (role `chat`), downloaded with the others on the first run;
  which one is chosen by the eval (`docs/apps/homedocs/BAKEOFF.md`).
- The rest of the app sees a small `Chat` interface (stream, stop, close); the tests use a fake model and a fake
  server script.

## Consequences
- No C to build or keep up with llama.cpp's changing API; a new llama.cpp is a new pin.
- Streaming and stopping are llama-server's own: closing the connection stops the answer.
- A crash or a missing build leaves the quotes working; the page says the written answer is off, in words.
- Starting it takes a second or two the first time; the first written answer after the app starts is that much
  slower.
- The Linux build comes from llama.cpp's Ubuntu runner, so it may need a newer glibc than the AppImage's floor
  (ADR 0030); to check on the oldest supported system, and build it in the container if it does.
