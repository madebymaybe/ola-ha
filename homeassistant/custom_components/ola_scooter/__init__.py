from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator
import aiohttp

from .const import CONF_API_KEY, CONF_HOST, CONF_PORT, DOMAIN, PLATFORMS


async def async_setup_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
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
        name="Ola scooter",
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
