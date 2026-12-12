# SPDX-License-Identifier: AGPL-3.0-or-later
"""The chat runner: llama-server as a child process, here a stand-in script (tests/fake_llama_server.py)."""

import json
import os
import sys
import time
from pathlib import Path

import pytest
from fakes import FakeChat

from homedocs_server.chat import ChatOff, LlamaServer

FAKE = Path(__file__).with_name("fake_llama_server.py")


def fake_server(tmp_path: Path, *extra: str) -> Path:
    """An executable that runs the stand-in with llama-server's arguments and EXTRA of its own."""
    exe = tmp_path / "llama-server"
    args = " ".join(f"'{e}'" for e in extra)
    exe.write_text(f'#!/bin/sh\nexec "{sys.executable}" "{FAKE}" "$@" {args}\n')
    exe.chmod(0o755)
    return exe


def model(tmp_path: Path) -> Path:
    f = tmp_path / "model.gguf"
    f.write_bytes(b"GGUF")
    return f


def collect(chat, should_stop=lambda: False):
    return list(chat.stream("You answer.", "Question?", 50, should_stop))


def test_streams_the_reply_in_pieces(tmp_path):
    chat = LlamaServer(model(tmp_path), fake_server(tmp_path, "--reply", "Three people live here."))
    try:
        pieces = collect(chat)
        assert len(pieces) > 1
        assert "".join(pieces) == "Three people live here."
    finally:
        chat.close()


def test_starts_once_and_reuses(tmp_path):
    pids = tmp_path / "pids"
    chat = LlamaServer(model(tmp_path), fake_server(tmp_path, "--pid-file", str(pids)))
    try:
        collect(chat)
        collect(chat)
        assert len(pids.read_text().split()) == 1
    finally:
        chat.close()


def test_sends_the_system_and_user_text(tmp_path):
    args = tmp_path / "args.json"
    chat = LlamaServer(model(tmp_path), fake_server(tmp_path, "--args-file", str(args)))
    try:
        collect(chat)
        sent = json.loads(Path(str(args) + ".request").read_text())
        assert sent["messages"] == [
            {"role": "system", "content": "You answer."},
            {"role": "user", "content": "Question?"},
        ]
        assert sent["stream"] is True
        assert sent["max_tokens"] == 50
    finally:
        chat.close()


def test_stop_ends_the_stream(tmp_path):
    reply = " ".join(f"w{i}" for i in range(40))
    chat = LlamaServer(model(tmp_path), fake_server(tmp_path, "--reply", reply, "--delay", "0.05"))
    try:
        got = []
        start = time.monotonic()
        for piece in chat.stream("s", "u", 100, lambda: len(got) >= 1):
            got.append(piece)
        assert len(got) < 40
        assert time.monotonic() - start < 1.5
    finally:
        chat.close()


def test_stop_from_another_thread(tmp_path):
    import threading

    reply = " ".join(f"w{i}" for i in range(40))
    chat = LlamaServer(model(tmp_path), fake_server(tmp_path, "--reply", reply, "--delay", "0.1"))
    try:
        got = []
        threading.Timer(0.5, chat.stop).start()
        for piece in chat.stream("s", "u", 100, lambda: False):
            got.append(piece)
        assert 0 < len(got) < 40
    finally:
        chat.close()


def test_server_that_dies_is_off(tmp_path):
    pids = tmp_path / "pids"
    exe = fake_server(tmp_path, "--reply", "one two three four", "--die-after", "1", "--pid-file", str(pids))
    chat = LlamaServer(model(tmp_path), exe)
    try:
        with pytest.raises(ChatOff, match="The written answer stopped"):
            collect(chat)
        with pytest.raises(ChatOff):
            collect(chat)  # a new process each time
        assert len(pids.read_text().split()) == 2
    finally:
        chat.close()


def test_no_executable_is_off(tmp_path, monkeypatch):
    monkeypatch.setattr("homedocs_server.chat.find_llama_server", lambda: None)
    chat = LlamaServer(model(tmp_path))
    with pytest.raises(ChatOff, match="The written answer isn't installed with this copy of HomeDocs."):
        collect(chat)


def test_server_that_never_starts_is_off(tmp_path):
    chat = LlamaServer(model(tmp_path), fake_server(tmp_path, "--slow-start", "5"), start_timeout=0.5)
    try:
        with pytest.raises(ChatOff, match="couldn't start"):
            collect(chat)
    finally:
        chat.close()


def test_listens_on_localhost_only(tmp_path):
    args = tmp_path / "args.json"
    chat = LlamaServer(model(tmp_path), fake_server(tmp_path, "--args-file", str(args)))
    try:
        collect(chat)
        sent = json.loads(args.read_text())
        assert sent[sent.index("--host") + 1] == "127.0.0.1"
    finally:
        chat.close()


def test_close_ends_the_process(tmp_path):
    pids = tmp_path / "pids"
    chat = LlamaServer(model(tmp_path), fake_server(tmp_path, "--pid-file", str(pids)))
    collect(chat)
    chat.close()
    pid = int(pids.read_text().split()[0])
    time.sleep(0.2)
    with pytest.raises(ProcessLookupError):
        os.kill(pid, 0)


def test_fake_chat_streams_and_records():
    chat = FakeChat(["Ann is 43."])
    assert "".join(chat.stream("sys", "user", 50, lambda: False)) == "Ann is 43."
    assert chat.calls == [("sys", "user")]


def test_fake_chat_stops():
    chat = FakeChat(["a b c d e f"])
    got = []
    for p in chat.stream("s", "u", 50, lambda: len(got) >= 2):
        got.append(p)
    assert len(got) == 2


def test_one_slot_and_no_extra_prompt_cache(tmp_path):
    """One answer at a time, and no RAM prompt cache on top (llama-server's default holds up to 8 GB)."""
    args = tmp_path / "args.json"
    chat = LlamaServer(model(tmp_path), fake_server(tmp_path, "--args-file", str(args)))
    try:
        collect(chat)
        sent = json.loads(args.read_text())
        assert sent[sent.index("--parallel") + 1] == "1"
        assert sent[sent.index("--cache-ram") + 1] == "0"
    finally:
        chat.close()
