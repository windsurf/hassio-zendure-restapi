"""A quiet meter: first nothing, then the floor, then the stop (v1.9.12).

A Zendure P1 meter read every second can hang for a few seconds: a read still
running, or one that hangs until the request timeout, while the poll has not
yet failed. Until v1.9.11 its last value counted for up to 60 s, so the mode
loop could steer on a value seconds old (a charge raised from 375 W to 501 W on a
grid reading of 4 s before). Now a reading older than two of the meter's polls
plus a second is none, and without a reading the loops first write nothing,
then hold the floor, then stop; every time counts from the last valid reading.
"""

from datetime import timedelta
from unittest.mock import MagicMock

from custom_components.zendure_restapi.const import (
    METER_HOLD_S,
    OPT_KEEP_READY,
    METER_QUIET_EXTRA_S,
    METER_QUIET_MARGIN_S,
    METER_QUIET_POLLS,
    METER_SOURCE_ZENDURE,
    OPT_METER_SOURCE,
    RUN_FLOOR_W,
)

from .test_stop_below_deadband import battery, cycle, discharging

S = timedelta(seconds=1)


def meter(clock, age_s, power=120.0, every_s=1, ok=True):
    m = MagicMock()
    m.last_update_success = ok
    m.updated_at = clock.now - age_s * S
    m.data = {"total_power": power}
    m.update_interval = timedelta(seconds=every_s)
    return m


def test_the_quiet_limit_follows_the_poll_of_the_meter(monkeypatch):
    c, clock, _ = battery(monkeypatch)
    assert (METER_QUIET_POLLS, METER_QUIET_MARGIN_S, METER_QUIET_EXTRA_S) == (2, 1.0, 2.0)
    c.meter = meter(clock, 0)
    assert c._meter_quiet_s() == 3.0
    c.meter = meter(clock, 0, every_s=10)
    assert c._meter_quiet_s() == 21.0


def test_a_reading_older_than_the_limit_is_none(monkeypatch):
    c, clock, _ = battery(monkeypatch)
    c.meter = meter(clock, 2.5)
    assert c._zendure_power() == 120.0
    c.meter = meter(clock, 3.5)
    assert c._zendure_power() is None, "a read that hangs: the poll has not failed, the value is old"
    c.meter = meter(clock, 15, every_s=10)
    assert c._zendure_power() == 120.0, "a meter polled every 10 s is not quiet after 15 s"


def test_a_hung_read_writes_nothing(monkeypatch):
    """A mode cycle with the last reading 3.8 s old: no write on it."""
    c, clock, feed = battery(monkeypatch)
    c._last_reading_at = clock.now - 3.8 * S
    data = discharging(376)
    feed.grid, feed.own = None, 375.0
    cycle(c, data)
    assert data["outputLimit"] == 376, "nothing written"
    assert c._set_state.call_args.args[0] == "holding"
    assert "meter quiet for 3 s: limits kept" in c._set_state.call_args.args[1]
    day = c.measure.control.today
    assert day is None or day.meter_holds == 0, "the quiet time counts no hold"


def test_back_within_the_quiet_time_counts_as_quiet(monkeypatch):
    c, clock, feed = battery(monkeypatch)
    data = discharging(800)
    feed.grid, feed.own = None, 800.0
    cycle(c, data)
    clock.advance(3)
    feed.grid, feed.own = 0.0, 800.0
    cycle(c, data)
    day = c.measure.control.today
    assert (day.meter_quiet, day.meter_holds, day.meter_out_s) == (1, 0, 0.0)
    assert c._meter_lost_at is None and c._meter_held is False


def test_the_floor_counts_from_the_last_valid_reading(monkeypatch):
    c, clock, feed = battery(monkeypatch, **{OPT_KEEP_READY: True})
    c._last_reading_at = clock.now - 6 * S
    data = discharging(800)
    feed.grid, feed.own = None, 800.0
    cycle(c, data)
    assert data["outputLimit"] == RUN_FLOOR_W, "past the quiet time already: the floor at once"
    assert "no valid meter reading for 6 of 30 s" in c._set_state.call_args.args[1]
    assert c.measure.control.today.meter_holds == 1


def test_the_stop_counts_from_the_last_valid_reading(monkeypatch):
    c, clock, feed = battery(monkeypatch)
    c._last_reading_at = clock.now - (METER_HOLD_S + 1) * S
    data = discharging(800)
    feed.grid, feed.own = None, 800.0
    cycle(c, data)
    assert data["outputLimit"] == 0 and data["inputLimit"] == 0
    assert c._set_state.call_args.args[0] == "blocked"


def test_a_valid_reading_is_remembered(monkeypatch):
    c, clock, _ = battery(monkeypatch)
    del c._meter_power, c._meter_reading       # the real ones, on a meter object
    c.settings.values[OPT_METER_SOURCE] = METER_SOURCE_ZENDURE
    c.meter = meter(clock, 0.5)
    assert c._meter_power() == 120.0
    assert c._last_reading_at == clock.now - 0.5 * S, "the time of the reading, not of the cycle"


def test_the_counters_load_from_an_older_store():
    from custom_components.zendure_restapi.controlcost import CostDay

    assert CostDay.from_dict({"day": "2026-11-09"}).meter_quiet == 0
    assert "meter_quiet" in CostDay("2026-11-09").summary()
