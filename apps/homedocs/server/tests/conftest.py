# SPDX-License-Identifier: AGPL-3.0-or-later
"""Shared test setup: the test helpers (samples, fakes) importable by name. Added at the end of the path, not
the front: homepix's tests import their own test_db and test_indexer by name, and run in the same session."""

import sys
from pathlib import Path

sys.path.append(str(Path(__file__).parent))
