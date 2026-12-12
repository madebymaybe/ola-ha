# Installation and pairing

OlaHA is beta software (0.3.x); compatibility and stability are not guaranteed.
The integration reads local telemetry only. It does not perform ADB or shell
operations, CAN writes, locking/unlocking, or vehicle controls. OlaHA is an
independent project, not affiliated with or endorsed by Ola Electric.

## Home Assistant

1. In HACS, add `https://github.com/madebymaybe/ola-ha` as a custom repository
   with category **Integration**.
2. Install the Ola Scooter integration and restart Home Assistant.
3. Open **Settings → Devices & services → Add integration**, then select
   **OlaHA Telemetry Service**.

The current integration polls local state every five seconds. It requires an
available Android service or developer/legacy gateway on port `8765`.

## Android service

Download the APK asset from the project's
[GitHub Releases](https://github.com/madebymaybe/ola-ha/releases) page and
sideload it on the scooter head unit. Manual APK sideloading is the currently
supported installation path. OpenDash Companion app-store integration is only
a possible future option and is not currently available.

## Discovery and pairing

When available, Home Assistant discovers the Android service over mDNS
(`_ola-telemetry._tcp.local.`). Enter the six-digit one-time pairing code shown
by the app. The Android QR encodes a URI in this form:

```text
ola-scooter://pair?v=1&host=<host>&port=8765&code=<six-digit-code>
```

The QR does not contain the permanent API key and a phone-camera scan does not
automatically open Home Assistant. If multicast discovery is unavailable (for
example, across isolated networks), use the integration's manual host and API
key configuration. IPv6 host literals must be bracketed, for example
`[<ipv6-address>]`.

Do not publish API keys, pairing codes, or scooter addresses. Treat the API key
as a local-network credential and do not expose port `8765` to the internet.

## Developer backend

The Python gateway is retained for developer/testing and legacy use, not the
normal user installation route. See its source and `CONTRIBUTING.md` for
development context. The Android service is the supported user-facing backend.

## Credits and license

This GPL-3.0 project credits OpenDash and Axiom; see [NOTICE](../NOTICE).
Neither project endorses OlaHA. See [LICENSE](../LICENSE).
