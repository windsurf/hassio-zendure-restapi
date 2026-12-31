"""The result of a cluster's Price Control, as on a battery (v1.10.3).

*Plan and result* shows *Expected margin*, *Realized margin* and *Battery
benefit* on a battery, a battery cluster and a Virtual cluster alike. On a
cluster *Realized margin* adds up the batteries taking part, or the copies:
each measures its margin at the prices of the cluster's Price Control.
"""

from __future__ import annotations

import json
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import MagicMock

from homeassistant.const import Platform

from custom_components.zendure_restapi import cluster_dashboard as CD
from custom_components.zendure_restapi import price_entities as P
from custom_components.zendure_restapi.const import DOMAIN, RETIRED_GROUP_PRICE_ENTITIES
from custom_components.zendure_restapi.measure import BatteryMeasure, GroupMargin, MarginDay, add_margins
from custom_components.zendure_restapi.pricecontrol import PriceControl

ROOT = Path(__file__).resolve().parents[1]


def _sensors(group: bool) -> list[str]:
    price = MagicMock(spec=PriceControl)
    price.group = group
    entry = SimpleNamespace(entry_id="pc", data={"battery_entry": "target"}, options={}, title="Price Control")
    hass = SimpleNamespace(data={DOMAIN: {"pc": price}}, config=SimpleNamespace(currency="EUR"))
    return [type(e).__name__ for e in P.price_entities(Platform.SENSOR, hass, entry)]


def test_a_cluster_price_control_has_a_realized_margin():
    assert "RealizedMarginSensor" in _sensors(group=True)
    assert "RealizedMarginSensor" in _sensors(group=False)
    assert ("sensor", "realized_margin") not in RETIRED_GROUP_PRICE_ENTITIES


def _measure(day: str, cost: float, revenue: float, avg: float, yesterday: dict | None = None) -> BatteryMeasure:
    m = BatteryMeasure()
    m.margin = MarginDay(day, cost=cost, revenue=revenue, priced_seconds=900, import_seconds=avg * 900)
    m.margin_yesterday = yesterday
    return m


def test_the_margin_of_a_cluster_adds_up_its_batteries():
    a = _measure("2026-11-10", cost=3.0, revenue=0.0, avg=0.40, yesterday={"day": "2026-11-09", "result": 2.0,
                                                                           "revenue": 7.0, "average_import_price": 0.5})
    b = _measure("2026-11-10", cost=1.0, revenue=2.5, avg=0.44)
    group = GroupMargin([a, b])
    assert group.realized_margin == round(a.realized_margin + b.realized_margin, 2)
    today = group.today()
    assert today["cost"] == 4.0 and today["revenue"] == 2.5
    assert today["average_import_price"] == 0.42
    assert group.margin_yesterday["result"] == 2.0, "a battery without a yesterday counts as nothing"
    assert GroupMargin([]).realized_margin is None
    assert add_margins([None, {}]) == {"day": None, "result": None, **{k: None for k in (
        "revenue", "cost", "stock_change_kwh", "stock_value", "charged_from_grid_kwh", "charged_from_surplus_kwh",
        "discharged_to_house_kwh", "discharged_to_grid_kwh", "wear", "unpriced_kwh")}, "average_import_price": None}


def test_the_price_control_of_a_cluster_reads_its_members():
    first, second = _measure("d", 1.0, 0.0, 0.4), _measure("d", 0.0, 2.0, 0.4)
    price = SimpleNamespace(group=True, hass=SimpleNamespace(data={DOMAIN: {}}), _battery_entry_id="bc",
                            group_members=lambda: [SimpleNamespace(controller=SimpleNamespace(measure=first)),
                                                   SimpleNamespace(controller=SimpleNamespace(measure=second))])
    margin = PriceControl.measure.fget(price)
    assert isinstance(margin, GroupMargin) and margin.realized_margin == round(first.realized_margin + second.realized_margin, 2)
    empty = SimpleNamespace(group=True, group_members=lambda: [])
    assert PriceControl.measure.fget(empty) is None


def test_the_sensor_shows_the_sum_with_its_parts():
    group = GroupMargin([_measure("2026-11-10", 2.0, 3.0, 0.4)])
    sensor = P.RealizedMarginSensor.__new__(P.RealizedMarginSensor)
    sensor._price = SimpleNamespace(measure=group)
    assert sensor.available and sensor.native_value == group.realized_margin
    attributes = sensor.extra_state_attributes
    assert attributes["cost"] == 2.0 and "day" not in attributes and "yesterday" in attributes


def test_the_cluster_tab_shows_the_plan_the_margin_and_the_benefit():
    for sample, prefix, benefit in (
            ("virtual_cluster.yaml", "sensor.price_control_virtual_cluster_", "sensor.virtual_cluster_battery_benefit"),
            ("battery_cluster.yaml", "sensor.price_control_battery_cluster_", "sensor.battery_cluster_battery_benefit")):
        text = (ROOT / "dashboard" / sample).read_text(encoding="utf-8")
        plan = text.split("heading: Plan and result", 1)[1].split("column_span", 1)[0]
        order = [plan.index(prefix + "expected_margin"), plan.index(prefix + "realized_margin"), plan.index(benefit)]
        assert order == sorted(order)


def test_without_books_nothing_is_added():
    template = json.loads((ROOT / "custom_components" / "zendure_restapi" / "templates"
                           / "dashboard_zendure_restapi.json").read_text(encoding="utf-8"))
    known = {"sensor.price_control_virtual_cluster_expected_margin"}
    view = CD.price_view(template, "price_control_virtual_cluster_", {}, known, None, None, 3, True)
    cards = [c for s in view["sections"] for c in s["cards"]]
    assert not any("battery_benefit" in str(c.get("entity", "")) for c in cards)
