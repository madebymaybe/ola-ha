# OlaHA S1 Read-only Telemetry

Read-only local telemetry for Ola S1 scooters, with a scooter-resident Android
service, a Python gateway, and a Home Assistant custom integration. It uses the
community `wifican` gRPC service and exposes a shared HTTP API on port `8765`.

> **Status: beta (0.2.x).** This works on the hardware it was developed
> against, but nothing here is stable yet. The API is intentionally read-only:
> no ADB, no shell, no CAN writes, no lock/unlock, no vehicle-mode control.
>
> This is an independent community project. It is not affiliated with, endorsed
> by, or supported by Ola Electric.

## Components

| Path | Runs on | Purpose |
| --- | --- | --- |
| `gateway/` | PC, Raspberry Pi, Docker | Python FastAPI + gRPC client. Decodes CAN frames and serves the HTTP API on port 8765. |
| `scooter-service/` | Scooter head unit (Android) | **OlaHA Telemetry Service** talks to the local `127.0.0.1:50005` wifican service and serves the same API. |
| `homeassistant/custom_components/ola_scooter/` | Home Assistant | Polls `/api/v1/state` every 5 seconds and exposes sensors. |

Run either the Python gateway or the Android service. The Home Assistant
integration connects to whichever one is running. All three components share
one read-only contract on port 8765.

## Requirements

- The scooter must be reachable over the same network or an IPv6 route.
- Python 3.11+ for the gateway (the Docker image uses 3.12).
- Android SDK, JDK 25 (Gradle daemon), and Gradle 9.6 for `scooter-service/`.
- Home Assistant 2024.x or newer for the integration.

## Gateway quick start

```bash
cd gateway
python -m venv .venv
.venv\Scripts\activate            # Windows
source .venv/bin/activate         # Linux/macOS
pip install -r requirements.txt
python generate_proto.py          # required: the pb2 files are generated, not committed
python -m ola_gateway --scooter <scooter-ip-or-ipv6> --api-key "$(openssl rand -hex 16)"
```

Flags: `--scooter` and `--api-key` are required. Defaults are
`--listen 0.0.0.0 --port 8765 --log-level info`.

`generate_proto.py` must run once after install and again whenever
`proto/wifican.proto` changes; it also patches the generated sibling import so
the package imports correctly.

### Docker

```bash
cp .env.example .env      # then set OLA_SCOOTER_HOST and OLA_API_KEY
docker compose up -d --build
```

Compose refuses to start if either variable is unset. A bare `docker run` of the
image also fails, because the required flags come from Compose.

## Android service

```bash
cd scooter-service
./gradlew :app:assembleDebug          # gradlew.bat on Windows
adb install -r app/build/outputs/apk/debug/app-debug.apk
adb shell am start -n com.olaha.telemetry/com.olaha.service.MainActivity
```

Requires `local.properties` with `sdk.dir`, Android SDK platform 37, and a JDK 25
Gradle daemon with Java 11 as the bytecode target. See
[`scooter-service/README.md`](scooter-service/README.md).

## Home Assistant

1. Copy `homeassistant/custom_components/ola_scooter` into
   `<config>/custom_components/ola_scooter`.
2. Restart Home Assistant.
3. Add **OlaHA Telemetry Service** from *Settings → Devices & services*.
4. Enter the gateway host and API key, or use mDNS discovery and the pairing
   code shown by the Android app.

### Android pairing

The scooter app shows a compact QR code on the right side of the screen. Its
payload is a one-time pairing URI, for example:

```text
ola-scooter://pair?v=1&host=192.168.1.50&port=8765&code=123456
```

The QR contains the scooter address, API port, and short pairing code. It does
not contain the permanent API key. Phone-camera scanning currently displays the
URI; it does not directly launch the Home Assistant app because Home Assistant
does not expose a standard deep link for pre-filling arbitrary custom
integration flows. The fastest supported flow is mDNS discovery in Home
Assistant followed by entering the six-digit code. The API key remains
available as a manual fallback.

Entities are read-only: battery, battery health, range (normal/eco/sport), speed,
odometer, pack voltage and current, charging current/voltage/power/rate, charge
times, temperatures, cell voltages, CAN frame rate, plus binary sensors for
connection, charging, charger plugged in, lock, and side stand. Values come from
`/api/v1/state` and refresh every 5 seconds.

## API

| Method | Path | Auth | Returns |
| --- | --- | --- | --- |
| `GET` | `/api/v1/health` | none | `{"ok": true, "connected": bool}` |
| `GET` | `/api/v1/state` | `X-API-Key` header | Current decoded state |
| `GET` | `/api/v1/stream` | `X-API-Key` header | Server-sent events, one per second |
| `WS` | `/api/v1/ws` | `?api_key=` query | Same state objects over WebSocket |
| `POST` | `/api/v1/pair` | none | Android only: exchanges a 6-digit code for the API key |

SSE and WebSocket exist only in the Python gateway. The Android service exposes
`/api/v1/health`, `/api/v1/state`, and `/api/v1/pair`.

## Security

- The gateway has no TLS. Never expose port 8765 to the internet or port-forward
  it; keep it on a trusted LAN.
- Every protected endpoint requires the API key. The gateway now refuses to start
  with an empty key, which previously would have disabled authentication.
- The API key is stored in plaintext by Home Assistant and in Android
  `SharedPreferences`. Treat it as a LAN credential, not a secret of record.
- The Android pairing code is single-use and its used-state is persisted. Clear
  the Android app data only if you intentionally need to pair a new Home
  Assistant instance.

## Development notes

- `gateway/ola_gateway/can_database.json` and
  `scooter-service/app/src/main/assets/can_database.json` must stay
  byte-identical.
- CAN decoding is duplicated in `decoder.py` and `CanDecoder.kt`; CAN ID to field
  mapping is duplicated in `collector.py` and `TelemetryService.kt`. Change both
  sides together.
- `wifican.proto` differs on purpose: the Android copy omits every write/ADB RPC.
- There are no automated tests yet (`tests/` is empty). Verify manually with
  `curl -H "X-API-Key: <key>" http://<gateway>:8765/api/v1/state`.

## Credits

This project stands on two GPL-3.0 community projects:

- **[OpenDash](https://github.com/abhijithvijayan/opendash)** by
  [Abhijith Vijayan](https://github.com/abhijithvijayan) — established the
  `wifican` gRPC service on port 50005 and the local/IPv6 route to it.
- **[Axiom](https://codeberg.org/pitzel/axiom)** by
  [Jacob Pitzel](https://codeberg.org/pitzel) — source of the CAN signal
  database (`can_database.json`, kept byte-identical) and the basis for
  `wifican.proto` and the signal definitions used here.

Neither project endorses this one, and neither is responsible for it.

## License

GNU General Public License v3.0; see [`LICENSE`](LICENSE).
Copyright (C) 2026 Sid and contributors.

Because the CAN database and protocol definitions come from GPL-3.0 projects,
this repository is GPL-3.0 as a whole. [`NOTICE`](NOTICE) lists exactly which
files are derived from which upstream project and what was changed. No Ola
firmware, proprietary application code, or manufacturer assets are included.

