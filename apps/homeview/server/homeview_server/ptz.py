# SPDX-License-Identifier: AGPL-3.0-or-later
"""Pan and tilt, whatever the camera: the joystick held moves the camera that way, let go it stops.

The page sends move(direction) when the joystick is pushed and again every few hundred ms while it's held, and
stop() when it's let go. A Hold stops the camera by itself when the moves stop coming (a phone dropped or out of
signal mustn't leave it turning). Each camera kind has a Mover: start(direction) begins the motion, renew(direction)
is called on each repeat (a camera that only takes steps steps again), stop() ends it."""

import logging
import threading
import time
from typing import Literal, Protocol

Direction = Literal["up", "down", "left", "right"]
DIRECTIONS = ("up", "down", "left", "right")
HOLD_TIMEOUT = 1.5  # seconds without a repeat before the camera is stopped

log = logging.getLogger("homeview.ptz")


class Mover(Protocol):
    def start(self, direction: Direction) -> None: ...

    def renew(self, direction: Direction) -> None: ...

    def stop(self) -> None: ...


class Hold:
    """The camera calls are made outside the lock, so a stop never waits for a start still on its way (a Kasa
    camera takes about a second to start); a start that lands after a stop is stopped again."""

    def __init__(self, mover: Mover, timeout: float = HOLD_TIMEOUT):
        self.mover = mover
        self.timeout = timeout
        self.direction: Direction | None = None
        self._last = 0.0
        self._lock = threading.Lock()
        self._timer: threading.Thread | None = None

    def move(self, direction: Direction) -> None:
        with self._lock:
            self._last = time.monotonic()
            same = self.direction == direction
            self.direction = direction
            if not same and (self._timer is None or not self._timer.is_alive()):
                self._timer = threading.Thread(target=self._watch, name="ptz-hold", daemon=True)
                self._timer.start()
        if same:
            self.mover.renew(direction)
            return
        try:
            self.mover.start(direction)
        except Exception:
            with self._lock:
                if self.direction == direction:
                    self.direction = None
            raise
        with self._lock:
            stopped_meanwhile = self.direction is None
        if stopped_meanwhile:
            self.mover.stop()

    def stop(self) -> None:
        with self._lock:
            self.direction = None
        self.mover.stop()

    def _watch(self) -> None:
        while True:
            time.sleep(self.timeout / 6)
            with self._lock:
                if self.direction is None:
                    return
                if time.monotonic() - self._last < self.timeout:
                    continue
                self.direction = None
            log.info("pan and tilt not renewed; stopping the camera")
            try:
                self.mover.stop()
            except Exception:  # noqa: BLE001 - nobody is waiting for this answer
                log.warning("couldn't stop the camera")
            return
