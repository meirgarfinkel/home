# SPDX-License-Identifier: AGPL-3.0-or-later
"""homedocs server: questions answered with quotes from your own documents."""

import os

# ONNX Runtime reports usage to Microsoft on a timer unless this is set before it loads (its Python
# disable_telemetry_events() doesn't stop it, measured with 1.32). homedocs sends nothing.
os.environ["ORT_DISABLE_TELEMETRY"] = "1"
