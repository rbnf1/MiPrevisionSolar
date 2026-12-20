"""Prueba el blueprint «Cargar la batería si mañana hay poco sol» en un Home Assistant de verdad."""

import shutil
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

import pytest
from homeassistant.core import HomeAssistant
from homeassistant.setup import async_setup_component
from pytest_homeassistant_custom_component.common import async_fire_time_changed, async_mock_service

TZ = ZoneInfo("Europe/Madrid")
SRC = Path(__file__).parent.parent / "blueprints/automation/miprevisionsolar/cargar_bateria_poco_sol.yaml"
TODAY, TOMORROW, SOC, CHARGING = "sensor.casa_prevision_hoy", "sensor.casa_prevision_manana", "sensor.bateria_soc", "input_boolean.cargando"


@pytest.fixture
async def setup(hass: HomeAssistant, freezer):
    await hass.config.async_set_time_zone("Europe/Madrid")
    dest = Path(hass.config.path("blueprints/automation/miprevisionsolar"))
    dest.mkdir(parents=True, exist_ok=True)
    shutil.copy(SRC, dest / SRC.name)

    async def go(now, today=3, tomorrow=20, soc=40, use_soc=True, start="00:00:00"):
        freezer.move_to(now)
        hass.states.async_set(TODAY, today, {"unit_of_measurement": "kWh", "device_class": "energy"})
        hass.states.async_set(TOMORROW, tomorrow, {"unit_of_measurement": "kWh", "device_class": "energy"})
        hass.states.async_set(SOC, soc, {"unit_of_measurement": "%", "device_class": "battery"})
        hass.data["logbook_calls"] = async_mock_service(hass, "logbook", "log")
        assert await async_setup_component(hass, "input_boolean", {"input_boolean": {"cargando": {}}})
        inputs = {
            "forecast_today": TODAY, "forecast_tomorrow": TOMORROW, "min_kwh": 8, "start_time": start, "end_time": "07:45:00",
            "target_soc": 80,
            "charge_action": [{"action": "input_boolean.turn_on", "target": {"entity_id": CHARGING}}],
            "stop_action": [{"action": "input_boolean.turn_off", "target": {"entity_id": CHARGING}}],
        }
        if use_soc:
            inputs["battery_soc"] = SOC
        assert await async_setup_component(hass, "automation", {"automation": [{
            "id": "bp", "alias": "bp",
            "use_blueprint": {"path": f"miprevisionsolar/{SRC.name}", "input": inputs},
        }]})
        await hass.async_block_till_done()
        assert hass.states.get("automation.bp").state == "on"

    yield go
    shutil.rmtree(dest)


async def tick(hass, freezer, when):
    freezer.move_to(when)
    async_fire_time_changed(hass, when)
    await hass.async_block_till_done()


def charging(hass):
    return hass.states.get(CHARGING).state == "on"


async def test_poco_sol_carga_y_para_al_llegar(hass, freezer, setup):
    await setup(datetime(2026, 12, 20, 23, 59, 50, tzinfo=TZ))
    await tick(hass, freezer, datetime(2026, 12, 21, 0, 0, 0, tzinfo=TZ))
    assert charging(hass)
    assert "cargo la batería desde el 40 %" in hass.data["logbook_calls"][-1].data["message"]
    hass.states.async_set(SOC, 85, {"unit_of_measurement": "%", "device_class": "battery"})
    await hass.async_block_till_done()
    assert not charging(hass)


async def test_mucho_sol_no_carga(hass, freezer, setup):
    await setup(datetime(2026, 12, 20, 23, 59, 50, tzinfo=TZ), today=20)
    await tick(hass, freezer, datetime(2026, 12, 21, 0, 0, 0, tzinfo=TZ))
    assert not charging(hass)
    assert hass.data["logbook_calls"][-1].data["message"] == "Se esperan 20.0 kWh (mínimo 8): no hace falta cargar."


async def test_bateria_ya_llena_no_carga(hass, freezer, setup):
    await setup(datetime(2026, 12, 20, 23, 59, 50, tzinfo=TZ), soc=90)
    await tick(hass, freezer, datetime(2026, 12, 21, 0, 0, 0, tzinfo=TZ))
    assert not charging(hass)


async def test_sin_prevision_no_carga(hass, freezer, setup):
    await setup(datetime(2026, 12, 20, 23, 59, 50, tzinfo=TZ), today="unavailable")
    await tick(hass, freezer, datetime(2026, 12, 21, 0, 0, 0, tzinfo=TZ))
    assert not charging(hass)


async def test_inicio_por_la_noche_mira_manana(hass, freezer, setup):
    # A las 23:00 el día de sol que viene es «mañana»: hoy (3 kWh) no cuenta.
    await setup(datetime(2026, 12, 20, 22, 59, 50, tzinfo=TZ), today=3, tomorrow=20, start="23:00:00")
    await tick(hass, freezer, datetime(2026, 12, 20, 23, 0, 0, tzinfo=TZ))
    assert not charging(hass)


async def test_inicio_por_la_noche_carga_si_manana_poco(hass, freezer, setup):
    await setup(datetime(2026, 12, 20, 22, 59, 50, tzinfo=TZ), today=20, tomorrow=3, start="23:00:00")
    await tick(hass, freezer, datetime(2026, 12, 20, 23, 0, 0, tzinfo=TZ))
    assert charging(hass)


async def test_sin_sensor_de_bateria_para_al_final(hass, freezer, setup):
    await setup(datetime(2026, 12, 20, 23, 59, 50, tzinfo=TZ), use_soc=False)
    await tick(hass, freezer, datetime(2026, 12, 21, 0, 0, 0, tzinfo=TZ))
    assert charging(hass)
    await tick(hass, freezer, datetime(2026, 12, 21, 7, 45, 0, tzinfo=TZ))
    assert not charging(hass)


async def test_bateria_llena_de_dia_no_toca_nada(hass, freezer, setup):
    # Fuera de la franja, que la batería llegue al 80 % con el sol no ejecuta «parar».
    await setup(datetime(2026, 12, 21, 12, 0, 0, tzinfo=TZ))
    await hass.services.async_call("input_boolean", "turn_on", {"entity_id": CHARGING}, blocking=True)
    hass.states.async_set(SOC, 85, {"unit_of_measurement": "%", "device_class": "battery"})
    await hass.async_block_till_done()
    assert charging(hass)
