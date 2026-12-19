"""Keep converter ready (v1.9.5): the relay stays closed while a smart mode steers.

Measured on a 3000 W battery: with both limits at 0 W the relay opens, at a
limit of 30 W it stays closed, also from charging to discharging in one
request. A running direction with nothing to do therefore holds the run floor
instead of ending, and turns to the other direction at the floor once the grid
has asked for that one past its start threshold for 3 s. Discharging then goes
up after Raise after, charging at once. Off is the behaviour until v1.9.4: the
stop rule and two cycles with nothing to do end a direction, and the relay opens.
"""

from datetime import datetime, timezone

from custom_components.zendure_restapi import controller as C
from custom_components.zendure_restapi.const import (
    BATTERY_RESET_KEYS,
    DEFAULTS,
    OPT_KEEP_READY,
    OPT_RAISE_AFTER,
    RUN_FLOOR_W,
    TURN_AFTER_S,
)
from custom_components.zendure_restapi.controlcost import ControlCost

from .helpers import sent
from .test_stop_below_deadband import battery, charging, cycle, discharging

ON = {OPT_KEEP_READY: True}
OFF = {OPT_KEEP_READY: False}


def test_on_by_default_and_reset_takes_it_back():
    assert DEFAULTS[OPT_KEEP_READY] is True
    assert OPT_KEEP_READY in BATTERY_RESET_KEYS
    assert RUN_FLOOR_W == 30 and TURN_AFTER_S == 3


def test_nothing_to_do_holds_the_floor_and_never_stops(monkeypatch):
    c, clock, feed = battery(monkeypatch, **ON)
    data = discharging(30)
    feed.grid, feed.own = -50.0, 30.0        # 50 W export: under the charge threshold
    for _ in range(12):                       # two minutes, well past Stop after
        cycle(c, data)
        clock.advance(10)
    assert data["outputLimit"] == RUN_FLOOR_W and data["inputLimit"] == 0
    assert c._stopped is None


def test_off_stops_as_before(monkeypatch):
    c, clock, feed = battery(monkeypatch, **OFF)
    data = discharging(30)
    feed.grid, feed.own = -50.0, 30.0
    for _ in range(12):
        cycle(c, data)
        clock.advance(10)
    assert data["outputLimit"] == 0 and data["inputLimit"] == 0


def test_a_running_direction_without_work_goes_to_the_floor_not_to_zero(monkeypatch):
    c, clock, feed = battery(monkeypatch, **ON)
    data = discharging(400)
    for _ in range(3):
        feed.own = float(data["outputLimit"])
        feed.grid = -(feed.own + 50.0)        # the load fell away: the battery's power is exported
        cycle(c, data)
        clock.advance(10)
    assert data["outputLimit"] == RUN_FLOOR_W, "the floor, not 0"
    assert c._stopped is None


def test_turns_to_charging_at_the_floor_after_three_seconds(monkeypatch):
    c, clock, feed = battery(monkeypatch, **ON)
    data = discharging(30)
    feed.grid, feed.own = -400.0, 30.0        # a surplus past the charge threshold
    cycle(c, data)
    assert data["outputLimit"] == 30 and data["inputLimit"] == 0, "not before 3 s"
    clock.advance(10)
    cycle(c, data)
    assert data["inputLimit"] == RUN_FLOOR_W and data["outputLimit"] == 0
    assert data["acMode"] == C.AC_MODE_CHARGE
    assert c._last_direction == "charge" and c._trim_direction == "charge"
    last = dict(sent(c)[-1])
    assert last.get("outputLimit") == 0 and last.get("inputLimit") == RUN_FLOOR_W, "one request"


def test_a_short_demand_the_other_way_does_not_turn(monkeypatch):
    c, clock, feed = battery(monkeypatch, **ON)
    data = discharging(30)
    feed.grid, feed.own = -400.0, 30.0
    cycle(c, data)
    clock.advance(2)
    feed.grid = -40.0                         # back under the threshold within 3 s
    cycle(c, data)
    clock.advance(2)
    feed.grid = -400.0
    cycle(c, data)
    assert data["outputLimit"] == 30 and data["inputLimit"] == 0, "the 3 s start again"


def test_no_turn_into_a_direction_the_device_has_closed(monkeypatch):
    c, clock, feed = battery(monkeypatch, **ON)
    c._bounds = lambda data: (True, False)    # full: charging is closed
    data = discharging(30)
    feed.grid, feed.own = -400.0, 30.0
    for _ in range(4):
        cycle(c, data)
        clock.advance(10)
    assert data["inputLimit"] == 0


def test_after_a_turn_charging_goes_up_at_once(monkeypatch):
    c, clock, feed = battery(monkeypatch, **ON)
    data = discharging(30)
    feed.grid, feed.own = -800.0, 30.0
    cycle(c, data)
    clock.advance(10)
    cycle(c, data)                            # turns to charging at 30 W
    feed.own = -30.0
    clock.advance(10)
    cycle(c, data)
    assert data["inputLimit"] > 500


def test_after_a_turn_discharging_waits_raise_after(monkeypatch):
    c, clock, feed = battery(monkeypatch, **ON, **{OPT_RAISE_AFTER: 15})
    data = charging(30)
    feed.grid, feed.own = 2200.0, -30.0       # a kettle while charging at the floor
    cycle(c, data)
    clock.advance(10)
    cycle(c, data)                            # turns to discharging at 30 W
    assert data["outputLimit"] == RUN_FLOOR_W
    feed.own = 30.0
    clock.advance(5)
    cycle(c, data)
    assert data["outputLimit"] == RUN_FLOOR_W, "the peak waits Raise after"


def test_off_never_turns_at_the_floor(monkeypatch):
    c, clock, feed = battery(monkeypatch, **OFF)
    data = discharging(30)
    feed.grid, feed.own = -400.0, 30.0
    for _ in range(3):
        cycle(c, data)
        clock.advance(10)
    assert data["inputLimit"] == 0


def test_in_a_cluster_only_the_primary_holds_the_floor(monkeypatch):
    c, _, _ = battery(monkeypatch, **ON)
    assert c._keep_ready() is True
    c.settings.coordinated = True
    assert c._keep_ready() is False, "a secondary, or a battery charged to its floor (v1.9.9)"
    c.settings.role = "primary"
    assert c._keep_ready() is True


def test_an_empty_battery_with_a_discharge_limit_is_rest_at_the_entry(monkeypatch):
    c, _, feed = battery(monkeypatch, **ON)
    c._smart_mode = None
    c._bounds = lambda data: (False, True)    # empty, after quick_discharge
    feed.grid, feed.own = -300.0, 0.0
    cycle(c, discharging(500))
    assert c._entry_at is not None


def test_off_an_empty_battery_with_a_discharge_limit_is_no_entry(monkeypatch):
    c, _, feed = battery(monkeypatch, **OFF)
    c._smart_mode = None
    c._bounds = lambda data: (False, True)
    feed.grid, feed.own = -300.0, 0.0
    cycle(c, discharging(500))
    assert c._entry_at is None


def test_an_end_by_the_zero_rule_counts_as_an_own_stop(monkeypatch):
    c, clock, feed = battery(monkeypatch, **OFF)
    data = discharging(30)
    feed.grid, feed.own = -80.0, 30.0
    for _ in range(3):
        cycle(c, data)
        clock.advance(10)
    assert data["outputLimit"] == 0
    assert "discharge" in c.measure.control._stopped


NOW = datetime(2030, 1, 1, 12, 0, tzinfo=timezone.utc)


def test_a_relay_that_opens_at_the_floor_counts_as_a_floor_drop():
    cost = ControlCost()
    cost.battery_sample(NOW, "2030-01-01", 1, 30.0, 55.0, 0.005, 0.3, at_floor=True)
    cost.battery_sample(NOW, "2030-01-01", 0, 0.0, 0.0, 0.005, 0.3, at_floor=True)
    assert cost.today.floor_drops == 1 and cost.floor_drops_total == 1
    assert cost.attributes()["floor_drops"] == 1
    cost.battery_sample(NOW, "2030-01-01", 2, -30.0, 0.0, 0.005, 0.3)
    cost.battery_sample(NOW, "2030-01-01", 0, 0.0, 0.0, 0.005, 0.3)
    assert cost.today.floor_drops == 1, "an open after the own 0 W is no drop"


def test_outside_the_smart_modes_relay_and_loss_are_out_of_reach():
    cost = ControlCost()
    cost.battery_sample(NOW, "2030-01-01", 0, 0.0, 0.0, 0.005, 0.3, balancing=False)
    cost.battery_sample(NOW, "2030-01-01", 1, 3000.0, 3100.0, 0.005, 0.3, balancing=False)
    assert cost.today.relay_eur == 0.0 and cost.today.loss_eur == 0.0
    assert cost.today.out_of_reach_eur > 0.0
    assert cost.today.closes == 1, "the close is still counted"
