# SPDX-License-Identifier: AGPL-3.0-or-later
"""Tests run with this folder on the path, so `synthetic` imports as a module."""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
