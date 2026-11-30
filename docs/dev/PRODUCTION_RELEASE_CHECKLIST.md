<!-- SPDX-License-Identifier: MIT -->
# Production release verification

**Purpose:** Describe required checks and publication procedures for
production container releases.

**Intended Audience:** Release maintainers and CI/CD operators.

This checklist is not an end-user installation guide. For installation
see [Installation](../INSTALLATION.md).

## Mandatory checks before tagging

1. Clean Git tree, code review, and `scripts/check-publication.sh`.
2. `bash scripts/audit-dependencies.sh` (RustSec audit).
3. `./deploy/docker-compose/test.sh` (isolated Rust test suite).
4. `bash scripts/check-prod-package.sh` to validate the intended
   production installer ZIP, image reference, executable modes, and scripts.
5. `docker build -f docker/Dockerfile.prod -t energy-ingest:release-check .`.
6. `./scripts/check-prod-image.sh energy-ingest:release-check`.
7. `./scripts/audit-prod-release.sh energy-ingest:release-check`.
8. `ENGY_TEST_IMAGE=energy-ingest:release-check ./scripts/test-prod-runtime.sh`.
9. `ENGY_TEST_IMAGE=energy-ingest:release-check \
   bash scripts/test-prod-e2e.sh` using approved sanitized XML.
   Confirm identical reimport, utility meter-number persistence/privacy,
   and rejection of conflicting resource ownership.
10. ARM64 Buildx build and administrative CLI/root-denial smoke tests.
11. Review critical CVE findings, build inputs, SBOM, and provenance.
12. Verify the source is on `main` and GitHub checks have passed.

## Stable release gate

Run `python3 scripts/manage_doc_versions.py --check` and review
[version management](VERSION_MANAGEMENT.md) before tagging.

Before tagging, run `bash scripts/audit-dependencies.sh` and
`bash scripts/test-prod-release-versions.sh` in addition to the
mandatory checks above. CI also audits Rust dependencies.

After publication, the Docker workflow runs
`scripts/verify-published-image.sh` against the expected registry digest
and verifies both `linux/amd64` and `linux/arm64`. Its success summary
is written only after this check passes. Inspect the completed workflow
and verify the image tag and digest before upgrading production.

For an existing `piha-w` installation, retain the current Compose
project, MariaDB volume, application credentials, and imported readings.
Do not use database-reset or teardown commands during the upgrade.
Verify the API response includes the expected utility-company name,
then validate Home Assistant integration against the upgraded API.

## Publishing

The intended stable release version is stored in `release/VERSION`.
Stable production packages and public release tags must match this
version. Run `bash scripts/check-prod-package.sh` without arguments
to validate the intended stable package.

Private release candidates use an explicit `X.Y.Z-rc.N` version.
The private RC publisher validates the requested version, requires
a clean and synchronized `main` checkout, and checks that the
requested registry tag does not already exist.

Historical release reproduction requires the appropriate source
checkout and release metadata. Do not treat a current source
checkout as equivalent to a historical release.

Publish only by pushing an annotated `energy-ingest-vX.Y.Z` tag.
The Docker workflow pushes AMD64 and ARM64 version tags, not `latest`.
Afterward inspect the image digest and both platform manifests, then
validate on a native Raspberry Pi 5 before production deployment.

## Historical release 0.1.0 evidence

GitHub Actions run `38649034462` passed isolated verification, Trivy,
MariaDB-backed runtime checks, sanitized XML import, an authenticated
API query, ARM64 QEMU smoke tests, and multi-platform publication.
The published image was separately pulled and executed natively on
Raspberry Pi 5 `piha` (ARM64); the full database deployment on `piha`
was not exercised. See
[release validation](../testing/RELEASE_0_1_0_VALIDATION.md).

Inspect the published index with:

```bash
docker buildx imagetools inspect \
  docker.io/pmelendez2/gb-energy-ingest:0.1.0
```

Expected digest for the immutable `0.1.0` index:

```text
sha256:d0eb788c6342f6b90e1d15a4048889cf2fb44d8f9b832505ca29ea8d18bffb62
```

## Current CI/CD release verification

The release workflow uses a native ARM64 runner for smoke testing
and a BuildKit cache for production builds. These checks apply to
the source at the release tag, not to previously published releases.
The cache does not guarantee that the published image is bit-for-bit
identical to the separately tested smoke image. Check the published
digest, platform manifests, and complete tag-triggered workflow
before approving a production upgrade.

## Guided multi-meter selection

Run `bash scripts/test-guided-meter-selection.sh` to check customer
selection of a registered meter, skip behavior, refusal of invalid
selections, and refusal of unconfirmed associations. This test uses
mocked database reads and validates the actual Bash selection function;
it does not replace the disposable MariaDB production E2E test.
