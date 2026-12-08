# SPDX-License-Identifier: AGPL-3.0-or-later
"""The downloads' program: starts homepix as `python -m homepix_server` does (homepix.spec builds it)."""

import multiprocessing

from homepix_server.__main__ import main

if __name__ == "__main__":
    multiprocessing.freeze_support()  # (a built program started again as a worker must not start HomePix twice)
    main()
