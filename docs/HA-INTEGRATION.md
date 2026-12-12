# Home Assistant integration architecture

The Home Assistant component is a local-polling custom integration. It does
not implement scooter transport; the Android service or Python gateway remains
the transport and decoding boundary.

## Current flow

```text
config flow (manual / QR / Zeroconf)
        -> ConfigEntry(host, port, API key)
        -> DataUpdateCoordinator (5-second shared poll)
        -> sensor and binary_sensor entities
```

The shared coordinator performs one authenticated `GET /api/v1/state` request
for all entities. The HA client uses the shared aiohttp session and supports
IPv4 and bracketed IPv6 hosts. Entry unload removes the forwarded platforms.

## Discovery and pairing

Manual host/port setup is always supported. The Android service advertises
`_ola-telemetry._tcp.local.` when available; the discovered host and port are
authoritative for that flow. QR payloads use:

```text
ola-scooter://pair?v=1&host=<host>&port=8765&code=<six-digit-code>
```

The QR contains a short-lived pairing code, not the permanent API key. HA
exchanges the code with the local `/api/v1/pair` endpoint. A QR reader cannot
currently launch and prefill an arbitrary HA custom config flow, so mDNS and
manual setup remain necessary fallbacks.

Zeroconf must not be treated as universal device discovery: multicast can be
blocked by VLANs, Wi-Fi isolation, Docker networking, or sleeping scooters.
The current unique ID is address-based because the local API does not yet
provide a verified stable vehicle identity. Replacing it with a VIN, serial,
or hardware identifier requires evidence that the identifier is available and
safe to expose.

## Entity policy

All entities are grouped under one `OlaHA Telemetry Service` device. Telemetry
is represented as individual sensors/binary sensors rather than a rapidly
changing attribute dictionary. Null values remain unavailable; the integration
must not substitute stale or guessed values.

The `5 s` interval is appropriate for the current tested local gateway
contract, but it should not be assumed safe for every direct scooter
transport. Future configurable intervals should use an options flow with
documented bounds, and unavailable services should back off rather than
poll aggressively.

## Follow-up quality work

- Add diagnostics with redacted host/credential information and coordinator
  status.
- Add explicit stale-data semantics and last-successful-poll metadata.
- Add config-entry migration if a stable vehicle identity or transport mode is
  introduced.
- Add tests for duplicate discovery, IP changes, offline/reconnect behavior,
  and entity availability.
- Add repairs only for actionable configuration/protocol failures; ordinary
  temporary timeouts belong in coordinator availability.

These improvements must preserve the local HTTP contract and the read-only
boundary.

## References

- HA config flows:
  https://developers.home-assistant.io/docs/config_entries_config_flow_handler
- HA data fetching:
  https://developers.home-assistant.io/docs/integration_fetching_data
- HA network discovery:
  https://developers.home-assistant.io/docs/network_discovery
- Project implementation:
  `homeassistant/custom_components/ola_scooter/`
