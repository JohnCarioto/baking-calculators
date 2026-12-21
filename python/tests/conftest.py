# Copyright 2026 John Carioto. Licensed under the Apache License, Version 2.0 (see LICENSE and NOTICE).
"""Pytest configuration adding python/src to sys.path."""

from __future__ import annotations

from pathlib import Path
import sys

SRC_DIR = Path(__file__).resolve().parent.parent / "src"
if str(SRC_DIR) not in sys.path:
    sys.path.insert(0, str(SRC_DIR))
