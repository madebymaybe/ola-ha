from __future__ import annotations

import asyncio
import logging
import time
from contextlib import suppress

import grpc
from google.protobuf.empty_pb2 import Empty

from .decoder import CanDecoder
from .state import StateStore
from . import wifican_pb2, wifican_pb2_grpc

LOG = logging.getLogger(__name__)

# IDs used by the OpenDash/Axiom community decoders.
FILTER_IDS = [
    850, 851, 323, 787, 0x11C, 0x120, 0x140, 0x150, 0x15B, 0x160,
    0x170, 0x180, 0x190, 0x1A4, 0x1A7, 0x1A8, 0x1A9, 0x1B0, 0x1B1,
    0x144, 0x356, 0x6F4, 0x113, 0x313, 0x223, 0x224, 0x217, 0x218, 0x219,
    0x122, 0x210, 0x213, 0x333, 0x334, 0x410, 0x411, 0x430,
    0x431, 0x508, 0x66E, 0x670, 0x6DA, 531, 1289, 1581,
]


class Collector:
    def __init__(self, host: str, state: StateStore) -> None:
        self.host = host
        self.state = state
        self.decoder = CanDecoder()
        self._stop = asyncio.Event()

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
        host = self.host
        if ":" in host and not host.startswith("["):
            host = f"[{host}]"
        target = f"{host}:50005"
        LOG.info("connecting to %s", target)
        async with grpc.aio.insecure_channel(target) as channel:
            stub = wifican_pb2_grpc.WifiCanRpcStub(channel)
            # Some firmware exposes Init (OpenDash protocol); Axiom firmware
            # accepts ReadCanStream directly. Probe Init without requiring it.
            try:
                response = await stub.Init(
                    wifican_pb2.Register(can_ids=FILTER_IDS),
                    timeout=3,
                )
                if response.status not in (0, 1):
                    raise RuntimeError(response.status_msg or "Init refused")
            except grpc.aio.AioRpcError as exc:
                if exc.code() not in (grpc.StatusCode.UNIMPLEMENTED,
                                      grpc.StatusCode.UNKNOWN):
                    raise
                LOG.info("Init unavailable; using unfiltered stream")

            self.state.replace(connected=True, host=self.host)
            count = 0
            started = time.monotonic()
            async for packet in stub.ReadCanStream(Empty()):
                decoded = self.decoder.decode(packet.can_frame)
                if decoded:
                    self._apply(*decoded)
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
            self.state.update(
                battery_percent=s.get("Display_SoC"),
                battery_health_percent=s.get("SOH_Disp") or s.get("Pack_SoH"),
            )
        elif can_id == 288:  # Overall battery state.
            self.state.update(
                battery_percent=_percent(s.get("Overall_SOC")),
                battery_current=s.get("Overall_Battery_Current"),
                charging_current_a=_positive(s.get("Overall_Battery_Current")),
                charging_voltage_v=s.get("Overall_Charge_Voltage_limit"),
            )
            self._derive_charging_power()
        elif can_id == 284:
            self.state.update(battery_percent=_percent(s.get("Pack_SOC_00")))
        elif can_id == 336:
            self.state.update(
                pack_voltage=s.get("Bus_Voltage_00"),
                battery_percent=_percent(s.get("Available_Capacity_00")),
                battery_health_percent=_percent(s.get("Pack_SoH")),
                cell_voltage_delta_v=s.get("Delta_Voltage_00"),
            )
        elif can_id == 0x140:
            current = s.get("Battery_Current_00") or s.get("Battery_Current")
            self.state.update(
                battery_current=current,
                charging_current_a=_positive(current),
            )
            self._derive_charging_power()
        elif can_id == 0x144:
            lock = s.get("Vehicle_state_BCM_ULock")
            if lock is not None:
                self.state.update(locked=lock == 1)
        elif can_id == 0x150:
            self.state.update(pack_voltage=s.get("Bus_Voltage") or s.get("Bus_Voltage_00"))
        elif can_id == 0x180:
            rate = s.get("Charging_Rate")
            self.state.update(
                charging_rate_percent=rate,
                charging_voltage_v=s.get("DC_output_voltage_limit_parameter"),
            )
            self._update_charging_state(rate)
            self._derive_charging_power()
        elif can_id == 400:
            self.state.update(
                charge_time_to_80_slow_min=s.get("Time_to_chargeSC_80"),
                charge_time_to_full_slow_min=s.get("Time_to_Full_chargeSC_00"),
                charge_time_to_80_fast_min=s.get("Time_to_chargeFC_80"),
                charge_time_to_full_fast_min=s.get("Time_to_chargeFC_100"),
            )
        elif can_id == 0x1A8:
            self.state.update(
                pack_voltage=s.get("Pack_Voltage") or s.get("Pack_Voltage_Measured")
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
        elif can_id == 368:
            self.state.update(
                cell_voltage_min_v=s.get("BMS0_Cell_Min_Voltage"),
                cell_voltage_max_v=s.get("BMS0_Cell_Max_Voltage"),
            )
        elif can_id == 531:
            self.state.update(
                charging_current_a=s.get("Charging_Current_Available_range"),
                charging_voltage_v=s.get("Charging_Voltage_Available_range"),
            )
            self._derive_charging_power()
        elif can_id == 1289:
            self.state.update(
                charging_current_a=s.get("DC_output_current"),
                charging_voltage_v=s.get("Output_voltage"),
            )
            self._derive_charging_power()
        elif can_id == 1581:
            plugged = (s.get("Charger_Plugged_In") or 0) > 0
            self.state.update(charger_plugged_in=plugged, charging=plugged)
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
        elif can_id in (0x143, 0x356, 323):
            odo = s.get("Odometer")
            if odo is not None:
                self.state.update(odometer_km=odo / 1000 if odo > 1000 else odo)
        elif can_id == 0x6F4:
            self.state.update(
                range_eco_km=s.get("Vehicle_Range_Eco") or s.get("Vehicle_Range_Limp"),
                range_km=s.get("Vehicle_Range_Normal") or s.get("Vehicle_Range"),
                range_sport_km=s.get("Vehicle_Range_Sport"),
            )
        elif can_id == 0x6AC:
            self.state.update(front_brake_pressed=s.get("Front_Brake_Press") == 1)
        elif can_id == 0x6AD:
            self.state.update(rear_brake_pressed=s.get("Rear_Brake_Press") == 1)
        elif can_id == 851:
            self.state.update(
                range_km=s.get("Vehicle_Range") or s.get("Vehicle_Range_Normal"),
                side_stand_up=s.get("Side_Stand_Status") == 0,
            )

    def _update_charging_state(self, rate: float | None) -> None:
        current = self.state.get()
        if current["charger_plugged_in"] is None:
            self.state.update(charging=bool(rate and rate > 0))

    def _derive_charging_power(self) -> None:
        current = self.state.get()
        amps = current.get("charging_current_a")
        volts = current.get("charging_voltage_v")
        if amps is not None and volts is not None:
            self.state.update(charging_power_w=abs(amps * volts))


def _percent(value: float | None) -> float | None:
    if value is None:
        return None
    # Some BMS frames use 0..1 or 0..100 fixed-point representations.
    if 0 <= value <= 1:
        return value * 100
    if 0 <= value <= 100:
        return value
    return value / 100 if value <= 10000 else None


def _positive(value: float | None) -> float | None:
    return abs(value) if value is not None else None


def _minimum(*values: float | None) -> float | None:
    values = tuple(v for v in values if v is not None)
    return min(values) if values else None


def _maximum(*values: float | None) -> float | None:
    values = tuple(v for v in values if v is not None)
    return max(values) if values else None
