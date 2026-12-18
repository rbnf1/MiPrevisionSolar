"""Base común de las entidades."""

from __future__ import annotations

from homeassistant.helpers.device_registry import DeviceEntryType, DeviceInfo
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .const import CONF_URL, DEFAULT_URL, DOMAIN
from .coordinator import MpsCoordinator


class MpsEntity(CoordinatorEntity[MpsCoordinator]):
    _attr_has_entity_name = True
    _attr_attribution = "Previsión de MiPrevisiónSolar con datos de Open-Meteo (CC BY 4.0)"

    def __init__(self, coordinator: MpsCoordinator, key: str) -> None:
        super().__init__(coordinator)
        entry = coordinator.config_entry
        self._attr_unique_id = f"{entry.unique_id}_{key}"
        self._attr_translation_key = key
        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, entry.unique_id)},
            name=entry.title,
            manufacturer="MiPrevisiónSolar",
            model="Previsión solar",
            entry_type=DeviceEntryType.SERVICE,
            configuration_url=entry.data.get(CONF_URL, DEFAULT_URL),
        )
