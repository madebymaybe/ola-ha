from homeassistant.components.binary_sensor import BinarySensorEntity
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .const import DOMAIN


async def async_setup_entry(hass, entry, async_add_entities):
    coordinator = hass.data[DOMAIN][entry.entry_id]
    async_add_entities([
        OlaBinary(coordinator, "connected", "Connected"),
        OlaBinary(coordinator, "charging", "Charging"),
        OlaBinary(coordinator, "charger_plugged_in", "Charger plugged in"),
        OlaBinary(coordinator, "locked", "Locked"),
        OlaBinary(coordinator, "side_stand_up", "Side stand up"),
    ])


class OlaBinary(CoordinatorEntity, BinarySensorEntity):
    def __init__(self, coordinator, key, name):
        super().__init__(coordinator)
        self.key = key
        self._attr_name = name
        self._attr_unique_id = f"{coordinator.config_entry.entry_id}_{key}"
        self._attr_device_class = "connectivity" if key == "connected" else None
        self._attr_device_info = {"identifiers": {(DOMAIN, coordinator.config_entry.entry_id)}, "name": "Ola Scooter"}

    @property
    def is_on(self):
        return bool(self.coordinator.data and self.coordinator.data.get(self.key))
