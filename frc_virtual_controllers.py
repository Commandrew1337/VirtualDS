#!/usr/bin/env python3
"""Direct launcher for the FRC virtual-controller program.

Run this file directly on Windows or Linux:

    python frc_virtual_controllers.py

The platform-specific backend is selected automatically by the program.
"""

from __future__ import annotations

import sys
from pathlib import Path


# Make the source folder available even when this file is launched from a
# different working directory.
SOURCE_DIR = Path(__file__).resolve().parent
if str(SOURCE_DIR) not in sys.path:
    sys.path.insert(0, str(SOURCE_DIR))

from virtual_frc_controllers.app import main  # noqa: E402


if __name__ == "__main__":
    raise SystemExit(main())
