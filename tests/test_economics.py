"""The battery's books: energy flows and what they are worth.

Grid charging cost, PV
opportunity cost, avoided grid cost, feed-in revenue and the battery benefit,
today and since the start; the cost of the stored energy; the economic
efficiency. Prices from Price Control, else Cost price.
"""

from datetime import datetime, timedelta, timezone
from types import SimpleNamespace

import pytest

from custom_components.zendure_restapi import cluster_entities as CE
from custom_components.zendure_restapi import economics as E
from custom_components.zendure_restapi.measure import BatteryMeasure, Prices, Sample
from custom_components.zendure_restapi.sensor import ECONOMICS_SENSORS

T0 = datetime(2030, 3, 4, 10, 0, tzinfo=timezone.utc)
DAY = "2030-03-04"


def book(e, seconds=3600, ac_in=0.0, ac_out=0.0, dc_in=None, dc_out=None, grid_w=None, empty=False,
         imp=0.30, exp=0.10, day=DAY, source=E.SOURCE_PRICE_CONTROL):
    e.sample(day, seconds, ac_in, ac_out, dc_in, dc_out, grid_w, empty, imp, exp, source)


# ── Flows ──────────────────────────────────────────────────────────

def test_charging_splits_into_grid_and_pv():
    e = E.Economics()
    # 1 kWh in over an hour while the grid imports 400 W: 0.4 from the grid, 0.6 surplus.
    book(e, ac_in=1.0, dc_in=0.95, grid_w=400)
    assert e.today["grid_to_battery"] == pytest.approx(0.4)
    assert e.today["pv_to_battery"] == pytest.approx(0.6)
    assert e.today["grid_charging_cost"] == pytest.approx(0.4 * 0.30)
    assert e.today["pv_opportunity_cost"] == pytest.approx(0.6 * 0.10)


def test_discharging_splits_into_home_and_grid():
    e = E.Economics()
    book(e, ac_out=1.0, dc_out=1.05, grid_w=-250)
    assert e.today["battery_to_grid"] == pytest.approx(0.25)
    assert e.today["battery_to_home"] == pytest.approx(0.75)
    assert e.today["grid_export"] == pytest.approx(0.25)
    assert e.today["avoided_grid_cost"] == pytest.approx(0.75 * 0.30)
    assert e.today["feed_in_revenue"] == pytest.approx(0.25 * 0.10)


def test_import_while_empty_is_counted():
    e = E.Economics()
    book(e, grid_w=500, empty=True)
    book(e, grid_w=500, empty=False)
    assert e.today["grid_while_empty"] == pytest.approx(0.5)


def test_own_panels_filling_the_cells_count_as_pv():
    e = E.Economics()
    book(e, ac_in=0.0, dc_in=0.8, grid_w=-100)
    assert e.today["pv_to_battery"] == pytest.approx(0.8)
    assert e.today["grid_to_battery"] == 0.0


# ── Balance ────────────────────────────────────────────────────────

def test_a_day_that_charges_is_negative_and_the_stored_cost_carries_it():
    e = E.Economics()
    book(e, ac_in=4.0, dc_in=3.8, grid_w=4000, imp=0.20)
    assert E.benefit(e.today) == pytest.approx(-0.80)
    assert E.at_cost(e.today) == 0.0           # nothing discharged, nothing booked
    assert e.stored_cost() == pytest.approx(0.80 / 3.8)
    # Next day: discharge it all to the house at 0.40.
    book(e, ac_out=3.6, dc_out=3.8, grid_w=0, imp=0.40, day="2030-03-05")
    assert E.benefit(e.today) == pytest.approx(3.6 * 0.40)
    assert E.at_cost(e.today) == pytest.approx(3.6 * 0.40 - 0.80)
    assert E.benefit(e.total) == pytest.approx(3.6 * 0.40 - 0.80)
    assert e.yesterday["grid_charging_cost"] == pytest.approx(0.80)


def test_the_stored_cost_is_weighted_over_grid_and_pv():
    e = E.Economics()
    book(e, ac_in=2.0, dc_in=2.0, grid_w=2000, imp=0.30)     # 0.60 for 2 kWh
    book(e, ac_in=2.0, dc_in=2.0, grid_w=0, exp=0.05)        # 0.10 for 2 kWh
    assert e.stored_cost() == pytest.approx(0.70 / 4.0)
    assert e.stock_pv_kwh == pytest.approx(2.0)
    book(e, ac_out=1.0, dc_out=1.0, grid_w=0)
    assert e.stored_cost() == pytest.approx(0.70 / 4.0)     # discharging does not change the unit cost
    assert e.stock_kwh == pytest.approx(3.0)


def test_energy_from_before_the_books_is_neither_gain_nor_loss():
    e = E.Economics()
    book(e, ac_out=1.0, dc_out=1.0, grid_w=0)
    assert E.at_cost(e.today) == pytest.approx(0.0)
    assert E.benefit(e.today) == pytest.approx(0.30)


def test_efficiency_shows_from_one_kwh_each_way():
    e = E.Economics()
    book(e, ac_in=0.5, dc_in=0.5, grid_w=500, imp=0.20)
    book(e, ac_out=0.5, dc_out=0.5, grid_w=0, imp=0.40)
    assert E.efficiency(e.total) is None
    book(e, ac_in=1.0, dc_in=1.0, grid_w=1000, imp=0.20)
    book(e, ac_out=1.0, dc_out=1.0, grid_w=0, imp=0.40)
    assert E.efficiency(e.total) == pytest.approx(200.0)
    assert E.discharge_value(e.total) == pytest.approx(0.40)


def test_month_and_reset_and_storage():
    e = E.Economics()
    book(e, ac_in=1.0, dc_in=1.0, grid_w=1000, day="2030-03-31")
    book(e, ac_in=1.0, dc_in=1.0, grid_w=1000, day="2030-04-01")
    assert e.this_month["grid_to_battery"] == pytest.approx(1.0)
    assert e.total["grid_to_battery"] == pytest.approx(2.0)
    again = E.Economics()
    again.load(e.to_dict())
    assert again.total == e.total and again.stored_cost() == pytest.approx(e.stored_cost())
    assert again.since == "2030-03-31"
    again.load("nonsense")
    e.reset()
    assert e.total["grid_to_battery"] == 0.0 and e.since is None and e.stock_kwh == 0.0


def test_break_even_only_with_price_control():
    e = E.Economics()
    book(e, ac_in=1.0, dc_in=1.0, grid_w=1000, imp=0.19)
    e.eta_discharge, e.wear = 0.95, 0.02
    assert e.break_even_price() == pytest.approx(0.19 / 0.95 + 0.02)
    book(e, ac_in=1.0, dc_in=1.0, grid_w=1000, imp=0.19, source=E.SOURCE_COST_PRICE)
    assert e.break_even_price() is None


# ── Fed by the battery measurement ─────────────────────────────────

def _run(m: BatteryMeasure, ac_w: float, grid_w: float, seconds: int = 600) -> None:
    for t in range(0, seconds + 1, 10):
        m.battery_sample(Sample(now=T0 + timedelta(seconds=t), today=DAY, ac_w=ac_w, dc_w=ac_w * 1.05,
                                soc=50, soc_limit=0, input_limit=0, output_limit=0, grid_w=grid_w))


def test_without_price_control_the_books_use_cost_price():
    m = BatteryMeasure()
    m.cost_price = lambda: 0.25
    _run(m, -1000.0, 1000.0)
    assert m.economics.source == E.SOURCE_COST_PRICE
    assert m.economics.today["grid_charging_cost"] == pytest.approx(m.economics.today["grid_to_battery"] * 0.25)


def test_with_price_control_its_prices_count():
    m = BatteryMeasure()
    m.cost_price = lambda: 0.25
    m.price_source = lambda: Prices(import_price=0.40, export_value=0.05, eta_discharge=0.9, wear=0.02)
    _run(m, 800.0, -200.0)
    e = m.economics
    assert e.source == E.SOURCE_PRICE_CONTROL
    assert e.today["feed_in_revenue"] == pytest.approx(e.today["battery_to_grid"] * 0.05)
    assert e.today["avoided_grid_cost"] == pytest.approx(e.today["battery_to_home"] * 0.40)
    assert e.average_price_today() == pytest.approx(0.40)
    restored = BatteryMeasure()
    restored.load(m.to_dict())
    assert restored.economics.total == e.total


def test_without_any_price_nothing_is_booked():
    m = BatteryMeasure()
    _run(m, -1000.0, 1000.0)
    assert m.economics.total["grid_to_battery"] == 0.0


# ── Entities ───────────────────────────────────────────────────────

def test_the_core_is_on_and_the_details_are_off_by_default():
    on = {d.key for d in ECONOMICS_SENSORS if d.entity_registry_enabled_default}
    assert on == {"grid_to_battery", "pv_to_battery", "battery_to_home", "battery_to_grid", "battery_benefit",
                  "battery_benefit_total", "economic_efficiency", "stored_energy_cost", "discharge_value"}


def _member(key, ac_in, ac_out, relay, lost, books):
    measure = SimpleNamespace(ac_in=ac_in, ac_out=ac_out, relay_switches=relay, lost_writes=lost,
                              economics=books, _last=SimpleNamespace(soc_ceiling=100.0))
    return SimpleNamespace(controller=SimpleNamespace(measure=measure))


def _reading(key, soc, cap, floor=10.0, full=False, empty=False, available=True):
    return SimpleNamespace(key=key, soc=soc, capacity_kwh=cap, floor=floor, full=full, empty=empty,
                           available=available)


def test_the_group_adds_up_its_batteries():
    a, b = E.Economics(), E.Economics()
    book(a, ac_in=2.0, dc_in=2.0, grid_w=2000, imp=0.20)
    book(b, ac_out=1.0, dc_out=1.0, grid_w=0, imp=0.40)
    cluster = SimpleNamespace(
        members={"a": _member("a", 2.0, 0.0, 3, 1, a), "b": _member("b", 0.0, 1.0, 2, 0, b)},
        readings=[_reading("a", 50, 8.0), _reading("b", 30, 8.0)], group_power=1600,
    )
    assert CE._sum("ac_in")(cluster) == 2.0
    assert CE._sum("relay_switches", 0)(cluster) == 5
    total = CE._books(cluster, "total")
    assert E.benefit(total) == pytest.approx(0.40 - 0.40)
    assert CE._group_stored_cost(cluster) == pytest.approx(0.20)
    # 8 x 0.4 + 8 x 0.2 = 4.8 kWh above the floors at 1.6 kW: 180 minutes.
    assert CE._remaining(cluster, False) == 180
    assert CE._remaining(cluster, True) is None
    assert CE._soc_limit(cluster) == "none"
    cluster.readings = [_reading("a", 100, 8.0, full=True), _reading("b", 100, 8.0, full=True)]
    assert CE._soc_limit(cluster) == "upper_limit"


def test_the_virtual_p1_counts_its_energy():
    from custom_components.zendure_restapi.virtual.meter import VirtualMeter

    meter = VirtualMeter.__new__(VirtualMeter)
    meter.energy = {"imported": 0.0, "exported": 0.0}
    meter._energy_at = None
    meter._integrate(T0, 1000.0)
    meter._integrate(T0 + timedelta(seconds=10), 1800.0)
    meter._integrate(T0 + timedelta(seconds=20), -360.0)
    meter._integrate(T0 + timedelta(seconds=120), -360.0)   # a gap: not counted
    assert meter.energy["imported"] == pytest.approx(1800 * 10 / 3_600_000)
    assert meter.energy["exported"] == pytest.approx(360 * 10 / 3_600_000)


def test_reset_economics_is_available_while_the_battery_is_reached():
    from custom_components.zendure_restapi.button import ResetEconomicsButton

    button = ResetEconomicsButton.__new__(ResetEconomicsButton)
    button.coordinator = SimpleNamespace(last_update_success=True, data={})
    assert button.available
    button.coordinator.last_update_success = False
    assert not button.available



def test_reset_economics_is_held_through_a_missed_poll():
    # As every other entity of the battery: a missed poll within the hold time
    # keeps the button available.
    from custom_components.zendure_restapi.button import ResetEconomicsButton

    class Held(SimpleNamespace):
        @property
        def shows_values(self):
            return self.held

    button = ResetEconomicsButton.__new__(ResetEconomicsButton)
    button.coordinator = Held(last_update_success=False, held=True, data={})
    assert button.available
    button.coordinator.held = False
    assert not button.available

# ── The books of a Virtual cluster (v1.10.1) ───────────────────────────────

def _virtual_meter():
    from datetime import datetime, timedelta, timezone

    from custom_components.zendure_restapi.virtual.meter import VirtualMeter

    source = SimpleNamespace(coordinator=SimpleNamespace(hass=None, data={}))
    meter = VirtualMeter(source, lambda: [], lambda: 1.0)
    start = datetime(2026, 11, 8, 12, 0, tzinfo=timezone.utc)
    return meter, start, timedelta


def test_the_virtual_cluster_books_the_copies_against_its_own_grid():
    from custom_components.zendure_restapi.measure import Prices

    meter, start, td = _virtual_meter()
    meter.prices = lambda: Prices(import_price=0.50, export_value=0.30)
    meter._book(start, 0.0, 0.0)                      # the first sample only starts the clock
    for step in range(1, 121):                        # an hour in samples of 30 s
        meter._book(start + td(seconds=30 * step), 1000.0, -400.0)  # 1 kW out, 400 W of it to the grid
    e = meter.economics
    assert round(e.total["battery_to_grid"], 3) == 0.4
    assert round(e.total["battery_to_home"], 3) == 0.6
    assert round(e.total["feed_in_revenue"], 3) == 0.12
    assert round(e.total["avoided_grid_cost"], 3) == 0.3
    assert e.source == "price_control"


def test_without_price_control_the_virtual_cluster_books_at_cost_price():
    meter, start, td = _virtual_meter()
    meter.cost_price = lambda: 0.25
    meter._book(start, 0.0, 0.0)
    for step in range(1, 121):
        meter._book(start + td(seconds=30 * step), -2000.0, 500.0)  # charging 2 kW, 500 W from the grid
    e = meter.economics
    assert round(e.total["grid_to_battery"], 3) == 0.5
    assert round(e.total["pv_to_battery"], 3) == 1.5
    assert e.source == "cost_price"


def test_no_prices_no_books_and_a_long_gap_is_not_booked():
    meter, start, td = _virtual_meter()
    meter._book(start, 0.0, 0.0)
    meter._book(start + td(seconds=10), 1000.0, 0.0)
    assert meter.economics.total["battery_to_home"] == 0.0
    meter.cost_price = lambda: 0.25
    meter._book(start + td(minutes=5), 1000.0, 0.0)   # more than 30 s since the last sample
    assert meter.economics.total["battery_to_home"] == 0.0


def test_the_group_sensors_read_the_virtual_clusters_own_books():
    from custom_components.zendure_restapi import cluster_entities as CE

    books = E.Economics()
    books.sample("2026-11-08", 3600, 0.0, 1.0, None, None, 0.0, False, 0.5, 0.3, "price_control")
    vc = SimpleNamespace(economics=books)
    assert CE._books(vc, "total")["battery_to_home"] == 1.0
    names = {s.entity_description.key for s in CE.book_sensors(SimpleNamespace(entry_id="x", data={}), vc)}
    assert {"group_battery_benefit", "group_battery_benefit_total", "group_grid_to_battery"} <= names
