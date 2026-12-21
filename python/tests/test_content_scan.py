# Copyright 2026 John Carioto. Licensed under the Apache License, Version 2.0 (see LICENSE and NOTICE).
"""Forbidden-word scan across python/ and README/CONTRIBUTING documentation files."""

from __future__ import annotations

from pathlib import Path
import re

ROOT = Path(__file__).resolve().parents[2]
THIS_FILE = Path(__file__).resolve()

FORBIDDEN_PATTERNS: list[tuple[str, re.Pattern[str]]] = [
    ("cookbook", re.compile(r"\bcookbook\b", re.IGNORECASE)),
    ("Companion", re.compile(r"\bcompanion\b", re.IGNORECASE)),
    ("Vercel", re.compile(r"\bvercel\b", re.IGNORECASE)),
    ("Ch <digit>", re.compile(r"\bCh\s+\d", re.IGNORECASE)),
    ("Tier 1/2/3", re.compile(r"\bTier\s+[123]\b", re.IGNORECASE)),
    ("Engineering Baking", re.compile(r"Engineering\s+Baking", re.IGNORECASE)),
]


def _scan_targets() -> list[Path]:
    targets: list[Path] = []
    for name in ("README.md", "CONTRIBUTING.md"):
        p = ROOT / name
        if p.exists():
            targets.append(p)
    py_dir = ROOT / "python"
    for p in py_dir.rglob("*"):
        if not p.is_file():
            continue
        if "__pycache__" in p.parts or p.suffix in (".pyc", ".pyo"):
            continue
        if p.resolve() == THIS_FILE:
            continue
        targets.append(p)
    return sorted(targets)


def test_python_and_docs_contain_no_forbidden_book_words() -> None:
    targets = _scan_targets()
    assert len(targets) >= 10
    violations: list[str] = []
    for path in targets:
        text = path.read_text(encoding="utf-8", errors="ignore")
        rel = path.relative_to(ROOT)
        for label, pat in FORBIDDEN_PATTERNS:
            if pat.search(text):
                violations.append(f"{rel}: matched {label}")
    assert not violations, violations
