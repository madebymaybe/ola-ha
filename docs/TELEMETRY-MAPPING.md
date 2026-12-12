# Telemetry and calculation mapping

`source` below means the CAN message ID and signal name used by the current
read-only implementation. Values are decoded using
`can_database.json` (raw bits × scaling + offset, with signed and endian rules).

| API field | Source / calculation | Classification |
| --- | --- | --- |
| `battery_percent` | `850.Display_SoC` only. The last valid value is cached across service restarts; other SOC-like signals never set this field. | decoded signal / persistent cache |
| `battery_health_percent` | `850.SOH_Disp`/`Pack_SoH`, or `336.Pack_SoH`. | decoded signal |
| `pack_voltage` | `336.Bus_Voltage_00`, `0x150.Bus_Voltage`, `0x1A8.Pack_Voltage`, or `424.BMS00_Battery_Pack_Voltage_Measured`. | decoded fallback |
| `battery_current` | `288.Overall_Battery_Current` or `0x140.Battery_Current_00`/`Battery_Current`. | decoded fallback |
| charging direction/current | Sign of `battery_current`: positive means charging; charging current is `max(0, battery_current)`. | derived |
| `charging_power_w` | `pack_voltage × max(0, battery_current)`. | derived |
| charge times | Only the verified slow-charge values from CAN ID `400` are retained internally. | decoded signals |
| `speed_kmh` | `787.Vehicle_speed_in_kmph`. | decoded signal |
| `motor_temperature_c` | `787.Motor_Temprature`/`Motor_Temperature`. | decoded signal |
| `controller_temperature_c` | `787.MCU_Temperatute`/`MCU_Temperature` or `0x313` MCU temperature. | decoded fallback |
| `motor_current` | `0x223.Motor_Current`/`MCU_DC_Current`. | decoded signal |
| `odometer_km` | `0x143`, `0x356`, or `323`. `Odometer` is divided by 1000 when above 1000. | decoded/normalised |
| range fields | `0x6F4.Vehicle_Range_*`, with `851.Vehicle_Range` fallback for normal range. | decoded fallback |
| pack temperature | `352` effective temperature, or `423.BMS00_Battery_Temperature_Display`. | decoded fallback |
| min/max pack temperature | min/max of `352`, `420` BMS sensors, or `423` BMS sensors. | derived from decoded signals |
| PDU temperature | maximum of `424.BMS00_PDU_Temperature_01/02`. | derived |
| balancing temperature | `424.BMS00_Cell_Balancing_Temperature`. | decoded signal |
| cell min/max voltage | `368.BMS0_Cell_Min_Voltage` and `BMS0_Cell_Max_Voltage`. | decoded signals |
| cell delta | `336.Delta_Voltage_00` retained in volts and multiplied by 1000 for `cell_voltage_delta_mv`. | decoded + unit conversion |
| lock | `0x144.Vehicle_state_BCM_ULock == 1`. | decoded state |
| side stand | `851.Side_Stand_Status == 0` means up. | decoded state |
| brakes | `347.Front_Brake_Press` and `Rear_Brake_Press == 1`. | decoded state |
| `frames_per_second` | decoded packet count divided by elapsed collection time. | transport statistic |
| `connected`, timestamps, last frame | gRPC/collector and local state-store metadata. | transport metadata |

## Not currently exposed in the common contract

The shared database contains many signals that are not mapped into the API.
Their presence is not evidence that they are stable, meaningful on every
vehicle, or safe to expose. Fault lists and `vehicle_state` remain reserved
fields in the common Python/Android contract until a verified source and
interpretation are documented. Android currently maps `vehicle_state` from
CAN ID `275` for its local JSON response, but Python does not; it is therefore
Android-only and must not be treated as cross-platform parity.

## Synchronization rule

`gateway/ola_gateway/decoder.py` and
`scooter-service/.../CanDecoder.kt` are intended to become behaviorally
equivalent, but are not proven equivalent today. `collector.py` and
`TelemetryService.kt` must be changed together. The two database copies must
remain byte-identical.

## Current implementation parity

`P` means the Python gateway currently populates the field, `A` means the
Android service currently populates it, and `—` means no verified mapping in
that implementation. “Common” means both populate the same API field, not that
they use identical source frames or fallback priority.

| API field | Python | Android | Current parity note |
| --- | :---: | :---: | --- |
| `battery_percent`, source | P | A | Common priority concept; must be fixture-tested |
| `battery_health_percent` | P | A | Common primary frames |
| `range_km` | P | A | Common, different alias coverage |
| `range_eco_km` | P | A | Common |
| `range_sport_km` | P | A | Common |
| `speed_kmh` | P | A | Common, ID `787` |
| `odometer_km` | P | A | Common, source aliases differ |
| `pack_voltage` | P | A | Python has `0x150`/`0x1A8`; Android has selected frames |
| `battery_current` | P | A | Python has `0x140`; Android does not currently map it |
| `charging_current_a` | P | A | Different fallback coverage |
| `charging_voltage_v` | P | A | Different fallback coverage |
| `charging_power_w` | P | A | Same formula, different input coverage |
| `motor_current` | P | A | Python `0x223` / Android decimal `547` |
| motor/controller temperatures | P | A | Common primary mapping |
| pack temperatures/min/max | P | A | Common, fallback coverage differs |
| PDU/balancing temperatures | P | A | Common |
| charging rate/state | P | A | Common, stale-state behavior differs |
| charge-time fields | P | A | Common ID `400` |
| cell min/max voltage | P | A | Common ID `368` |
| cell delta volts/mV | P | A | Common ID `336` |
| `locked` | P | A | Common ID `0x144` |
| `side_stand_up` | P | A | Common ID `851` |
| brake inputs | P | A | Common ID `347` |
| `vehicle_state` | — | A | Android maps ID `275`; Python intentionally does not yet |
| `faults` | — | — | Reserved in both; no verified mapping |
| `connected`/host/last frame | P | A | Transport metadata, not CAN parity |
| `frames_per_second` | P | A | Similar statistic, implementation differs |
| `updated_at` | P | A | Snapshot timestamp; not per-field freshness |

The table prevents the documentation from claiming a synchronized contract
before tests establish one. Until then, the supported contract is the
intersection of verified fields, and Android-only `vehicle_state` must not be
described as cross-platform parity.

## Freshness and safety gap

Both state stores ignore `None` updates and retain the last known value when a
signal disappears. On stream disconnect, connection status changes but most
telemetry remains present. This can make charging, lock, side-stand, speed, or
temperature values appear current when they are not. A future contract must
choose either per-field timestamps/expiry or explicit invalidation on frame
timeout and disconnect. Until then, consumers must treat `connected` and
`updated_at` as necessary but insufficient freshness indicators.
