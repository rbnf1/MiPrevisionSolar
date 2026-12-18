"""Previsión para el panel de Energía de Home Assistant."""

from __future__ import annotations

from typing import Any

from homeassistant.core import HomeAssistant

from .coordinator import MpsConfigEntry


async def async_get_solar_forecast(hass: HomeAssistant, config_entry_id: str) -> dict[str, Any] | None:
    entry: MpsConfigEntry | None = hass.config_entries.async_get_entry(config_entry_id)
    if entry is None or not hasattr(entry, "runtime_data") or entry.runtime_data.data is None:
        return None
    # Wh de cada hora, con la marca del inicio de la hora
    return {"wh_hours": {s.isoformat(): wh for s, _e, wh in entry.runtime_data.data.hours}}
