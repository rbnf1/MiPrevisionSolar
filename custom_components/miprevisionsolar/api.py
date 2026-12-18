"""Cliente mínimo de la API v1 de MiPrevisiónSolar."""

from __future__ import annotations

from typing import Any

import aiohttp


class MpsError(Exception):
    """Error de comunicación con la web."""


class MpsAuthError(MpsError):
    """Clave no válida o revocada."""


class MpsClient:
    """Lee la previsión y manda la producción real."""

    def __init__(self, session: aiohttp.ClientSession, url: str, key: str) -> None:
        self._session = session
        self._url = url.rstrip("/")
        self._headers = {"Authorization": f"Bearer {key}"}

    async def _req(self, method: str, path: str, **kw: Any) -> Any:
        try:
            async with self._session.request(
                method,
                self._url + path,
                headers=self._headers,
                timeout=aiohttp.ClientTimeout(total=30),
                **kw,
            ) as r:
                if r.status == 401:
                    raise MpsAuthError("Clave de API no válida")
                data = await r.json(content_type=None)
                if r.status >= 400:
                    msg = data.get("error") if isinstance(data, dict) else None
                    raise MpsError(msg or f"HTTP {r.status}")
                return data
        except (aiohttp.ClientError, TimeoutError, ValueError) as e:
            raise MpsError(str(e) or type(e).__name__) from e

    async def installations(self) -> list[dict[str, Any]]:
        data = await self._req("GET", "/api/v1/installations")
        return data.get("installations", [])

    async def forecast(self, installation: int) -> dict[str, Any]:
        return await self._req(
            "GET", "/api/v1/forecast", params={"installation": str(installation)}
        )

    async def send_actual(self, installation: int, date: str, kwh: float) -> dict[str, Any]:
        return await self._req(
            "POST",
            "/api/v1/actual",
            json={"installation": installation, "date": date, "kwh": round(kwh, 2)},
        )
