# ruff: noqa: E501 (the SVG template's lines)
"""Draws the README's download buttons (docs/readme/buttons/*.svg) in the design system's colours.

Run after changing a button: python3 docs/readme/make_buttons.py
The platform marks in icons/ are from Simple Icons (CC0-1.0); windows.svg is four plain squares.
"""

import re
from pathlib import Path

HERE = Path(__file__).parent
OUT = HERE / "buttons"

W, H, R = 232, 60, 14
FONT = "-apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, Helvetica, Arial, sans-serif"

# name: (icon, small line, big line)
BUTTONS = {
    "linux-appimage": ("linux", "AppImage · any distribution", "Linux"),
    "linux-deb": ("debian", ".deb · Debian, Ubuntu", "Linux"),
    "linux-arm": ("debian", ".deb · Raspberry Pi", "Linux ARM"),
    "windows": ("windows", "Installer", "Windows"),
    "mac": ("apple", "Apple chip", "Mac"),
    "android": ("android", "APK", "Android"),
    "iphone": ("apple", "Test build", "iPhone"),
}

# The design system's accent (packages/design/tokens/day.json): a lit face over a darker edge.
ON = {"top": "#c4683b", "bottom": "#9a4a24", "edge": "#7a3a1c", "ink": "#fff7ee", "sub": "#fde3cf"}
OFF = {"top": "#e3e6e9", "bottom": "#d3d7db", "edge": "#b9bec4", "ink": "#5a6067", "sub": "#5a6067"}


def icon_path(name: str) -> str:
    svg = (HERE / "icons" / f"{name}.svg").read_text()
    return re.search(r' d="([^"]+)"', svg).group(1)


def button(icon: str, sub: str, big: str, c: dict, arrow: bool) -> str:
    gid = "on" if arrow else "off"
    mark = (
        f'<path d="M{W - 34} 22v13m-6-6 6 6 6-6" fill="none" stroke="{c["ink"]}" '
        'stroke-width="2.4" stroke-linecap="round" stroke-linejoin="round" opacity=".9"/>'
        if arrow
        else ""
    )
    return f"""<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H + 6}" viewBox="0 0 {W} {H + 6}" role="img" aria-label="{big}: {sub}">
<title>{big}: {sub}</title>
<defs>
<linearGradient id="{gid}-face" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="{c["top"]}"/><stop offset="1" stop-color="{c["bottom"]}"/></linearGradient>
<linearGradient id="{gid}-shine" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#fff" stop-opacity=".22"/><stop offset=".55" stop-color="#fff" stop-opacity="0"/></linearGradient>
</defs>
<rect x="1" y="5" width="{W - 2}" height="{H}" rx="{R}" fill="#14202a" opacity=".18"/>
<rect x="1" y="3" width="{W - 2}" height="{H}" rx="{R}" fill="{c["edge"]}"/>
<rect x="1" y="1" width="{W - 2}" height="{H - 1}" rx="{R}" fill="url(#{gid}-face)"/>
<rect x="1" y="1" width="{W - 2}" height="{H - 1}" rx="{R}" fill="url(#{gid}-shine)"/>
<rect x="1.5" y="1.5" width="{W - 3}" height="{H - 2}" rx="{R - 0.5}" fill="none" stroke="#fff" stroke-opacity=".28"/>
<g transform="translate(18 {(H - 26) / 2 + 0.5}) scale({26 / 24})" fill="{c["ink"]}"><path d="{icon_path(icon)}"/></g>
<text x="58" y="25" font-family="{FONT}" font-size="12" fill="{c["sub"]}">{sub}</text>
<text x="58" y="45" font-family="{FONT}" font-size="19" font-weight="600" fill="{c["ink"]}">{big}</text>
{mark}
</svg>
"""


def main() -> None:
    OUT.mkdir(exist_ok=True)
    for name, (icon, sub, big) in BUTTONS.items():
        (OUT / f"{name}.svg").write_text(button(icon, sub, big, ON, True))
        (OUT / f"{name}-soon.svg").write_text(button(icon, "Coming soon", big, OFF, False))


if __name__ == "__main__":
    main()
