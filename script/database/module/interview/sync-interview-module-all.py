#!/usr/bin/env python3
"""Sync all modules' interview.yml to MySQL (default) or Oracle (--db oracle)."""

from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from _assessment_sync import entrypoint  # noqa: E402

if __name__ == "__main__":
    raise SystemExit(entrypoint("interview", single=False))
