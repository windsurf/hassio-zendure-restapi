"""Relay cost and Cost price of a cluster, and the periods of its figures (v1.10.3).

Until v1.10.2 a cluster counted with values of a battery it did not show: a
Virtual cluster's books took Cost price of the real battery, its copies a
snapshot of that battery's settings, and a battery of a battery cluster priced
its books without the cluster's Price Control. Now a cluster has both values of
its own; a battery that takes part, and a copy, use them and the prices of the
cluster's Price Control. A cluster figure writes its attributes when they
change, also while its value stands still.
"""

from __future__ import annotations

import inspect
import logging
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import MagicMock

from custom_components.zendure_restapi import cluster_dashboard as CD
from custom_components.zendure_restapi import cluster_entities as CE
from custom_components.zendure_restapi.const import COORDINATED_KEYS, DOMAIN, OPT_COST_PRICE, OPT_RELAY_COST
from custom_components.zendure_restapi.controller import ZendureController
from custom_components.zendure_restapi.settings import SettingsView, ZendureSettings, start_costs

ROOT = Path(__file__).resolve().parents[1] / "custom_components" / "zendure_restapi"


def settings(options: dict | None = None) -> ZendureSettings:
    entry = SimpleNamespace(data={}, options=dict(options or {}))
    hass = MagicMock()
    hass.config_entries.async_update_entry.side_effect = lambda e, options: setattr(e, "options", options)
    return ZendureSettings(hass, entry)


def test_a_battery_taking_part_counts_with_the_clusters_values():
    assert {OPT_RELAY_COST, OPT_COST_PRICE} <= COORDINATED_KEYS
    view = SettingsView(settings({OPT_COST_PRICE: 0.25, OPT_RELAY_COST: 0.005}))
    view.group, view.role, view.group_entry_id = settings({OPT_COST_PRICE: 0.31, OPT_RELAY_COST: 0.002}), "primary", "C"
    assert view.get_float(OPT_COST_PRICE) == 0.31 and view.get_float(OPT_RELAY_COST) == 0.002
    view.group, view.role, view.group_entry_id = None, None, None
    assert view.get_float(OPT_COST_PRICE) == 0.25, "its own value back once it leaves"


def _controller(own_prices, coordinated: bool, items: dict) -> SimpleNamespace:
    fake = SimpleNamespace(
        _prices=lambda: own_prices,
        settings=SimpleNamespace(coordinated=coordinated, group_entry_id="C"),
        coordinator=SimpleNamespace(hass=SimpleNamespace(data={DOMAIN: items})),
    )
    return fake


def test_the_books_take_the_clusters_price_control_when_the_battery_has_none():
    cluster_pc = SimpleNamespace(group=True, battery_entry_id="C", prices=lambda: "cluster prices")
    other = SimpleNamespace(group=True, battery_entry_id="X", prices=lambda: "other prices")
    book = ZendureController._book_prices
    assert book(_controller("own prices", True, {"a": cluster_pc})) == "own prices", "its own Price Control first"
    assert book(_controller(None, True, {"a": other, "b": cluster_pc})) == "cluster prices"
    assert book(_controller(None, False, {"a": cluster_pc})) is None, "not while it does not take part"


def test_the_control_cost_and_the_books_use_those_prices():
    source = inspect.getsource(ZendureController)
    assert "self.measure.book_price_source = self._book_prices" in source
    assert "prices = self._book_prices()" in inspect.getsource(ZendureController._cost_price)


def test_a_cluster_takes_its_values_once_and_says_so(caplog):
    own = settings()
    battery = settings({OPT_COST_PRICE: 0.36, OPT_RELAY_COST: 0.004})
    with caplog.at_level(logging.INFO):
        start_costs(own, battery, "Battery cluster", "the battery A")
    assert own.stored(OPT_COST_PRICE) == 0.36 and own.stored(OPT_RELAY_COST) == 0.004
    assert "taken from the battery A" in caplog.text
    battery.set(OPT_COST_PRICE, 0.40)
    start_costs(own, battery, "Battery cluster", "the battery A")
    assert own.stored(OPT_COST_PRICE) == 0.36, "from then on the cluster's own"
    empty = settings()
    start_costs(empty, None, "Battery cluster", "nothing")
    assert empty.stored(OPT_COST_PRICE) is None


def test_a_battery_cluster_starts_from_the_battery_first_in_line(caplog):
    from custom_components.zendure_restapi import _start_cluster_costs

    a = SimpleNamespace(name="A", priority=5, own=settings({OPT_COST_PRICE: 0.30}))
    b = SimpleNamespace(name="B", priority=6, own=settings({OPT_COST_PRICE: 0.36}))
    cluster = SimpleNamespace(settings=settings(), entry=SimpleNamespace(title="Battery cluster"))
    with caplog.at_level(logging.INFO):
        _start_cluster_costs(cluster, [a, b])
    assert cluster.settings.stored(OPT_COST_PRICE) == 0.36
    assert "A had other values" in caplog.text


def test_the_virtual_cluster_counts_with_its_own_cost_price():
    source = (ROOT / "virtual" / "cluster.py").read_text(encoding="utf-8")
    assert "self.meter.cost_price = lambda: max(0.0, float(self.settings.get_float(OPT_COST_PRICE)))" in source
    assert "self.source_settings.get_float(OPT_COST_PRICE)" not in source
    assert "start_costs(self.settings, self.source_settings" in source


def test_the_cost_numbers_are_in_the_currency():
    numbers = CE.cost_numbers(SimpleNamespace(entry_id="C", title="Battery cluster", data={}), MagicMock(),
                              settings({OPT_COST_PRICE: 0.31}))
    # v1.10.4: Investment, for the payback of the group.
    assert [n.entity_description.key for n in numbers] == ["relay_cost", "cost_price", "investment", "rated_cycles"]
    cost = numbers[1]
    cost.hass = SimpleNamespace(config=SimpleNamespace(currency="EUR"))
    assert cost.native_unit_of_measurement == "EUR/kWh" and cost.native_value == 0.31
    assert numbers[0].native_value == 0.005


def test_the_economics_tab_of_a_cluster_shows_them():
    g = "number.virtual_cluster_"
    view = CD.economics_view({"control_cost": "sensor.virtual_cluster_control_cost",
                              "relay_cost": g + "relay_cost", "cost_price": g + "cost_price"})
    entities = [c.get("entity") for s in view["sections"] for c in s["cards"]]
    assert entities[1:] == [g + "relay_cost", g + "cost_price", "sensor.virtual_cluster_control_cost"]


def test_the_periods_are_written_when_they_change():
    gate = CE.AttributeGate(interval=60)
    gate.mark({"today": 22.1, "yesterday": 0.0}, now=0)
    assert not gate.due(lambda: {"today": 0.0, "yesterday": 22.1}, now=30), "at most once a minute"
    assert gate.due(lambda: {"today": 0.0, "yesterday": 22.1}, now=61), "after midnight, without a new value"
    assert not gate.due(lambda: {"today": 0.0, "yesterday": 22.1}, now=130), "unchanged: nothing to write"


def test_a_figure_that_stands_still_writes_its_new_periods():
    periods = {"today": 22.1}
    value = CE.ClusterValue(SimpleNamespace(entry_id="C", title="Battery cluster", data={}), MagicMock(),
                            CE.GROUP_FLOWS[0][0], lambda c: 22.1, {"today": lambda c: periods["today"]}, step=0.01)
    clock = iter([0.0, 61.0, 125.0])
    original = CE.time.monotonic
    CE.time.monotonic = lambda: next(clock)
    try:
        assert value._due(), "the first value"
        periods["today"] = 0.0
        assert value._due(), "the same total, a new today"
        assert not value._due()
    finally:
        CE.time.monotonic = original


def test_values_equal_to_the_defaults_are_stored_too():
    """The battery had the defaults: the cluster must still hold them, not read the battery again."""
    own = settings()
    start_costs(own, settings({OPT_COST_PRICE: 0.25, OPT_RELAY_COST: 0.005}), "Virtual cluster", "the real battery")
    assert own.stored(OPT_COST_PRICE) == 0.25 and own.stored(OPT_RELAY_COST) == 0.005
    start_costs(own, settings({OPT_COST_PRICE: 0.40}), "Virtual cluster", "the real battery")
    assert own.stored(OPT_COST_PRICE) == 0.25, "a later change on the battery is not taken over"
