# SPDX-License-Identifier: AGPL-3.0-or-later
"""Pan and tilt on a Kasa camera (LINKIE module smartlife.cam.ipcamera.ptz), ported from the old homeview.

Measured on a KC410S: set_move is one fixed step; set_target glides smoothly (~450 units/s) and stops by itself at
the end of travel when the target is past it; set_stop halts either at once. So a held joystick sends one
set_target at the far edge in that direction, and letting go sends set_stop, on a connection opened when the move
began (the camera's TLS handshake is slow, and it answers nothing else while one runs). A camera without set_target
gets set_move steps, again on each repeat."""

import contextlib
import threading
import time

from ..ptz import Direction
from .linkie import NOT_SUPPORTED, Linkie, LinkieError

FAR = 99_999  # (further than the travel in any direction; KC410S: x ±1934, y ±387)
STEP_SPEED = 5
STEP_EVERY = 0.6  # seconds between steps while held, for a camera that only steps
SPARE_FOR = 8.0  # seconds a spare connection is trusted (the camera keeps an idle one at least 10 s)
MOVE = {"up": "top", "down": "bottom", "left": "left", "right": "right"}


def edge(x: int, y: int, direction: Direction) -> dict:
    """A target past the end of travel that way, the other axis kept. Whole numbers: the camera refuses 12.0
    ("The parameter format error", err_code -41202)."""
    return {
        "left": {"x": -FAR, "y": y},
        "right": {"x": FAR, "y": y},
        "up": {"x": x, "y": FAR},
        "down": {"x": x, "y": -FAR},
    }[direction]


class KasaMover:
    def __init__(self, linkie: Linkie):
        self.linkie = linkie
        self.steps_only = False
        self._spare = None
        self._spare_at = 0.0
        self._last_step = 0.0
        self._lock = threading.Lock()

    def _keep_spare(self) -> None:
        with contextlib.suppress(Exception):
            spare = self.linkie.spare()
            with self._lock:
                old, self._spare, self._spare_at = self._spare, spare, time.monotonic()
            if old is not None:
                old.close()

    def _take_spare(self):
        with self._lock:
            spare, self._spare = self._spare, None
            fresh = time.monotonic() - self._spare_at < SPARE_FOR
        if spare is not None and not fresh:
            spare.close()
            return None
        return spare

    def start(self, direction: Direction) -> None:
        self._keep_spare()
        if not self.steps_only:
            try:
                at = self.linkie.call("ptz", "get_position")
                x, y = round(float(at.get("x", 0))), round(float(at.get("y", 0)))
                self.linkie.call("ptz", "set_target", edge(x, y, direction))
                return
            except LinkieError as e:
                if e.code not in NOT_SUPPORTED:
                    raise
                self.steps_only = True
        self._step(direction)

    def renew(self, direction: Direction) -> None:
        if self.steps_only and time.monotonic() - self._last_step >= STEP_EVERY:
            self._step(direction)

    def _step(self, direction: Direction) -> None:
        self._last_step = time.monotonic()
        self.linkie.call("ptz", "set_move", {"direction": MOVE[direction], "speed": STEP_SPEED})

    def stop(self) -> None:
        self.linkie.call("ptz", "set_stop", {}, conn=self._take_spare())


def has_ptz(linkie: Linkie) -> bool:
    """Whether the camera pans and tilts: it reports a position."""
    try:
        linkie.call("ptz", "get_position")
        return True
    except LinkieError:
        return False
