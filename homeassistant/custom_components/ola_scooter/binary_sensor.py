from homeassistant.components.binary_sensor import BinarySensorEntity
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .const import DOMAIN


async def async_setup_entry(hass, entry, async_add_entities):
    coordinator = hass.data[DOMAIN][entry.entry_id]
    async_add_entities([
        OlaBinary(coordinator, "connected", "Connected"),
        OlaBinary(coordinator, "vehicle_data_available", "Vehicle telemetry available"),
        OlaBinary(coordinator, "charging", "Charging"),
        OlaBinary(coordinator, "locked", "Locked"),
        OlaBinary(coordinator, "side_stand_up", "Side stand up"),
        OlaBinary(coordinator, "front_brake_pressed", "Front brake pressed"),
        OlaBinary(coordinator, "rear_brake_pressed", "Rear brake pressed"),
    ])


class OlaBinary(CoordinatorEntity, BinarySensorEntity):
    def __init__(self, coordinator, key, name):
        super().__init__(coordinator)
        self.key = key
        self._attr_name = name
        self._attr_unique_id = f"{coordinator.config_entry.entry_id}_{key}"
        self._attr_device_class = "connectivity" if key in (
            "connected", "vehicle_data_available"
        ) else None
        self._attr_device_info = {"identifiers": {(DOMAIN, coordinator.config_entry.entry_id)}, "name": "OlaHA Telemetry Service"}

    @property
    def available(self):
        return super().available

    @property
    def is_on(self):
        if not self.coordinator.data or self.key not in self.coordinator.data:
            return None
        value = self.coordinator.data.get(self.key)
        return None if value is None else bool(value)
