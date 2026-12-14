# SPDX-License-Identifier: AGPL-3.0-or-later
"""The "TP-Link Smart Home" autokey XOR cipher: Kasa devices use it for discovery (UDP 9999) and, wrapped in
base64, for a camera's LINKIE API. Obfuscation, not encryption: the key is a public constant."""

import json

INITIAL_KEY = 0xAB


def encrypt(plain: bytes) -> bytes:
    out = bytearray(len(plain))
    key = INITIAL_KEY
    for i, b in enumerate(plain):
        key ^= b
        out[i] = key
    return bytes(out)


def decrypt(cipher: bytes) -> bytes:
    out = bytearray(len(cipher))
    key = INITIAL_KEY
    for i, b in enumerate(cipher):
        out[i] = b ^ key
        key = b
    return bytes(out)


def encrypt_json(value: object) -> bytes:
    return encrypt(json.dumps(value, separators=(",", ":")).encode())


def decrypt_json(cipher: bytes) -> object:
    return json.loads(decrypt(cipher).decode("utf-8"))
