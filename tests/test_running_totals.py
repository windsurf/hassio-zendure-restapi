"""Amounts run since their start (v1.10.3).

Battery benefit, Realized margin and Control cost show the total since their
start, with today, yesterday and this month as attributes; Home Assistant's
statistics make the days, weeks and months. Battery benefit since start took
the entity id of today's Battery benefit, which is gone with its history.
"""

from __future__ import annotations

import asyncio
from datetime import datetime
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock

import homeassistant.helpers.entity_registry as er

from custom_components.zendure_restapi import cluster_entities as CE
from custom_components.zendure_restapi.controlcost import ControlCost
from custom_components.zendure_restapi.measure import BatteryMeasure, GroupMargin, MarginDay
from custom_components.zendure_restapi.running import RunningTotal

from .test_virtual_names import Registry


def test_a_running_total_adds_the_days_once():
    r = RunningTotal()
    r.close("2026-10-31", 1.0)
    r.close("2026-11-01", 2.0)
    r.close("2026-11-01", 2.0)
    assert r.since == "2026-10-31" and r.total(0.5) == 3.5
    assert r.this_month("2026-11-02", 0.5) == 2.5, "only the days of this month"
    r.reset("2026-11-02")
    assert r.total(0.0) == 0.0 and r.since == "2026-11-02"


def test_an_observed_source_keeps_its_day_across_a_restart():
    r = RunningTotal()
    r.observe("2026-11-09", 1.0)
    r.observe("2026-11-09", 1.5)
    r.observe("2026-11-10", 0.2)
    assert r.total() == 1.7 and r.today() == 0.2
    stored = r.to_dict()
    again = RunningTotal()
    again.load(stored, restarted=True)
    again.observe("2026-11-10", 0.1)            # the copies start again from nothing
    assert round(again.today(), 3) == 0.3 and again.total() == 1.8
    again.observe("2026-11-11", 0.0)
    assert round(again.closed, 3) == 1.8, "the day closes with what it had before the restart"


def test_the_control_cost_runs_since_its_start():
    control = ControlCost()
    t = datetime(2026, 11, 9, 12, 0)
    control.grid_sample(t, "2026-11-09", 5000.0, 0.0, 5000.0, 0.0, True, 0.40, False)
    control.grid_sample(t.replace(second=4), "2026-11-09", 5000.0, 0.0, 5000.0, 0.0, True, 0.40, False)
    first = control.today_value
    assert first > 0 and control.value == first
    control.grid_sample(datetime(2026, 11, 10, 0, 1), "2026-11-10", 0.0, 0.0, 0.0, 0.0, True, 0.40, False)
    assert control.today_value == 0.0 and control.value == first, "yesterday stays in the total"
    assert control.periods()["since"] == "2026-11-09"
    loaded = ControlCost()
    loaded.load(control.to_dict())
    assert loaded.value == control.value


def test_a_battery_that_kept_only_yesterday_starts_its_total_with_it():
    loaded = ControlCost()
    loaded.load({"today": None, "yesterday": {"day": "2026-11-09", "control_error": 0.23}})
    assert loaded.value == 0.23 and loaded.running.since == "2026-11-09"
    m = BatteryMeasure()
    m.load({"version": 1, "margin_yesterday": {"day": "2026-11-09", "result": 2.15}})
    assert m.margin_running.closed == 2.15 and m.margin_running.since == "2026-11-09"


def test_the_realized_margin_runs_and_starts_afresh_with_the_books():
    m = BatteryMeasure()
    m.margin = MarginDay("2026-11-10", cost=3.0, revenue=0.0, priced_seconds=900, import_seconds=360)
    m.margin_running.close("2026-11-09", 2.15)
    assert m.realized_margin_total == round(2.15 + m.realized_margin, 2)
    assert m.margin_periods()["since"] == "2026-11-09"
    m.reset_margin("2026-11-10")
    assert m.realized_margin_total == 0.0, "today before the reset is left out too"
    assert m.margin.cost == 0.0 and m.margin_yesterday is None


def test_a_virtual_cluster_keeps_its_margin_itself():
    copy = BatteryMeasure()
    copy.margin = MarginDay("2026-11-10", cost=0.0, revenue=1.0, priced_seconds=900, import_seconds=360)
    running = RunningTotal()
    running.close("2026-11-09", 5.0)
    group = GroupMargin([copy], running, "2026-11-10")
    assert group.realized_margin_total == round(5.0 + copy.realized_margin, 2)
    assert group.margin_periods()["since"] == "2026-11-09"


def test_a_cluster_control_cost_runs():
    # A battery cluster adds up its batteries' running totals.
    a, b = ControlCost(), ControlCost()
    a.load({"yesterday": {"day": "2026-11-09", "control_error": 0.2}})
    b.load({"yesterday": {"day": "2026-11-08", "control_error": 0.1}})
    members = {k: SimpleNamespace(controller=SimpleNamespace(measure=SimpleNamespace(control=c)))
               for k, c in (("a", a), ("b", b))}
    running = CE.control_cost_running(SimpleNamespace(members=members))
    assert running["total"] == 0.3 and running["since"] == "2026-11-08"
    # A Virtual cluster keeps its own.
    own = RunningTotal()
    own.close("2026-11-09", 0.4)
    vc = SimpleNamespace(members={}, control_running=own)
    assert CE.control_cost_running(vc)["total"] == 0.4


def test_battery_benefit_takes_the_id_of_todays(monkeypatch):
    from custom_components.zendure_restapi import _async_benefit_takes_old_id

    registry = Registry({
        ("sensor", "SN_battery_benefit"): "sensor.bat_battery_benefit",
        ("sensor", "SN_battery_benefit_total"): "sensor.bat_battery_benefit_since_start",
    })
    monkeypatch.setattr(er, "async_get", lambda _hass: registry)
    hass = MagicMock()
    hass.states.get.return_value = None
    hass.services.has_service.return_value = True
    hass.services.async_call = AsyncMock()
    assert asyncio.run(_async_benefit_takes_old_id(hass, "SN", "battery_benefit", "battery_benefit_total", "Bat"))
    assert registry.removed == ["sensor.bat_battery_benefit"]
    assert registry.ids == {("sensor", "SN_battery_benefit_total"): "sensor.bat_battery_benefit"}
    hass.services.async_call.assert_awaited_once()
    assert hass.services.async_call.await_args.args[:2] == ("recorder", "purge_entities")
    # Once: without today's sensor nothing happens.
    assert not asyncio.run(_async_benefit_takes_old_id(hass, "SN", "battery_benefit", "battery_benefit_total", "Bat"))


def test_reset_economics_leaves_out_todays_control_cost_so_far():
    control = ControlCost()
    t = datetime(2026, 11, 10, 6, 0)
    control.grid_sample(t, "2026-11-10", 5000.0, 0.0, 5000.0, 0.0, True, 0.40, False)
    control.grid_sample(t.replace(second=4), "2026-11-10", 5000.0, 0.0, 5000.0, 0.0, True, 0.40, False)
    before = control.today_value
    assert before > 0
    control.reset("2026-11-10")
    assert control.value == 0.0 and control.periods()["today"] == 0.0 and control.periods()["since"] == "2026-11-10"
    assert control.today_value == before, "today's diagnostics stay"
    control.reset("2026-11-10")
    assert control.value == 0.0, "a second reset the same day"
    control.grid_sample(t.replace(second=8), "2026-11-10", 5000.0, 0.0, 5000.0, 0.0, True, 0.40, False)
    after = round(control.today_value - before, 3)
    assert after > 0 and round(control.value, 3) == after
    control.grid_sample(datetime(2026, 11, 11, 0, 1), "2026-11-11", 0.0, 0.0, 0.0, 0.0, True, 0.40, False)
    assert round(control.value, 3) == after, "the day closes with only what came after the reset"
    again = ControlCost()
    again.load(control.to_dict())
    assert again.value == control.value


def test_a_virtual_cluster_reset_keeps_its_copies_going():
    own = RunningTotal()
    own.observe("2026-11-09", 1.0)
    own.observe("2026-11-10", 0.3)
    own.reset("2026-11-10", own.carry + own.last, own.day)
    assert own.total() == 0.0 and own.since == "2026-11-10"
    own.observe("2026-11-10", 0.5)
    assert round(own.total(), 3) == 0.2
    own.observe("2026-11-11", 0.0)
    assert round(own.closed, 3) == 0.2 and own.base == 0.0


def test_reset_economics_clears_the_history_of_the_books(monkeypatch):
    from custom_components.zendure_restapi import books_reset as R
    from custom_components.zendure_restapi.const import DOMAIN
    from custom_components.zendure_restapi.pricecontrol import PriceControl

    keys = R.battery_book_keys()
    assert {"battery_benefit_total", "control_cost", "grid_to_battery", "feed_in_revenue"} <= set(keys)
    assert {"group_battery_benefit_total", "control_cost", "group_grid_to_battery"} <= set(R.cluster_book_keys())
    registry = Registry({("sensor", f"SN_{k}"): f"sensor.bat_{k}" for k in keys})
    registry.ids[("sensor", "pc_realized_margin")] = "sensor.price_control_realized_margin"
    registry.ids[("sensor", "pc_expected_margin")] = "sensor.price_control_expected_margin"
    monkeypatch.setattr(er, "async_get", lambda _hass: registry)
    price = MagicMock(spec=PriceControl)
    price.battery_entry_id = "battery"
    price._entry = SimpleNamespace(entry_id="pc")
    order = []
    measure = BatteryMeasure()
    measure.economics.reset = lambda: order.append("books")
    controller = SimpleNamespace(measure=measure, async_save_measure=AsyncMock())
    hass = MagicMock()
    hass.data = {DOMAIN: {"pc": price, "battery_runtime": {"controller": controller},
                          "battery": SimpleNamespace(device_id="SN")}}
    hass.services.has_service.return_value = True
    hass.services.async_call = AsyncMock(side_effect=lambda *a, **k: order.append("forget"))
    entry = SimpleNamespace(entry_id="battery", title="Bat", unique_id="SN")
    assert asyncio.run(R.async_reset_battery_economics(hass, entry))
    assert order == ["forget", "books"], "the history goes before the books start afresh"
    purged = hass.services.async_call.await_args.args[2]["entity_id"]
    assert "sensor.price_control_realized_margin" in purged and "sensor.bat_control_cost" in purged
    assert "sensor.price_control_expected_margin" in purged, "the margins start at the reset too"
    controller.async_save_measure.assert_awaited_once()
    # Without the battery running nothing happens.
    assert not asyncio.run(R.async_reset_battery_economics(MagicMock(data={}), entry))


def test_a_cluster_shows_no_yesterday_after_reset_economics():
    # As on a battery: after Reset economics there is no yesterday yet; a
    # cluster adds up nothing to nothing, not to a day of zeros.
    from custom_components.zendure_restapi.economics import Economics

    fresh, other = Economics(), Economics()
    cluster = SimpleNamespace(meter=SimpleNamespace(economics=fresh), members={})
    books = [fresh, other]
    import custom_components.zendure_restapi.cluster_entities as C
    original = C._economies
    try:
        C._economies = lambda _c: books
        assert C._books(cluster, "yesterday") is None
        assert C._period_flow(cluster, "yesterday", "battery_to_grid") is None
        other.yesterday = dict(fresh.today, battery_to_grid=1.5)
        assert C._period_flow(cluster, "yesterday", "battery_to_grid") == 1.5
        assert C._books(cluster, "today") is not None, "today starts at zero"
    finally:
        C._economies = original
