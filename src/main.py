"""Streamlit Cloud entry point kept for existing deployment configuration."""

from __future__ import annotations

import runpy
import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

# Execute the full app on every Streamlit rerun; a cached plain import would
# otherwise render the UI only the first time the script runs.
runpy.run_path(str(PROJECT_ROOT / "app.py"), run_name="__main__")
