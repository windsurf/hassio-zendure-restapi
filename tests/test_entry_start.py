"""The first start after entering a smart mode (v1.9.1).

Start after keeps a peak that has just begun off the battery. Entering a smart
mode, after a restart or reload or from standby, quick, manual, follow or
another smart mode, no peak has just begun: the demand was there already and
nothing steered it. A demand that stood at the entry into a battery at rest
starts at once; a demand that begins later waits Start after as always, and a
direction still running at the entry ends first, as any change does.
"""

import asyncio

from custom_components.zendure_restapi import controller as C

from .test_stop_below_deadband import battery, charging, cycle

REST = {"smartMode": 1, "inputLimit": 0, "outputLimit": 0, "acMode": C.AC_MODE_CHARGE}


def test_a_demand_standing_at_the_entry_starts_at_once(monkeypatch):
    c, clock, feed = battery(monkeypatch)
    c._last_direction = "none"
    data = dict(REST)
    feed.grid, feed.own = 300.0, 0.0              # standby to smart_matching, 300 W asked
    cycle(c, data)
    assert data["acMode"] == C.AC_MODE_DISCHARGE and data["outputLimit"] > 0
    assert c.measure.skipped_peaks == 0


def test_a_demand_that_begins_after_the_entry_waits_start_after(monkeypatch):
    c, clock, feed = battery(monkeypatch)
    c._last_direction = "none"
    data = dict(REST)
    feed.grid, feed.own = 3.0, 0.0
    cycle(c, data)                                # the entry, nothing asked
    clock.advance(20)
    feed.grid = 2200.0                            # a peak twenty seconds later
    cycle(c, data)
    assert data["outputLimit"] == 0, "waits Start after"
    for _ in range(3):
        clock.advance(10)
        cycle(c, data)
    assert data["outputLimit"] > 0, "after Start after"


def test_a_switch_between_smart_modes_is_an_entry(monkeypatch):
    c, clock, feed = battery(monkeypatch)
    c._last_direction = "none"
    data = dict(REST)
    feed.grid, feed.own = -400.0, 0.0             # smart_discharge_only: surplus, nothing to do
    asyncio.run(c._apply_smart(data, C.MODE_SMART_DISCHARGE))
    assert data["inputLimit"] == 0
    clock.advance(60)
    asyncio.run(c._apply_smart(data, C.MODE_SMART_MATCHING))   # the surplus stood at the switch
    assert data["acMode"] == C.AC_MODE_CHARGE and data["inputLimit"] > 0


def test_leaving_the_smart_modes_makes_the_next_cycle_an_entry_again(monkeypatch):
    c, clock, feed = battery(monkeypatch)
    c._last_direction = "none"
    data = dict(REST)
    feed.grid, feed.own = 3.0, 0.0
    cycle(c, data)
    c._smart_mode = None                          # as _run says in standby, quick, manual or follow
    clock.advance(600)
    feed.grid = 300.0
    cycle(c, data)
    assert data["outputLimit"] > 0


def test_a_direction_running_at_the_entry_is_no_entry_start(monkeypatch):
    c, clock, feed = battery(monkeypatch)
    c._last_direction = "charge"
    data = charging(30)                           # quick charge left 30 W running
    feed.grid, feed.own = 80.0, -30.0
    cycle(c, data)
    assert data["outputLimit"] == 0
    clock.advance(10)
    cycle(c, data)                                # the charge ends
    clock.advance(10)
    feed.own = 0.0
    cycle(c, data)
    assert data["outputLimit"] == 0, "the change waits Start after"
