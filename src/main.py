"""Streamlit Cloud entry point kept for existing deployment configuration."""

from __future__ import annotations

import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

# The complete app lives at the repository root. Importing it runs the Streamlit UI.
import app  # noqa: F401, E402
