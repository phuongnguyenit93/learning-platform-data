#!/usr/bin/env python3
"""Read-only report of modules missing Interview data (MySQL default, --db oracle)."""

from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from _missing_data_report import entrypoint  # noqa: E402

if __name__ == "__main__":
    raise SystemExit(entrypoint("interview"))
