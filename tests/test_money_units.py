"""Every amount shows the currency sign (v1.10.3).

Home Assistant shows a monetary sensor with the sign of the currency and any
other sensor with its unit as text. Every amount is monetary and runs since its
start, with the start as its last reset, on a battery and on a cluster; Relay
cost is a monetary number. A price per kWh keeps its unit.
"""

from __future__ import annotations

import inspect
from datetime import date
from types import SimpleNamespace

from homeassistant.components.number import NumberDeviceClass
from homeassistant.components.sensor import SensorDeviceClass, SensorStateClass
from homeassistant.util import dt as dt_util

from custom_components.zendure_restapi import cluster_entities as CE
from custom_components.zendure_restapi import number as N
from custom_components.zendure_restapi import sensor as S
from custom_components.zendure_restapi.measure import BatteryMeasure

RUNNING = {"control_cost", "battery_benefit_total", "grid_charging_cost", "pv_opportunity_cost",
           "avoided_grid_cost", "feed_in_revenue"}


def _descriptions():
    return {d.key: d for d in (*S.MEASURE_SENSORS, *S.ECONOMICS_SENSORS)}


def test_an_amount_is_monetary_and_runs_since_its_start():
    found = _descriptions()
    for key in RUNNING:
        d = found[key]
        assert d.device_class == SensorDeviceClass.MONETARY, key
        assert d.state_class == SensorStateClass.TOTAL and d.since is not None, key
    assert found["battery_benefit_total"].name == "Battery benefit"
    for key in ("stored_energy_cost", "discharge_value"):
        assert found[key].device_class is None, "a price per kWh is not an amount"


def test_the_last_reset_is_the_start():
    sensor = S.ZendureMeasureSensor.__new__(S.ZendureMeasureSensor)
    sensor._controller = SimpleNamespace(measure=SimpleNamespace(economics=SimpleNamespace(since="2026-11-09")))
    sensor.entity_description = _descriptions()["battery_benefit_total"]
    assert sensor.last_reset == dt_util.start_of_local_day(date(2026, 11, 9))
    sensor.entity_description = _descriptions()["stored_energy_cost"]
    assert sensor.last_reset is None


def test_the_cluster_amounts_are_monetary_too():
    for d in (CE.CONTROL_COST_DESCRIPTION, CE.GROUP_BENEFIT_TOTAL):
        assert d.device_class == SensorDeviceClass.MONETARY and d.state_class == SensorStateClass.TOTAL
    assert CE.GROUP_BENEFIT_TOTAL.name == "Battery benefit" and not hasattr(CE, "GROUP_BENEFIT")
    money = CE.ClusterMoney.__new__(CE.ClusterMoney)
    money._cluster = SimpleNamespace(economics=SimpleNamespace(since="2026-11-09"))
    money.entity_description = CE.GROUP_BENEFIT_TOTAL
    assert money.last_reset == dt_util.start_of_local_day(date(2026, 11, 9))
    money.entity_description = CE.GROUP_STORED_COST
    assert money.last_reset is None


def test_relay_cost_is_an_amount_and_cost_price_a_price():
    battery = {d.key: d for d, _ in N.SETTING_NUMBERS}
    assert battery["relay_cost"].device_class == NumberDeviceClass.MONETARY
    assert battery["cost_price"].device_class is None
    cluster = {d.key: d for d, _, _ in CE.CLUSTER_COST_NUMBERS}
    assert cluster["relay_cost"].device_class == NumberDeviceClass.MONETARY
    assert cluster["cost_price"].device_class is None


def test_the_margin_takes_the_prices_of_the_books():
    source = inspect.getsource(BatteryMeasure._margin)
    assert "self.book_price_source or self.price_source" in source


def test_the_shown_name_is_battery_benefit_in_every_language():
    # Home Assistant takes the name from the translations, not from the description.
    import json
    from pathlib import Path

    folder = Path(S.__file__).parent
    for path in [folder / "strings.json", *sorted((folder / "translations").glob("*.json"))]:
        sensors = json.loads(path.read_text(encoding="utf-8"))["entity"]["sensor"]
        for old, total in (("battery_benefit", "battery_benefit_total"),
                           ("group_battery_benefit", "group_battery_benefit_total")):
            assert old not in sensors, (path.name, old)
            assert "  " not in sensors[total]["name"] and len(sensors[total]["name"].split()) <= 4, (path.name, total)
    en = json.loads((folder / "translations" / "en.json").read_text(encoding="utf-8"))["entity"]["sensor"]
    assert en["battery_benefit_total"]["name"] == "Battery benefit"
    assert en["group_battery_benefit_total"]["name"] == "Battery benefit"
    nl = json.loads((folder / "translations" / "nl.json").read_text(encoding="utf-8"))["entity"]["sensor"]
    assert nl["battery_benefit_total"]["name"] == "Batterijopbrengst"
