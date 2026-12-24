"""Solar at the lower SOC bound: the output stays open at what the house asks
for while the device reports solar, so that solar reaches the house instead of
charging the pack while the house imports.

A battery with its own PV inputs at its floor delivers min(output limit,
solar), the surplus charges the pack, and the pack is not discharged. These
tests cover what the controller commands in that situation,
the safety net for a device that behaves otherwise, and - the larger half - the
cases in which nothing may change at all.
"""

import asyncio
from datetime import timedelta
from unittest.mock import MagicMock

from custom_components.zendure_restapi import const as K
from custom_components.zendure_restapi import controller as C
from custom_components.zendure_restapi.const import (
    PV_PASS_BAND_MARGIN_W,
    PV_PASS_DRAIN_FOR_S,
    PV_PASS_DRAIN_HOLD_S,
    PV_PASS_GAP_S,
    PV_PASS_MIN_W,
    PV_PASS_SETTLE_S,
    PV_PASS_STOP_W,
    SOC_PROTECT_DIRECT,
)

from .helpers import T0, make_controller, sent

FLOOR = 22  # minSoc in percent


class Settings:
    def __init__(self, **values):
        self.values = {
            K.OPT_OPERATION_MODE: K.MODE_SMART_MATCHING,
            K.OPT_STOP_CHARGE_BELOW: 50,
            K.OPT_STOP_DISCHARGE_BELOW: 50,
            K.OPT_STOP_AFTER: 30,
            K.OPT_START_AFTER: 30,
            K.OPT_START_DISCHARGE_AT: 5,
            K.OPT_START_CHARGE_AT: 5,
            K.OPT_DISCHARGE_BUFFER: 0,
            K.OPT_CHARGE_BUFFER: 0,
            K.OPT_MIN_DISCHARGE_POWER: 0,
            K.OPT_MIN_CHARGE_POWER: 0,
            K.OPT_MODE_THRESHOLD: 10,
            K.OPT_SOC_PROTECTION: K.SOC_PROTECT_OFF,
            K.OPT_TRIM_FACTOR: 50,
            K.OPT_METER_SOURCE: "external",
        }
        self.values.update(values)
        self.coordinated = False
        self.group = None

    def get(self, key, default=None):
        return self.values.get(key, default)

    def get_int(self, key):
        return int(self.values.get(key, 0))


class Clock:
    def __init__(self):
        self.now = T0

    def __call__(self):
        return self.now

    def advance(self, seconds):
        self.now += timedelta(seconds=seconds)


class Feed:
    """What the meter and the battery read on the next cycle."""

    grid = 0.0
    own = 0.0


def battery(monkeypatch, **values):
    """A battery with its own PV inputs, at its floor, in smart_matching."""
    c = make_controller(K.MODE_SMART_MATCHING)
    c.settings = Settings(**values)
    c.state = C.ControllerState()
    c._set_state = C.ZendureController._set_state.__get__(c)
    for name, value in {
        "_below_since": None, "_below_dir": None, "_stopped": None, "_stopped_mode": None,
        "_start_since": None, "_start_dir": None, "_start_wh": 0.0, "_start_last": None,
        "_trim_direction": None, "_pending": 0.0, "_hold": 0, "_resting": False,
        "_fast_write_at": None, "_aside_logged": False, "_idle_since": None,
        "_prev_grid": None, "_commanded": 0, "_idle_flag": False, "start_check": None,
        "waiting_for": None, "virtual": False, "_last_direction": "discharge",
        "_owns_limits": True, "_zero_once": False, "_empty_latch": False,
        "_full_latch": False, "_protecting": False, "_passing": None,
        "_pass_since": None, "_pass_drain": 0, "_pass_hold_until": None,
        "_rest_since": None, "_trim_busy": False, "_busy": False, "_trim_writes": 0,
        "_source_used": "test", "trace": MagicMock(),
    }.items():
        setattr(c, name, value)
    c.coordinator.fetch_started_at = None
    c.coordinator.pack_count = 1
    feed = Feed()
    c._claim_grid = lambda: None
    c._meter_power = lambda: feed.grid
    c._meter_reading = lambda: (feed.grid, "test")
    c._battery_power = lambda data: feed.own
    c._cap = lambda data, charging: 2400
    c._hold_cycles = lambda: 0
    c._stop_key = lambda: "test"

    async def no_guard(data, wanted):
        return False

    c._reverse_guard = no_guard
    clock = Clock()
    monkeypatch.setattr(C.dt_util, "utcnow", clock)
    monkeypatch.setattr(C, "_OPEN_LIMITS", set())
    return c, clock, feed


def cycle(c, data):
    asyncio.run(c._apply_smart(data, K.MODE_SMART_MATCHING))


def top(limit=0, solar=600, pack=0, exports=False, **over):
    """A report at the upper bound: the device refuses to charge the pack."""
    data = {
        "smartMode": 1,
        "inputLimit": 500,
        "outputLimit": limit,
        "acMode": K.AC_MODE_CHARGE,
        "socLimit": 1,
        "electricLevel": 100,
        "minSoc": FLOOR * 10,
        "socSet": 1000,
        "solarInputPower": solar,
        "gridReverse": 1 if exports else 2,
        "pack1.power": abs(pack),
        "pack1.state": 1 if pack < 0 else 2,
    }
    data.update(over)
    return data


def bound(limit=150, solar=111, soc=FLOOR, pack=0, **over):
    """A report at the lower bound: the device refuses to discharge the pack."""
    data = {
        "smartMode": 1,
        "inputLimit": 0,
        "outputLimit": limit,
        "acMode": K.AC_MODE_DISCHARGE,
        "socLimit": 2,
        "electricLevel": soc,
        "minSoc": FLOOR * 10,
        "socSet": 1000,
        "pack1.power": abs(pack),
        "pack1.state": 1 if pack < 0 else 2,
    }
    if solar is not None:
        data["solarInputPower"] = solar
    data.update(over)
    return data


# ── Passing the solar ────────────────────────────────────────────────────


def test_the_output_follows_the_house_instead_of_going_to_zero(monkeypatch):
    c, _clock, feed = battery(monkeypatch)
    data = bound(limit=150, solar=111)
    feed.grid, feed.own = 139.0, 111.0      # the house asks 250 W
    cycle(c, data)
    assert data["outputLimit"] == 250, "what the house asks, not zero"
    assert c.state.status == "passing" and "111 W of 111 W solar" in c.state.reason
    assert c._last_direction == "discharge" and c._passing == "lower"
    assert c._trim_direction is None, "the trim loop stays out of the pass-through"
    assert data["smartMode"] == 1


def test_the_status_reports_what_the_device_delivers(monkeypatch):
    """A device can keep its output shut with the limit open: the status then
    says nothing reaches the house, instead of repeating the limit."""
    c, _clock, feed = battery(monkeypatch)
    data = bound(limit=150, solar=200)
    feed.grid, feed.own = 250.0, 0.0        # the house asks 250 W, nothing comes
    cycle(c, data)
    assert c.state.status == "passing"
    assert "passing 0 W of 200 W solar" in c.state.reason


def test_no_ceiling_is_taken_from_the_reported_solar(monkeypatch):
    """At its floor the device reports as solar what it passes. A ceiling
    under that reading pushes the next reading down, report by report. At its own
    floor the device delivers no more than the solar whatever it is asked, so
    the house demand decides."""
    c, clock, feed = battery(monkeypatch)
    data = bound(limit=150, solar=111)
    feed.grid, feed.own = 250.0, 0.0        # the house asks 250 W, solar is 111
    cycle(c, data)
    assert data["outputLimit"] == 250
    # The reading follows the output: it does not pull the limit down.
    for solar in (77, 54, 38, 26):
        clock.advance(10)
        data["solarInputPower"] = solar
        cycle(c, data)
        assert data["outputLimit"] == 250, f"{solar} W reported, the house still asks 250 W"


def test_above_the_device_floor_the_output_stays_under_the_solar(monkeypatch):
    """One point above its floor the device serves a demand from the pack, so
    between the floor and the point where discharging opens again the output
    is held a margin under the reported solar: the house gets the solar, the
    pack keeps charging with the rest."""
    c, _clock, feed = battery(monkeypatch)
    c._empty_latch = True                   # held empty past the device's flag
    data = bound(limit=150, solar=400, soc=FLOOR + 2, socLimit=0)
    feed.grid, feed.own = 200.0, 400.0      # the house asks 600 W
    cycle(c, data)
    assert data["outputLimit"] == 400 - PV_PASS_BAND_MARGIN_W
    assert c._passing == "lower" and c.state.status == "passing"


def test_a_pass_through_report_does_not_move_the_ceiling(monkeypatch):
    """While the device passes its PV straight to the output it reports as
    solar what it passes. Taken as a new reading, the ceiling followed the
    output down, the next real reading lifted it again, and the limit jumped
    every report."""
    c, clock, feed = battery(monkeypatch)
    c._empty_latch = True
    data = bound(limit=150, solar=110, soc=FLOOR + 2, socLimit=0, **{"pass": 0})
    feed.grid, feed.own = 150.0, 0.0       # the house asks 150 W
    cycle(c, data)
    ceiling = 110 - PV_PASS_BAND_MARGIN_W
    assert data["outputLimit"] == ceiling
    for _ in range(6):
        clock.advance(10)
        # Pass-through: the reported solar is what leaves the output.
        data.update({"pass": 2, "solarInputPower": data["outputLimit"]})
        feed.grid, feed.own = 150.0 - data["outputLimit"], float(data["outputLimit"])
        cycle(c, data)
        assert data["outputLimit"] == ceiling, "a clipped reading must not lower it"
        clock.advance(10)
        data.update({"pass": 0, "solarInputPower": 110})
        cycle(c, data)
        assert data["outputLimit"] == ceiling
    assert c._passing == "lower"


def test_a_real_drop_in_the_solar_still_lowers_the_ceiling(monkeypatch):
    c, clock, feed = battery(monkeypatch)
    c._empty_latch = True
    data = bound(limit=150, solar=200, soc=FLOOR + 2, socLimit=0, **{"pass": 0})
    feed.grid, feed.own = 300.0, 0.0
    cycle(c, data)
    assert data["outputLimit"] == 200 - PV_PASS_BAND_MARGIN_W
    clock.advance(10)
    data.update({"pass": 0, "solarInputPower": 120})
    feed.grid, feed.own = 130.0, 170.0
    cycle(c, data)
    assert data["outputLimit"] == 120 - PV_PASS_BAND_MARGIN_W


def test_the_safety_net_ignores_a_wrapped_pack_reading(monkeypatch):
    c, _clock, _feed = battery(monkeypatch)
    data = bound(limit=150, solar=113, **{"pack1.power": 65536 - 49, "pack1.state": 2})
    pack, _state = c._pack_power(data)
    assert pack == 49


def test_a_running_pass_through_rides_out_a_dip(monkeypatch):
    """With the reported solar hovering around the start value, a single value
    switches the output off and on with every cloud. Under the start value but
    above the stop value it keeps
    running, with the output still open."""
    c, clock, feed = battery(monkeypatch)
    data = bound(limit=150, solar=111)
    feed.grid, feed.own = 139.0, 111.0
    cycle(c, data)
    assert c._passing == "lower"
    for solar in (45, 35, 25, PV_PASS_STOP_W):
        clock.advance(10)
        data["solarInputPower"] = solar
        cycle(c, data)
        assert c.state.status == "passing", f"{solar} W is a dip, not the end"
        assert data["outputLimit"] > 0, "the output, and the relay, stay open"
        assert c._passing == "lower"


def test_it_lets_go_when_the_solar_stays_under_the_stop_value(monkeypatch):
    c, clock, feed = battery(monkeypatch)
    data = bound(limit=150, solar=111)
    feed.grid, feed.own = 139.0, 111.0
    cycle(c, data)
    clock.advance(10)
    data["solarInputPower"] = PV_PASS_STOP_W - 1
    cycle(c, data)
    assert c._passing == "lower", "one report under the stop value is a gap"
    clock.advance(PV_PASS_GAP_S)
    cycle(c, data)
    assert data["outputLimit"] == 0 and c.state.status == "released"
    assert c._passing is None and c._pass_low_since is None


def test_the_device_closing_its_output_for_a_few_seconds_is_ridden_out(monkeypatch):
    """Now and then the device reports no solar and closes its output by
    itself for a few seconds, and then resumes. Letting go on it adds a write
    to zero, a restart and a pack draw each time."""
    c, clock, feed = battery(monkeypatch)
    data = bound(limit=150, solar=81)
    feed.grid, feed.own = 82.0, 81.0
    cycle(c, data)
    limit = data["outputLimit"]
    assert c._passing == "lower" and limit > 0
    for _ in range(3):                        # three reports, two seconds apart
        clock.advance(2)
        data["solarInputPower"] = 0
        feed.grid, feed.own = 163.0, 0.0      # the device delivers nothing meanwhile
        cycle(c, data)
        assert c.state.status == "passing" and data["outputLimit"] > 0
    clock.advance(2)
    data["solarInputPower"] = 79
    feed.grid, feed.own = 84.0, 79.0
    cycle(c, data)
    assert c.state.status == "passing" and c._pass_low_since is None
    assert c._hold == 0, "no direction change, so nothing to settle"


def test_a_device_that_does_not_report_solar_is_untouched(monkeypatch):
    c, clock, feed = battery(monkeypatch)
    data = bound(limit=150, solar=None)     # no solarInputPower at all
    feed.grid, feed.own = 139.0, 111.0
    cycle(c, data)
    assert data["outputLimit"] == 0 and c.state.status == "released"
    clock.advance(10)
    cycle(c, data)
    assert len(sent(c)) == 1, "one request, and nothing on top of it"


def test_under_the_device_floor_there_is_no_pass_through(monkeypatch):
    c, _clock, feed = battery(monkeypatch)
    data = bound(limit=150, solar=600, soc=FLOOR - 1)
    feed.grid, feed.own = 1800.0, 600.0
    cycle(c, data)
    assert data["outputLimit"] == 0, "first back to the floor, then pass solar"
    assert c._passing is None


def test_the_trim_loop_writes_nothing_while_passing(monkeypatch):
    c, _clock, feed = battery(monkeypatch)
    data = bound(limit=150, solar=111)
    feed.grid, feed.own = 139.0, 111.0
    cycle(c, data)
    before = len(sent(c))
    c.coordinator.data = data
    feed.grid = 239.0                        # the house takes 100 W more
    c._trim_direction = "discharge"          # even if something enabled it
    asyncio.run(c.async_trim())
    assert len(sent(c)) == before, "the bound closes the trim loop"
    assert c._trim_writes == 0


def test_the_pack_is_not_judged_while_the_device_settles(monkeypatch):
    c, clock, feed = battery(monkeypatch)
    data = bound(limit=150, solar=400, pack=0)
    feed.grid, feed.own = 200.0, 400.0
    cycle(c, data)
    # Two reports right after the bound, the pack still settling.
    for pack in (515, 54):
        clock.advance(10)
        data["pack1.power"], data["pack1.state"] = pack, 2
        cycle(c, data)
        assert c.state.status == "passing", "settling is not discharging"
    assert data["outputLimit"] > 0 and c._pass_hold_until is None


def test_a_pack_that_keeps_discharging_stands_the_pass_through_down(monkeypatch):
    c, clock, feed = battery(monkeypatch)
    data = bound(limit=150, solar=400, pack=0)
    feed.grid, feed.own = 200.0, 400.0
    cycle(c, data)
    clock.advance(PV_PASS_SETTLE_S + 10)
    data["pack1.power"], data["pack1.state"] = 60, 2
    cycle(c, data)
    assert c.state.status == "passing", "one report is not enough"
    clock.advance(10)
    cycle(c, data)
    assert c.state.status == "passing", "two reports ten seconds apart are not enough either"
    clock.advance(PV_PASS_DRAIN_FOR_S - 10)
    cycle(c, data)
    assert data["outputLimit"] == 0 and c._pass_hold_until is not None
    # It stays off while the stand-down runs, solar or no solar.
    clock.advance(10)
    data["pack1.power"], data["pack1.state"] = 0, 2
    cycle(c, data)
    assert data["outputLimit"] == 0 and c._passing is None
    # And it tries again when that time is over; the start gate runs first,
    # as it does for any direction that stopped.
    clock.advance(PV_PASS_DRAIN_HOLD_S)
    for _ in range(6):
        cycle(c, data)
        if data["outputLimit"] > 0:
            break
        clock.advance(10)
    assert data["outputLimit"] > 0 and c._passing == "lower"


def test_a_battery_in_a_cluster_does_not_pass_solar(monkeypatch):
    c, _clock, feed = battery(monkeypatch)
    c.settings.coordinated = True
    group = MagicMock()
    group.get_int.return_value = 300          # Concentrate below, as a cluster has it
    c.settings.group = group
    c.settings.group_name = "the cluster"
    c.settings.role = "primary"
    data = bound(limit=150, solar=600)
    feed.grid, feed.own = 100.0, 400.0
    cycle(c, data)
    assert data["outputLimit"] == 0, "the cluster distributes on the bounds"
    assert c.state.status == "released" and c._passing is None


def test_the_output_opens_without_waiting_when_there_is_solar(monkeypatch):
    c, _clock, feed = battery(monkeypatch)
    c._last_direction = "none"
    c._owns_limits = False
    data = top(limit=0, solar=680, exports=False, inputLimit=0, acMode=K.AC_MODE_DISCHARGE)
    feed.grid, feed.own = 400.0, 0.0        # the house asks 400 W
    cycle(c, data)
    assert data["outputLimit"] == 300, "started at once, undershooting by a quarter"
    assert c._start_since is None, "the start gate is skipped while solar is clipped"


def test_without_solar_the_upper_bound_still_waits(monkeypatch):
    """Without solar, now or a moment ago, the upper bound gives no reason to
    skip Start after: the start waits exactly as before."""
    c, _clock, _feed = battery(monkeypatch)
    data = top(limit=0, solar=0, exports=False, inputLimit=0, acMode=K.AC_MODE_DISCHARGE)
    assert c._top_pass(data, True, True) is False
    assert c._top_pass(top(solar=600), True, True) is True
    assert c._top_pass(top(solar=600), False, True) is False, "not full"
    assert c._top_pass(top(solar=600), True, False) is False, "discharging not allowed"


def test_the_memory_runs_out(monkeypatch):
    c, clock, feed = battery(monkeypatch)
    c._last_direction = "none"
    c._owns_limits = False
    c._solar_seen_at = clock.now - timedelta(seconds=C.PV_PASS_SEEN_S + 1)
    data = top(limit=0, solar=0, exports=True, inputLimit=0,
               acMode=K.AC_MODE_DISCHARGE)
    feed.grid, feed.own = -10.0, 0.0
    cycle(c, data)
    assert data["outputLimit"] == 0, "the sun is gone, stop trying"


def test_the_fields_exist_without_init(monkeypatch):
    c = C.ZendureController.__new__(C.ZendureController)
    assert c._passing is None and c._pass_since is None
    assert c._pass_drain == 0 and c._pass_hold_until is None
    assert c._pass_drain_since is None
    assert c._pass_low_since is None
