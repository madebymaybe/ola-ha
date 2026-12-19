# S1Scope for Home Assistant

S1Scope for Home Assistant provides local, read-only telemetry for compatible
Ola S1 scooters through a Home Assistant integration. This repository (legacy
name `ola-ha`) is the Home Assistant integration and includes the legacy
scooter-service sources.

**S1Scope Node** is the scooter head-unit Android app; **S1Scope Mobile** is the
phone app.

> **Beta 0.3.x:** hardware and firmware coverage is limited; stability is not
> guaranteed. The project is strictly read-only: no ADB/shell operations, CAN
> writes, lock/unlock, or vehicle controls. It is independent and is not
> affiliated with, endorsed by, or supported by Ola Electric.

## Supported user setup

1. Add this repository to HACS as a custom repository (Integration category),
   install **Ola HA — Scooter Telemetry** (current display name), then restart
   Home Assistant. The integration domain is `ola_scooter`.
2. Download the **S1Scope Node** Android APK from the
   [S1Scope Node releases](https://github.com/madebymaybe/s1scope-node/releases)
   (current v0.3.8) and sideload it on the scooter head unit. Sideloading is
   the currently supported installation route.
3. In Home Assistant, add **Ola HA Telemetry** (current display name). Use mDNS
   discovery and the six-digit code displayed by the **S1Scope Node** app, or
   enter the host and API key manually. The app's QR contains an
   `ola-scooter://pair` URI with host, port `8765`, and a one-time code;
   scanning it does not launch HA automatically. Manual discovery/configuration
   is the fallback when multicast is unavailable.

> **Release note:** New **S1Scope Node** scooter app releases now publish from
> [`madebymaybe/s1scope-node`](https://github.com/madebymaybe/s1scope-node)
> (current v0.3.8). This repository remains the **S1Scope for Home Assistant**
> integration; the old v0.3.7 scooter APK stays in this repository's
> [Releases](https://github.com/madebymaybe/ola-ha/releases) for compatibility
> and reference only.

The Python gateway remains in this repository for developer/testing and legacy
backend use; it is not the normal end-user installation path. OpenDash Companion
app-store installation may be explored in the future, but is not available or
supported now.

See [Installation and pairing](docs/INSTALLATION.md) for the versioned setup
guide and [Home Assistant integration details](docs/HA-INTEGRATION.md).

## Project components

| Path | Purpose |
| --- | --- |
| `scooter-service/` | Legacy sources for **S1Scope Node**, the scooter head-unit Android telemetry service |
| `custom_components/ola_scooter/` | HACS-installable Home Assistant integration (domain `ola_scooter`) |
| `gateway/` | Developer/test-only and legacy Python backend |
| `docs/` | Versioned project and user documentation |

## Safety, credits, and license

The API and Home Assistant entities are read-only. Keep local telemetry on a
trusted network; do not expose it to the public internet. This project builds on
GPL-3.0 community work from [OpenDash](https://github.com/abhijithvijayan/opendash)
and [Axiom](https://codeberg.org/pitzel/axiom); see [NOTICE](NOTICE) for
attribution. Neither upstream project endorses S1Scope. Licensed under GPL-3.0;
see [LICENSE](LICENSE).
