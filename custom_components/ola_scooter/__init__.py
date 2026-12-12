from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.helpers import entity_registry as er
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator
import aiohttp

from .const import CONF_API_KEY, CONF_HOST, CONF_PORT, DOMAIN, PLATFORMS


async def async_setup_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    if entry.title != "Ola HA Telemetry":
        hass.config_entries.async_update_entry(entry, title="Ola HA Telemetry")

    retired_entities = (
        ("sensor", "charging_rate_percent"),
        ("sensor", "charge_time_to_80_fast_min"),
        ("sensor", "charge_time_to_full_fast_min"),
        ("binary_sensor", "charger_plugged_in"),
        ("sensor", "charging_voltage_v"),
        ("sensor", "charging_current_a"),
    )
    registry = er.async_get(hass)
    for entity_domain, unique_id in retired_entities:
        registry_entry = registry.async_get_entity_id(
            entity_domain, DOMAIN, f"{entry.entry_id}_{unique_id}"
        )
        if registry_entry:
            registry.async_remove(registry_entry)

    async def update():
        host = entry.data[CONF_HOST]
        url_host = f"[{host}]" if ":" in host and not host.startswith("[") else host
        url = f"http://{url_host}:{entry.data[CONF_PORT]}/api/v1/state"
        session = async_get_clientsession(hass)
        async with session.get(
            url,
            headers={"X-API-Key": entry.data[CONF_API_KEY]},
            timeout=aiohttp.ClientTimeout(total=5),
        ) as response:
            response.raise_for_status()
            return await response.json()

    coordinator = DataUpdateCoordinator(
        hass,
        logger=__import__("logging").getLogger(__name__),
        name="Ola HA Telemetry",
        update_method=update,
        update_interval=__import__("datetime").timedelta(seconds=5),
    )
    coordinator.config_entry = entry
    await coordinator.async_config_entry_first_refresh()
    hass.data.setdefault(DOMAIN, {})[entry.entry_id] = coordinator
    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    return True


async def async_unload_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    unloaded = await hass.config_entries.async_unload_platforms(entry, PLATFORMS)
    hass.data[DOMAIN].pop(entry.entry_id, None)
    return unloaded
