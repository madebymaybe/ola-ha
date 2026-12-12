# Read-only telemetry architecture

This document records the architecture established from the current source tree
and the public OpenDash/Axiom sources reviewed on 2026-12-11. It is a
reference, not a claim that every Ola firmware build behaves identically.

## Data paths

### OpenDash on the scooter

OpenDash is an Android/Flutter replacement dashboard with two local inputs:

1. a stock HHMIS/Binder path for dashboard-level interpreted values; and
2. a local `diagnostics_server`/`wifican` gRPC path for raw CAN, cells, and
   detailed diagnostics.

For the HHMIS path, its current Android implementation:

1. identifies the installed stock `com.android.hmiserverapp` contract;
2. binds `VehicleParserService` through Android Binder;
3. registers `HhmisCallback`;
4. converts ordinal state/event values to stable application names; and
5. sends selected commands back through the stock service.

The public `HhmisService.kt`, `HhmisCallback.kt`, `StockReader.kt`, and
`StockContract.kt` show this Binder path. It is richer than a passive CAN
reader: it includes vehicle state, range-by-mode callbacks, hardware
information, notifications, faults/events, and command operations.

OpenDash's `can_link.dart`, `can_session.dart`, `bms_decoder.dart`, and
`vehicle_provider.dart` show the second path. It connects to local
`127.0.0.1:50005`, receives raw CAN frames, decodes selected IDs, and merges
that data with HHMIS state. Its upstream source also contains
write-capable client code; that code is not imported into this project's
read-only boundary.

OpenDash's README also states that the scooter's own controllers continue to
operate and that the dashboard is a display/client. Its cloud traffic is
limited to OpenDash updates, signed app/theme metadata, optional anonymous
install counting, and the stock software's existing manufacturer traffic.
Those cloud paths are not a substitute for the local vehicle telemetry
contract.

### Axiom/OpenDash community CAN path

The Axiom-derived `wifican.proto` exposes a scooter-local gRPC service,
normally on TCP port `50005`. The relevant read-only RPC is:

```text
Init(Register) -> Response
ReadCanStream(Empty) -> stream CANPacket
```

The Python gateway connects to the scooter address on port `50005`, optionally
registers CAN filters, receives raw CAN frames, decodes them with the shared
database, and publishes state. The Android service connects to
`127.0.0.1:50005` on the head unit and performs the same decoding locally.

The Python proto declares write/ADB RPCs only because they exist in the
upstream wire description. This project never invokes them. The Android proto
omits them entirely.

### This project

```text
vehicle CAN bus
    -> scooter wifican service :50005
        -> OlaHA Telemetry Service (supported user backend)
           OR Python gateway (developer/test and legacy backend)
          -> read-only HTTP :8765
             -> Home Assistant polling integration
```

The Android and Python implementations are intended to converge on:

- the CAN database;
- CAN extraction/scaling rules;
- CAN-ID-to-state mappings;
- battery SOC priority rules; and
- the JSON field names exposed at `/api/v1/state`.

They do **not yet have proven behavioral parity**. The mapping code is
duplicated and currently diverges: for example, Android maps vehicle state
from CAN ID `275` while Python does not; Python has additional fallback
handling for several charger/voltage frames; and both implementations differ
in which frame aliases populate individual fields. The parity table in
`TELEMETRY-MAPPING.md` is the authoritative current-status record.

Home Assistant does not access CAN, Binder, ADB, the Ola cloud, or the
manufacturer application. It only consumes the local HTTP contract.

## Safety boundary

The supported boundary is strictly read-only. No component in this project
may perform ADB, shell execution, Binder vehicle commands, CAN writes,
locking/unlocking, drive-mode changes, or other vehicle controls. Any future
feature that would cross that boundary requires an explicit architectural
decision and is out of scope for the current roadmap.

## Evidence and limitations

- CAN signal names/scaling originate in the byte-identical Axiom-derived
  database; individual values are not invented by this project.
- State values can currently remain stale when a frame disappears or a stream
  disconnects; `updated_at` alone does not provide per-field freshness.
- The current mapping is tested against the hardware and firmware used during
  development, not all S1 models or MoveOS versions.
- OpenDash's Binder values and the CAN database are related observations, not
  a proof that every field has a one-to-one mapping.
- Cloud/OEM APIs, remote commands, trip history, and manufacturer account
  data are not part of the local read-only contract.

## Sources

- OpenDash README:
  https://github.com/abhijithvijayan/opendash/blob/main/README.md
- OpenDash `HhmisService.kt`:
  https://github.com/abhijithvijayan/opendash/blob/main/android/app/src/main/kotlin/in/abhijithvijayan/opendash/hhmis/HhmisService.kt
- OpenDash `HhmisCallback.kt`:
  https://github.com/abhijithvijayan/opendash/blob/main/android/app/src/main/kotlin/in/abhijithvijayan/opendash/hhmis/HhmisCallback.kt
- Local protocol: `gateway/proto/wifican.proto`
- Local acquisition: `gateway/ola_gateway/collector.py` and
  `scooter-service/app/src/main/java/com/olaha/service/TelemetryService.kt`
- Local CAN database: `gateway/ola_gateway/can_database.json`
