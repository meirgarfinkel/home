# SPDX-License-Identifier: Apache-2.0
"""The check every request passes before it reaches an app (ADR 0011, 0015, 0017).

The server listens on 127.0.0.1 only, so every request comes from this computer: either a browser here, which
is the computer's owner, or the app's Tailscale helper, which forwards a tailnet visitor and proves itself
with the per-run secret. Everything else is refused:

- a request from any other address;
- a `Host` that isn't `localhost`/`127.0.0.1` on the app's port or, with the secret, the app's tailnet name
  (this stops DNS rebinding);
- identity headers without the secret, which are ignored, and the secret with a local `Host`;
- a state-changing request or any WebSocket whose `Origin` isn't the app's own page (no cross-site requests),
  except an HTTP request to one of `token_paths` that carries `Authorization: Bearer …`: a native app (the
  phone's) has no page, and a browser can't send that header cross-site without CORS, which no app allows. The
  route itself checks the token.
"""

import hmac
from collections.abc import Callable
from dataclasses import dataclass
from typing import Literal
from urllib.parse import unquote

from fastapi import HTTPException
from starlette.requests import Request
from starlette.responses import PlainTextResponse
from starlette.types import ASGIApp, Receive, Scope, Send

SAFE_METHODS = {"GET", "HEAD", "OPTIONS"}
LOCAL_CLIENTS = {"127.0.0.1", "::1"}


@dataclass(frozen=True)
class Visitor:
    kind: Literal["owner", "tailnet"]
    login: str | None = None
    name: str | None = None
    device: str | None = None


OWNER = Visitor(kind="owner")


def visitor(request: Request) -> Visitor:
    """Who sent this request, as the gatekeeper found."""
    return request.state.visitor


def visitor_view(request: Request) -> dict:
    """Who is asking, for an app's page: the owner, or a tailnet visitor with their login, name and device."""
    v = visitor(request)
    if v.kind == "owner":
        return {"kind": "owner"}
    return {"kind": "tailnet", "login": v.login, "name": v.name, "device": v.device}


def require_owner(request: Request, message: str = "Only on the computer this app runs on.") -> None:
    """For routes that change things on the computer: a phone or a tailnet visitor gets a 403 with `message`."""
    if visitor(request).kind != "owner":
        raise HTTPException(403, message)


class Gatekeeper:
    def __init__(
        self,
        app: ASGIApp,
        *,
        secret: str,
        port: Callable[[], int],
        tailnet_host: Callable[[], str | None],
        token_paths: tuple[str, ...] = (),
    ):
        self.app = app
        self.secret = secret
        self.port = port
        self.tailnet_host = tailnet_host
        self.token_paths = token_paths

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] not in ("http", "websocket"):
            await self.app(scope, receive, send)
            return
        found = self._check(scope)
        if isinstance(found, str):
            if scope["type"] == "websocket":
                await send({"type": "websocket.close", "code": 1008, "reason": found})
            else:
                await PlainTextResponse(found, status_code=403)(scope, receive, send)
            return
        scope.setdefault("state", {})["visitor"] = found
        await self.app(scope, receive, send)

    def _check(self, scope: Scope) -> Visitor | str:
        """The visitor, or why the request is refused."""
        headers = {k.decode("latin-1").lower(): v.decode("latin-1") for k, v in scope["headers"]}
        client = scope.get("client")
        if not client or client[0] not in LOCAL_CLIENTS:
            return "Not from this computer."
        host = headers.get("host", "")
        given = headers.get("home-helper-secret")
        tailnet_host = self.tailnet_host()

        if tailnet_host and host == tailnet_host:
            if not given or not hmac.compare_digest(given.encode(), self.secret.encode()):
                return "Wrong address."
            found = Visitor(
                kind="tailnet",
                login=unquote(headers.get("home-user-login", "")) or None,
                name=unquote(headers.get("home-user-name", "")) or None,
                device=unquote(headers.get("home-device", "")) or None,
            )
            origin = f"https://{host}"
        elif host in (f"localhost:{self.port()}", f"127.0.0.1:{self.port()}") and given is None:
            found = OWNER
            origin = f"http://{host}"
        else:
            return "Wrong address."

        changes_things = scope["type"] == "websocket" or scope["method"] not in SAFE_METHODS
        own_token = (
            scope["type"] == "http"
            and scope["path"].startswith(self.token_paths)
            and headers.get("authorization", "").startswith("Bearer ")
        )
        if changes_things and not own_token and headers.get("origin") != origin:
            return "This request didn't come from the app's own page."
        return found
