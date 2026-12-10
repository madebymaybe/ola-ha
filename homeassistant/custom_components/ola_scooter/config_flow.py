from collections.abc import Mapping

import aiohttp
import voluptuous as vol
from homeassistant import config_entries
from homeassistant.const import CONF_HOST
from homeassistant.helpers.aiohttp_client import async_get_clientsession

from .const import CONF_API_KEY, CONF_PAIRING_CODE, CONF_PORT, DEFAULT_PORT, DOMAIN


def _discovery_value(info, name, default=None):
    """Read a field from a dict or from ZeroconfServiceInfo."""
    if isinstance(info, Mapping):
        return info.get(name, default)
    return getattr(info, name, default)


class OlaConfigFlow(config_entries.ConfigFlow, domain=DOMAIN):
    VERSION = 1
    _discovered: dict | None = None

    async def async_step_zeroconf(self, discovery_info):
        host = _discovery_value(discovery_info, "hostname") or _discovery_value(
            discovery_info, "host"
        )
        if not host:
            return self.async_abort(reason="cannot_connect")
        port = _discovery_value(discovery_info, "port", DEFAULT_PORT) or DEFAULT_PORT
        self._discovered = {CONF_HOST: host, CONF_PORT: port}
        self.context["title_placeholders"] = {
            "name": _discovery_value(discovery_info, "name", "Ola Scooter")
        }
        await self.async_set_unique_id(f"{host}:{port}")
        self._abort_if_unique_id_configured(
            updates={CONF_HOST: host, CONF_PORT: port}
        )
        return await self.async_step_user()

    async def async_step_user(self, user_input=None):
        errors = {}
        defaults = self._discovered or {}
        if user_input:
            data = dict(user_input)
            pairing = data.pop(CONF_PAIRING_CODE, "").strip()
            api_key = data.get(CONF_API_KEY, "").strip()
            if pairing and not api_key:
                try:
                    host = data[CONF_HOST]
                    url_host = f"[{host}]" if ":" in host and not host.startswith("[") else host
                    session = async_get_clientsession(self.hass)
                    async with session.post(
                        f"http://{url_host}:{data[CONF_PORT]}/api/v1/pair",
                        json={"code": pairing},
                        timeout=aiohttp.ClientTimeout(total=5),
                    ) as response:
                        if response.status != 200:
                            errors["base"] = "invalid_pairing_code"
                        else:
                            data[CONF_API_KEY] = (await response.json())["api_key"]
                except (aiohttp.ClientError, TimeoutError, KeyError):
                    errors["base"] = "pairing_failed"
            if not errors and data.get(CONF_API_KEY):
                await self.async_set_unique_id(f"{data[CONF_HOST]}:{data[CONF_PORT]}")
                self._abort_if_unique_id_configured()
                return self.async_create_entry(
                    title=f"Ola Scooter ({data[CONF_HOST]})",
                    data=data,
                )
            if not errors:
                errors["base"] = "api_key_or_pairing_required"
        return self.async_show_form(
            step_id="user",
            data_schema=vol.Schema({
                vol.Required(CONF_HOST, default=defaults.get(CONF_HOST, "")): str,
                vol.Optional(CONF_PORT, default=defaults.get(CONF_PORT, DEFAULT_PORT)): int,
                vol.Optional(CONF_API_KEY, default=""): str,
                vol.Optional(CONF_PAIRING_CODE, default=""): str,
            }),
            errors=errors,
        )
