"""Only a jump waits Start after (v1.9.2), with the window and a minimum as settings (v1.9.3).

Start after holds a peak that has just begun off the battery: a kettle or a
coffee machine asks 1.4 to 2.2 kW within a second and is over before the
battery would deliver. A demand without such a jump is no peak (sunset, a base
load that grows): from standstill it starts after Soft start after (10 s by
default) instead of Start after, provided it stayed at least Soft start above
(100 W) all the while. A small surplus of a cloudy afternoon would only start a
run that stops again. A change from a direction that still ran waits Start
after as before; Soft start after 0 turns the soft start off.
"""

from custom_components.zendure_restapi import controller as C
from custom_components.zendure_restapi.const import (
    DEFAULTS,
    OPT_SOFT_START_ABOVE,
    OPT_SOFT_START_AFTER,
)

from .test_stop_below import controller, run
from .test_stop_below_deadband import battery, cycle

HOLD = (C.MODE_SMART_MATCHING, 5, -5, True, True)
# A short window without a minimum, to test the window and the jump on their own.
FAST = {OPT_SOFT_START_AFTER: 3, OPT_SOFT_START_ABOVE: 0}


def hold(c, grid):
    return run(c._hold_start(grid, *HOLD))


def test_the_defaults_are_ten_seconds_from_a_hundred_watts():
    assert DEFAULTS[OPT_SOFT_START_AFTER] == 10 and DEFAULTS[OPT_SOFT_START_ABOVE] == 100


def test_a_demand_without_a_jump_starts_after_the_window(monkeypatch):
    # sunset: the house asks a little more every second
    c, clock = controller(monkeypatch, **FAST)
    for second, demand in enumerate((90, 120, 160)):
        assert hold(c, demand) is True, f"still waiting at {second} s"
        clock.advance(1)
    assert hold(c, 200) is False, "starts after 3 s, not after Start after"
    assert c.measure.skipped_peaks == 0


def test_by_default_a_steady_demand_starts_after_ten_seconds(monkeypatch):
    c, clock = controller(monkeypatch)
    for second in range(10):
        assert hold(c, 250) is True, f"still waiting at {second} s"
        clock.advance(1)
    assert hold(c, 250) is False, "starts after 10 s"


def test_a_small_demand_waits_start_after(monkeypatch):
    # a cloudy afternoon: 80 W of surplus is under Soft start above
    c, clock = controller(monkeypatch)
    for second in range(30):
        assert hold(c, 80) is True, f"still waiting at {second} s"
        clock.advance(1)
    assert hold(c, 80) is False, "after Start after, as before"


def test_one_reading_under_the_minimum_is_enough_to_wait(monkeypatch):
    c, clock = controller(monkeypatch)
    for demand in (250, 250, 90, 250, 250, 250, 250, 250, 250, 250):
        assert hold(c, demand) is True
        clock.advance(1)
    assert hold(c, 250) is True, "the wait dipped to 90 W: no soft start"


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


def test_a_jump_within_the_window_waits_start_after(monkeypatch):
    c, clock = controller(monkeypatch, **FAST)
    assert hold(c, 300) is True
    clock.advance(2)
    assert hold(c, 1000) is True                  # a jump at 2 s
    clock.advance(2)
    assert hold(c, 1000) is True, "no soft start after a jump"
    clock.advance(26)
    assert hold(c, 1000) is False


def test_a_jump_after_the_window_comes_after_the_start(monkeypatch):
    c, clock = controller(monkeypatch, **FAST)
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


def test_soft_start_after_zero_turns_it_off(monkeypatch):
    c, clock = controller(monkeypatch, **{OPT_SOFT_START_AFTER: 0})
    for second in range(30):
        assert hold(c, 400) is True, f"still waiting at {second} s"
        clock.advance(1)
    assert hold(c, 400) is False, "every start waits Start after"


def test_a_change_from_a_running_direction_waits_start_after(monkeypatch):
    c, clock, feed = battery(monkeypatch, **FAST)
    c._last_direction = "charge"
    data = {"smartMode": 1, "inputLimit": 30, "outputLimit": 0, "acMode": C.AC_MODE_CHARGE}
    feed.grid, feed.own = 80.0, -30.0             # sunset: a quiet charge, the house asks 80 W
    cycle(c, data)
    assert c._start_dir == "discharge" and not c._start_quiet
    assert c._start_needed("discharge") == 30.0, "a change, not a start from standstill"


def test_the_soft_start_comes_on_the_sample(monkeypatch):
    from unittest.mock import AsyncMock

    from .test_start_clock import trim_sample

    c, clock, feed = battery(monkeypatch, **FAST)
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
    assert c._set_state.call_args.args[1].endswith("for 1 of 10 s")
    c2, clock2 = controller(monkeypatch)
    hold(c2, 2200)
    clock2.advance(1)
    hold(c2, 2200)
    assert c2._set_state.call_args.args[1].endswith("for 1 of 30 s")


def test_after_a_stop_of_its_own_the_status_names_both_times(monkeypatch):
    c, _ = controller(monkeypatch, **{C.OPT_STOP_DISCHARGE_BELOW: 100})
    c._stopped, c._stopped_mode = "discharge", C.MODE_SMART_MATCHING
    assert hold(c, 80) is True
    assert c._set_state.call_args.args[1].endswith(
        "starts again above 120 W for 30 s, 10 s from 100 W without a jump"
    )
