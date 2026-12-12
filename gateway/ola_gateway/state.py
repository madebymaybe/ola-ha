from __future__ import annotations

from collections import Counter, deque
from dataclasses import asdict, dataclass, field
from datetime import datetime, timezone
from threading import Lock
from time import monotonic
from typing import Any


@dataclass
class VehicleState:
    connected: bool = False
    vehicle_data_available: bool = False
    telemetry_status: str = "disconnected"
    host: str = ""
    last_frame: str | None = None
    last_can_packet_at: str | None = None
    last_decoded_frame_at: str | None = None
    last_vehicle_frame_at: str | None = None
    can_packets_total: int = 0
    decoded_frames_total: int = 0
    battery_percent: float | None = None
    battery_percent_source: str | None = None
    soc_frame_counts: dict[str, int] = field(default_factory=lambda: {
        "display_soc": 0, "overall_soc": 0,
    })
    soc_last_values: dict[str, float] = field(default_factory=dict)
    battery_health_percent: float | None = None
    range_km: float | None = None
    range_eco_km: float | None = None
    range_sport_km: float | None = None
    speed_kmh: float | None = None
    odometer_km: float | None = None
    pack_voltage: float | None = None
    battery_current: float | None = None
    charging_current_a: float | None = None
    charging_voltage_v: float | None = None
    charging_power_w: float | None = None
    motor_current: float | None = None
    motor_temperature_c: float | None = None
    controller_temperature_c: float | None = None
    pack_temperature_c: float | None = None
    pack_temperature_min_c: float | None = None
    pack_temperature_max_c: float | None = None
    pdu_temperature_c: float | None = None
    balancing_temperature_c: float | None = None
    charging_rate_percent: float | None = None
    charging: bool | None = False
    charger_plugged_in: bool | None = False
    charge_time_to_80_slow_min: float | None = None
    charge_time_to_full_slow_min: float | None = None
    cell_voltage_min_v: float | None = None
    cell_voltage_max_v: float | None = None
    cell_voltage_delta_v: float | None = None
    cell_voltage_delta_mv: float | None = None
    cell_voltage_delta_reported_mv: float | None = None
    locked: bool | None = None
    side_stand_up: bool | None = None
    front_brake_pressed: bool | None = None
    rear_brake_pressed: bool | None = None
    vehicle_state: str | None = None
    faults: list[str] = field(default_factory=list)
    frames_per_second: int = 0
    updated_at: str | None = None

    def json(self) -> dict[str, Any]:
        return asdict(self)


class StateStore:
    _SLEEP_TRICKLE_IDS = {0x6D2, 0x643, 0x6DB, 0x66D, 0x65D}
    _TELEMETRY_FIELDS = (
        "battery_percent", "battery_percent_source", "battery_health_percent",
        "range_km", "range_eco_km", "range_sport_km", "speed_kmh",
        "odometer_km", "pack_voltage", "battery_current",
        "charging_current_a", "charging_voltage_v", "charging_power_w",
        "motor_current", "motor_temperature_c", "controller_temperature_c",
        "pack_temperature_c", "pack_temperature_min_c", "pack_temperature_max_c",
        "pdu_temperature_c", "balancing_temperature_c", "charging_rate_percent",
        "charging", "charger_plugged_in", "charge_time_to_80_slow_min",
        "charge_time_to_full_slow_min", "cell_voltage_min_v", "cell_voltage_max_v",
        "cell_voltage_delta_v", "cell_voltage_delta_mv",
        "cell_voltage_delta_reported_mv", "side_stand_up",
        "front_brake_pressed", "rear_brake_pressed",
    )
    _VEHICLE_DATA_TIMEOUT_S = 15.0

    def __init__(self) -> None:
        self._state = VehicleState()
        self._lock = Lock()
        self._battery_priority = -1
        self._last_vehicle_frame = 0.0
        self._last_can_packet = 0.0
        self._recent_can_frames: deque[tuple[float, int]] = deque()
        self._recent_can_frame_counts: Counter[int] = Counter()

    def mark_can_packet(self, received_at: str | None = None) -> None:
        now = monotonic()
        with self._lock:
            self._last_can_packet = now
            self._state.last_can_packet_at = received_at or datetime.now(timezone.utc).isoformat()
            self._state.can_packets_total += 1

    def _prune_recent_frames(self, now: float) -> None:
        while self._recent_can_frames and now - self._recent_can_frames[0][0] > 60:
            _, expired_id = self._recent_can_frames.popleft()
            self._recent_can_frame_counts[expired_id] -= 1
            if self._recent_can_frame_counts[expired_id] <= 0:
                del self._recent_can_frame_counts[expired_id]

    def mark_can_frame(self, can_id: int, received_at: str | None = None) -> bool:
        now = monotonic()
        with self._lock:
            self._recent_can_frames.append((now, can_id))
            self._recent_can_frame_counts[can_id] += 1
            self._prune_recent_frames(now)
            stamp = received_at or datetime.now(timezone.utc).isoformat()
            self._state.last_decoded_frame_at = stamp
            self._state.decoded_frames_total += 1
        if can_id in self._SLEEP_TRICKLE_IDS:
            return False
        with self._lock:
            self._last_vehicle_frame = now
            self._state.vehicle_data_available = True
            self._state.last_vehicle_frame_at = stamp
            self._state.telemetry_status = "active"
        return True

    def _refresh_availability(self) -> None:
        age = monotonic() - self._last_vehicle_frame if self._last_vehicle_frame else None
        available = (
            self._state.connected
            and age is not None
            and age <= self._VEHICLE_DATA_TIMEOUT_S
        )
        self._state.vehicle_data_available = available
        if not self._last_can_packet or monotonic() - self._last_can_packet > 1.5:
            self._state.frames_per_second = 0
        if not self._state.connected:
            self._state.telemetry_status = "disconnected"
        elif not available:
            self._state.telemetry_status = "vehicle_asleep"
        else:
            self._state.telemetry_status = "active"

    def get(self) -> dict[str, Any]:
        with self._lock:
            self._refresh_availability()
            self._prune_recent_frames(monotonic())
            result = self._state.json()
            result["can_frame_counts_60s"] = {
                f"0x{can_id:x}": count
                for can_id, count in sorted(
                    self._recent_can_frame_counts.items(), key=lambda item: -item[1]
                )[:50]
            }
            return result

    def update(self, **values: Any) -> None:
        with self._lock:
            for key, value in values.items():
                if hasattr(self._state, key) and value is not None:
                    setattr(self._state, key, value)
            self._state.updated_at = datetime.now(timezone.utc).isoformat()

    def clear(self, *fields: str) -> None:
        with self._lock:
            for key in fields:
                if key in self._TELEMETRY_FIELDS:
                    setattr(self._state, key, None)
            self._state.updated_at = datetime.now(timezone.utc).isoformat()

    def set_battery_percent(self, value: float | None, source: str, priority: int) -> None:
        if value is None or not 0 <= value <= 100:
            return
        with self._lock:
            if priority < self._battery_priority:
                return
            self._state.battery_percent = value
            self._state.battery_percent_source = source
            self._battery_priority = priority
            self._state.updated_at = datetime.now(timezone.utc).isoformat()

    def record_soc_frame(self, can_id: int, signal: str, value: float | None) -> None:
        keys = {850: "display_soc", 288: "overall_soc"}
        key = keys.get(can_id)
        if key is None:
            return
        with self._lock:
            self._state.soc_frame_counts[key] += 1
            if value is not None:
                self._state.soc_last_values[signal] = value

    def reset_battery_selection(self) -> None:
        with self._lock:
            self._state.battery_percent = None
            self._state.battery_percent_source = None
            self._battery_priority = -1

    def replace(self, **values: Any) -> None:
        with self._lock:
            for key, value in values.items():
                if hasattr(self._state, key):
                    setattr(self._state, key, value)
            if values.get("connected") is False:
                self._last_vehicle_frame = 0.0
