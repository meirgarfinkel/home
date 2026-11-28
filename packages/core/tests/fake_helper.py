# SPDX-License-Identifier: Apache-2.0
"""A stand-in for the Go helper in tests. Each argument is a step:

- `emit:<json>` prints that event; `say:<text>` prints a non-JSON line
- `sleep:<seconds>`; `exit:<code>` exits; `wait` waits until stdin closes, then exits 0

Each start appends a line to the file named by FAKE_HELPER_LOG, if set.
"""

import os
import sys
import time

if log := os.environ.get("FAKE_HELPER_LOG"):
    with open(log, "a") as f:
        f.write("start\n")

for step in sys.argv[1:]:
    kind, _, arg = step.partition(":")
    if kind == "emit" or kind == "say":
        print(arg, flush=True)
    elif kind == "sleep":
        time.sleep(float(arg))
    elif kind == "exit":
        sys.exit(int(arg))
    elif kind == "wait":
        sys.stdin.read()
        sys.exit(0)
