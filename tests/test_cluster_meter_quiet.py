"""The group and a quiet meter (v1.9.13).

The group reads the grid through the primary's meter, outside the primary's
own quiet time. Since v1.9.12 a reading older than two meter polls plus a
second counts as none, so a read that hung for 4 s stopped every secondary at
once (meter_stale). Now the secondaries keep what they run, as the primary
does, until the quiet time is over; then they stop as before.
"""

from dataclasses import replace
from datetime import timedelta
from unittest.mock import MagicMock

from custom_components.zendure_restapi import member as M
from custom_components.zendure_restapi.cluster.contract import (
    ROLE_SECONDARY, SMART_DISCHARGE, SMART_MATCHING, GroupSettings, Reading,
)
from custom_components.zendure_restapi.cluster.group import Distributor
from custom_components.zendure_restapi.member import ZendureMember

from .helpers import T0, make_controller

S = timedelta(seconds=1)
SETTINGS = GroupSettings(
    mode=SMART_MATCHING, charge_buffer=0, discharge_buffer=0, start_charge_at=5,
    start_discharge_at=5, concentrate_below=300, redistribute_s=30, start_after=0,
)


def reading(key, *, priority=5, limit=0) -> Reading:
    return Reading(
        key=key, name=key, phase=1, priority=priority, available=True, power=float(limit),
        charge_limit=0, discharge_limit=limit, charge_cap=3000, discharge_cap=3000,
        full=False, empty=False, soc=50.0, capacity_kwh=8.0, response_s=2.0,
    )


def running():
    d = Distributor()
    group = [reading("p", priority=6, limit=2500), reading("a", limit=800), reading("b", limit=800)]
    before = d.decide(group, SETTINGS, grid=0.0, now=0.0)
    assert before.roles["a"].role == ROLE_SECONDARY and before.roles["a"].limit > 0
    return d, group, before


def test_within_the_quiet_time_the_secondaries_keep_their_limits():
    d, group, before = running()
    after = d.decide(group, SETTINGS, grid=None, now=4.0, grid_quiet_s=4.0)
    assert after.status == "holding"
    assert after.reason == "meter quiet for 4 s: limits kept"
    assert after.roles["a"] == before.roles["a"] and after.roles["b"] == before.roles["b"]
    assert after.changed == []


def test_after_the_quiet_time_they_stop_as_before():
    d, group, _ = running()
    after = d.decide(group, SETTINGS, grid=None, now=6.0, grid_quiet_s=None)
    assert after.status == "meter_stale"
    assert all(after.roles[k].limit == 0 for k in "ab")


def test_a_mode_that_forbids_the_direction_still_stops():
    d, group, _ = running()
    charging = [replace(r, discharge_limit=0, charge_limit=r.discharge_limit, power=-r.power) for r in group]
    d.decide(charging, SETTINGS, grid=0.0, now=0.0)
    after = d.decide(charging, replace(SETTINGS, mode=SMART_DISCHARGE), grid=None, now=2.0, grid_quiet_s=2.0)
    assert after.status != "holding"


# ── How long the group counts as quiet: the primary's own quiet time ─────


def member(monkeypatch, lost_s, every_s=1):
    clock = {"now": T0}
    monkeypatch.setattr(M.dt_util, "utcnow", lambda: clock["now"])
    c = make_controller("smart_matching")
    c._last_reading_at = T0 - lost_s * S
    c._meter_quiet_s = lambda: 2 * every_s + 1.0
    m = ZendureMember("p", "p", {}, c, MagicMock(), MagicMock())
    return m


def test_the_group_counts_from_the_reading(monkeypatch):
    assert member(monkeypatch, 4.0).meter_quiet_for() == 4.0
    assert member(monkeypatch, 4.99).meter_quiet_for() == 4.99
    assert member(monkeypatch, 5.0).meter_quiet_for() is None
    assert member(monkeypatch, 22.0, every_s=10).meter_quiet_for() == 22.0
    assert member(monkeypatch, 23.0, every_s=10).meter_quiet_for() is None


def test_without_a_known_reading_there_is_no_quiet_time(monkeypatch):
    m = member(monkeypatch, 1.0)
    m.controller._last_reading_at = None
    assert m.meter_quiet_for() is None
