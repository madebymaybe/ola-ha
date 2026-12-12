from collections.abc import Mapping
from urllib.parse import parse_qs, urlparse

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


def _parse_pairing_payload(value: str) -> dict:
    try:
        parsed = urlparse(value)
    except ValueError:
        return {}
    if parsed.scheme != "ola-scooter" or parsed.netloc != "pair":
        return {}
    query = parse_qs(parsed.query)
    if query.get("v", [""])[0] != "1":
        return {}
    result = {}
    for key in (CONF_HOST, CONF_PORT):
        if query.get(key) and query[key][0]:
            result[key] = query[key][0]
    # The QR payload uses the compact ``code`` key; accept the form field
    # spelling too for compatibility with older/manual payloads.
    pairing_values = query.get("code") or query.get(CONF_PAIRING_CODE)
    if pairing_values and pairing_values[0]:
        result[CONF_PAIRING_CODE] = pairing_values[0]
    if CONF_PORT in result:
        try:
            result[CONF_PORT] = int(result[CONF_PORT])
        except ValueError:
            result.pop(CONF_PORT)
    return result


class OlaConfigFlow(config_entries.ConfigFlow, domain=DOMAIN):
    VERSION = 1
    _discovered: dict | None = None

    async def async_step_zeroconf(self, discovery_info):
        # Prefer the resolved address so pairing does not depend on local
        # mDNS hostname resolution.
        host = _discovery_value(discovery_info, "host") or _discovery_value(
            discovery_info, "hostname"
        )
        if not host:
            return self.async_abort(reason="cannot_connect")
        port = _discovery_value(discovery_info, "port", DEFAULT_PORT) or DEFAULT_PORT
        self._discovered = {CONF_HOST: host, CONF_PORT: port}
        self.context["title_placeholders"] = {
            "name": _discovery_value(
                discovery_info, "name", "OlaHA Telemetry Service"
            )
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
            # Zeroconf supplies host and port; manual setup supplies them in
            # the form. Start with discovery defaults so the compact
            # discovered-device form does not lose those values.
            data = {**defaults, **dict(user_input)}
            pairing = data.pop(CONF_PAIRING_CODE, "").strip()
            payload = _parse_pairing_payload(pairing)
            if payload:
                # Discovery is authoritative when this flow was started by
                # Zeroconf; otherwise a QR payload supplies host and port.
                if not self._discovered:
                    data.update(payload)
                    pairing = data.get(CONF_PAIRING_CODE, pairing)
                else:
                    pairing = payload.get(CONF_PAIRING_CODE, pairing)
            data.pop(CONF_PAIRING_CODE, None)
            api_key = data.get(CONF_API_KEY, "").strip()
            data[CONF_API_KEY] = api_key
            data[CONF_HOST] = data.get(CONF_HOST, "").strip()
            if not data[CONF_HOST]:
                errors["base"] = "host_required"
            port = data.get(CONF_PORT, DEFAULT_PORT)
            if not isinstance(port, int) or not 1 <= port <= 65535:
                errors["base"] = "invalid_port"
            if not errors and pairing and not api_key:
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
                except (aiohttp.ClientError, TimeoutError, ValueError, KeyError):
                    errors["base"] = "pairing_failed"
            if not errors and data.get(CONF_API_KEY):
                await self.async_set_unique_id(f"{data[CONF_HOST]}:{data[CONF_PORT]}")
                self._abort_if_unique_id_configured()
                return self.async_create_entry(
                    title="OlaHA Telemetry Service",
                    data=data,
                )
            if not errors:
                errors["base"] = "api_key_or_pairing_required"
        schema = {
            vol.Optional(CONF_API_KEY, default=""): str,
            vol.Optional(CONF_PAIRING_CODE, default=""): str,
        }
        if not self._discovered:
            schema = {
                vol.Optional(CONF_HOST, default=""): str,
                vol.Optional(CONF_PORT, default=DEFAULT_PORT): int,
                **schema,
            }
        return self.async_show_form(
            step_id="user",
            data_schema=vol.Schema(schema),
            errors=errors,
        )
