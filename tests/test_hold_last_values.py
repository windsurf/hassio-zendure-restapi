"""A short gap keeps the last values (v1.9.13).

A failed poll made every entity of the battery and of a Zendure meter
unavailable at once, until the next poll that worked. Now the entities keep
their last values until the hold time after the last successful poll (one
minute, or two polls and a second when the poll is slower), and only then
show unavailable. Only the entities are told when that time is over: the
control loops listen on the same coordinator and must not run another round
on data that old.
"""

import asyncio
from datetime import timedelta
from unittest.mock import MagicMock

import pytest

from custom_components.zendure_restapi import coordinator as CO
from custom_components.zendure_restapi.api import ZendureApiError
from custom_components.zendure_restapi.entity import entity_shows_values
from homeassistant.helpers.update_coordinator import UpdateFailed

from .helpers import T0, make_coordinator

S = timedelta(seconds=1)


class Clock:
    def __init__(self):
        self.now = T0

    def __call__(self):
        return self.now


def gap(monkeypatch, poll_s=10):
    clock = Clock()
    monkeypatch.setattr(CO.dt_util, "utcnow", clock)
    co = make_coordinator()
    co.update_interval = timedelta(seconds=poll_s)
    co.updated_at = T0                      # the last poll that worked
    co.last_update_success = False          # the ones after it fail
    co.api.async_get_report = MagicMock(side_effect=ZendureApiError("timeout after 8s"))
    told = []
    co.async_add_hold_listener(lambda: told.append(clock.now))
    co.hass.loop.call_soon = lambda f: f()
    return co, clock, told


def fail(co):
    with pytest.raises(UpdateFailed):
        asyncio.run(co._async_update_data())


def test_the_hold_time_is_a_minute_or_two_polls():
    co = make_coordinator()
    for poll, hold in ((1, 60.0), (10, 60.0), (30, 61.0), (60, 121.0)):
        co.update_interval = timedelta(seconds=poll)
        assert co.hold_s() == hold


def test_within_the_hold_time_the_values_stay(monkeypatch):
    co, clock, told = gap(monkeypatch)
    clock.now = T0 + 30 * S
    fail(co)
    assert co.shows_values is True
    assert told == []


def test_past_the_hold_time_the_entities_are_told_once(monkeypatch):
    co, clock, told = gap(monkeypatch)
    for t in (20, 40, 59.9):
        clock.now = T0 + t * S
        fail(co)
    assert told == []
    clock.now = T0 + 60 * S
    fail(co)
    assert co.shows_values is False
    assert told == [T0 + 60 * S], "one message on the limit"
    clock.now = T0 + 70 * S
    fail(co)
    assert len(told) == 1, "once per gap"


def test_the_control_loops_are_not_called_on_the_limit(monkeypatch):
    co, clock, told = gap(monkeypatch)
    co.async_update_listeners = MagicMock()
    clock.now = T0 + 61 * S
    fail(co)
    assert told and not co.async_update_listeners.called


def test_a_poll_that_works_starts_a_new_gap(monkeypatch):
    co, clock, told = gap(monkeypatch)
    clock.now = T0 + 61 * S
    fail(co)
    co.api.async_get_report = MagicMock(side_effect=None)

    async def report():
        return {"messageId": 1}

    co.api.async_get_report = report
    clock.now = T0 + 70 * S
    asyncio.run(co._async_update_data())
    assert co._hold_over is False and co.updated_at == T0 + 70 * S
    co.api.async_get_report = MagicMock(side_effect=ZendureApiError("timeout"))
    clock.now = T0 + 131 * S
    fail(co)
    assert len(told) == 2


def test_a_slow_poll_holds_two_polls(monkeypatch):
    co, clock, told = gap(monkeypatch, poll_s=60)
    clock.now = T0 + 120 * S
    fail(co)
    assert co.shows_values is True and told == []
    clock.now = T0 + 121 * S
    fail(co)
    assert told


def test_a_first_poll_that_fails_shows_nothing(monkeypatch):
    co, clock, told = gap(monkeypatch)
    co.updated_at = None
    fail(co)
    assert co.shows_values is False and told == []


def test_missed_polls_are_counted_per_day(monkeypatch):
    co, clock, told = gap(monkeypatch)
    fail(co)
    fail(co)
    assert (co.missed_polls_today, co.missed_polls_total) == (2, 2)
    co.missed_polls_day = "2000-01-01"
    fail(co)
    assert (co.missed_polls_today, co.missed_polls_total) == (1, 3)


def test_removing_an_entity_removes_its_listener():
    co = make_coordinator()
    remove = co.async_add_hold_listener(lambda: None)
    assert len(co._hold_listeners) == 1
    remove()
    assert co._hold_listeners == set()


def test_entities_follow_the_hold_rule(monkeypatch):
    co, clock, _ = gap(monkeypatch)
    clock.now = T0 + 30 * S
    assert entity_shows_values(co) is True
    clock.now = T0 + 61 * S
    assert entity_shows_values(co) is False
    mock = MagicMock()
    mock.last_update_success = False
    assert entity_shows_values(mock) is False, "a coordinator without the rule: as before"
