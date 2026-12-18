"""A report fetched too soon after an own write keeps the own value (v1.9.6).

The device shows a new limit in its report only after some 2 to 3 s, and a
poll that was already on its way when the controller wrote comes back with the
value from before the write. Taken as is, a start then reads as nothing running:
a new wait begins and the trim loop stops for a whole poll interval. The own
written value stays until a report fetched 3 s or later after the write; the
rest of the report is taken as reported. A start or a turn gets one extra
report 3 s later, so it is confirmed without waiting for the next poll.
"""

import asyncio
from datetime import datetime, timedelta, timezone
from unittest.mock import MagicMock

from custom_components.zendure_restapi import controller as C
from custom_components.zendure_restapi import measure as M
from custom_components.zendure_restapi.const import CONFIRM_AFTER_S, REPORT_SETTLE_S
from custom_components.zendure_restapi.measure import BatteryMeasure

from .test_stop_below_deadband import battery, discharging

S = timedelta(seconds=1)


def report(c, clock, data, fetched_s):
    """A report arrives; its fetch began `fetched_s` seconds from now."""
    c.coordinator.data = data
    c.coordinator.fetch_started_at = clock.now + fetched_s * S
    c.keep_own_writes()
    return data


def stopped():
    return {"smartMode": 1, "inputLimit": 0, "outputLimit": 0, "acMode": C.AC_MODE_DISCHARGE,
            "electricLevel": 55, "acStatus": 0}


def test_the_window_and_the_echo_check_are_three_seconds():
    assert REPORT_SETTLE_S == 3 and CONFIRM_AFTER_S == 3
    assert M.ECHO_SETTLE == 3.0


def test_an_own_write_is_remembered(monkeypatch):
    c, clock, _ = battery(monkeypatch)
    c._written("outputLimit", 250, stopped())
    assert c._own_writes["outputLimit"] == (250, clock.now)


def test_a_report_already_on_its_way_keeps_the_written_limit(monkeypatch):
    c, clock, _ = battery(monkeypatch)
    c._written("outputLimit", 300, stopped())
    data = report(c, clock, stopped(), fetched_s=-0.5)
    assert data["outputLimit"] == 300
    assert c.measure.stale_reports == 1


def test_a_report_fetched_just_after_the_write_keeps_it_too(monkeypatch):
    c, clock, _ = battery(monkeypatch)
    c._written("outputLimit", 300, stopped())
    clock.advance(1)
    data = report(c, clock, stopped(), fetched_s=0)
    assert data["outputLimit"] == 300


def test_the_rest_of_the_report_stays_as_reported(monkeypatch):
    c, clock, _ = battery(monkeypatch)
    c._written("outputLimit", 300, stopped())
    fresh = stopped()
    fresh.update(electricLevel=54, acStatus=0)
    data = report(c, clock, fresh, fetched_s=-0.5)
    assert data["electricLevel"] == 54 and data["acStatus"] == 0


def test_a_report_three_seconds_after_the_write_is_taken_as_reported(monkeypatch):
    c, clock, _ = battery(monkeypatch)
    c._written("outputLimit", 300, stopped())
    clock.advance(3)
    data = report(c, clock, stopped(), fetched_s=0)
    assert data["outputLimit"] == 0, "the device did not keep it: seen now"
    assert c.measure.stale_reports == 0


def test_a_report_that_shows_the_write_counts_nothing(monkeypatch):
    c, clock, _ = battery(monkeypatch)
    c._written("outputLimit", 300, stopped())
    shown = stopped()
    shown["outputLimit"] = 300
    report(c, clock, shown, fetched_s=0.5)
    assert c.measure.stale_reports == 0


def test_a_start_is_not_idle_until_a_report_after_the_window(monkeypatch):
    c, clock, _ = battery(monkeypatch)
    data = discharging(300)
    c._direction_write_at = clock.now
    c.coordinator.fetch_started_at = clock.now + 1 * S
    assert c._is_idle(data, 0.0) is False, "the converter is still starting"
    c.coordinator.fetch_started_at = clock.now + 4 * S
    assert c._is_idle(data, 0.0) is True


def scheduled(monkeypatch, c):
    calls = []

    def fake_call_later(hass, delay, action):
        calls.append((delay, action))
        return lambda: None

    monkeypatch.setattr(C, "async_call_later", fake_call_later)
    c.coordinator.hass = MagicMock()
    c.coordinator.async_refresh = MagicMock(return_value="refresh")
    return calls


def test_a_start_asks_for_one_extra_report(monkeypatch):
    c, _, _ = battery(monkeypatch)
    calls = scheduled(monkeypatch, c)
    asyncio.run(c._write_direction(stopped(), C.AC_MODE_DISCHARGE, 300))
    assert [d for d, _ in calls] == [CONFIRM_AFTER_S]
    calls[0][1](None)
    c.coordinator.hass.async_create_task.assert_called_once_with("refresh")


def test_a_turn_asks_for_one_too(monkeypatch):
    c, _, _ = battery(monkeypatch)
    calls = scheduled(monkeypatch, c)
    asyncio.run(c._write_direction(discharging(30), C.AC_MODE_CHARGE, 30))
    assert len(calls) == 1


def test_a_trim_step_does_not(monkeypatch):
    c, _, _ = battery(monkeypatch)
    calls = scheduled(monkeypatch, c)
    asyncio.run(c._write_direction(discharging(300), C.AC_MODE_DISCHARGE, 400))
    assert calls == []


def test_never_two_extra_reports_at_once(monkeypatch):
    c, _, _ = battery(monkeypatch)
    calls = scheduled(monkeypatch, c)
    asyncio.run(c._write_direction(stopped(), C.AC_MODE_DISCHARGE, 300))
    asyncio.run(c._write_direction(discharging(300), C.AC_MODE_CHARGE, 30))
    assert len(calls) == 1


def test_no_extra_report_after_the_entry_unloaded(monkeypatch):
    c, _, _ = battery(monkeypatch)
    calls = scheduled(monkeypatch, c)
    asyncio.run(c._write_direction(stopped(), C.AC_MODE_DISCHARGE, 300))
    c._unloaded = True
    calls[0][1](None)
    c.coordinator.hass.async_create_task.assert_not_called()


NOW = datetime(2030, 1, 1, 12, 0, tzinfo=timezone.utc)


def test_the_time_until_a_report_shows_a_write_is_measured():
    m = BatteryMeasure()
    m.on_request(NOW, {"outputLimit": 300})
    m.check_echo(NOW + 2 * S, {"outputLimit": 300, "inputLimit": 0}, None)
    assert list(m.echo_delays) == [2.0]
    # Two bounds since v1.9.8: no report before it, so between 0 and 2 s.
    assert list(m.echo_windows) == [(0.0, 2.0)] and m.echo_delay == 1.0


def test_a_report_two_and_a_half_seconds_after_a_write_is_no_lost_write():
    m = BatteryMeasure()
    m.on_request(NOW, {"outputLimit": 300})
    m.check_echo(NOW + 2.5 * S, {"outputLimit": 200, "inputLimit": 0}, None)
    assert m.checked_writes == 0 and m.lost_writes == 0
    m.check_echo(NOW + 3.5 * S, {"outputLimit": 300, "inputLimit": 0}, None)
    assert m.checked_writes == 1 and m.lost_writes == 0


def test_a_write_still_missing_after_three_seconds_is_lost():
    m = BatteryMeasure()
    m.on_request(NOW, {"outputLimit": 300})
    m.check_echo(NOW + 3.5 * S, {"outputLimit": 200, "inputLimit": 0}, None)
    assert m.lost_writes == 1


def test_echo_delays_and_stale_reports_are_kept_over_a_restart():
    m = BatteryMeasure()
    m.on_request(NOW, {"outputLimit": 300})
    m.check_echo(NOW + 2 * S, {"outputLimit": 300}, None)
    m.on_stale_report()
    again = BatteryMeasure()
    again.load(m.to_dict())
    assert list(again.echo_delays) == [2.0] and again.stale_reports == 1
    assert list(again.echo_windows) == [(0.0, 2.0)]


def test_the_echo_delay_lies_between_the_last_report_without_and_the_first_with_it():
    m = BatteryMeasure()
    m.on_request(NOW, {"outputLimit": 300})
    m.check_echo(NOW + 1 * S, {"outputLimit": 200, "inputLimit": 0}, None)
    m.check_echo(NOW + 3 * S, {"outputLimit": 300, "inputLimit": 0}, None)
    assert list(m.echo_windows) == [(1.0, 3.0)]
    assert m.echo_delay == 2.0 and m.echo_delay_bounds == (1.0, 3.0)
