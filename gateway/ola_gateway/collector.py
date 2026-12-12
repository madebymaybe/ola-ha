from __future__ import annotations

import asyncio
import logging
import time
from contextlib import suppress
from datetime import datetime, timezone

from .decoder import CanDecoder
from .state import StateStore

LOG = logging.getLogger(__name__)

# IDs used by the OpenDash/Axiom community decoders.
FILTER_IDS = [
    850, 851, 323, 787, 0x11C, 0x120, 0x140, 0x150, 0x15B, 0x160,
    0x170, 0x180, 0x190, 0x1A4, 0x1A5, 0x1A6, 0x1A7, 0x1A8, 0x1A9,
    0x1AA, 0x1B0, 0x1B1,
    0x144, 0x356, 0x6F4, 0x113, 0x313, 0x223, 0x224, 0x217, 0x218, 0x219,
    0x122, 0x210, 0x213, 0x333, 0x334, 0x410, 0x411, 0x430,
    0x431, 0x508, 0x66E, 0x670, 0x6DA, 531, 1289, 1581,
]
TRACKED_CAN_IDS = set(FILTER_IDS) | {
    275, 288, 320, 336, 347, 352, 368, 400, 420, 421, 422, 423, 424,
    425, 426, 531, 787, 1289, 1581, 1780,
}


class Collector:
    def __init__(self, host: str, state: StateStore) -> None:
        self.host = host
        self.state = state
        self.decoder = CanDecoder()
        self._stop = asyncio.Event()
        self._cell_voltages: dict[str, float] = {}

    async def run(self) -> None:
        delay = 1
        while not self._stop.is_set():
            try:
                await self._connect()
                delay = 1
            except asyncio.CancelledError:
                raise
            except Exception:
                LOG.exception("scooter connection failed")
                self.state.replace(connected=False)
                await asyncio.sleep(delay)
                delay = min(delay * 2, 30)

    async def stop(self) -> None:
        self._stop.set()

    async def _connect(self) -> None:
        import grpc
        from google.protobuf.empty_pb2 import Empty

        from . import wifican_pb2_grpc

        host = self.host
        self._cell_voltages.clear()
        if ":" in host and not host.startswith("["):
            host = f"[{host}]"
        target = f"{host}:50005"
        LOG.info("connecting to %s", target)
        async with grpc.aio.insecure_channel(target) as channel:
            stub = wifican_pb2_grpc.WifiCanRpcStub(channel)
            self.state.replace(connected=True, host=self.host)
            count = 0
            started = time.monotonic()
            async for packet in stub.CanDumpStream(Empty()):
                received_at = datetime.now(timezone.utc).isoformat()
                self.state.mark_can_packet(received_at)
                decoded = self.decoder.decode(packet.can_frame)
                if decoded and decoded[0] in TRACKED_CAN_IDS:
                    vehicle_frame = self.state.mark_can_frame(decoded[0], received_at)
                    self._apply(*decoded)
                else:
                    vehicle_frame = False
                if vehicle_frame:
                    count += 1
                elapsed = time.monotonic() - started
                if elapsed >= 1:
                    self.state.update(frames_per_second=round(count / elapsed))
                    count, started = 0, time.monotonic()
                if self._stop.is_set():
                    return
            raise ConnectionError("CAN stream ended")

    def _apply(self, can_id: int, _name: str, s: dict[str, float]) -> None:
        self.state.update(last_frame=hex(can_id))
        # Axiom's database uses decimal CAN IDs; these constants are the same
        # IDs written in hexadecimal for readability.
        if can_id == 850:  # Display battery SOC and pack SOH.
            self.state.record_soc_frame(can_id, "Display_SoC", s.get("Display_SoC"))
            self.state.set_battery_percent(s.get("Display_SoC"), "Display_SoC", 4)
            self.state.update(battery_health_percent=s.get("SOH_Disp") or s.get("Pack_SoH"))
        elif can_id == 288:  # Overall battery state.
            self.state.record_soc_frame(can_id, "Overall_SOC", s.get("Overall_SOC"))
            self.state.update(battery_current=s.get("Overall_Battery_Current"))
            self._update_charge_measurements()
        elif can_id == 336:
            self.state.update(
                battery_health_percent=_percent(s.get("Pack_SoH")),
                cell_voltage_delta_reported_mv=_millivolts(s.get("Delta_Voltage_00")),
            )
        elif can_id == 0x140:
            current = s.get("Battery_Current_00")
            if current is None:
                current = s.get("Battery_Current")
            self.state.update(battery_current=current)
            self._update_charge_measurements()
        elif can_id == 0x144:
            lock = s.get("Vehicle_state_BCM_ULock")
            if lock is not None:
                if lock == 3:
                    self._cell_voltages.clear()
                self.state.update(
                    locked=True if lock == 3 else False if lock == 1 else None
                )
        elif can_id == 0x180:
            rate = s.get("Charging_Rate")
            if rate is not None and rate > 0:
                self.state.update(charging_rate_percent=rate)
            else:
                self.state.clear("charging_rate_percent")
            self._update_charging_state(rate)
            self._update_charge_measurements()
        elif can_id == 400:
            self.state.update(
                charge_time_to_80_slow_min=s.get("Time_to_chargeFC_100"),
                charge_time_to_full_slow_min=s.get("Time_to_Full_chargeSC_00"),
            )
        elif can_id == 352:
            self.state.update(
                pack_temperature_c=s.get("Effective_Battery_Temperature_00"),
                pack_temperature_min_c=s.get("Battery_Temperature_Min_00"),
                pack_temperature_max_c=s.get("Battery_Temperature_Max_00"),
            )
        elif can_id == 420:
            self.state.update(
                pack_temperature_min_c=_minimum(
                    s.get("BMS00_Pack_Temperature_01"),
                    s.get("BMS00_Pack_Temperature_02"),
                    s.get("BMS00_Pack_Temperature_03"),
                    s.get("BMS00_Pack_Temperature_04"),
                ),
                pack_temperature_max_c=_maximum(
                    s.get("BMS00_Pack_Temperature_01"),
                    s.get("BMS00_Pack_Temperature_02"),
                    s.get("BMS00_Pack_Temperature_03"),
                    s.get("BMS00_Pack_Temperature_04"),
                ),
            )
        elif can_id == 423:
            self.state.update(
                pack_temperature_c=s.get("BMS00_Battery_Temperature_Display"),
                pack_temperature_min_c=_minimum(
                    s.get("BMS00_Pack_Temperature_05"),
                    s.get("BMS00_Pack_Temperature_06"),
                ),
                pack_temperature_max_c=_maximum(
                    s.get("BMS00_Pack_Temperature_05"),
                    s.get("BMS00_Pack_Temperature_06"),
                ),
            )
        elif can_id == 424:
            self.state.update(
                pack_voltage=s.get("BMS00_Battery_Pack_Voltage_Measured"),
                pdu_temperature_c=_maximum(
                    s.get("BMS00_PDU_Temperature_01"),
                    s.get("BMS00_PDU_Temperature_02"),
                ),
                balancing_temperature_c=s.get("BMS00_Cell_Balancing_Temperature"),
            )
            self._update_charge_measurements()
        elif can_id == 368:
            if len(self._cell_voltages) < 14:
                self._set_cell_extrema(
                    s.get("BMS0_Cell_Min_Voltage"),
                    s.get("BMS0_Cell_Max_Voltage"),
                )
        elif can_id in (421, 422, 425, 426):
            for name, value in s.items():
                if name.startswith("Cell_Voltage_Cell_") and value > 0:
                    self._cell_voltages[name] = value
            if len(self._cell_voltages) == 14:
                cells = tuple(self._cell_voltages.values())
                self._set_cell_extrema(min(cells), max(cells))
        elif can_id == 531:
            # Available-range limit, not measured charger output.
            pass
        elif can_id == 1289:
            output_current = s.get("DC_output_current")
            output_voltage = s.get("Output_voltage")
            if output_current and output_voltage:
                self.state.update(
                    charging_current_a=abs(output_current),
                    charging_voltage_v=output_voltage,
                    charging_power_w=abs(output_current * output_voltage),
                )
        elif can_id == 1581:
            plugged = (s.get("Charger_Plugged_In") or 0) > 0
            self.state.update(charger_plugged_in=plugged)
            self._update_charge_measurements()
        elif can_id == 0x223:
            self.state.update(motor_current=s.get("Motor_Current") or s.get("MCU_DC_Current"))
        elif can_id == 787:  # Speed, motor/controller temperatures, RPM.
            self.state.update(
                speed_kmh=s.get("Vehicle_speed_in_kmph"),
                motor_temperature_c=s.get("Motor_Temprature") or s.get("Motor_Temperature"),
                controller_temperature_c=s.get("MCU_Temperatute") or s.get("MCU_Temperature"),
            )
        elif can_id == 0x313:
            self.state.update(controller_temperature_c=s.get("MCU_Temperature") or s.get("MCU_Temparature"))
        elif can_id == 0x356:
            odo = s.get("Odometer_Value_in_mtrs")
            if odo is not None:
                self.state.update(odometer_km=odo / 1000)
        elif can_id in (0x143, 323):
            odo = s.get("Odometer")
            if odo is not None:
                self.state.update(odometer_km=odo)
        elif can_id == 0x6F4:
            self.state.update(
                range_eco_km=s.get("Vehicle_Range_Eco") or s.get("Vehicle_Range_Limp"),
                range_km=s.get("Vehicle_Range_Normal") or s.get("Vehicle_Range"),
                range_sport_km=s.get("Vehicle_Range_Sport"),
            )
        elif can_id == 347:  # Brake inputs and vehicle discharge mode request.
            self.state.update(
                front_brake_pressed=s.get("Rear_Brake_Press") == 1,
                rear_brake_pressed=s.get("Front_Brake_Press") == 1,
            )
        elif can_id == 851:
            self.state.update(
                range_km=s.get("Vehicle_Range") or s.get("Vehicle_Range_Normal"),
                side_stand_up=s.get("Side_Stand_Status") == 0,
            )

    def _update_charging_state(self, rate: float | None) -> None:
        current = self.state.get()
        if current["charger_plugged_in"] is None:
            self.state.update(charging=bool(rate and rate > 0))

    def _update_charge_measurements(self) -> None:
        current = self.state.get()
        amps = current.get("battery_current")
        volts = current.get("pack_voltage")
        if amps is None:
            return
        charging_amps = max(0.0, amps)
        self.state.update(
            charging=amps > 0,
            charging_current_a=charging_amps,
        )
        if volts is not None and amps > 0:
            self.state.update(
                charging_voltage_v=volts,
                charging_power_w=charging_amps * volts,
            )
        elif amps <= 0:
            self.state.update(charging_power_w=0.0)

    def _set_cell_extrema(self, minimum: float | None, maximum: float | None) -> None:
        if minimum is None or maximum is None or minimum <= 0 or maximum <= 0:
            return
        spread = maximum - minimum
        self.state.update(
            cell_voltage_min_v=minimum,
            cell_voltage_max_v=maximum,
            cell_voltage_delta_v=spread,
            cell_voltage_delta_mv=spread * 1000,
        )


def _percent(value: float | None) -> float | None:
    if value is None:
        return None
    # Some BMS frames use 0..1 or 0..100 fixed-point representations.
    if 0 <= value <= 1:
        return value * 100
    if 0 <= value <= 100:
        return value
    return value / 100 if value <= 10000 else None


def _millivolts(value: float | None) -> float | None:
    return value * 1000 if value is not None else None


def _minimum(*values: float | None) -> float | None:
    values = tuple(v for v in values if v is not None)
    return min(values) if values else None


def _maximum(*values: float | None) -> float | None:
    values = tuple(v for v in values if v is not None)
    return max(values) if values else None
