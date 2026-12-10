from __future__ import annotations

from dataclasses import asdict, dataclass, field
from datetime import datetime, timezone
from threading import Lock
from typing import Any


@dataclass
class VehicleState:
    connected: bool = False
    host: str = ""
    last_frame: str | None = None
    battery_percent: float | None = None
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
    charging: bool | None = None
    charger_plugged_in: bool | None = None
    charge_time_to_80_slow_min: float | None = None
    charge_time_to_full_slow_min: float | None = None
    charge_time_to_80_fast_min: float | None = None
    charge_time_to_full_fast_min: float | None = None
    cell_voltage_min_v: float | None = None
    cell_voltage_max_v: float | None = None
    cell_voltage_delta_v: float | None = None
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
    def __init__(self) -> None:
        self._state = VehicleState()
        self._lock = Lock()

    def get(self) -> dict[str, Any]:
        with self._lock:
            return self._state.json()

    def update(self, **values: Any) -> None:
        with self._lock:
            for key, value in values.items():
                if hasattr(self._state, key) and value is not None:
                    setattr(self._state, key, value)
            self._state.updated_at = datetime.now(timezone.utc).isoformat()

    def replace(self, **values: Any) -> None:
        with self._lock:
            for key, value in values.items():
                if hasattr(self._state, key):
                    setattr(self._state, key, value)
