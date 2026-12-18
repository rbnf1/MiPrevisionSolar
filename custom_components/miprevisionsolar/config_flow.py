"""Configuración desde la interfaz de Home Assistant."""

from __future__ import annotations

import hashlib
from typing import Any

import voluptuous as vol

from homeassistant.components.sensor import SensorDeviceClass
from homeassistant.config_entries import ConfigEntry, ConfigFlow, ConfigFlowResult, OptionsFlow
from homeassistant.const import CONF_API_KEY
from homeassistant.core import callback
from homeassistant.helpers import selector
from homeassistant.helpers.aiohttp_client import async_get_clientsession

from .api import MpsAuthError, MpsClient, MpsError
from .const import (
    CONF_INSTALLATION,
    CONF_PRODUCTION_SENSOR,
    CONF_SEND_TIME,
    CONF_URL,
    DEFAULT_SEND_TIME,
    DEFAULT_URL,
    DOMAIN,
)


def _uid(key: str, installation: int) -> str:
    return hashlib.sha256(key.encode()).hexdigest()[:16] + f"_{installation}"


class MpsConfigFlow(ConfigFlow, domain=DOMAIN):
    """Pide la clave y, si hay varias, la instalación."""

    VERSION = 1

    def __init__(self) -> None:
        self._data: dict[str, Any] = {}
        self._installs: list[dict[str, Any]] = []

    async def _check(self, url: str, key: str) -> str | None:
        try:
            self._installs = await MpsClient(async_get_clientsession(self.hass), url, key).installations()
        except MpsAuthError:
            return "invalid_auth"
        except MpsError:
            return "cannot_connect"
        return None if self._installs else "no_installations"

    async def async_step_user(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        errors: dict[str, str] = {}
        if user_input is not None:
            key = user_input[CONF_API_KEY].strip()
            url = (user_input.get(CONF_URL) or DEFAULT_URL).strip().rstrip("/")
            err = await self._check(url, key)
            if err:
                errors["base"] = err
            else:
                self._data = {CONF_API_KEY: key, CONF_URL: url}
                if len(self._installs) == 1:
                    return await self._create(self._installs[0])
                return await self.async_step_installation()
        schema = vol.Schema(
            {
                vol.Required(CONF_API_KEY): selector.TextSelector(
                    selector.TextSelectorConfig(type=selector.TextSelectorType.PASSWORD)
                ),
                vol.Optional(CONF_URL, default=DEFAULT_URL): str,
            }
        )
        return self.async_show_form(step_id="user", data_schema=schema, errors=errors)

    async def async_step_installation(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        if user_input is not None:
            inst = next(i for i in self._installs if str(i["id"]) == user_input[CONF_INSTALLATION])
            return await self._create(inst)
        options = [
            selector.SelectOptionDict(
                value=str(i["id"]),
                label=f"{i.get('name')} · {i.get('kwp')} kWp" + (f" · {i['location']}" if i.get("location") else ""),
            )
            for i in self._installs
        ]
        schema = vol.Schema(
            {vol.Required(CONF_INSTALLATION): selector.SelectSelector(selector.SelectSelectorConfig(options=options))}
        )
        return self.async_show_form(step_id="installation", data_schema=schema)

    async def _create(self, inst: dict[str, Any]) -> ConfigFlowResult:
        n = int(inst["id"])
        await self.async_set_unique_id(_uid(self._data[CONF_API_KEY], n))
        self._abort_if_unique_id_configured()
        return self.async_create_entry(title=inst.get("name") or f"Instalación {n + 1}", data={**self._data, CONF_INSTALLATION: n})

    async def async_step_reauth(self, entry_data: dict[str, Any]) -> ConfigFlowResult:
        return await self.async_step_reauth_confirm()

    async def async_step_reauth_confirm(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        errors: dict[str, str] = {}
        entry = self._get_reauth_entry()
        if user_input is not None:
            key = user_input[CONF_API_KEY].strip()
            err = await self._check(entry.data.get(CONF_URL, DEFAULT_URL), key)
            if err:
                errors["base"] = err
            else:
                return self.async_update_reload_and_abort(entry, data_updates={CONF_API_KEY: key})
        schema = vol.Schema(
            {vol.Required(CONF_API_KEY): selector.TextSelector(selector.TextSelectorConfig(type=selector.TextSelectorType.PASSWORD))}
        )
        return self.async_show_form(step_id="reauth_confirm", data_schema=schema, errors=errors)

    @staticmethod
    @callback
    def async_get_options_flow(config_entry: ConfigEntry) -> OptionsFlow:
        return MpsOptionsFlow()


class MpsOptionsFlow(OptionsFlow):
    """Sensor de producción diaria para mandar la producción real cada noche."""

    async def async_step_init(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        if user_input is not None:
            return self.async_create_entry(data=user_input)
        cur = self.config_entry.options
        sensor_key = (
            vol.Optional(CONF_PRODUCTION_SENSOR, description={"suggested_value": cur.get(CONF_PRODUCTION_SENSOR)})
        )
        schema = vol.Schema(
            {
                sensor_key: selector.EntitySelector(
                    selector.EntitySelectorConfig(domain="sensor", device_class=SensorDeviceClass.ENERGY)
                ),
                vol.Optional(CONF_SEND_TIME, default=cur.get(CONF_SEND_TIME, DEFAULT_SEND_TIME)): selector.TimeSelector(),
            }
        )
        return self.async_show_form(step_id="init", data_schema=schema)
