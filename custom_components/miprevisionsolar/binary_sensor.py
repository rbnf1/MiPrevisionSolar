"""¿Es ahora buena hora para consumir?"""

from __future__ import annotations

from datetime import timedelta

from homeassistant.components.binary_sensor import BinarySensorEntity
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback
from homeassistant.helpers.event import async_track_time_interval
from homeassistant.util import dt as dt_util

from .coordinator import MpsConfigEntry
from .entity import MpsEntity


async def async_setup_entry(hass: HomeAssistant, entry: MpsConfigEntry, async_add_entities: AddConfigEntryEntitiesCallback) -> None:
    async_add_entities([MpsGoodTime(entry.runtime_data, "good_time_now")])


class MpsGoodTime(MpsEntity, BinarySensorEntity):
    """Encendido dentro de las mejores horas solares de hoy."""

    _attr_icon = "mdi:washing-machine"

    async def async_added_to_hass(self) -> None:
        await super().async_added_to_hass()
        # Comprobar cada minuto para que cambie justo a la hora, no cada 30 minutos.
        self.async_on_remove(async_track_time_interval(self.hass, self._tick, timedelta(minutes=1)))

    @callback
    def _tick(self, _now) -> None:
        self.async_write_ha_state()

    @property
    def is_on(self) -> bool:
        f = self.coordinator.data
        d = f.day(0) or {}
        start, end = f.at(d.get("best_start"), f.today()), f.at(d.get("best_end"), f.today())
        return bool(start and end and start <= dt_util.now(f.tz) < end)
