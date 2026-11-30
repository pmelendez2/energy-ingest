# Energy Ingest

Energy Ingest is a local-first service for importing, validating and storing
residential electricity and natural gas usage data from utility companies.
It makes historical utility readings available to applications such as Home
Assistant through an authenticated local API.

The initial supported import format is Green Button / ESPI XML, with
San Diego Gas & Electric (SDG&E) Download My Data exports serving as the
first validated utility data source.

## Installation

Energy Ingest is distributed as a versioned Docker image and a downloadable
installation ZIP for Linux AMD64 and ARM64 systems. You do not need to
clone the source repository or install Rust to use the production release.

- [Energy Ingest GitHub repository](https://github.com/pmelendez2/energy-ingest)
- [Download official releases](https://github.com/pmelendez2/energy-ingest/releases)
- [Install on Linux](docs/INSTALL_LINUX.md)
- [Utility registration and XML import guide](docs/INSTALLATION.md)

Start with the Linux installation guide, then follow the XML import guide.
Use a published release and verify its installation archive checksum.

## What Energy Ingest does

- Imports historical and incremental Green Button electricity and gas data.
- Validates source measurements and preserves reading metadata and provenance.
- Stores imported utility readings in a persistent local MariaDB database.
- Registers physical electricity and gas meters and associates imported
  resources with the correct meter through guided confirmation.
- Handles repeated imports without creating duplicate readings and accepts
  supported revisions and corrections to previously imported observations.
- Preserves missing readings rather than inventing usage for gaps.
- Provides an authenticated API for downstream applications to retrieve
  imported meter history.

Your original utility XML files remain under your control. The backend does
not require Home Assistant to be running in order to import or store data.

## Home Assistant integration

[HA Energy Usage](https://github.com/pmelendez2/ha-energy-usage) is a separate
Home Assistant integration that depends on Energy Ingest for imported
utility usage data. Energy Ingest does not depend on Home Assistant.

The two projects have different responsibilities:

| Energy Ingest | HA Energy Usage |
| --- | --- |
| Imports and validates utility XML | Connects Home Assistant to the backend API |
| Stores utility readings in MariaDB | Retrieves imported electricity and gas usage |
| Manages physical meter associations | Imports usage into Home Assistant statistics |
| Provides an authenticated local API | Makes usage available to the Energy Dashboard |

The data flow is:

```text
Utility company Green Button XML
             |
             v
       Energy Ingest
             |
             v
       Local MariaDB
             |
             v
     Energy Ingest API
             |
             v
       HA Energy Usage
             |
             v
 Home Assistant Energy Dashboard
```

To use the Home Assistant Energy Dashboard:

1. Install Energy Ingest and import your utility data.
2. Configure authenticated API access from Home Assistant.
3. Install HA Energy Usage and configure its connection to Energy Ingest.
4. Follow the integration guide to import usage statistics and configure
   the Energy Dashboard.

Install the integration separately using its own documentation:

- [HA Energy Usage repository](https://github.com/pmelendez2/ha-energy-usage)
- [HA Energy Usage releases](https://github.com/pmelendez2/ha-energy-usage/releases)
- [HA Energy Usage installation](https://github.com/pmelendez2/ha-energy-usage/blob/main/INSTALLATION.md)

## Software versions

The source checkout tracks independent version targets for both projects:

- Backend development target: <!-- current-version:energy-ingest -->0.1.10<!-- /current-version:energy-ingest -->
- HA integration compatibility target: <!-- current-version:ha-energy-usage -->0.1.5<!-- /current-version:ha-energy-usage -->

These are source version targets, not guarantees of publication or completed
compatibility testing. Check both projects' published releases before
installing. Their version numbers do not need to match.

## Scope and planned development

The implemented import workflow focuses on actual electricity and natural
gas usage from Green Button XML. Support for additional utility providers
requires appropriate validation of their data formats.

Automated provider acquisition, OAuth-based utility connections, solar and
net-metering support, and billing or rate calculations are not advertised as
completed production capabilities.

## Security and operation

Energy Ingest uses local persistent storage and authenticated API access.
Keep original utility exports and credentials private, retain backups of
important data, and follow the deployment guide for network configuration.
Do not expose the database or an unprotected API to the public Internet.

- [Configuration](docs/CONFIGURATION.md)
- [Production database operations](docs/PRODUCTION_DATABASE.md)
- [Security policy](SECURITY.md)

## Development and contributions

Energy Ingest is written in Rust. The source repository contains the backend,
Green Button processing tools, deployment scripts and verification suites.

- [Development environment](docs/dev/DEVELOPMENT_ENVIRONMENT.md)
- [Architecture decisions](docs/adr/)
- [Project tasks](docs/dev/PROJECT_TASKS.md)
- [Provider profiles](profiles/README.md)
- [Privacy-safe fixture contributions](docs/GB_FIXTURE_CONTRIBUTION.md)
- [Testing strategy](docs/testing/TEST_STRATEGY.md)
- [Version management](docs/dev/VERSION_MANAGEMENT.md)
- [Production release checklist](docs/dev/PRODUCTION_RELEASE_CHECKLIST.md)

## License

Energy Ingest is licensed under the MIT License. See [LICENSE](LICENSE).
