"""Sensores de previsión."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from datetime import datetime, timedelta
from typing import Any

from homeassistant.components.sensor import (
    SensorDeviceClass,
    SensorEntity,
    SensorEntityDescription,
    SensorStateClass,
)
from homeassistant.const import PERCENTAGE, UnitOfEnergy, UnitOfPower
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback
from homeassistant.util import dt as dt_util

from .coordinator import Forecast, MpsConfigEntry
from .entity import MpsEntity


def _day(n: int, field: str) -> Callable[[Forecast], Any]:
    return lambda f: (f.day(n) or {}).get(field)


def _day_time(n: int, field: str) -> Callable[[Forecast], Any]:
    def get(f: Forecast) -> datetime | None:
        return f.at((f.day(n) or {}).get(field), f.today() + timedelta(days=n))

    return get


def _remaining(f: Forecast) -> float:
    now = dt_util.now(f.tz)
    end = datetime.combine(now.date() + timedelta(days=1), datetime.min.time(), f.tz)
    return round(f.wh_between(now, end) / 1000, 2)


def _hour(offset: int) -> Callable[[Forecast], Any]:
    def get(f: Forecast) -> float | None:
        wh = f.hour_wh(dt_util.now(f.tz) + timedelta(hours=offset))
        return None if wh is None else round(wh / 1000, 2)

    return get


def _power_now(f: Forecast) -> int | None:
    wh = f.hour_wh(dt_util.now(f.tz))
    return None if wh is None else round(wh)


def _next_days(f: Forecast) -> float:
    return f.raw.get("next_7_days_kwh")


def _days_attr(f: Forecast) -> dict[str, Any]:
    return {"days": [{"date": d["date"], "kwh": d.get("kwh"), "best_start": d.get("best_start"), "best_end": d.get("best_end"), "cloud_cover_pct": d.get("cloud_cover_pct")} for d in f.raw.get("days") or []]}


def _today_attr(f: Forecast) -> dict[str, Any]:
    d = f.day(0) or {}
    return {k: d.get(k) for k in ("date", "cloud_cover_pct", "self_consumption_kwh", "import_kwh", "correction_factor", "appliances")}


@dataclass(frozen=True, kw_only=True)
class MpsSensorDescription(SensorEntityDescription):
    value: Callable[[Forecast], Any]
    attrs: Callable[[Forecast], dict[str, Any]] | None = None


ENERGY = {"device_class": SensorDeviceClass.ENERGY, "native_unit_of_measurement": UnitOfEnergy.KILO_WATT_HOUR, "suggested_display_precision": 1}
TS = {"device_class": SensorDeviceClass.TIMESTAMP}

SENSORS: tuple[MpsSensorDescription, ...] = (
    MpsSensorDescription(key="energy_today", value=_day(0, "kwh"), attrs=_today_attr, icon="mdi:solar-power-variant", **ENERGY),
    MpsSensorDescription(key="energy_tomorrow", value=_day(1, "kwh"), icon="mdi:solar-power-variant-outline", **ENERGY),
    MpsSensorDescription(key="energy_remaining_today", value=_remaining, icon="mdi:solar-power", **ENERGY),
    MpsSensorDescription(key="energy_next_7_days", value=_next_days, attrs=_days_attr, icon="mdi:calendar-week", **ENERGY),
    MpsSensorDescription(key="energy_current_hour", value=_hour(0), **{**ENERGY, "suggested_display_precision": 2}),
    MpsSensorDescription(key="energy_next_hour", value=_hour(1), **{**ENERGY, "suggested_display_precision": 2}),
    MpsSensorDescription(
        key="power_now", value=_power_now, device_class=SensorDeviceClass.POWER, state_class=SensorStateClass.MEASUREMENT,
        native_unit_of_measurement=UnitOfPower.WATT,
    ),
    MpsSensorDescription(
        key="peak_power_today", value=_day(0, "peak_kw"), device_class=SensorDeviceClass.POWER,
        native_unit_of_measurement=UnitOfPower.KILO_WATT, suggested_display_precision=2,
    ),
    MpsSensorDescription(key="peak_time_today", value=_day_time(0, "peak_time"), icon="mdi:weather-sunny", **TS),
    MpsSensorDescription(key="best_start_today", value=_day_time(0, "best_start"), icon="mdi:clock-start", **TS),
    MpsSensorDescription(key="best_end_today", value=_day_time(0, "best_end"), icon="mdi:clock-end", **TS),
    MpsSensorDescription(key="best_start_tomorrow", value=_day_time(1, "best_start"), icon="mdi:clock-start", **TS),
    MpsSensorDescription(key="best_end_tomorrow", value=_day_time(1, "best_end"), icon="mdi:clock-end", **TS),
    MpsSensorDescription(key="export_today", value=_day(0, "export_kwh"), icon="mdi:transmission-tower-export", **ENERGY),
    MpsSensorDescription(key="battery_full_today", value=_day_time(0, "battery_full_at"), icon="mdi:battery-charging-100", **TS),
    MpsSensorDescription(
        key="battery_max_today", value=_day(0, "battery_max_pct"), native_unit_of_measurement=PERCENTAGE, icon="mdi:battery-high",
    ),
)


async def async_setup_entry(hass: HomeAssistant, entry: MpsConfigEntry, async_add_entities: AddConfigEntryEntitiesCallback) -> None:
    coordinator = entry.runtime_data
    has_battery = bool((coordinator.data.raw.get("installation") or {}).get("battery_kwh"))
    async_add_entities(
        MpsSensor(coordinator, d) for d in SENSORS if has_battery or not d.key.startswith("battery_")
    )


class MpsSensor(MpsEntity, SensorEntity):
    entity_description: MpsSensorDescription

    def __init__(self, coordinator, description: MpsSensorDescription) -> None:
        super().__init__(coordinator, description.key)
        self.entity_description = description

    @property
    def native_value(self) -> Any:
        return self.entity_description.value(self.coordinator.data)

    @property
    def extra_state_attributes(self) -> dict[str, Any] | None:
        f = self.entity_description.attrs
        return f(self.coordinator.data) if f else None
