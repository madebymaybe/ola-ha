import unittest
from unittest.mock import patch

from ola_gateway.collector import Collector, TRACKED_CAN_IDS
from ola_gateway.state import StateStore


class TelemetryCorrectionTests(unittest.TestCase):
    def setUp(self):
        self.state = StateStore()
        self.collector = Collector("scooter", self.state)
        self.state.replace(connected=True)
        self.state.mark_can_frame(0x120)

    def test_available_capacity_is_not_used_as_soc(self):
        self.collector._apply(
            336,
            "BMS00_Parameter_3",
            {"Available_Capacity_00": 100.0, "Delta_Voltage_00": 0.16},
        )
        self.assertIsNone(self.state.get()["battery_percent"])

        self.collector._apply(
            288, "Overall_Battery_Status_Info", {"Overall_SOC": 75.0}
        )
        self.assertIsNone(self.state.get()["battery_percent"])

        self.collector._apply(
            850, "Display_Info_4", {"Display_SoC": 77.0}
        )
        self.assertEqual(self.state.get()["battery_percent"], 77.0)
        self.assertEqual(self.state.get()["battery_percent_source"], "Display_SoC")
        self.collector._apply(
            288, "Overall_Battery_Status_Info", {"Overall_SOC": 80.0}
        )
        self.assertEqual(self.state.get()["battery_percent"], 77.0)
        self.assertEqual(self.state.get()["battery_percent_source"], "Display_SoC")

    def test_local_raw_stream_filter_includes_display_soc_frame(self):
        self.assertIn(850, TRACKED_CAN_IDS)
        self.assertIn(851, TRACKED_CAN_IDS)

    def test_verified_soc_frames_and_recent_ids_are_exposed(self):
        self.collector._apply(850, "Display_Info_4", {"Display_SoC": 75.0})
        self.collector._apply(288, "Overall_Battery_Status_Info", {"Overall_SOC": 75.31})
        self.collector._apply(284, "BMS00_Parameter_1", {"Pack_SOC_00": 75.27})
        self.state.mark_can_frame(0x120)
        self.state.mark_can_frame(0x6D2)  # Trickle IDs remain visible diagnostically.

        value = self.state.get()
        self.assertEqual(
            value["soc_frame_counts"],
            {"display_soc": 1, "overall_soc": 1},
        )
        self.assertEqual(
            value["soc_last_values"],
            {"Display_SoC": 75.0, "Overall_SOC": 75.31},
        )
        self.assertEqual(value["can_frame_counts_60s"], {"0x120": 2, "0x6d2": 1})
        current = self.state.get()
        self.assertIn("0x6d2", current["can_frame_counts_60s"])

    def test_odometer_units_and_brake_mapping(self):
        self.collector._apply(323, "Vehicle_Mode", {"Odometer": 15635.0})
        self.assertEqual(self.state.get()["odometer_km"], 15635.0)
        self.collector._apply(
            347,
            "Vehicle_Discharge_Mode_Request",
            {"Front_Brake_Press": 1.0, "Rear_Brake_Press": 0.0},
        )
        value = self.state.get()
        self.assertFalse(value["front_brake_pressed"])
        self.assertTrue(value["rear_brake_pressed"])

    def test_only_verified_slow_charge_eta_fields_remain(self):
        self.collector._apply(
            400,
            "BMS00_Parameter_6",
            {
                "Time_to_chargeSC_80": 7.0,
                "Time_to_Full_chargeSC_00": 132.0,
                "Time_to_chargeFC_80": 0.0,
                "Time_to_chargeFC_100": 127.0,
            },
        )
        value = self.state.get()
        self.assertEqual(value["charge_time_to_80_slow_min"], 127.0)
        self.assertEqual(value["charge_time_to_full_slow_min"], 132.0)
        self.assertNotIn("charge_time_to_80_fast_min", value)
        self.assertNotIn("charge_time_to_full_fast_min", value)

    def test_charger_is_unplugged_by_default_when_data_is_fresh(self):
        value = self.state.get()
        self.assertFalse(value["charger_plugged_in"])

    def test_cell_spread_is_calculated_from_individual_cells(self):
        for can_id, signals in (
            (421, {f"Cell_Voltage_Cell_{i}": v for i, v in enumerate(
                (3.950, 3.960, 3.970, 3.960), 1
            )}),
            (422, {f"Cell_Voltage_Cell_{i}": 3.960 for i in range(5, 9)}),
            (425, {f"Cell_Voltage_Cell_{i}": 3.960 for i in range(9, 13)}),
            (426, {"Cell_Voltage_Cell_13": 3.982, "Cell_Voltage_Cell_14": 3.960}),
        ):
            self.collector._apply(can_id, "cell_voltage", signals)

        value = self.state.get()
        self.assertAlmostEqual(value["cell_voltage_delta_mv"], 32.0)
        self.assertAlmostEqual(value["cell_voltage_delta_v"], 0.032)

    def test_charger_limit_is_not_measured_current_or_power(self):
        self.collector._apply(
            1581, "Charger_Connection_Status", {"Charger_Plugged_In": 1.0}
        )
        self.collector._apply(
            531,
            "Charger_Status",
            {
                "Charging_Current_Available_range": 12.0,
                "Charging_Voltage_Available_range": 60.0,
            },
        )
        self.assertIsNone(self.state.get()["charging_current_a"])
        self.assertIsNone(self.state.get()["charging_power_w"])

        self.collector._apply(
            288,
            "Overall_Battery_Status_Info",
            {"Overall_Battery_Current": 10.5},
        )
        self.collector._apply(
            424,
            "BMS00_PDU_Temp",
            {"BMS00_Battery_Pack_Voltage_Measured": 55.5},
        )
        value = self.state.get()
        self.assertEqual(value["charging_current_a"], 10.5)
        self.assertAlmostEqual(value["charging_power_w"], 582.75)

    def test_signed_battery_current_drives_charging_without_plug_flag(self):
        self.collector._apply(
            424,
            "BMS00_PDU_Temp",
            {"BMS00_Battery_Pack_Voltage_Measured": 55.0},
        )
        self.collector._apply(
            288,
            "Overall_Battery_Status_Info",
            {"Overall_Battery_Current": 11.5},
        )
        charging = self.state.get()
        self.assertTrue(charging["charging"])
        self.assertFalse(charging["charger_plugged_in"])
        self.assertEqual(charging["battery_current"], 11.5)
        self.assertEqual(charging["charging_current_a"], 11.5)
        self.assertEqual(charging["charging_voltage_v"], 55.0)
        self.assertAlmostEqual(charging["charging_power_w"], 632.5)

        self.collector._apply(
            288,
            "Overall_Battery_Status_Info",
            {"Overall_Battery_Current": -0.33},
        )
        discharging = self.state.get()
        self.assertFalse(discharging["charging"])
        self.assertEqual(discharging["battery_current"], -0.33)
        self.assertEqual(discharging["charging_current_a"], 0.0)
        self.assertEqual(discharging["charging_power_w"], 0.0)

    def test_locked_vehicle_data_stays_available_while_frames_are_fresh(self):
        self.state.replace(connected=True)
        self.state.mark_can_frame(0x120)
        self.state.update(battery_percent=77.0, locked=False)
        self.assertEqual(self.state.get()["battery_percent"], 77.0)

        self.collector._apply(
            0x144, "VehicleLockStateBCM", {"Vehicle_state_BCM_ULock": 3.0}
        )
        locked = self.state.get()
        self.assertTrue(locked["locked"])
        self.assertTrue(locked["vehicle_data_available"])
        self.assertEqual(locked["telemetry_status"], "active")
        self.assertEqual(locked["battery_percent"], 77.0)

        with self.state._lock:
            self.state._last_vehicle_frame -= 20
        asleep = self.state.get()
        self.assertFalse(asleep["vehicle_data_available"])
        self.assertEqual(asleep["telemetry_status"], "vehicle_asleep")
        self.assertEqual(asleep["battery_percent"], 77.0)
        self.assertEqual(asleep["pack_voltage"], None)

        self.state.replace(connected=False)
        disconnected = self.state.get()
        self.assertEqual(disconnected["battery_percent"], 77.0)
        self.assertEqual(disconnected["telemetry_status"], "disconnected")

    def test_recent_frame_histogram_expires_even_if_stream_is_silent(self):
        state = StateStore()
        state.replace(connected=True)
        with patch("ola_gateway.state.monotonic", return_value=100.0):
            state.mark_can_packet("t0")
            state.mark_can_frame(0x120, "t0")
            self.assertEqual(state.get()["can_frame_counts_60s"], {"0x120": 1})
        with patch("ola_gateway.state.monotonic", return_value=161.0):
            snapshot = state.get()
            self.assertEqual(snapshot["can_frame_counts_60s"], {})
            self.assertEqual(snapshot["frames_per_second"], 0)
            self.assertEqual(snapshot["last_decoded_frame_at"], "t0")


if __name__ == "__main__":
    unittest.main()
