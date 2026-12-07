"""Only a jump waits Start after (v1.9.2).

Start after holds a peak that has just begun off the battery: a kettle or a
coffee machine asks 1.4 to 2.2 kW within a second and is over before the
battery would deliver. A demand that stays under 500 W in its first three
seconds is no such peak (sunset, a cloud, a fridge, a base load that grows):
from standstill it now starts after those seconds. A jump of 500 W or more in
them waits Start after as before, and so does a change from a direction that
still ran.
"""

from custom_components.zendure_restapi import controller as C
from custom_components.zendure_restapi.const import SOFT_START_S

from .test_stop_below import controller, run
from .test_stop_below_deadband import battery, cycle

HOLD = (C.MODE_SMART_MATCHING, 5, -5, True, True)


def hold(c, grid):
    return run(c._hold_start(grid, *HOLD))


def test_a_demand_without_a_jump_starts_after_three_seconds(monkeypatch):
    # sunset: the house asks a little more every second
    c, clock = controller(monkeypatch)
    for second, demand in enumerate((90, 120, 160)):
        assert hold(c, demand) is True, f"still waiting at {second} s"
        clock.advance(1)
    assert SOFT_START_S == 3
    assert hold(c, 200) is False, "starts after 3 s, not after Start after"
    assert c.measure.skipped_peaks == 0


def test_a_kettle_from_standstill_waits_and_is_a_skipped_peak(monkeypatch):
    c, clock = controller(monkeypatch)
    for _ in range(10):
        assert hold(c, 2200) is True
        clock.advance(1)
    assert hold(c, 3) is False                    # the kettle is done after 10 s
    assert c.measure.skipped_peaks == 1


def test_an_oven_that_stays_starts_after_start_after(monkeypatch):
    c, clock = controller(monkeypatch)
    for _ in range(30):
        assert hold(c, 2000) is True
        clock.advance(1)
    assert hold(c, 2000) is False


def test_a_jump_within_the_first_seconds_waits_start_after(monkeypatch):
    c, clock = controller(monkeypatch)
    assert hold(c, 300) is True
    clock.advance(2)
    assert hold(c, 1000) is True                  # a jump at 2 s
    clock.advance(2)
    assert hold(c, 1000) is True, "no soft start after a jump"
    clock.advance(26)
    assert hold(c, 1000) is False


def test_a_jump_after_the_first_seconds_comes_after_the_start(monkeypatch):
    c, clock = controller(monkeypatch)
    assert hold(c, 300) is True
    clock.advance(3)
    assert hold(c, 1000) is False, "the soft start is due at 3 s; a jump now changes nothing"


def test_a_short_start_after_stays_the_limit(monkeypatch):
    c, clock = controller(monkeypatch, **{C.OPT_START_AFTER: 2})
    assert hold(c, 300) is True
    clock.advance(2)
    assert hold(c, 300) is False, "never longer than Start after"


def test_start_after_zero_starts_at_once_as_before(monkeypatch):
    c, _ = controller(monkeypatch, **{C.OPT_START_AFTER: 0})
    assert hold(c, 300) is False


def test_a_change_from_a_running_direction_waits_start_after(monkeypatch):
    c, clock, feed = battery(monkeypatch)
    c._last_direction = "charge"
    data = {"smartMode": 1, "inputLimit": 30, "outputLimit": 0, "acMode": C.AC_MODE_CHARGE}
    feed.grid, feed.own = 80.0, -30.0             # sunset: a quiet charge, the house asks 80 W
    cycle(c, data)
    assert c._start_dir == "discharge" and not c._start_quiet
    assert c._start_needed("discharge") == 30.0, "a change, not a start from standstill"


def test_the_soft_start_comes_on_the_sample(monkeypatch):
    from unittest.mock import AsyncMock

    from .test_start_clock import trim_sample

    c, clock, feed = battery(monkeypatch)
    c._last_direction = "none"
    data = {"smartMode": 1, "inputLimit": 0, "outputLimit": 0, "acMode": C.AC_MODE_CHARGE}
    feed.grid, feed.own = 3.0, 0.0
    cycle(c, data)                                # entering the mode, nothing asked
    clock.advance(1)
    feed.grid = 200.0
    cycle(c, data)                                # the wait starts with this cycle
    c.async_run = AsyncMock()
    for second in range(1, 6):
        clock.advance(1)
        trim_sample(c, data)
        if second < 3:
            assert c.async_run.await_count == 0, f"still waiting at {second} s"
    assert c.async_run.await_count == 1, "at 3 s, once"


def test_the_status_shows_the_time_that_applies(monkeypatch):
    c, clock = controller(monkeypatch)
    hold(c, 200)
    clock.advance(1)
    hold(c, 200)
    assert c._set_state.call_args.args[1].endswith("for 1 of 3 s")
    c2, clock2 = controller(monkeypatch)
    hold(c2, 2200)
    clock2.advance(1)
    hold(c2, 2200)
    assert c2._set_state.call_args.args[1].endswith("for 1 of 30 s")

