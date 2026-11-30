# SPDX-License-Identifier: MIT
"""Exercise the naming gate against temporary tracked repositories."""
import importlib.util
from pathlib import Path
import subprocess
import tempfile
import unittest

spec = importlib.util.spec_from_file_location(
    "naming", Path(__file__).resolve().parents[1] /
    "scripts/check-project-naming.py")
naming = importlib.util.module_from_spec(spec)
spec.loader.exec_module(naming)


class NamingTests(unittest.TestCase):
    def test_tracked_names(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            subprocess.run(["git", "init", "-q", directory], check=True)
            path = root / "example.txt"
            path.write_text("energy-ingest\nenergy_usage\n")
            subprocess.run(["git", "add", "example.txt"], cwd=root,
                           check=True)
            self.assertEqual(naming.check(root), 0)
            path.write_text("DB=" + naming.TOKEN + "\n")
            self.assertEqual(naming.check(root), 1)

    def test_git_failure(self):
        with tempfile.TemporaryDirectory() as directory:
            self.assertEqual(naming.check(directory), 2)

    def test_database_character_class(self):
        for value, expected in [("energy-ingest", 0),
                                ("energy-ingest-test", 0),
                                ("bad;name", 1), ("bad'", 1),
                                ("bad`", 1), ("", 1)]:
            result = subprocess.run(
                ["sh", "-c", 'case "$1" in '
                 "''|*[!A-Za-z0-9_-]*) exit 1;; esac", "sh", value],
                check=False)
            self.assertEqual(result.returncode, expected)
