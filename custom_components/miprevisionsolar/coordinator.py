"""Coordinador: pide la previsión cada 30 minutos y la deja lista para las entidades."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date, datetime, timedelta
import logging
from typing import Any
from zoneinfo import ZoneInfo

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import ConfigEntryAuthFailed
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator, UpdateFailed
from homeassistant.util import dt as dt_util

from .api import MpsAuthError, MpsClient, MpsError
from .const import DOMAIN, UPDATE_INTERVAL

_LOGGER = logging.getLogger(__name__)


@dataclass
class Forecast:
    """Previsión ya interpretada.

    hours: (inicio, fin, Wh) de cada hora. El valor que da la web para las 13:00 es lo
    producido entre las 12:00 y las 13:00, así que el inicio es una hora antes.
    """

    raw: dict[str, Any]
    tz: ZoneInfo
    hours: list[tuple[datetime, datetime, float]] = field(default_factory=list)
    days: dict[date, dict[str, Any]] = field(default_factory=dict)

    @classmethod
    def parse(cls, raw: dict[str, Any]) -> Forecast:
        try:
            tz = ZoneInfo(raw.get("timezone") or "Europe/Madrid")
        except Exception:  # noqa: BLE001
            tz = ZoneInfo("Europe/Madrid")
        fc = cls(raw=raw, tz=tz)
        for h in raw.get("hours") or []:
            end = datetime.fromisoformat(h["time"]).replace(tzinfo=tz)
            fc.hours.append((end - timedelta(hours=1), end, float(h.get("kwh") or 0) * 1000))
        for d in raw.get("days") or []:
            fc.days[date.fromisoformat(d["date"])] = d
        return fc

    def at(self, hhmm: str | None, day: date) -> datetime | None:
        """Convierte una hora "HH:MM" de un día en fecha con zona horaria."""
        if not hhmm:
            return None
        h, m = (int(x) for x in hhmm.split(":")[:2])
        return datetime(day.year, day.month, day.day, h, m, tzinfo=self.tz)

    def today(self) -> date:
        return dt_util.now(self.tz).date()

    def day(self, offset: int = 0) -> dict[str, Any] | None:
        return self.days.get(self.today() + timedelta(days=offset))

    def wh_between(self, start: datetime, end: datetime) -> float:
        """Wh previstos entre dos instantes (reparte en proporción las horas a medias)."""
        total = 0.0
        for s, e, wh in self.hours:
            a, b = max(s, start), min(e, end)
            if b > a:
                total += wh * (b - a).total_seconds() / 3600
        return total

    def hour_wh(self, when: datetime) -> float | None:
        for s, e, wh in self.hours:
            if s <= when < e:
                return wh
        return None


type MpsConfigEntry = ConfigEntry[MpsCoordinator]


class MpsCoordinator(DataUpdateCoordinator[Forecast]):
    """Actualiza la previsión de una instalación."""

    def __init__(
        self, hass: HomeAssistant, entry: MpsConfigEntry, client: MpsClient, installation: int
    ) -> None:
        super().__init__(
            hass,
            _LOGGER,
            config_entry=entry,
            name=DOMAIN,
            update_interval=UPDATE_INTERVAL,
        )
        self.client = client
        self.installation = installation

    async def _async_update_data(self) -> Forecast:
        try:
            raw = await self.client.forecast(self.installation)
        except MpsAuthError as e:
            raise ConfigEntryAuthFailed(str(e)) from e
        except MpsError as e:
            raise UpdateFailed(str(e)) from e
        return Forecast.parse(raw)
