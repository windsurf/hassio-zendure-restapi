"""The Start after clock and a running direction (v1.9.0).

Until v1.8.9 the clock was kept only while nothing ran, once per mode cycle,
and a running direction under the deadband gave way as soon as the grid asked
5 W the other way. Two things followed: a peak met while charging left its
start time standing, so minutes later one sample past the threshold started
or reversed the battery at once; and a small limit stood unbalanced, its stop
rule and trim loop off, while the start logic waited for 70 W. Now the clock
is kept on every reading whatever runs, and a running direction is balanced
until it ends the usual way.
"""

import asyncio

from custom_components.zendure_restapi import controller as C

from .test_stop_below import controller, run
from .test_stop_below_deadband import battery, charging, cycle, discharging


def tick(c, data):
    """One meter sample between two mode cycles."""
    c.coordinator.data = data
    c._tick_start_clock()


def reasons(c):
    return [call.args[1] for call in c._set_state.call_args_list if len(call.args) > 1]


def test_a_peak_while_charging_leaves_no_clock_behind(monkeypatch):
    c, clock, feed = battery(monkeypatch)
    c._last_direction = "charge"
    data = charging(400)
    feed.grid, feed.own = 2000.0, -400.0          # a kettle while the sun charges
    cycle(c, data)
    assert c._start_dir == "discharge", "the wait runs while a direction runs"
    for _ in range(9):
        clock.advance(1)
        tick(c, data)
    clock.advance(1)
    feed.grid = 0.0                               # the kettle is done after 10 s
    tick(c, data)
    skipped = c.measure.switching["skipped"]
    assert c.measure.skipped_peaks == 1 and skipped["longest_s_today"] == 10.0
    assert c._start_since is None
    # five minutes of charging later, quietly at 30 W, one sample asks 80 W
    clock.advance(300)
    data = charging(400)
    feed.grid, feed.own = 0.0, -400.0
    cycle(c, data)
    clock.advance(10)
    data = charging(30)
    feed.grid, feed.own = 0.0, -30.0
    cycle(c, data)
    clock.advance(10)
    feed.grid = 80.0
    cycle(c, data)
    assert data["outputLimit"] == 0, "no discharge on a single sample"
    assert c._start_waited("discharge") == 0.0, "the wait starts now, not five minutes ago"


def test_a_quiet_charge_under_import_is_balanced_and_ends(monkeypatch):
    c, clock, feed = battery(monkeypatch)
    c._last_direction = "charge"
    data = charging(30)
    feed.grid, feed.own = 40.0, -30.0
    for _ in range(2):
        cycle(c, data)
        clock.advance(10)
    assert data["inputLimit"] == 0, "ended within two cycles, not left at 30 W"
    assert not any("waits" in r for r in reasons(c)), "no start wait while it ran"


def test_a_quiet_discharge_under_export_is_balanced_and_ends(monkeypatch):
    c, clock, feed = battery(monkeypatch)
    data = discharging(48)
    feed.grid, feed.own = -60.0, 48.0
    for _ in range(2):
        cycle(c, data)
        clock.advance(10)
    assert data["outputLimit"] == 0, "ended within two cycles, not left at 48 W into the grid"
    assert not any("waits" in r for r in reasons(c))


def test_a_quiet_charge_gives_way_only_after_start_after(monkeypatch):
    c, clock, feed = battery(monkeypatch)
    c._last_direction = "charge"
    data = charging(30)
    feed.grid, feed.own = 80.0, -30.0             # sunset: the house asks 80 W
    cycle(c, data)
    for second in range(1, 31):
        clock.advance(1)
        if data["inputLimit"] == 0:
            feed.own = 0.0
        tick(c, data)
        if second % 10 == 0:
            cycle(c, data)
        if second == 20:
            assert data["inputLimit"] == 0 and data["outputLimit"] == 0, "ended, still waiting"
    assert data["acMode"] == C.AC_MODE_DISCHARGE and data["outputLimit"] > 0, "after 30 s"


def test_one_sample_under_the_threshold_starts_the_wait_again(monkeypatch):
    c, clock = controller(monkeypatch)
    for _ in range(25):
        assert run(c._hold_start(800, C.MODE_SMART_MATCHING, 5, -5, True, True)) is True
        clock.advance(1)
    assert run(c._hold_start(3, C.MODE_SMART_MATCHING, 5, -5, True, True)) is False
    clock.advance(1)
    for _ in range(25):
        assert run(c._hold_start(800, C.MODE_SMART_MATCHING, 5, -5, True, True)) is True
        clock.advance(1)
    assert c.measure.skipped_peaks == 1
    assert c.measure.switching["skipped"]["longest_s_today"] == 25.0


def test_a_wait_under_500_w_is_no_skipped_peak(monkeypatch):
    # Kept on every reading, a wait ends at every dip: a grid hovering around
    # the start threshold is no peak, a kettle is.
    c, clock = controller(monkeypatch)
    for demand in (400, 3, 120, 3, 450, 3):
        run(c._hold_start(demand, C.MODE_SMART_MATCHING, 5, -5, True, True))
        clock.advance(5)
    assert c.measure.skipped_peaks == 0
    run(c._hold_start(2200, C.MODE_SMART_MATCHING, 5, -5, True, True))
    clock.advance(5)
    run(c._hold_start(2200, C.MODE_SMART_MATCHING, 5, -5, True, True))
    clock.advance(5)
    run(c._hold_start(3, C.MODE_SMART_MATCHING, 5, -5, True, True))
    assert c.measure.skipped_peaks == 1


def test_a_single_reading_is_no_skipped_peak(monkeypatch):
    # Right after a peak the meter can lag a sample behind the battery and
    # show its export for one reading: no peak.
    c, clock = controller(monkeypatch)
    run(c._hold_start(2041, C.MODE_SMART_MATCHING, 5, -5, True, True))
    clock.advance(10)
    run(c._hold_start(3, C.MODE_SMART_MATCHING, 5, -5, True, True))
    assert c.measure.skipped_peaks == 0


def trim_sample(c, data):
    c._source_used = c._trim_source = "test"
    c._trim_writes = getattr(c, "_trim_writes", 0)
    c.coordinator.data = data
    asyncio.run(c._trim())


def test_the_start_comes_on_the_sample_the_wait_is_over(monkeypatch):
    from unittest.mock import AsyncMock

    c, clock, feed = battery(monkeypatch)
    c._last_direction = "none"
    data = {"smartMode": 1, "inputLimit": 0, "outputLimit": 0, "acMode": C.AC_MODE_CHARGE}
    feed.grid, feed.own = 3.0, 0.0
    cycle(c, data)                                # entering the mode, nothing asked
    clock.advance(1)
    feed.grid = 2200.0                            # a jump: Start after holds it
    cycle(c, data)                                # the wait starts with this cycle
    c.async_run = AsyncMock()
    for second in range(1, 36):
        clock.advance(1)
        trim_sample(c, data)
        if second < 30:
            assert c.async_run.await_count == 0, f"still waiting at {second} s"
    assert c.async_run.await_count == 1, "at 30 s, once, not at the next mode cycle"


def test_start_after_zero_starts_on_the_first_sample(monkeypatch):
    from unittest.mock import AsyncMock

    c, clock, feed = battery(monkeypatch, **{C.OPT_START_AFTER: 0})
    c._last_direction = "none"
    data = {"smartMode": 1, "inputLimit": 0, "outputLimit": 0, "acMode": C.AC_MODE_CHARGE}
    feed.grid, feed.own = 3.0, 0.0
    cycle(c, data)
    c.async_run = AsyncMock()
    feed.grid = 400.0
    clock.advance(1)
    trim_sample(c, data)
    assert c.async_run.await_count == 1


def test_no_start_on_a_sample_while_a_direction_runs(monkeypatch):
    from unittest.mock import AsyncMock

    c, clock, feed = battery(monkeypatch)
    c._last_direction = "charge"
    data = charging(400)
    feed.grid, feed.own = 2000.0, -400.0
    cycle(c, data)
    c.async_run = AsyncMock()
    for _ in range(40):
        clock.advance(1)
        trim_sample(c, data)
    assert c.async_run.await_count == 0, "the running direction ends first, in the mode loop"


def test_a_meter_without_a_reading_clears_the_clock(monkeypatch):
    c, clock, feed = battery(monkeypatch)
    c._last_direction = "none"
    data = {"smartMode": 1, "inputLimit": 0, "outputLimit": 0, "acMode": C.AC_MODE_CHARGE}
    feed.grid, feed.own = 3.0, 0.0
    cycle(c, data)                                # entering the mode, nothing asked
    clock.advance(1)
    feed.grid = 400.0
    cycle(c, data)
    assert c._start_dir == "discharge"
    c._meter_power = lambda: None
    clock.advance(1)
    tick(c, data)
    assert c._start_since is None and c.measure.skipped_peaks == 0


def test_the_clock_is_kept_only_while_a_smart_mode_steers(monkeypatch):
    c, clock, feed = battery(monkeypatch)
    c._last_direction = "none"
    data = {"smartMode": 1, "inputLimit": 0, "outputLimit": 0, "acMode": C.AC_MODE_CHARGE}
    feed.grid, feed.own = 3.0, 0.0
    cycle(c, data)                                # entering the mode, nothing asked
    clock.advance(1)
    feed.grid = 400.0
    cycle(c, data)
    assert c._start_dir == "discharge"
    c._smart_active = False                       # as _run says before any other mode
    clock.advance(1)
    tick(c, data)
    assert c._start_since is None and c.measure.skipped_peaks == 0


def test_in_smart_charge_only_a_quiet_charge_ends_and_nothing_waits(monkeypatch):
    c, clock, feed = battery(monkeypatch, **{C.OPT_OPERATION_MODE: C.MODE_SMART_CHARGE})
    c._last_direction = "charge"
    data = charging(30)
    feed.grid, feed.own = 80.0, -30.0
    for _ in range(4):
        asyncio.run(c._apply_smart(data, C.MODE_SMART_CHARGE))
        tick(c, data)
        clock.advance(10)
    assert data["inputLimit"] == 0 and data["outputLimit"] == 0
    assert c._start_dir is None, "discharging is not allowed, so nothing waits"
