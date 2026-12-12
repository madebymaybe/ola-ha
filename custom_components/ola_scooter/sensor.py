from homeassistant.components.sensor import SensorEntity
from homeassistant.const import EntityCategory, PERCENTAGE, UnitOfSpeed, UnitOfTemperature
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .const import DOMAIN

SENSORS = {
    "telemetry_status": ("Telemetry status", None, None, None),
    "battery_percent_source": ("Battery SOC source", None, None, None),
    "battery_percent": ("Battery", PERCENTAGE, "measurement", "battery"),
    "battery_health_percent": ("Battery health", PERCENTAGE, "measurement", None),
    "range_km": ("Range", "km", "measurement", "distance"),
    "range_eco_km": ("Eco range", "km", "measurement", "distance"),
    "range_sport_km": ("Sport range", "km", "measurement", "distance"),
    "speed_kmh": ("Speed", UnitOfSpeed.KILOMETERS_PER_HOUR, "measurement", "speed"),
    "odometer_km": ("Odometer", "km", "total_increasing", "distance"),
    "pack_voltage": ("Pack voltage", "V", "measurement", "voltage"),
    "battery_current": ("Battery current", "A", "measurement", "current"),
    "motor_current": ("Motor current", "A", "measurement", "current"),
    "charging_power_w": ("Charging power", "W", "measurement", "power"),
    "motor_temperature_c": ("Motor temperature", UnitOfTemperature.CELSIUS, "measurement", "temperature"),
    "controller_temperature_c": ("Controller temperature", UnitOfTemperature.CELSIUS, "measurement", "temperature"),
    "pack_temperature_c": ("Pack temperature", UnitOfTemperature.CELSIUS, "measurement", "temperature"),
    "pack_temperature_min_c": ("Pack temperature minimum", UnitOfTemperature.CELSIUS, "measurement", "temperature"),
    "pack_temperature_max_c": ("Pack temperature maximum", UnitOfTemperature.CELSIUS, "measurement", "temperature"),
    "pdu_temperature_c": ("PDU temperature", UnitOfTemperature.CELSIUS, "measurement", "temperature"),
    "balancing_temperature_c": ("Cell balancing temperature", UnitOfTemperature.CELSIUS, "measurement", "temperature"),
    "charge_time_to_80_slow_min": ("Time to 80% (slow)", "min", "measurement", "duration"),
    "charge_time_to_full_slow_min": ("Time to full (slow)", "min", "measurement", "duration"),
    "cell_voltage_min_v": ("Cell voltage minimum", "V", "measurement", "voltage"),
    "cell_voltage_max_v": ("Cell voltage maximum", "V", "measurement", "voltage"),
    "cell_voltage_delta_mv": ("Cell voltage delta", "mV", "measurement", "voltage"),
    "frames_per_second": ("CAN frames per second", "frames/s", "measurement", None),
}


async def async_setup_entry(hass, entry, async_add_entities):
    coordinator = hass.data[DOMAIN][entry.entry_id]
    async_add_entities([OlaSensor(coordinator, key, *details) for key, details in SENSORS.items()])


class OlaSensor(CoordinatorEntity, SensorEntity):
    def __init__(self, coordinator, key, name, unit, state_class, device_class):
        super().__init__(coordinator)
        self.key = key
        self._attr_name = name
        entity_key = "cell_voltage_delta_v" if key == "cell_voltage_delta_mv" else key
        self._attr_unique_id = f"{coordinator.config_entry.entry_id}_{entity_key}"
        self._attr_native_unit_of_measurement = unit
        self._attr_state_class = state_class
        self._attr_device_class = device_class
        if key in ("telemetry_status", "battery_percent_source"):
            self._attr_entity_category = EntityCategory.DIAGNOSTIC
        self._attr_device_info = {"identifiers": {(DOMAIN, coordinator.config_entry.entry_id)}, "name": "OlaHA Telemetry Service"}

    @property
    def native_value(self):
        if not self.coordinator.data:
            return None
        value = self.coordinator.data.get(self.key)
        if self.key == "telemetry_status" and isinstance(value, str):
            return value.replace("_", " ").title()
        return value

    @property
    def available(self):
        return super().available

    @property
    def extra_state_attributes(self):
        data = self.coordinator.data or {}
        return {
            "telemetry_status": data.get("telemetry_status"),
            "telemetry_stale": data.get("vehicle_data_available") is False,
            "last_decoded_frame_at": data.get("last_decoded_frame_at"),
            "last_vehicle_frame_at": data.get("last_vehicle_frame_at"),
        }
