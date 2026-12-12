# Feature parity matrix

This matrix compares OpenDash's public feature surface with the narrower
Ola HA read-only telemetry objective. “No” is intentional where a feature would
require control, stock Binder access, cloud services, or UI work.

| OpenDash capability | Ola HA status | Reason / boundary |
| --- | --- | --- |
| Speed, battery SOC, range, odometer | Supported | Local CAN stream and HTTP sensors |
| Normal/eco/sport range | Supported where frames are present | CAN fields; availability varies by firmware |
| Pack/cell voltage and temperatures | Supported in aggregate | Current API exposes min/max/delta, not every cell |
| Battery current, charging values, power, charge times | Supported | Decoded signals and local calculations |
| CAN connection/frame-rate health | Supported | Local transport metadata |
| Charger/charging/side-stand/brake/lock states | Read-only supported where decoded | No state-changing operation |
| Fault flags and stored trouble codes | Not supported | Current project lacks a verified fault-code contract |
| Every individual cell diagnostic | Not supported | Database/API mapping only exposes aggregate cell values |
| Drive mode, reverse, cruise, hill hold | Partially supported / Android-only | Android currently maps a limited `vehicle_state` value from CAN ID `275`; Python and the common HA contract do not expose verified parity |
| Safety overlays, alarm/tow/fall UI | Not supported | Dashboard presentation and/or stock callbacks, not HA telemetry |
| Lock screen, passcode, lock/unlock | Not supported by design | Control/security boundary |
| Vehicle commands and mode changes | Prohibited | Strict read-only requirement |
| Trip statistics/history and energy-added history | Not supported | No persistent ride-history model |
| Bluetooth/media/calls/Android Auto/apps | Not applicable | UI/platform features |
| Themes, brightness, display settings | Not applicable | UI features |
| OTA/update installation or blocking | Not supported | Cloud/system operation and unsafe scope |
| Manufacturer account, remote commands, location/cloud history | Not supported | No cloud/OEM API integration |
| Local pairing and discovery | Supported | QR, single-use code, mDNS `_ola-telemetry._tcp`, manual fallback |
| HA sensors and binary sensors | Supported | Polls local `/api/v1/state` every 5 seconds |

## Interpretation

“Supported” means the project has a local implementation and contract; it
does not mean every scooter firmware emits the relevant frame. A missing frame
must produce an unavailable/null value rather than a fabricated value.
