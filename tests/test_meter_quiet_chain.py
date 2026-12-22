"""The quiet time counts from the reading, through the whole chain (v1.9.12).

The quiet time, the floor and the stop count from the last valid meter reading.
In the first build of v1.9.12 they counted from the last cycle that still
accepted that reading. A reading stays valid until it is older than the quiet
limit, so with a meter read that hung everything came up to that limit late: no
floor in a gap of 6 s, the stop after 34 s instead of 30 s. These tests run
the real meter reading, with the meter's poll time frozen as in a hung read.
"""

from datetime import timedelta
from unittest.mock import MagicMock

from custom_components.zendure_restapi.const import (
    METER_HOLD_S,
    METER_SOURCE_ZENDURE,
    OPT_KEEP_READY,
    OPT_METER_SOURCE,
    RUN_FLOOR_W,
)

from .test_stop_below_deadband import battery, cycle, discharging

S = timedelta(seconds=1)


def hung(monkeypatch, every_s=1, keep=True):
    """A Zendure meter that delivered one reading at T and then hangs."""
    c, clock, feed = battery(monkeypatch, **{OPT_KEEP_READY: keep})
    del c._meter_power, c._meter_reading       # the real ones, on a meter object
    c.settings.values[OPT_METER_SOURCE] = METER_SOURCE_ZENDURE
    m = MagicMock()
    m.last_update_success = True
    m.updated_at = clock.now
    m.data = {"total_power": 0.0}
    m.update_interval = timedelta(seconds=every_s)
    c.meter = m
    feed.own = 1495.0
    return c, clock, m


def test_a_reading_accepted_late_still_counts_from_its_own_time(monkeypatch):
    c, clock, _ = hung(monkeypatch)
    clock.advance(2.9)
    data = discharging(1495)
    cycle(c, data)                              # 2.9 s old: still valid
    assert c._last_reading_at == clock.now - 2.9 * S


def test_poll_1_s_keep_on_the_floor_at_5_s(monkeypatch):
    c, clock, _ = hung(monkeypatch)
    data = discharging(1495)
    clock.advance(2.9)
    cycle(c, data)                              # the last cycle that accepts it
    for _ in range(2):                          # 3.9 s and 4.9 s: quiet
        clock.advance(1)
        cycle(c, data)
    assert data["outputLimit"] == 1495, "quiet: nothing written"
    clock.advance(0.1)
    cycle(c, data)                              # 5.0 s after the reading
    assert data["outputLimit"] == RUN_FLOOR_W, "a gap of 6 s gets the floor"


def test_poll_1_s_keep_off_the_stop_at_5_s(monkeypatch):
    c, clock, _ = hung(monkeypatch, keep=False)
    data = discharging(1495)
    clock.advance(2.9)
    cycle(c, data)
    clock.advance(2.0)
    cycle(c, data)                              # 4.9 s: quiet
    assert data["outputLimit"] == 1495
    clock.advance(0.1)
    cycle(c, data)                              # 5.0 s
    assert data["outputLimit"] == 0 and data["inputLimit"] == 0


def test_poll_1_s_the_stop_at_30_s(monkeypatch):
    c, clock, _ = hung(monkeypatch)
    data = discharging(1495)
    clock.advance(2.9)
    cycle(c, data)
    clock.advance(METER_HOLD_S - 2.9 - 0.1)
    cycle(c, data)                              # 29.9 s: the floor
    assert data["outputLimit"] == RUN_FLOOR_W
    clock.advance(0.1)
    cycle(c, data)                              # 30.0 s: the stop
    assert data["outputLimit"] == 0 and data["inputLimit"] == 0
    assert c._set_state.call_args.args[0] == "blocked"


def test_poll_10_s_valid_to_21_s_quiet_to_23_s_then_the_floor(monkeypatch):
    c, clock, _ = hung(monkeypatch, every_s=10)
    data = discharging(1495)
    clock.advance(21)
    cycle(c, data)                              # 21 s old: still valid
    assert c._last_reading_at == clock.now - 21 * S
    clock.advance(1.9)
    cycle(c, data)                              # 22.9 s: quiet
    assert data["outputLimit"] != RUN_FLOOR_W
    assert "meter quiet" in c._set_state.call_args.args[1]
    clock.advance(0.1)
    cycle(c, data)                              # 23.0 s: the floor
    assert data["outputLimit"] == RUN_FLOOR_W, "a gap of 26 s gets the floor"


def test_a_failed_poll_counts_from_the_reading_as_well(monkeypatch):
    c, clock, m = hung(monkeypatch)
    data = discharging(1495)
    clock.advance(1)
    cycle(c, data)
    m.last_update_success = False               # the poll fails 2 s after the reading
    clock.advance(1)
    cycle(c, data)
    clock.advance(3)
    cycle(c, data)                              # 5.0 s after the reading
    assert data["outputLimit"] == RUN_FLOOR_W
