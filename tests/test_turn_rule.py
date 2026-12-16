"""The turn rule (v1.9.7): a turn at the floor only when it pays.

To discharging: only once the demand has lasted Raise after, because
discharging goes up only after Raise after anyway. A shorter peak while
charging at the floor ends before the battery would deliver; turning for it
costs two turns and leaves export behind when charging starts over from the
floor. After such a turn discharging follows the demand at once.

To charging: not within RAMP_WAIT_S of an own step down of the discharge limit
by RAMP_STEP_W or more. The battery takes 2 to 3 s to follow a lower limit and
delivers more than the house uses until then; that export is its own, not a
surplus.

Entering a smart mode is no peak: the first turn within ENTRY_TURN_S of the
entry keeps the short wait of TURN_AFTER_S.
"""

from custom_components.zendure_restapi import controller as C
from custom_components.zendure_restapi.const import (
    ENTRY_TURN_S,
    OPT_KEEP_READY,
    OPT_RAISE_AFTER,
    RAMP_STEP_W,
    RAMP_WAIT_S,
    RUN_FLOOR_W,
    TURN_AFTER_S,
)

from .test_stop_below_deadband import battery, charging, cycle, discharging

ON = {OPT_KEEP_READY: True, OPT_RAISE_AFTER: 15}


def settled(monkeypatch, data, grid, own, **values):
    """A battery past its smart-mode entry, holding the floor with a small grid reading."""
    c, clock, feed = battery(monkeypatch, **{**ON, **values})
    feed.grid, feed.own = grid, own
    cycle(c, data)
    clock.advance(ENTRY_TURN_S + 30)
    cycle(c, data)
    return c, clock, feed


def test_the_fixed_values():
    assert RAMP_STEP_W == 200 and RAMP_WAIT_S == 6 and ENTRY_TURN_S == 30
    assert TURN_AFTER_S == 3


def test_a_short_peak_while_charging_does_not_turn(monkeypatch):
    data = charging(30)
    c, clock, feed = settled(monkeypatch, data, 50.0, -30.0)
    feed.grid = 2200.0                        # a kettle for 10 s
    for _ in range(2):
        cycle(c, data)
        clock.advance(5)
    cycle(c, data)
    assert data["acMode"] == C.AC_MODE_CHARGE and data["inputLimit"] == RUN_FLOOR_W
    feed.grid = -400.0                        # the peak is over: charging goes on
    cycle(c, data)
    assert data["acMode"] == C.AC_MODE_CHARGE and data["outputLimit"] == 0


def test_a_demand_of_raise_after_turns_and_discharging_follows_at_once(monkeypatch):
    data = charging(30)
    c, clock, feed = settled(monkeypatch, data, 50.0, -30.0)
    feed.grid = 1500.0
    cycle(c, data)
    clock.advance(10)
    cycle(c, data)
    assert data["acMode"] == C.AC_MODE_CHARGE, "10 s is under Raise after"
    clock.advance(10)
    cycle(c, data)
    assert data["acMode"] == C.AC_MODE_DISCHARGE and data["outputLimit"] == RUN_FLOOR_W
    feed.own = 30.0
    clock.advance(10)
    cycle(c, data)
    assert data["outputLimit"] > RUN_FLOOR_W, "no second wait of Raise after"


def test_raise_after_zero_keeps_the_three_seconds(monkeypatch):
    data = charging(30)
    c, clock, feed = settled(monkeypatch, data, 50.0, -30.0, **{OPT_RAISE_AFTER: 0})
    feed.grid = 1500.0
    cycle(c, data)
    clock.advance(TURN_AFTER_S)
    cycle(c, data)
    assert data["acMode"] == C.AC_MODE_DISCHARGE


def test_to_charging_still_after_three_seconds(monkeypatch):
    data = discharging(30)
    c, clock, feed = settled(monkeypatch, data, -50.0, 30.0)
    feed.grid = -400.0
    cycle(c, data)
    clock.advance(TURN_AFTER_S)
    cycle(c, data)
    assert data["acMode"] == C.AC_MODE_CHARGE and data["inputLimit"] == RUN_FLOOR_W


def test_the_first_turn_after_an_entry_keeps_the_short_wait(monkeypatch):
    c, clock, feed = battery(monkeypatch, **ON)
    data = charging(30)                       # as after quick_charge into a smart mode
    feed.grid, feed.own = 1500.0, -30.0
    cycle(c, data)
    clock.advance(TURN_AFTER_S)
    cycle(c, data)
    assert data["acMode"] == C.AC_MODE_DISCHARGE
    assert c._smart_entry_at is None, "only the first turn"


def test_a_step_down_marks_the_ramp(monkeypatch):
    c, clock, _ = battery(monkeypatch, **ON)
    c._written("outputLimit", 30, discharging(1500))
    assert c._ramp_down_at == clock.now


def test_a_small_step_or_a_charge_step_does_not(monkeypatch):
    c, _, _ = battery(monkeypatch, **ON)
    c._written("outputLimit", 30, discharging(30 + RAMP_STEP_W - 1))
    c._written("inputLimit", 30, charging(1500))
    assert getattr(c, "_ramp_down_at", None) is None


def test_no_turn_to_charging_while_the_battery_ramps_down(monkeypatch):
    data = discharging(30)
    c, clock, feed = settled(monkeypatch, data, -50.0, 30.0)
    c._written("outputLimit", 30, discharging(1500))
    feed.grid = -400.0                        # its own export while it ramps down
    for _ in range(2):
        clock.advance(TURN_AFTER_S)
        cycle(c, data)
    assert data["acMode"] == C.AC_MODE_DISCHARGE, "6 s after the step the 3 s only start"
    clock.advance(1)
    cycle(c, data)
    clock.advance(TURN_AFTER_S)
    cycle(c, data)
    assert data["acMode"] == C.AC_MODE_CHARGE
