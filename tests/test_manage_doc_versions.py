# SPDX-License-Identifier: MIT
"""Version-contract regressions in disposable trees, never the live checkout."""
import importlib.util
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

SCRIPT = Path(__file__).resolve().parents[1] / 'scripts/manage_doc_versions.py'
spec = importlib.util.spec_from_file_location('versions', SCRIPT)
v = importlib.util.module_from_spec(spec)
spec.loader.exec_module(v)


class VersionTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        self.put('release/VERSION', '0.1.10\n')
        self.put('release/HA_ENERGY_USAGE_VERSION', '0.1.5\n')
        members = sorted(v.LOCKED | {v.INDEPENDENT})
        self.put('Cargo.toml', '[workspace]\nmembers = [' + ', '.join(
            f'"crates/{p}"' for p in members) + ']\n')
        lock = 'version = 4\n'
        for name in (*v.PACKAGES, v.INDEPENDENT):
            version = '0.1.0' if name == v.INDEPENDENT else '0.1.10'
            self.put(f'crates/{name}/Cargo.toml',
                     f'[package]\nname = "{name}"\nversion = "{version}"\n')
            if name in members:
                lock += f'\n[[package]]\nname = "{name}"\nversion = "{version}"\n'
        self.third_party = ('\n[[package]]\nname = "third-party"\n'
                            'version = "0.1.10"\nsource = "registry+x"\n')
        self.put('Cargo.lock', lock + self.third_party)
        self.put(v.IMAGE_FILE,
                 'ENGY_APP_IMAGE=docker.io/pmelendez2/gb-energy-ingest:0.1.10\n')
        self.put('README.md', '\n'.join(
            v.LABELS[p] + f'<!-- current-version:{p} -->{version}'
            f'<!-- /current-version:{p} -->' for p, version in
            ((v.BACKEND, '0.1.10'), (v.HA, '0.1.5'))) + '\n')
        self.put('docs/releases/0.1.10.md', 'Historical 0.1.10 and 0.1.5\n')
        self.put('crates/energy-api/src/lib.rs',
                 'version = env!("CARGO_PKG_VERSION"),\n')
        self.put('scripts/build-install-candidate.sh',
                 'version="$(<"$root/release/VERSION")"\n')

    def put(self, name, text):
        path = self.root / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text)

    def snapshot(self):
        return {p.relative_to(self.root).as_posix(): p.read_bytes()
                for p in self.root.rglob('*') if p.is_file()}

    def test_read_only(self):
        before = self.snapshot()
        self.assertEqual(v.plan(self.root), {})
        self.assertEqual(before, self.snapshot())

    def test_backend_bump(self):
        before = self.snapshot()
        changes = v.plan(self.root, v.BACKEND, '0.1.11')
        v.apply(self.root, changes)
        after = self.snapshot()
        self.assertEqual(set(changes), {p for p in before if before[p] != after[p]})
        self.assertEqual(len(changes), 10)
        self.assertEqual(after['release/HA_ENERGY_USAGE_VERSION'], b'0.1.5\n')
        self.assertEqual(before['crates/gb_profile/Cargo.toml'],
                         after['crates/gb_profile/Cargo.toml'])
        self.assertIn(self.third_party.encode(), after['Cargo.lock'])
        self.assertEqual(before['docs/releases/0.1.10.md'],
                         after['docs/releases/0.1.10.md'])
        self.assertEqual(v.plan(self.root, v.BACKEND, '0.1.11'), {})

    def test_ha_bump(self):
        changes = v.plan(self.root, v.HA, '0.1.6')
        self.assertEqual(set(changes), {'README.md', 'release/HA_ENERGY_USAGE_VERSION'})
        v.apply(self.root, changes)
        self.assertEqual(v.plan(self.root), {})

    def test_invalid_versions(self):
        for version in ['01.2.3', '1.2', '1.2.3-rc.1', 'v1.2.3', '1.2.3\n']:
            with self.subTest(version=version), self.assertRaises(ValueError):
                v.plan(self.root, v.BACKEND, version)

    def test_stale_metadata_no_write(self):
        self.put('release/VERSION', '0.1.11\n')
        before = self.snapshot()
        with self.assertRaises(ValueError):
            v.plan(self.root, v.HA, '0.1.6')
        self.assertEqual(before, self.snapshot())

    def test_missing_marker(self):
        self.put('README.md', 'No markers\n')
        with self.assertRaises(ValueError):
            v.plan(self.root)

    def test_duplicate_marker(self):
        text = (self.root / 'README.md').read_text()
        self.put('README.md', text + text)
        with self.assertRaises(ValueError):
            v.plan(self.root)

    def test_malformed_marker(self):
        text = (self.root / 'README.md').read_text()
        self.put('README.md', text.replace('/current-version:', '/current-version:bad-', 1))
        with self.assertRaises(ValueError):
            v.plan(self.root)

    def test_historical_marker_rejected(self):
        self.put('docs/releases/0.1.10.md', (self.root / 'README.md').read_text())
        with self.assertRaises(ValueError):
            v.plan(self.root)

    def test_wrong_placement(self):
        text = (self.root / 'README.md').read_text()
        self.put('README.md', '```text\n' + text + '```\n')
        with self.assertRaises(ValueError):
            v.plan(self.root)

    def test_stale_lock(self):
        text = (self.root / 'Cargo.lock').read_text()
        self.put('Cargo.lock', text.replace('0.1.10', '0.1.9', 1))
        with self.assertRaises(ValueError):
            v.plan(self.root)

    def test_stale_image(self):
        self.put(v.IMAGE_FILE,
                 'ENGY_APP_IMAGE=docker.io/pmelendez2/gb-energy-ingest:0.1.9\n')
        with self.assertRaises(ValueError):
            v.plan(self.root)

    def test_invalid_update_is_atomic(self):
        self.put('README.md', 'bad markers\n')
        before = self.snapshot()
        with self.assertRaises(ValueError):
            v.apply(self.root, v.plan(self.root, v.BACKEND, '0.1.11'))
        self.assertEqual(before, self.snapshot())

    def test_write_error_rolls_back(self):
        changes = v.plan(self.root, v.BACKEND, '0.1.11')
        before = self.snapshot()
        original = v.write_atomic
        calls = 0

        def once(path, content):
            nonlocal calls
            calls += 1
            if calls == 2:
                raise OSError('simulated write failure')
            original(path, content)

        with patch.object(v, 'write_atomic', side_effect=once):
            with self.assertRaises(OSError):
                v.apply(self.root, changes)
        self.assertEqual(before, self.snapshot())


if __name__ == '__main__':
    unittest.main()
