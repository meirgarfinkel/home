# SPDX-License-Identifier: AGPL-3.0-or-later
"""The program PyInstaller freezes into the homepix bundle (the entry script; the server's own entry is
`homepix_server.__main__`, which must be imported, not run, from a frozen script)."""

from homepix_server.__main__ import main

if __name__ == "__main__":
    main()
