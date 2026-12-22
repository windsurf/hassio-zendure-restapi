"""Without a meter, first the floor (v1.9.10), after a quiet time (v1.9.12).

A meter that is gone for a few seconds, a restart or a lost connection, stopped
the battery at once: both limits 0, the relay open some 10 s later, and a cold
start for the next demand while the meter had long been back. With Keep
converter ready on, a running direction now holds the run floor for up to
METER_HOLD_S and keeps the relay closed; after that both limits go to 0 as
before. With the switch off, or with nothing running, nothing changes. The
first valid reading after a time without one is acted on at once.

Since v1.9.12 the floor comes after a quiet time in which nothing is written
(test_meter_quiet.py): 5 s here, the test controller having no meter of its own
(two polls of 1 s plus 1 s, plus 2 s). Both times count from the last valid
reading; in these tests that is the first cycle without one.
"""

import asyncio

from custom_components.zendure_restapi import controller as C
from custom_components.zendure_restapi.const import METER_HOLD_S, OPT_KEEP_READY, RUN_FLOOR_W
from custom_components.zendure_restapi.controlcost import ControlCost, CostDay

from .test_stop_below_deadband import battery, charging, cycle, discharging

QUIET = 5  # the quiet time of a controller without a meter object, in s

ON = {OPT_KEEP_READY: True}
OFF = {OPT_KEEP_READY: False}


def test_the_hold_lasts_thirty_seconds():
    assert METER_HOLD_S == 30


def test_a_discharge_without_a_meter_holds_the_floor(monkeypatch):
    c, clock, feed = battery(monkeypatch, **ON)
    data = discharging(800)
    feed.grid, feed.own = None, 800.0
    cycle(c, data)
    assert data["outputLimit"] == 800, "quiet first: nothing written"
    clock.advance(QUIET)
    cycle(c, data)
    assert data["outputLimit"] == RUN_FLOOR_W and data["inputLimit"] == 0
    assert c._set_state.call_args.args[0] == "holding"
    assert "no valid meter reading for 5 of 30 s" in c._set_state.call_args.args[1]
    assert c.measure.control.today.meter_holds == 1


def test_a_charge_without_a_meter_holds_the_floor(monkeypatch):
    c, clock, feed = battery(monkeypatch, **ON)
    data = charging(1200)
    feed.grid, feed.own = None, -1200.0
    cycle(c, data)
    clock.advance(QUIET)
    cycle(c, data)
    assert data["inputLimit"] == RUN_FLOOR_W and data["outputLimit"] == 0


def test_a_limit_under_the_floor_stays_as_it_is(monkeypatch):
    c, clock, feed = battery(monkeypatch, **ON)
    data = discharging(15)
    feed.grid, feed.own = None, 15.0
    cycle(c, data)
    clock.advance(QUIET)
    cycle(c, data)
    assert data["outputLimit"] == 15


def test_after_the_hold_the_battery_stops(monkeypatch):
    c, clock, feed = battery(monkeypatch, **ON)
    data = discharging(800)
    feed.grid, feed.own = None, 800.0
    cycle(c, data)
    clock.advance(QUIET)
    cycle(c, data)
    clock.advance(METER_HOLD_S - 1 - QUIET)
    cycle(c, data)
    assert data["outputLimit"] == RUN_FLOOR_W, "still within the hold"
    clock.advance(1)
    cycle(c, data)
    assert data["outputLimit"] == 0 and data["inputLimit"] == 0
    assert c._set_state.call_args.args[0] == "blocked"
    assert c.measure.control.today.meter_holds == 1, "one episode, however long"


def test_a_meter_back_within_the_hold_steers_on(monkeypatch):
    c, clock, feed = battery(monkeypatch, **ON)
    data = discharging(800)
    feed.grid, feed.own = None, 800.0
    cycle(c, data)
    clock.advance(QUIET)
    cycle(c, data)
    assert data["outputLimit"] == RUN_FLOOR_W
    clock.advance(1)
    feed.grid, feed.own = 240.0, 30.0
    cycle(c, data)
    assert data["outputLimit"] > RUN_FLOOR_W, "back to the demand, from the floor"
    assert c._meter_lost_at is None
    assert c.measure.control.today.meter_out_s == 6.0


def test_with_the_switch_off_the_battery_stops_after_the_quiet_time(monkeypatch):
    c, clock, feed = battery(monkeypatch, **OFF)
    data = discharging(800)
    feed.grid, feed.own = None, 800.0
    cycle(c, data)
    assert data["outputLimit"] == 800
    clock.advance(QUIET)
    cycle(c, data)
    assert data["outputLimit"] == 0 and data["inputLimit"] == 0
    assert c._set_state.call_args.args[0] == "blocked"


def test_with_nothing_running_there_is_nothing_to_hold(monkeypatch):
    c, clock, feed = battery(monkeypatch, **ON)
    data = discharging(0)
    feed.grid, feed.own = None, 0.0
    cycle(c, data)
    clock.advance(QUIET)
    cycle(c, data)
    assert data["outputLimit"] == 0 and data["inputLimit"] == 0
    assert c._set_state.call_args.args[0] == "blocked"


def test_the_trim_loop_hands_a_meter_that_is_back_to_the_mode_loop(monkeypatch):
    c, clock, feed = battery(monkeypatch, **ON)
    c._meter_lost_at = clock.now
    c._meter_held = True
    clock.advance(3)
    feed.grid = 240.0
    runs = []

    async def run():
        runs.append(True)

    c.async_run = run
    c._sample_noise = lambda: None
    asyncio.run(c._trim())
    assert runs == [True] and c._meter_lost_at is None
    assert c.measure.control.today.meter_out_s == 3.0


def test_the_counters_are_in_the_day_and_survive_storage():
    cost = ControlCost()
    cost.on_meter_lost("2026-11-10")
    cost.on_meter_back("2026-11-10", 4.25)
    summary = cost.today.summary()
    assert summary["meter_holds"] == 1 and summary["meter_out_s"] == 4.2
    again = CostDay.from_dict(cost.today.to_dict())
    assert again.meter_holds == 1 and again.meter_out_s == 4.25
    assert CostDay.from_dict({"day": "2026-11-09"}).meter_holds == 0, "an older store loads"


def test_the_mode_loop_no_longer_stops_on_the_first_missing_reading():
    import inspect

    source = inspect.getsource(C.ZendureController._apply_smart)
    assert "_meter_lost(data)" in source and "_fail_safe(data, \"no valid meter reading\")" not in source
