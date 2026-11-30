<!-- SPDX-License-Identifier: MIT -->

# Independent software version management

**Purpose:** Maintain release targets without coupling the backend and
Home Assistant integration release schedules.

**Intended Audience:** Developers and release maintainers.

## Authoritative metadata

- `release/VERSION` is the stable backend development target.
- `release/HA_ENERGY_USAGE_VERSION` is the intended compatible integration
  version. It is not proof of a validated deployment or published release.
- `crates/gb_profile/Cargo.toml` independently controls the standalone
  profile tool and its release tags. See [profile releases](PROFILE_RELEASES.md).

The manager synchronizes the six backend package manifests, their local
workspace entries in `Cargo.lock`, the source production image example,
and the backend marker in the root README. The two currently unused Rust
package manifests remain synchronized even though they are not workspace
members. The standalone profile tool and third-party lock entries remain
independent. OpenAPI metadata derives from the API's Cargo package version;
installation-candidate filenames derive from `release/VERSION`.

## Commands

Run from the repository root with Python 3.11 or newer:

```bash
python3 scripts/manage_doc_versions.py --check
```

To change a version, replace `X.Y.Z` below with a valid stable version.
The commands are alternatives, not a sequence to run unchanged:

```bash
python3 scripts/manage_doc_versions.py --set-energy-ingest X.Y.Z
python3 scripts/manage_doc_versions.py --set-ha-energy-usage X.Y.Z
```

The setter validates the original contract before writing anything. Use a
clean working tree and inspect the resulting diff. A repeated update to the
same value makes no changes. Ordinary write errors trigger restoration of
files already replaced; do not edit the checkout concurrently. Git remains
the recovery mechanism for abrupt interruption or filesystem failure.

The README contains exactly one machine-managed version line for each
product. Keep its labels and paired product-specific markers intact when
editing the document. Do not place markers in historical release notes,
ADRs, dated validation evidence, or examples. To add another maintained
reference, update the manager's explicit contract and its regression tests.
Historical records and dependency versions are not search-and-replace targets.

## Release verification

After a backend bump, create and review separate version-matched release
notes in `docs/releases/`; do not rewrite the notes for a published release.
The version manager does not create tags, publish images, generate release
notes, or claim a compatibility target has been tested. Installation users
must obtain a verified published release rather than use a source target.

Run the read-only check, regression tests, release-note validation and full
isolated verification before publication:

```bash
python3 scripts/manage_doc_versions.py --check
python3 -m unittest discover -s tests -p 'test_*.py'
python3 scripts/check-doc-release.py
python3 scripts/check-release-notes.py
bash scripts/test-prod-release-versions.sh
bash deploy/docker-compose/test.sh
```

Private release candidates continue to use explicit `X.Y.Z-rc.N` package
and image tags. The authoritative backend target remains stable SemVer;
packaging rewrites the installer template to the requested candidate image.
The stable publication tag must match the backend development target.
See the [production release checklist](PRODUCTION_RELEASE_CHECKLIST.md).
