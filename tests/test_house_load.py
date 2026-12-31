"""The house load counts what the house uses, whoever supplies it.

The grid plus this battery, plus the solar power from outside the battery
(the sensor chosen under Configure, else the Energy dashboard's solar power
that is not this integration's own), plus, while the battery takes part in a
battery cluster, the other members taking part and their solar sensors.
"""

import asyncio
from datetime import datetime, timedelta, timezone
from types import SimpleNamespace

from custom_components.zendure_restapi import solarforecast as SF
from custom_components.zendure_restapi.measure import BatteryMeasure, Sample
from custom_components.zendure_restapi.member import ZendureMember

T0 = datetime(2026, 11, 2, 10, 0, tzinfo=timezone.utc)   # a Monday


def _hour(m: BatteryMeasure, grid_w: float, battery_w: float) -> None:
    for t in range(0, 3600, 10):
        now = T0 + timedelta(seconds=t)
        m.battery_sample(Sample(now=now, today="2026-11-02", ac_w=battery_w, dc_w=None, soc=50,
                                soc_limit=0, input_limit=0, output_limit=0))
        m.grid_sample(now, grid_w, None)


def test_without_anything_beyond_the_house_is_grid_plus_battery():
    m = BatteryMeasure()
    _hour(m, 500.0, -1000.0)            # charging 1000 W, 500 W from the grid
    assert m.house.today["house_kwh"] == 0.0     # -500 W counts as nothing


def test_the_sun_from_outside_counts():
    m = BatteryMeasure()
    m.house_extra = lambda: 700.0       # the inverter gives 700 W
    _hour(m, 500.0, -1000.0)            # house = 500 - 1000 + 700 = 200 W
    assert 0.19 < m.house.today["house_kwh"] < 0.21


def test_a_broken_extra_counts_as_nothing():
    m = BatteryMeasure()
    m.house_extra = lambda: "unknown"
    _hour(m, 300.0, 0.0)
    assert 0.29 < m.house.today["house_kwh"] < 0.31


def _hass(states):
    return SimpleNamespace(states=SimpleNamespace(get=lambda e: states.get(e)))


def _state(value, unit="W"):
    return SimpleNamespace(state=value, attributes={"unit_of_measurement": unit})


def test_power_in_w_kw_and_off_at_night():
    hass = _hass({"sensor.a": _state("300"), "sensor.b": _state("0.4", "kW"),
                  "sensor.c": _state("unavailable"), "sensor.d": _state("5", "BTU")})
    assert SF.power_w(hass, ["sensor.a", "sensor.b", "sensor.c", "sensor.d", "sensor.missing"]) == 700.0


def test_the_energy_dashboard_solar_power_leaves_out_our_own(monkeypatch):
    from homeassistant.components.energy import data as energy_data
    from homeassistant.helpers import entity_registry as er

    async def manager(_hass):
        return SimpleNamespace(data={"energy_sources": [
            {"type": "solar", "stat_energy_from": "sensor.x", "stat_rate": "sensor.inverter_power"},
            {"type": "solar", "stat_energy_from": "sensor.y", "stat_rate": "sensor.zendure_pv_input_power"},
            {"type": "solar", "stat_energy_from": "sensor.z"},
            {"type": "grid", "stat_rate": "sensor.grid"},
        ]})

    own = SimpleNamespace(platform="zendure_restapi")
    monkeypatch.setattr(energy_data, "async_get_manager", manager)
    monkeypatch.setattr(er, "async_get", lambda _hass: SimpleNamespace(
        async_get=lambda e: own if e == "sensor.zendure_pv_input_power" else None))
    assert asyncio.run(SF.async_energy_solar_power(SimpleNamespace())) == ["sensor.inverter_power"]


def test_the_energy_dashboard_of_2027_1(monkeypatch):
    """From Home Assistant 2027.1 the sources are in `sources`, solar as electricity production."""
    from homeassistant.components.energy import data as energy_data
    from homeassistant.helpers import entity_registry as er

    prefs = {"sources": [
        {"resource": "electricity", "type": "production", "stat_energy_from": "sensor.x",
         "stat_rate": "sensor.inverter_power", "config_entry_solar_forecast": ["forecast"]},
        {"resource": "electricity", "type": "meter", "stat_energy_from": "sensor.grid_in",
         "stat_rate": "sensor.grid"},
        {"resource": "electricity", "type": "storage", "stat_energy_from": "sensor.out",
         "stat_rate": "sensor.battery"},
    ], "devices": [], "fixed_costs": []}

    async def manager(_hass):
        return SimpleNamespace(data=prefs)

    monkeypatch.setattr(energy_data, "async_get_manager", manager)
    monkeypatch.setattr(er, "async_get", lambda _hass: SimpleNamespace(async_get=lambda e: None))
    assert asyncio.run(SF.async_energy_solar_power(SimpleNamespace())) == ["sensor.inverter_power"]
    assert asyncio.run(SF.async_energy_entries(SimpleNamespace())) == (["forecast"], "sensor.x")


def test_any_error_finds_no_solar(monkeypatch):
    from homeassistant.components.energy import data as energy_data

    async def broken(_hass):
        raise RuntimeError("no energy")

    monkeypatch.setattr(energy_data, "async_get_manager", broken)
    assert asyncio.run(SF.async_energy_solar_power(SimpleNamespace())) == []


def _member(key, power, take_part=True, solar=()):
    controller = SimpleNamespace(
        coordinator=SimpleNamespace(data={"x": 1}), _unloaded=False,
        _battery_power=lambda data, p=power: p, solar_entities=list(solar), house_group=None,
    )
    member = ZendureMember.__new__(ZendureMember)
    member.key, member.controller = key, controller
    member.own = SimpleNamespace(get_bool=lambda _key, t=take_part: t)
    return member


def test_a_member_taking_part_counts_the_others_and_their_sun():
    a = _member("a", 300.0, solar=["sensor.sun_a"])
    b = _member("b", 200.0, solar=["sensor.sun_b"])
    c = _member("c", 500.0, take_part=False, solar=["sensor.sun_c"])
    members = [a, b, c]
    for m in members:
        m.house_from(members)
    assert a.controller.house_group(a.controller) == (200.0, ["sensor.sun_b"])
    assert b.controller.house_group(b.controller) == (300.0, ["sensor.sun_a"])
    # Not taking part: on its own, as before.
    assert c.controller.house_group(c.controller) == (0.0, [])


def test_leaving_the_cluster_measures_alone_again():
    a = _member("a", 300.0)
    a.view = SimpleNamespace()
    a.controller.follow_direction = a.controller.follow_limit = None
    a.house_from([a, _member("b", 200.0)])
    a.leave()
    assert a.controller.house_group is None
