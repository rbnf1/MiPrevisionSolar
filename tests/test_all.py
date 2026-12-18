from datetime import datetime, timedelta
from zoneinfo import ZoneInfo
from unittest.mock import patch
import pytest
from homeassistant import config_entries
from homeassistant.core import HomeAssistant
from homeassistant.data_entry_flow import FlowResultType
from homeassistant.util import dt as dt_util
from pytest_homeassistant_custom_component.common import MockConfigEntry, async_fire_time_changed
from custom_components.miprevisionsolar.const import DOMAIN

URL = "https://miprevisionsolar.es"
TZ = ZoneInfo("Europe/Madrid")

def fc():
    today = dt_util.now(TZ).date()
    hours, days = [], []
    for n in range(3):
        d = today + timedelta(days=n)
        tot = 0
        for h in range(24):
            k = 1.5 if 10 <= h <= 16 else 0
            tot += k
            hours.append({"time": f"{d}T{h:02d}:00", "kwh": k, "battery_pct": None})
        days.append({"date": str(d), "kwh": tot, "peak_kw": 1.5, "peak_time": "12:00", "best_start": "00:00", "best_end": "23:59",
                     "cloud_cover_pct": 10, "export_kwh": 3.2, "battery_full_at": None, "battery_max_pct": None, "appliances": [{"id": "washer", "name": "Lavadora", "start": "12:00", "end": "14:00", "solar_pct": 95}]})
    return {"generated_at": "x", "timezone": "Europe/Madrid", "installation": {"name": "Casa", "kwp": 5, "battery_kwh": None, "location": {}},
            "today": days[0], "tomorrow": days[1], "next_7_days_kwh": 31.5, "days": days, "hours": hours, "calibration": None}

INSTALLS = {"installations": [{"id": 0, "name": "Casa", "kwp": 5, "location": "Madrid"}, {"id": 1, "name": "Camper", "kwp": 0.4, "location": None}]}

async def test_flow_two_installs(hass: HomeAssistant, aioclient_mock):
    aioclient_mock.get(URL + "/api/v1/installations", json=INSTALLS)
    aioclient_mock.get(URL + "/api/v1/forecast", json=fc())
    r = await hass.config_entries.flow.async_init(DOMAIN, context={"source": config_entries.SOURCE_USER})
    assert r["type"] is FlowResultType.FORM
    r = await hass.config_entries.flow.async_configure(r["flow_id"], {"api_key": "mps_abc", "url": URL})
    assert r["step_id"] == "installation"
    r = await hass.config_entries.flow.async_configure(r["flow_id"], {"installation": "1"})
    assert r["type"] is FlowResultType.CREATE_ENTRY
    assert r["title"] == "Camper" and r["data"]["installation"] == 1
    await hass.async_block_till_done()

async def test_flow_bad_key(hass, aioclient_mock):
    aioclient_mock.get(URL + "/api/v1/installations", status=401, json={"error": "Clave de API no válida"})
    r = await hass.config_entries.flow.async_init(DOMAIN, context={"source": config_entries.SOURCE_USER})
    r = await hass.config_entries.flow.async_configure(r["flow_id"], {"api_key": "x", "url": URL})
    assert r["errors"] == {"base": "invalid_auth"}

async def setup(hass, aioclient_mock, options=None):
    aioclient_mock.get(URL + "/api/v1/forecast", json=fc())
    e = MockConfigEntry(domain=DOMAIN, unique_id="u_0", title="Casa", data={"api_key": "mps_abc", "url": URL, "installation": 0}, options=options or {})
    e.add_to_hass(hass)
    assert await hass.config_entries.async_setup(e.entry_id)
    await hass.async_block_till_done()
    return e

async def test_sensors_and_energy(hass, aioclient_mock):
    await hass.config.async_set_time_zone("Europe/Madrid")
    e = await setup(hass, aioclient_mock)
    states = {s.entity_id: s.state for s in hass.states.async_all()}
    for k, v in sorted(states.items()): print(k, v)
    assert states["sensor.casa_forecast_today"] == "10.5"
    assert not any(k.startswith("sensor.casa_battery") or "bateria" in k for k in states)
    assert any(k.startswith("binary_sensor.") and v == "on" for k, v in states.items())
    from custom_components.miprevisionsolar.energy import async_get_solar_forecast
    f = await async_get_solar_forecast(hass, e.entry_id)
    d = dt_util.now(TZ).date()
    assert f["wh_hours"][datetime(d.year, d.month, d.day, 8, tzinfo=TZ).isoformat()] == 0
    assert f["wh_hours"][datetime(d.year, d.month, d.day, 9, tzinfo=TZ).isoformat()] == 1500  # la marca de las 10:00 es lo de 9 a 10
    assert len(f["wh_hours"]) == 72
    ap = hass.states.get("sensor.casa_lavadora_today")
    assert ap is not None and ap.attributes["solar_pct"] == 95 and ap.attributes["end"] == "14:00"
    assert hass.states.get("sensor.casa_lavadora_tomorrow") is not None

async def test_daily_send(hass, aioclient_mock):
    await hass.config.async_set_time_zone("Europe/Madrid")
    hass.states.async_set("sensor.inv_hoy", "12340", {"unit_of_measurement": "Wh", "device_class": "energy"})
    aioclient_mock.post(URL + "/api/v1/actual", json={"ok": True})
    await setup(hass, aioclient_mock, {"production_sensor": "sensor.inv_hoy", "send_time": "23:55:00"})
    now = dt_util.now()
    async_fire_time_changed(hass, now.replace(hour=23, minute=55, second=0, microsecond=0) + (timedelta(days=1) if now.hour == 23 and now.minute >= 55 else timedelta()))
    await hass.async_block_till_done()
    posts = [c for c in aioclient_mock.mock_calls if c[0] == "POST"]
    assert posts and posts[0][2]["kwh"] == 12.34 and posts[0][2]["installation"] == 0, aioclient_mock.mock_calls

async def test_options_flow(hass, aioclient_mock):
    e = await setup(hass, aioclient_mock)
    r = await hass.config_entries.options.async_init(e.entry_id)
    assert r["type"] is FlowResultType.FORM
    r = await hass.config_entries.options.async_configure(r["flow_id"], {"production_sensor": "sensor.x", "send_time": "23:50:00"})
    assert r["type"] is FlowResultType.CREATE_ENTRY
    await hass.async_block_till_done()
