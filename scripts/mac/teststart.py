#!/usr/bin/env python3
"""Moved to scripts/teststart.py, which also runs on Windows. This keeps the old call working."""

import runpy
from pathlib import Path

if __name__ == "__main__":
    runpy.run_path(str(Path(__file__).resolve().parents[1] / "teststart.py"), run_name="__main__")
