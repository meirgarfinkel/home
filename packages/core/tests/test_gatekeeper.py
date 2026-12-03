# SPDX-License-Identifier: Apache-2.0
from urllib.parse import quote

import pytest
from starlette.applications import Starlette
from starlette.responses import JSONResponse
from starlette.routing import Route
from starlette.testclient import TestClient

from home_core.gatekeeper import Gatekeeper, visitor

PORT = 47250
TAILNET = "homepix.tail1.ts.net"
SECRET = "s3cret"


def who(request):
    v = visitor(request)
    return JSONResponse({"kind": v.kind, "login": v.login, "name": v.name, "device": v.device})


def make(client_ip="127.0.0.1", tailnet_host=TAILNET):
    inner = Starlette(routes=[Route("/", who, methods=["GET", "POST"])])
    app = Gatekeeper(inner, secret=SECRET, port=lambda: PORT, tailnet_host=lambda: tailnet_host)
    return TestClient(app, client=(client_ip, 50000))


def tailnet_headers(name="Zoë 李雷", secret=SECRET):
    return {
        "Host": TAILNET,
        "Home-User-Login": quote("zoe@example.com", safe=""),
        "Home-User-Name": quote(name, safe=""),
        "Home-Device": quote("Zoë's Pixel", safe=""),
        "Home-Helper-Secret": secret,
    }


@pytest.mark.parametrize("host", [f"localhost:{PORT}", f"127.0.0.1:{PORT}"])
def test_a_local_request_is_the_owner(host):
    r = make().get("/", headers={"Host": host})
    assert r.status_code == 200
    assert r.json()["kind"] == "owner"


def test_home_headers_on_a_local_request_are_ignored():
    headers = {"Host": f"localhost:{PORT}", "Home-User-Login": "evil@x", "Home-User-Name": "Evil"}
    body = make().get("/", headers=headers).json()
    assert body == {"kind": "owner", "login": None, "name": None, "device": None}


def test_the_helper_with_its_secret_brings_a_tailnet_visitor():
    body = make().get("/", headers=tailnet_headers()).json()
    assert body == {"kind": "tailnet", "login": "zoe@example.com", "name": "Zoë 李雷", "device": "Zoë's Pixel"}


@pytest.mark.parametrize("secret", [None, "", "guess"])
def test_the_tailnet_name_without_the_right_secret_is_refused(secret):
    headers = tailnet_headers()
    if secret is None:
        del headers["Home-Helper-Secret"]
    else:
        headers["Home-Helper-Secret"] = secret
    assert make().get("/", headers=headers).status_code == 403


def test_the_secret_with_a_local_host_is_refused():
    headers = tailnet_headers() | {"Host": f"localhost:{PORT}"}
    assert make().get("/", headers=headers).status_code == 403


def test_the_tailnet_name_before_the_helper_is_ready_is_refused():
    assert make(tailnet_host=None).get("/", headers=tailnet_headers()).status_code == 403


@pytest.mark.parametrize("host", ["evil.example", f"localhost:{PORT + 1}", "localhost", f"evil.example:{PORT}"])
def test_any_other_host_is_refused(host):
    assert make().get("/", headers={"Host": host}).status_code == 403


def test_a_request_from_another_machine_is_refused():
    assert make(client_ip="192.168.1.20").get("/", headers={"Host": f"localhost:{PORT}"}).status_code == 403


def test_a_cross_site_post_is_refused():
    headers = {"Host": f"localhost:{PORT}", "Origin": "https://evil.example"}
    assert make().post("/", headers=headers).status_code == 403


def test_a_post_from_the_apps_own_page_is_allowed():
    local = {"Host": f"localhost:{PORT}", "Origin": f"http://localhost:{PORT}"}
    assert make().post("/", headers=local).status_code == 200
    remote = tailnet_headers() | {"Origin": f"https://{TAILNET}"}
    assert make().post("/", headers=remote).status_code == 200


def test_a_post_without_origin_is_refused():
    assert make().post("/", headers={"Host": f"localhost:{PORT}"}).status_code == 403


def test_a_get_without_origin_is_allowed():
    assert make().get("/", headers={"Host": f"localhost:{PORT}"}).status_code == 200


def websocket_app():
    from starlette.routing import WebSocketRoute

    async def ws(websocket):
        await websocket.accept()
        await websocket.send_text(visitor(websocket).kind)
        await websocket.close()

    inner = Starlette(routes=[WebSocketRoute("/ws", ws)])
    app = Gatekeeper(inner, secret=SECRET, port=lambda: PORT, tailnet_host=lambda: TAILNET)
    return TestClient(app, client=("127.0.0.1", 50000))


@pytest.mark.parametrize("origin", [None, "https://evil.example"])
def test_a_cross_site_websocket_is_refused(origin):
    from starlette.websockets import WebSocketDisconnect

    headers = {"Host": f"localhost:{PORT}"} | ({"Origin": origin} if origin else {})
    with pytest.raises(WebSocketDisconnect), websocket_app().websocket_connect("/ws", headers=headers) as ws:
        ws.receive_text()


def test_a_websocket_from_the_apps_own_page_is_allowed():
    headers = {"Host": f"localhost:{PORT}", "Origin": f"http://localhost:{PORT}"}
    with websocket_app().websocket_connect("/ws", headers=headers) as ws:
        assert ws.receive_text() == "owner"


# --- routes that carry their own token (the phone app has no page, so no Origin) ---------------------------


def make_with_tokens():
    routes = [Route("/api/phone/have", who, methods=["POST"]), Route("/api/x", who, methods=["POST"])]
    app = Gatekeeper(
        Starlette(routes=routes), secret=SECRET, port=lambda: PORT, tailnet_host=lambda: TAILNET,
        token_paths=("/api/phone/",),
    )  # fmt: skip
    return TestClient(app, client=("127.0.0.1", 50000))


BEARER = {"Authorization": "Bearer x"}


def test_a_token_route_needs_no_origin():
    r = make_with_tokens().post("/api/phone/have", headers=tailnet_headers() | BEARER)
    assert r.status_code == 200
    assert r.json()["kind"] == "tailnet"


def test_a_token_route_without_a_token_still_needs_the_origin():
    assert make_with_tokens().post("/api/phone/have", headers=tailnet_headers()).status_code == 403


def test_other_routes_still_need_the_origin():
    assert make_with_tokens().post("/api/x", headers=tailnet_headers() | BEARER).status_code == 403


def test_a_token_route_still_needs_the_secret():
    headers = tailnet_headers(secret="guess") | BEARER
    assert make_with_tokens().post("/api/phone/have", headers=headers).status_code == 403
