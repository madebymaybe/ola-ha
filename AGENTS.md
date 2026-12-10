# AGENTS.md

Read-only Ola S1 telemetry. Three components share one HTTP contract on port 8765:
`gateway/` (Python FastAPI + gRPC client), `scooter-service/` (Android, local gRPC),
`homeassistant/custom_components/ola_scooter/` (polls `/api/v1/state` every 5s).

## Safety invariant
This project is intentionally read-only. Do not add ADB, shell, CAN-write, or
vehicle-control endpoints. `wifican.proto` defines write/ADB RPCs; leave them unused.

## Gateway (Python)
```bash
cd gateway
python -m venv .venv
.venv\Scripts\activate            # Windows; source .venv/bin/activate elsewhere
pip install -r requirements.txt
python generate_proto.py          # REQUIRED: pb2 files are gitignored + import patched
python -m ola_gateway --scooter <ip-or-ipv6> --api-key <generated-key>
```
- The flag is `--scooter`; older documentation used `--host`.
- Defaults: `--listen 0.0.0.0 --port 8765 --log-level info`. Compose interpolates
  `OLA_SCOOTER_HOST` and `OLA_API_KEY` from `.env`; no Python code reads env vars.
- Auth: `/api/v1/health` is open; `/api/v1/state`, `/api/v1/stream`, `/api/v1/ws`
  need the API key. Startup fails on an empty key.

## Android (`scooter-service/`)
```bash
cd scooter-service
gradlew.bat :app:assembleDebug    # ./gradlew on Unix
adb install -r app/build/outputs/apk/debug/app-debug.apk
adb shell am start -n com.olaha.telemetry/com.olaha.service.MainActivity
```
- `applicationId` is `com.olaha.telemetry`; Kotlin package is `com.olaha.service`. Don't mix.
- Needs `local.properties` (`sdk.dir`), Gradle 9.6, JDK 25 daemon, Java 11 target, compileSdk 37.
- API key is generated on first launch and shown in the activity (SharedPreferences `ola_telemetry`).
- Android serves only `/api/v1/health` and `/api/v1/state`; SSE/WebSocket exist only in the Python gateway.

## Keep duplicated sources in sync
- `gateway/ola_gateway/can_database.json` == `scooter-service/app/src/main/assets/can_database.json`.
- CAN decoding is duplicated in `decoder.py` and `CanDecoder.kt`; ID→field mapping in
  `collector.py` and `TelemetryService.kt`. Change both sides together.
- `wifican.proto` differs on purpose: Android omits all write/ADB RPCs. Do not copy the full proto.

## Verification / gotchas
- There are no automated tests (`tests/` is empty). Verify with
  `curl -H 'X-API-Key: ...' localhost:8765/api/v1/state`.
- `build/`, `.gradle/`, `.kotlin/`, `.idea/`, and `local.properties` are gitignored; keep them out of commits.
- Trust code over README prose for flags, paths, and API surface.
