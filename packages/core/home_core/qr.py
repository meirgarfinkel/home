# SPDX-License-Identifier: Apache-2.0
"""A QR code as a standalone SVG (with its xmlns), so an <img> can show it: how a phone is pointed at an app."""

import io

import segno


def qr_svg(text: str) -> bytes:
    out = io.BytesIO()
    segno.make(text, error="m").save(out, kind="svg", scale=6, border=2)
    return out.getvalue()
