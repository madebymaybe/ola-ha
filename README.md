# OlaHA S1 Read-only Telemetry

OlaHA provides local, read-only telemetry for compatible Ola S1 scooters through
a scooter-resident Android service and a Home Assistant integration.

> **Beta 0.3.x:** hardware and firmware coverage is limited; stability is not
> guaranteed. The project is strictly read-only: no ADB/shell operations, CAN
> writes, lock/unlock, or vehicle controls. It is independent and is not
> affiliated with, endorsed by, or supported by Ola Electric.

## Supported user setup

1. Install the **Ola Scooter** integration from HACS using this repository as a
   custom repository (Integration category), then restart Home Assistant.
2. Download the Android APK from [GitHub Releases](https://github.com/madebymaybe/ola-ha/releases)
   and sideload it on the scooter head unit. Sideloading is the currently
   supported installation route.
3. In Home Assistant, add **OlaHA Telemetry Service**. Use mDNS discovery and
   the six-digit code displayed by the Android app, or enter the host and API
   key manually. The app's QR contains an `ola-scooter://pair` URI with host,
   port `8765`, and a one-time code; scanning it does not launch HA automatically.
   Manual discovery/configuration is the fallback when multicast is unavailable.

The Python gateway remains in this repository for developer/testing and legacy
backend use; it is not the normal end-user installation path. OpenDash Companion
app-store installation may be explored in the future, but is not available or
supported now.

See [Installation and pairing](docs/INSTALLATION.md) for the versioned setup
guide and [Home Assistant integration details](docs/HA-INTEGRATION.md).

## Project components

| Path | Purpose |
| --- | --- |
| `scooter-service/` | Android telemetry service for the scooter head unit |
| `custom_components/ola_scooter/` | HACS-installable Home Assistant integration |
| `gateway/` | Developer/test-only and legacy Python backend |
| `docs/` | Versioned project and user documentation |

## Safety, credits, and license

The API and Home Assistant entities are read-only. Keep local telemetry on a
trusted network; do not expose it to the public internet. This project builds on
GPL-3.0 community work from [OpenDash](https://github.com/abhijithvijayan/opendash)
and [Axiom](https://codeberg.org/pitzel/axiom); see [NOTICE](NOTICE) for
attribution. Neither upstream project endorses OlaHA. Licensed under GPL-3.0;
see [LICENSE](LICENSE).
