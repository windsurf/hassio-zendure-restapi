"""Grid cost: what the house paid the grid, from the same samples as the books.

Import at the import price minus export at the export value, today,
yesterday, this month and since the start; without_battery adds the battery
benefit back. On a battery cluster the batteries read one meter, so the grid
counts once; the Virtual cluster keeps its own books on its virtual P1.
"""

from datetime import datetime, timezone
from types import SimpleNamespace

import pytest

from custom_components.zendure_restapi import cluster_entities as CE
from custom_components.zendure_restapi import economics as E
from custom_components.zendure_restapi.measure import BatteryMeasure

DAY = "2030-03-04"


def book(e, seconds=3600, ac_in=0.0, ac_out=0.0, grid_w=None, imp=0.30, exp=0.10, day=DAY):
    e.sample(day, seconds, ac_in, ac_out, None, None, grid_w, False, imp, exp, E.SOURCE_PRICE_CONTROL)


def test_import_and_export_are_priced_per_sample():
    e = E.Economics()
    book(e, grid_w=500, imp=0.30)        # 0.5 kWh at 0.30
    book(e, grid_w=-1000, exp=0.08)      # 1 kWh at 0.08
    assert e.today["grid_import"] == pytest.approx(0.5)
    assert e.today["grid_export"] == pytest.approx(1.0)
    assert e.today["grid_import_cost"] == pytest.approx(0.15)
    assert e.today["grid_export_revenue"] == pytest.approx(0.08)
    assert E.grid_cost(e.today) == pytest.approx(0.07)
    b = E.grid_balance(e.today)
    assert (b["imported_kwh"], b["exported_kwh"], b["grid_cost"]) == (0.5, 1.0, 0.07)
    assert b["average_import_price"] == 0.3 and b["average_export_value"] == 0.08


def test_without_the_battery_adds_its_benefit_back():
    e = E.Economics()
    # The battery covers 1 kWh of the house at 0.30: the grid sees nothing.
    book(e, ac_out=1.0, grid_w=0, imp=0.30)
    assert E.grid_cost(e.today) == 0.0
    assert E.grid_balance(e.today)["without_battery"] == pytest.approx(0.30)


def test_midnight_moves_today_to_yesterday():
    e = E.Economics()
    book(e, grid_w=1000, imp=0.20)
    book(e, grid_w=1000, imp=0.40, day="2030-03-05")
    assert e.yesterday["grid_import_cost"] == pytest.approx(0.20)
    assert e.today["grid_import_cost"] == pytest.approx(0.40)
    assert e.total["grid_import_cost"] == pytest.approx(0.60)


def test_a_restart_keeps_the_grid():
    e = E.Economics()
    book(e, grid_w=1000)
    restored = E.Economics()
    restored.load(e.to_dict())
    assert restored.total == e.total and restored.grid_since == DAY


def test_reset_economics_starts_the_grid_afresh():
    e = E.Economics()
    book(e, grid_w=1000)
    e.reset()
    assert e.total["grid_import"] == 0.0 and e.grid_since is None
    book(e, grid_w=1000, day="2030-03-06")
    assert e.grid_since == e.since == "2030-03-06"


def test_books_of_an_older_version_compare_only_whole_periods():
    """Books started before the grid was booked: without_battery stays empty
    for a period the grid does not cover in whole."""
    old = {"day": "2030-03-01", "month": "2030-03", "since": "2030-02-20", "today": {}, "this_month": {},
           "total": {"grid_to_battery": 3.0}}
    e = E.Economics()
    e.load(old)
    assert e.grid_since is None
    book(e, grid_w=1000, day="2030-03-04")
    assert e.grid_since == "2030-03-04"
    assert not e.grid_whole("total") and not e.grid_whole("this_month") and not e.grid_whole("today")
    assert E.grid_balance(e.total, e.grid_whole("total"))["without_battery"] is None
    book(e, grid_w=1000, day="2030-03-05")
    assert e.grid_whole("today") and not e.grid_whole("yesterday")
    book(e, grid_w=1000, day="2030-03-06")
    assert e.grid_whole("yesterday")


def test_the_battery_sensor_shows_grid_cost_since_the_start():
    from custom_components.zendure_restapi.sensor import ECONOMICS_SENSORS

    d = next(d for d in ECONOMICS_SENSORS if d.key == "grid_cost")
    m = BatteryMeasure()
    assert d.value(m) is None
    book(m.economics, grid_w=1000, imp=0.25)
    assert d.value(m) == 0.25
    attributes = d.attributes(m)
    assert attributes["today"]["grid_cost"] == 0.25 and attributes["since"] == DAY
    assert d.since(m) == DAY


def _cluster(*books, own=None):
    members = {
        str(k): SimpleNamespace(controller=SimpleNamespace(measure=SimpleNamespace(economics=b, cycles=[])))
        for k, b in enumerate(books)
    }
    return SimpleNamespace(cluster=SimpleNamespace(members=members), economics=own)


def test_a_battery_cluster_counts_its_one_meter_once():
    a, b = E.Economics(), E.Economics()
    for e in (a, b):
        book(e, ac_out=0.5, grid_w=1000, imp=0.30)
    cluster = _cluster(a, b)
    books = CE._books(cluster, "today")
    assert books["grid_import"] == pytest.approx(1.0)
    assert books["battery_to_home"] == pytest.approx(1.0)        # the batteries do add up
    assert CE._grid_balance(cluster, "today")["grid_cost"] == pytest.approx(0.30)
    assert CE._grid_since(cluster) == DAY


def test_the_virtual_cluster_keeps_its_own():
    own = E.Economics()
    book(own, grid_w=2000, imp=0.10)
    cluster = _cluster(E.Economics(), own=own)
    assert CE._grid_balance(cluster, "today")["grid_cost"] == pytest.approx(0.20)


def test_the_group_round_trip_adds_up_the_cycles():
    m1 = SimpleNamespace(economics=E.Economics(), cycles=[{"ac_in_kwh": 2.0, "ac_out_kwh": 1.7}])
    m2 = SimpleNamespace(economics=E.Economics(), cycles=[{"ac_in_kwh": 2.0, "ac_out_kwh": 1.9}])
    cluster = SimpleNamespace(cluster=SimpleNamespace(members={
        "a": SimpleNamespace(controller=SimpleNamespace(measure=m1)),
        "b": SimpleNamespace(controller=SimpleNamespace(measure=m2)),
    }))
    assert CE._round_trip_value(cluster) == 90.0
    assert CE.GROUP_ROUND_TRIP_ATTRIBUTES["cycle_count"](cluster) == 2
    assert CE._round_trip_value(SimpleNamespace(cluster=SimpleNamespace(members={}))) is None


def test_reset_economics_clears_the_history_of_grid_cost_too():
    from custom_components.zendure_restapi.books_reset import battery_book_keys, cluster_book_keys

    assert "grid_cost" in battery_book_keys()
    assert "group_grid_cost" in cluster_book_keys()
