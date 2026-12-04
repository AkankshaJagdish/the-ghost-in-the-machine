#!/usr/bin/env python3
"""Scan the repository for hardcoded secrets. Exit 1 if any are found."""
from __future__ import annotations

import re
import sys
from pathlib import Path

SKIP_DIRS = {".git", "node_modules", ".next", ".venv", "__pycache__", ".hypothesis", ".pytest_cache"}
SKIP_FILES = {"package-lock.json"}
MAX_BYTES = 1_000_000

PATTERNS: dict[str, re.Pattern[str]] = {
    "OpenAI/Anthropic style key": re.compile(r"\bsk-[A-Za-z0-9_-]{20,}"),
    "AWS access key id": re.compile(r"\bAKIA[0-9A-Z]{16}\b"),
    "GitHub token": re.compile(r"\bgh[pousr]_[A-Za-z0-9]{30,}"),
    "Google API key": re.compile(r"\bAIza[0-9A-Za-z_-]{35}\b"),
    "Private key block": re.compile(r"-----BEGIN [A-Z ]*PRIVATE KEY-----"),
    "Generic credential assignment": re.compile(
        r"""(?ix)\b(api[_-]?key|secret|token|password|passwd)\b\s*[:=]\s*["'][A-Za-z0-9_\-/+=]{16,}["']"""
    ),
}


def scan_text(text: str) -> list[tuple[int, str]]:
    """Return (line number, pattern name) for each match."""
    hits: list[tuple[int, str]] = []
    for lineno, line in enumerate(text.splitlines(), start=1):
        for name, pattern in PATTERNS.items():
            if pattern.search(line):
                hits.append((lineno, name))
    return hits


def scan_tree(root: Path) -> list[tuple[Path, int, str]]:
    findings: list[tuple[Path, int, str]] = []
    for path in sorted(root.rglob("*")):
        if not path.is_file() or SKIP_DIRS.intersection(path.relative_to(root).parts):
            continue
        if path.name in SKIP_FILES or path.stat().st_size > MAX_BYTES:
            continue
        if path.name == ".env" or (path.name.startswith(".env.") and path.name != ".env.example"):
            findings.append((path, 0, ".env file present in tree"))
            continue
        try:
            text = path.read_text(encoding="utf-8")
        except (UnicodeDecodeError, OSError):
            continue
        findings.extend((path, ln, name) for ln, name in scan_text(text))
    return findings


def main(argv: list[str]) -> int:
    root = Path(argv[1]) if len(argv) > 1 else Path(__file__).resolve().parent.parent
    findings = scan_tree(root)
    for path, lineno, name in findings:
        print(f"{path.relative_to(root)}:{lineno}: possible secret ({name})")
    if findings:
        print(f"FAIL: {len(findings)} potential secret(s) found")
        return 1
    print("OK: no hardcoded secrets found")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
