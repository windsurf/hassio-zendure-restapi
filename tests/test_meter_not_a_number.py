"""NaN is no meter reading (v1.9.13).

`float("nan")` passes float(), and `abs(nan) > limit` is false, so a meter
that sent NaN counted as a valid reading and the loops steered on it. Now NaN
and infinity count as no reading, like any other invalid value: the quiet
time, then the floor, then the stop.
"""

import math
from datetime import timedelta
from unittest.mock import MagicMock

import pytest

from custom_components.zendure_restapi import controller as C
from custom_components.zendure_restapi.const import METER_SOURCE_ZENDURE, OPT_METER_SOURCE

from .test_stop_below_deadband import battery, cycle, discharging


@pytest.mark.parametrize("value", [float("nan"), "nan", float("inf"), "-inf"])
def test_not_a_number_is_none(value):
    assert C.ZendureController._checked(C.dt_util.utcnow(), value, 60) is None


def test_a_real_number_still_passes():
    assert C.ZendureController._checked(C.dt_util.utcnow(), "-120.5", 60) == -120.5


def test_nan_from_the_meter_goes_the_quiet_way(monkeypatch):
    c, clock, feed = battery(monkeypatch)
    del c._meter_power, c._meter_reading       # the real ones, on a meter object
    c.settings.values[OPT_METER_SOURCE] = METER_SOURCE_ZENDURE
    m = MagicMock()
    m.last_update_success = True
    m.updated_at = clock.now
    m.data = {"total_power": math.nan}
    m.update_interval = timedelta(seconds=1)
    c.meter = m
    assert c._meter_power() is None
    data = discharging(800)
    feed.own = 800.0
    c._last_reading_at = clock.now
    cycle(c, data)
    assert data["outputLimit"] == 800, "nothing written on NaN"
    assert "meter quiet" in c._set_state.call_args.args[1]
