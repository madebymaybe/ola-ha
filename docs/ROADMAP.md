# Read-only telemetry roadmap

This is the pre-implementation plan produced after the architecture and parity
review phase. It is deliberately limited to telemetry and integration quality.

## Already implemented (with qualification)

- Scooter-local `wifican` gRPC acquisition in Python and Android.
- Shared CAN decoding database and read-only HTTP boundary on port `8765`.
  Python and Android mappings are similar but not yet behaviorally equivalent;
  the parity table records the divergence.
- SOC fallback priority, charging calculations, temperatures, range, odometer,
  states, and aggregate cell-voltage metrics.
- Android service, Python gateway, and Home Assistant polling integration.
- mDNS discovery, QR pairing, persistent single-use pairing codes, API-key
  authentication, and read-only documentation.

## Phase 1: required before treating the contract as reliable

1. Add recorded CAN-frame fixtures for every mapped message.
2. Add decoder and calculation tests in Python; add equivalent Android tests
   for extraction and mapping.
3. Add an explicit `schema_version`, RFC 3339 freshness semantics, and
   consistent null/unknown rules to both API implementations.
4. Define stale-data semantics: per-field age versus whole-connection status;
   do not retain a disappeared signal indefinitely.
5. Document supported firmware/model observations and reject unsafe assumptions.
6. Keep the JSON schema backward compatible; add fields only with explicit
   units and null behavior.
7. Add a concrete Python/Android parity test for every API field and either
   implement the missing mappings or explicitly remove them from the common
   contract.
8. Add a static/build-time guard proving that generated Python gRPC write/ADB
   methods are never invoked; the Android proto must remain read-only.

## Phase 2: diagnostics, only if evidence is sufficient

1. Add redacted Home Assistant diagnostics and connection/error reporting.
2. Validate API keys during manual config flow and use typed coordinator
   runtime data.
3. Add a stable, non-sensitive mDNS/device identity only after confirming it
   is available on the service.
4. Locate authoritative fault identifiers and meanings in an allowed,
   read-only upstream source.
5. Map only fields with reproducible frame evidence.
6. Expose diagnostics as read-only sensors/text entities, never clear faults.
7. Add fixture coverage across more than one firmware/model before enabling by
   default.

## Phase 3: Home Assistant quality

1. Add config-entry diagnostics and clear connection/error reporting.
2. Verify Zeroconf discovery behavior against supported HA releases.
3. Add entity availability and device metadata tests.
4. Consider push/SSE only as an optional optimization; retain the port `8765`
   polling contract.

## Explicitly out of scope

ADB, shell, CAN writes, Binder vehicle commands, locking/unlocking,
drive-mode changes, cloud/OEM authentication, remote control, OTA operations,
and manufacturer trip/location services.

## Open questions

- Which exact firmware/model matrix guarantees each CAN message?
- Are the current aggregate cell and temperature signals stable across Gen 1,
  Gen 2, and Gen 3 vehicles?
- Can verified fault definitions be sourced without importing proprietary
  firmware or crossing the read-only boundary?
- Should stale fields be cleared independently, and what timeout is safe?
- Is a local TLS option needed for deployments beyond a trusted LAN?
- Can HA expose QR pairing through a supported deep-link mechanism in future?

No feature implementation or parity claim should begin until the required
Phase 1 contract, freshness, and parity tests are approved. No work may cross
the read-only boundary. Open questions also require their evidence,
compatibility impact, and read-only safety implications to be recorded.
