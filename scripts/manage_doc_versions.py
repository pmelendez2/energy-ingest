#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Manage independent stable backend and compatible integration versions."""
from __future__ import annotations

import argparse
import os
from pathlib import Path
import re
import stat
import sys
import tempfile
import tomllib

ROOT = Path(__file__).resolve().parents[1]
BACKEND = 'energy-ingest'
HA = 'ha-energy-usage'
METADATA = {
    BACKEND: 'release/VERSION',
    HA: 'release/HA_ENERGY_USAGE_VERSION',
}
SEMVER = r'(?:0|[1-9][0-9]*)\.(?:0|[1-9][0-9]*)\.(?:0|[1-9][0-9]*)'
PACKAGES = (
    'energy-api', 'energy-core', 'energy-oauth', 'energy-store',
    'fixture_privacy', 'gb',
)
# energy-core and energy-oauth are not currently workspace members.
LOCKED = {'energy-api', 'energy-store', 'fixture_privacy', 'gb'}
INDEPENDENT = 'gb_profile'
MARKERS = {'README.md': {BACKEND: 1, HA: 1}}
LABELS = {BACKEND: '- Backend development target: ',
          HA: '- HA integration compatibility target: '}
MARKER = re.compile(
    r'<!-- current-version:(energy-ingest|ha-energy-usage) -->'
    r'(v?)(' + SEMVER + r')<!-- /current-version:\1 -->'
)
MARKER_TOKEN = re.compile(r'<!--\s*/?current-version\b')
SKIP = {'.git', 'target', 'dist', 'node_modules', '.venv', '__pycache__'}
IMAGE_FILE = 'deploy/docker-compose/.env.prod.example'
IMAGE_LINE = re.compile(
    r'(?m)^(ENGY_APP_IMAGE=docker\.io/pmelendez2/gb-energy-ingest:)'
    r'(' + SEMVER + r')$'
)


def valid(version: str) -> bool:
    return re.fullmatch(SEMVER, version) is not None


def require(condition: bool, message: str) -> None:
    if not condition:
        raise ValueError(message)


def read(root: Path, path: str) -> str:
    p = root / path
    require(p.is_file() and not p.is_symlink(), f'{path}: missing regular file')
    return p.read_bytes().decode('utf-8')


def metadata(root: Path) -> dict[str, str]:
    values = {}
    for product, path in METADATA.items():
        text = read(root, path)
        require(text.endswith('\n') and valid(text[:-1]),
                f'{path}: expected one stable X.Y.Z version and newline')
        values[product] = text[:-1]
    return values


def replace_version(text: str, old: str, new: str, path: str) -> str:
    pattern = re.compile(r'(?m)^(version\s*=\s*")' + re.escape(old) + r'("\s*)$')
    updated, count = pattern.subn(lambda m: m[1] + new + m[2], text)
    require(count == 1, f'{path}: expected exactly one package version line')
    return updated


def plan(root: Path, product: str | None = None,
         version: str | None = None, *, initialize: bool = False) -> dict[str, str]:
    """Read and validate the entire contract before planning any writes."""
    old = metadata(root)
    new = dict(old)
    if product is not None:
        require(product in old and version is not None and valid(version),
                'Expected stable X.Y.Z version (no leading zeros)')
        new[product] = version
    updates = {}
    workspace = tomllib.loads(read(root, 'Cargo.toml'))['workspace']
    members = set(workspace['members'])
    expected_members = {'crates/' + p for p in LOCKED | {INDEPENDENT}}
    require(members == expected_members,
            'Cargo.toml: workspace members changed; review version contract')
    paths = {p.parent.name for p in (root / 'crates').glob('*/Cargo.toml')}
    require(paths == set(PACKAGES) | {INDEPENDENT},
            'crates/: package inventory changed; review version contract')
    package_versions = {}
    for name in (*PACKAGES, INDEPENDENT):
        path = f'crates/{name}/Cargo.toml'
        text = read(root, path)
        package = tomllib.loads(text)['package']
        require(package['name'] == name, f'{path}: unexpected package name')
        current = package['version']
        require(isinstance(current, str) and (
            valid(current) or (name == INDEPENDENT and
                              re.fullmatch(SEMVER + r'[-+][0-9A-Za-z.+-]+', current))
        ), f'{path}: invalid package version')
        package_versions[name] = current
        if name == INDEPENDENT:
            continue
        expected = '0.1.0' if initialize else old[BACKEND]
        require(current == expected,
                f'{path}: version {current}; expected {expected}')
        updates[path] = replace_version(text, current, new[BACKEND], path)

    path = 'Cargo.lock'
    text = read(root, path)
    local = [p for p in tomllib.loads(text)['package'] if 'source' not in p]
    require(len(local) == len(LOCKED) + 1 and
            {p['name'] for p in local} == LOCKED | {INDEPENDENT},
            'Cargo.lock: local package inventory changed')
    for p in local:
        require(p['version'] == package_versions[p['name']],
                f'Cargo.lock: {p["name"]} differs from its manifest')
    blocks = text.split('[[package]]')
    for i, block in enumerate(blocks[1:], 1):
        item = tomllib.loads('[[package]]' + block)['package'][0]
        if 'source' not in item and item['name'] in LOCKED:
            blocks[i] = replace_version(block, item['version'], new[BACKEND], path)
        # Unqualified local dependency names are expected in this lockfile.
        # Fail closed if that assumption changes.
        for dep in item.get('dependencies', []):
            if dep.split()[0] in LOCKED:
                require(dep in LOCKED,
                        f'Cargo.lock: qualified local dependency: {dep}')
    updates[path] = '[[package]]'.join(blocks)
    tomllib.loads(updates[path])

    text = read(root, IMAGE_FILE)
    matches = list(IMAGE_LINE.finditer(text))
    require(len(matches) == 1 and sum(
        line.startswith('ENGY_APP_IMAGE=') for line in text.splitlines()
    ) == 1, f'{IMAGE_FILE}: expected exactly one versioned image setting')
    expected_image = '0.1.0' if initialize else old[BACKEND]
    require(matches[0][2] == expected_image,
            f'{IMAGE_FILE}: image version differs from {expected_image}')
    updates[IMAGE_FILE] = IMAGE_LINE.sub(lambda m: m[1] + new[BACKEND], text)

    for path in sorted(root.rglob('*.md')):
        rel = path.relative_to(root)
        if set(rel.parts) & SKIP:
            continue
        name = rel.as_posix()
        text = read(root, name)
        matches = list(MARKER.finditer(text))
        require(len(MARKER_TOKEN.findall(text)) == 2 * len(matches),
                f'{name}: malformed or unmatched version marker')
        expected = MARKERS.get(name, {})
        actual = {p: sum(m[1] == p for m in matches) for p in METADATA}
        require(all(actual[p] == expected.get(p, 0) for p in METADATA),
                f'{name}: missing, duplicate or forbidden version marker')
        for m in matches:
            start = text.rfind('\n', 0, m.start()) + 1
            end = text.find('\n', m.end())
            if end == -1:
                end = len(text)
            require(text[start:m.start()] == LABELS[m[1]] and
                    text[m.end():end] == '',
                    f'{name}: misplaced marker for {m[1]}')
            # A marker in a fenced example is never a current reference.
            fences = re.findall(r'(?m)^\s*(`{3,}|~{3,})', text[:start])
            require(len(fences) % 2 == 0, f'{name}: marker in code fence')
            line = text.count('\n', 0, m.start()) + 1
            require(m[3] == old[m[1]],
                    f'{name}:{line}: {m[1]} is {m[3]}; expected {old[m[1]]}')
        if matches:
            updates[name] = MARKER.sub(
                lambda m: f'<!-- current-version:{m[1]} -->{m[2]}'
                          f'{new[m[1]]}<!-- /current-version:{m[1]} -->', text)
    for name in MARKERS:
        require(name in updates, f'{name}: required markers missing')
    api = read(root, 'crates/energy-api/src/lib.rs')
    require(api.count('version = env!("CARGO_PKG_VERSION"),') == 1,
            'crates/energy-api/src/lib.rs: expected Cargo-derived API version')
    candidate = read(root, 'scripts/build-install-candidate.sh')
    require('version="$(<"$root/release/VERSION")"' in candidate,
            'scripts/build-install-candidate.sh: expected release metadata')
    for p, path in METADATA.items():
        updates[path] = new[p] + '\n'
    # Check mode is read-only; only changed files are returned for a setter.
    return {p: v for p, v in updates.items() if read(root, p) != v}


def write_atomic(path: Path, content: str) -> None:
    mode = stat.S_IMODE(path.stat().st_mode)
    fd, temp = tempfile.mkstemp(prefix='.version-', dir=path.parent)
    try:
        with os.fdopen(fd, 'wb') as f:
            f.write(content.encode('utf-8'))
        os.chmod(temp, mode)
        os.replace(temp, path)
    finally:
        if os.path.exists(temp):
            os.unlink(temp)


def apply(root: Path, changes: dict[str, str]) -> None:
    originals = {p: read(root, p) for p in changes}
    written = []
    try:
        for path, text in changes.items():
            write_atomic(root / path, text)
            written.append(path)
        require(not plan(root), 'Post-update version check failed')
    except Exception:
        for path in reversed(written):
            write_atomic(root / path, originals[path])
        raise
    for path in written:
        print(f'Updated {path}')


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument('--check', action='store_true')
    group.add_argument('--set-energy-ingest', dest="backend_version", metavar='VERSION')
    group.add_argument('--set-ha-energy-usage', dest="integration_version", metavar='VERSION')
    parser.add_argument('--root', type=Path, default=ROOT)
    args = parser.parse_args()
    try:
        root = args.root.resolve()
        if args.check:
            require(not plan(root), 'Current version references differ')
        else:
            product = BACKEND if args.backend_version is not None else HA
            version = args.backend_version if product == BACKEND else args.integration_version
            apply(root, plan(root, product, version))
        versions = metadata(root)
        print(f'Version check passed: {BACKEND}={versions[BACKEND]}, '
              f'{HA}={versions[HA]}')
        return 0
    except (ValueError, OSError, KeyError, TypeError) as exc:
        print(f'ERROR: {exc}', file=sys.stderr)
        return 1


if __name__ == '__main__':
    raise SystemExit(main())
