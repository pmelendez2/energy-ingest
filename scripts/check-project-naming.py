#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Reject obsolete project spelling in tracked text."""
from pathlib import Path
import subprocess
import sys

TOKEN = "energy" + "_ingest"


def check(root):
    result = subprocess.run(
        ["git", "grep", "-I", "-n", "-F", TOKEN, "--"],
        cwd=root, capture_output=True, text=True, check=False,
    )
    if result.returncode not in (0, 1):
        print(result.stderr, file=sys.stderr)
        return 2
    if result.returncode == 0:
        print(result.stdout, end="", file=sys.stderr)
        return 1
    print("Naming check passed: no legacy project spelling")
    return 0


if __name__ == "__main__":
    sys.exit(check(Path(__file__).resolve().parents[1]))
