# SPDX-License-Identifier: AGPL-3.0-or-later
"""How a Kasa camera's password goes into its login (HTTP Basic, the username being the account email or the
camera's own login). From the Kasa app: the camera lists the schemes it takes in its sysinfo's `c_opt`
(0 = base64, 1 = MD5) and the highest wins; newer firmware says [0, 1], so MD5."""

import base64
import hashlib

CIPHER_OPTION = {0: "base64", 1: "md5"}


def encode_password(password: str, encoding: str) -> str:
    if encoding == "md5":
        return hashlib.md5(password.encode()).hexdigest()  # noqa: S324 - the camera's own scheme
    return base64.b64encode(password.encode()).decode()


def basic_auth(username: str, password: str, encoding: str) -> str:
    token = f"{username}:{encode_password(password, encoding)}".encode()
    return "Basic " + base64.b64encode(token).decode()


def encodings_for(c_opt: list | None) -> list[str]:
    """Encodings to try, the camera's favourite first."""
    known = sorted({n for n in (c_opt or []) if n in CIPHER_OPTION}, reverse=True)
    order = [CIPHER_OPTION[n] for n in known]
    return order + [e for e in ("md5", "base64") if e not in order]
