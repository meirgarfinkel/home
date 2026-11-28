# SPDX-License-Identifier: Apache-2.0
import json
import socket
import threading
from http.server import BaseHTTPRequestHandler, HTTPServer

import pytest

from home_core.instance import Claim, Running, claim
from home_core.places import Places


@pytest.fixture
def places(tmp_path, monkeypatch):
    monkeypatch.setenv("HOME_DATA_DIR", str(tmp_path))
    return Places("homepix")


def free_port() -> int:
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


def serve_health(port: int, app: str) -> HTTPServer:
    class Health(BaseHTTPRequestHandler):
        def do_GET(self):
            body = json.dumps({"app": app}).encode()
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.end_headers()
            self.wfile.write(body)

        def log_message(self, *args):
            pass

    server = HTTPServer(("127.0.0.1", port), Health)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    return server


def test_the_first_copy_claims_its_preferred_port(places):
    port = free_port()
    first = claim(places, "homepix", port)
    assert isinstance(first, Claim)
    assert first.port == port
    assert json.loads(places.instance_file.read_text())["port"] == port
    first.release()


def test_a_second_copy_finds_the_running_one(places):
    first = claim(places, "homepix", free_port())
    server = serve_health(first.port, "homepix")
    try:
        second = claim(places, "homepix", free_port())
        assert second == Running(url=f"http://localhost:{first.port}/")
    finally:
        server.shutdown()
        first.release()


def test_a_foreign_program_on_the_port_means_another_port(places):
    taken = socket.socket()
    taken.bind(("127.0.0.1", 0))
    taken.listen()
    port = taken.getsockname()[1]
    try:
        got = claim(places, "homepix", port)
        assert isinstance(got, Claim)
        assert got.port != port
        got.release()
    finally:
        taken.close()


def test_after_release_the_next_copy_claims_again(places):
    first = claim(places, "homepix", free_port())
    first.release()
    again = claim(places, "homepix", free_port())
    assert isinstance(again, Claim)
    again.release()


def test_restarting_soon_after_quitting_keeps_the_same_port(places):
    """Quitting leaves the port's closed connections waiting a minute (TIME_WAIT); homepix keeps its port."""
    port = free_port()
    listener = socket.socket()
    listener.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)  # as uvicorn does
    listener.bind(("127.0.0.1", port))
    listener.listen()
    client = socket.create_connection(("127.0.0.1", port))
    served, _ = listener.accept()
    served.close()  # the server closes first, as uvicorn does on quit
    client.close()
    listener.close()

    got = claim(places, "homepix", port)
    assert isinstance(got, Claim)
    assert got.port == port
    got.release()
