# SPDX-License-Identifier: AGPL-3.0-or-later
# PyInstaller's recipe for the downloads (build_linux.sh, build_windows.ps1): one folder, dist/HomePix/, holding the
# program and its own Python and libraries. The build scripts then add, beside the program, what homepix finds
# there when built (homepix_server/bundle.py): web/ (the page), home-tailnet (the Tailscale helper) and exiftool/.
import sys
from pathlib import Path

from PyInstaller.utils.hooks import collect_submodules

HERE = Path(SPECPATH)
SERVER = HERE.parent / "server" / "homepix_server"
WINDOWS = sys.platform == "win32"
ICON = None
if WINDOWS:  # the program's icon in Explorer and the Start menu: made from the tray's logo
    from PIL import Image

    ICON = str(Path(workpath) / "homepix.ico")  # (workpath is --workpath\homepix: build_windows.ps1 gives it to the installer)
    Image.open(SERVER / "homepix-icon.png").save(ICON, sizes=[(16, 16), (32, 32), (48, 48), (64, 64), (256, 256)])

a = Analysis(
    [str(HERE / "entry.py")],
    datas=[(str(SERVER / "homepix-icon.png"), "homepix_server")],
    # loaded by name at run time, which PyInstaller can't see
    hiddenimports=[
        *collect_submodules("uvicorn"),
        "pystray._win32" if WINDOWS else "pystray._xorg",
    ],
    excludes=["tkinter", "matplotlib", "IPython", "pytest", "scipy", "pandas", "yaml"],
    noarchive=False,
)
pyz = PYZ(a.pure)
exe = EXE(
    pyz,
    a.scripts,
    [],
    exclude_binaries=True,
    name="HomePix",
    console=False,  # (no console window on Windows; on Linux it's the same program either way)
    icon=ICON,
)
coll = COLLECT(exe, a.binaries, a.datas, name="HomePix")
