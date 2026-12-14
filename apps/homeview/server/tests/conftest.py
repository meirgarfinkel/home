# SPDX-License-Identifier: AGPL-3.0-or-later
"""Shared test setup: the fakes importable by name (added at the end of the path, as homedocs' tests do)."""

import sys
from pathlib import Path

sys.path.append(str(Path(__file__).parent))
