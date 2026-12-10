from homeassistant.components.sensor import SensorEntity
from homeassistant.const import PERCENTAGE, UnitOfSpeed, UnitOfTemperature
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .const import DOMAIN

SENSORS = {
    "battery_percent": ("Battery", PERCENTAGE, "measurement", "battery"),
    "battery_health_percent": ("Battery health", PERCENTAGE, "measurement", None),
    "range_km": ("Range", "km", "measurement", "distance"),
    "range_eco_km": ("Eco range", "km", "measurement", "distance"),
    "range_sport_km": ("Sport range", "km", "measurement", "distance"),
    "speed_kmh": ("Speed", UnitOfSpeed.KILOMETERS_PER_HOUR, "measurement", "speed"),
    "odometer_km": ("Odometer", "km", "total_increasing", "distance"),
    "pack_voltage": ("Pack voltage", "V", "measurement", "voltage"),
    "battery_current": ("Battery current", "A", "measurement", "current"),
    "charging_current_a": ("Charging current", "A", "measurement", "current"),
    "charging_voltage_v": ("Charging voltage", "V", "measurement", "voltage"),
    "charging_power_w": ("Charging power", "W", "measurement", "power"),
    "motor_temperature_c": ("Motor temperature", UnitOfTemperature.CELSIUS, "measurement", "temperature"),
    "controller_temperature_c": ("Controller temperature", UnitOfTemperature.CELSIUS, "measurement", "temperature"),
    "pack_temperature_c": ("Pack temperature", UnitOfTemperature.CELSIUS, "measurement", "temperature"),
    "pack_temperature_min_c": ("Pack temperature minimum", UnitOfTemperature.CELSIUS, "measurement", "temperature"),
    "pack_temperature_max_c": ("Pack temperature maximum", UnitOfTemperature.CELSIUS, "measurement", "temperature"),
    "pdu_temperature_c": ("PDU temperature", UnitOfTemperature.CELSIUS, "measurement", "temperature"),
    "balancing_temperature_c": ("Cell balancing temperature", UnitOfTemperature.CELSIUS, "measurement", "temperature"),
    "charging_rate_percent": ("Charging rate", PERCENTAGE, "measurement", None),
    "charge_time_to_80_slow_min": ("Time to 80% (slow)", "min", "measurement", "duration"),
    "charge_time_to_full_slow_min": ("Time to full (slow)", "min", "measurement", "duration"),
    "charge_time_to_80_fast_min": ("Time to 80% (fast)", "min", "measurement", "duration"),
    "charge_time_to_full_fast_min": ("Time to full (fast)", "min", "measurement", "duration"),
    "cell_voltage_min_v": ("Cell voltage minimum", "V", "measurement", "voltage"),
    "cell_voltage_max_v": ("Cell voltage maximum", "V", "measurement", "voltage"),
    "cell_voltage_delta_v": ("Cell voltage delta", "V", "measurement", "voltage"),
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
        self._attr_unique_id = f"{coordinator.config_entry.entry_id}_{key}"
        self._attr_native_unit_of_measurement = unit
        self._attr_state_class = state_class
        self._attr_device_class = device_class
        self._attr_device_info = {"identifiers": {(DOMAIN, coordinator.config_entry.entry_id)}, "name": "Ola Scooter"}

    @property
    def native_value(self):
        return self.coordinator.data.get(self.key) if self.coordinator.data else None
