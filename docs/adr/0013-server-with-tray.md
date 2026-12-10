# 0013. Each app is one program: the server plus a tray icon, opened in the normal browser

- Status: accepted
- Date: 2026-11-27

## Context

Since the apps are for anyone (ADR 0010), something has to start the server, show it's running and start it at
login. Some file actions can't be done by a browser: show in folder, open in an editor, the system Trash, files
on the system clipboard. But when an app is used at `localhost` the server is on the same computer as the
person using it, so the server can do those itself.

## Options

1. **Server and tray in one program, opening the default browser.** Built per system with PyInstaller, as the
   old homepix and homedocs installers were.
2. A Tauri wrapper per app: a window of its own, but WebKitGTK on Linux is slower and plays fewer video formats
   than Chrome or Firefox, against ADR 0008, and it's a second build chain per app.
3. Nothing visible: a background service and a bookmark. No sign it's running, no easy way to quit.

## Decision

Option 1.

- Each app is one download per system: its server plus a tray icon (Open, Start with this computer, Quit).
  It opens in the person's default browser.
- **All changes to files are made by the server,** on the computer it runs on, through homepix's journaled
  file operations (organize, rename, move, delete, metadata, rotate), whichever device asked. A phone on the
  tailnet can organize or delete the computer's photos too, with the same preview and Undo.
- **Show in folder** and **open in another app** are done by the server on its own computer, and are shown
  only to requests from `localhost` (they mean nothing on a phone).
- **Delete** goes to the computer's system Trash (the old `core/trash.py`: freedesktop.org on Linux, the
  Recycle Bin, the Finder's Trash).
- **Files on the system clipboard** (copy in homepix, paste into the file manager) are dropped for now.

## Consequences

- No Tauri, no Electron. The old homeview's Electron shell is not carried over.
- Installers, start at login and updates are built on the old homepix packaging (PyInstaller, .deb, AppImage,
  Windows installer, Mac disk image); their details are ported when phase 3 packages homepix.
- The browser never touches files on the device it runs on, except uploads the person picks and downloads
  (export).

## Update (2026-12-10): the tray's menu on Linux
pystray's Linux menus need PyGObject, which pip can't build without the system's headers; without it pystray
shows an X11 icon with no menu, so on Linux the menu never appeared. `home_core.sni` now shows the icon as a
StatusNotifierItem with a dbusmenu menu, over D-Bus with jeepney (pure Python). Xfce, KDE, Cinnamon, MATE, Budgie
and GNOME with its AppIndicator extension show it; a left click opens the app, the menu has the rest. Where no
desktop takes one (no StatusNotifierWatcher), pystray is used as before. It has no hover tooltip.
