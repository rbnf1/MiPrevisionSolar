"""MiPrevisiónSolar: previsión de producción solar para los próximos días."""

from __future__ import annotations

import logging

from homeassistant.const import CONF_API_KEY, Platform, UnitOfEnergy
from homeassistant.core import HomeAssistant
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.helpers.event import async_track_time_change
from homeassistant.util import dt as dt_util

from .api import MpsClient, MpsError
from .const import (
    CONF_INSTALLATION,
    CONF_PRODUCTION_SENSOR,
    CONF_SEND_TIME,
    CONF_URL,
    DEFAULT_SEND_TIME,
    DEFAULT_URL,
)
from .coordinator import MpsConfigEntry, MpsCoordinator

_LOGGER = logging.getLogger(__name__)
PLATFORMS = [Platform.SENSOR, Platform.BINARY_SENSOR]
TO_KWH = {UnitOfEnergy.WATT_HOUR: 0.001, UnitOfEnergy.KILO_WATT_HOUR: 1, UnitOfEnergy.MEGA_WATT_HOUR: 1000}


async def async_setup_entry(hass: HomeAssistant, entry: MpsConfigEntry) -> bool:
    client = MpsClient(
        async_get_clientsession(hass),
        entry.data.get(CONF_URL, DEFAULT_URL),
        entry.data[CONF_API_KEY],
    )
    coordinator = MpsCoordinator(hass, entry, client, int(entry.data.get(CONF_INSTALLATION, 0)))
    await coordinator.async_config_entry_first_refresh()
    entry.runtime_data = coordinator
    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    _setup_daily_send(hass, entry, coordinator)
    entry.async_on_unload(entry.add_update_listener(_reload))
    return True


async def async_unload_entry(hass: HomeAssistant, entry: MpsConfigEntry) -> bool:
    return await hass.config_entries.async_unload_platforms(entry, PLATFORMS)


async def _reload(hass: HomeAssistant, entry: MpsConfigEntry) -> None:
    await hass.config_entries.async_reload(entry.entry_id)


def _setup_daily_send(hass: HomeAssistant, entry: MpsConfigEntry, coordinator: MpsCoordinator) -> None:
    """Cada noche manda los kWh del día para que la web ajuste la previsión."""
    sensor = entry.options.get(CONF_PRODUCTION_SENSOR)
    if not sensor:
        return
    h, m, s = (int(x) for x in (entry.options.get(CONF_SEND_TIME) or DEFAULT_SEND_TIME).split(":"))

    async def _send(_now) -> None:
        st = hass.states.get(sensor)
        try:
            value = float(st.state) if st else None
        except ValueError:
            value = None
        # Si el sensor no está disponible no se manda nada: un 0 falso estropea el ajuste.
        if value is None or value < 0:
            _LOGGER.warning("No mando la producción de hoy: %s no tiene un valor válido", sensor)
            return
        kwh = value * TO_KWH.get(st.attributes.get("unit_of_measurement"), 1)
        day = dt_util.now().date().isoformat()
        try:
            await coordinator.client.send_actual(coordinator.installation, day, kwh)
            _LOGGER.info("Producción de %s enviada: %.2f kWh", day, kwh)
        except MpsError as e:
            _LOGGER.warning("No se pudo mandar la producción de hoy: %s", e)

    entry.async_on_unload(async_track_time_change(hass, _send, hour=h, minute=m, second=s))
