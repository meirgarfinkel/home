# SPDX-License-Identifier: AGPL-3.0-or-later
import threading
import time

from homedocs_server import keeper


class FakeEngine:
    def __init__(self):
        self.runs = 0
        self.ran = threading.Event()

    def index(self):
        self.runs += 1
        self.ran.set()


def wait_for(cond, timeout=3.0):
    end = time.monotonic() + timeout
    while time.monotonic() < end:
        if cond():
            return True
        time.sleep(0.01)
    return False


def test_a_nudge_indexes_now():
    e = FakeEngine()
    keeper.keep(e, every_s=60).nudge()
    assert e.ran.wait(3)


def test_it_indexes_every_few_minutes_without_a_nudge():
    e = FakeEngine()
    keeper.keep(e, every_s=0.05)
    assert wait_for(lambda: e.runs >= 2)


def test_one_keeper_per_engine():
    e = FakeEngine()
    assert keeper.keep(e, every_s=60) is keeper.keep(e, every_s=60)


def test_a_failed_run_doesnt_stop_it():
    class Flaky(FakeEngine):
        def index(self):
            super().index()
            if self.runs == 1:
                raise RuntimeError("a bad file")

    e = Flaky()
    keeper.keep(e, every_s=0.05)
    assert wait_for(lambda: e.runs >= 2)
