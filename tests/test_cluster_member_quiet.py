"""A cluster member that misses a poll keeps its role (v1.9.13).

A battery whose last poll failed counted as unavailable at once: the group
gave it the role standby (one stop command, the relay open, a cold start
afterwards) and, when it was the primary, handed the lead to another battery
and stopped the secondaries. Now a battery that answered shortly before stays
in the distribution, with its last readings, its role and its limit and
without a new write, until two of its polls and three seconds have passed
since its last answer. After that it leaves the distribution as before.
"""

from dataclasses import replace
from datetime import timedelta
from unittest.mock import MagicMock

from custom_components.zendure_restapi import member as M
from custom_components.zendure_restapi.cluster.contract import (
    ROLE_PRIMARY, ROLE_SECONDARY, ROLE_STANDBY, SMART_MATCHING, STANDBY,
    GroupSettings, Reading,
)
from custom_components.zendure_restapi.cluster.group import Distributor
from custom_components.zendure_restapi.member import ZendureMember

from .helpers import T0, make_controller, make_coordinator

S = timedelta(seconds=1)
SETTINGS = GroupSettings(
    mode=SMART_MATCHING, charge_buffer=0, discharge_buffer=0, start_charge_at=5,
    start_discharge_at=5, concentrate_below=300, redistribute_s=30, start_after=0,
)


def reading(key, *, priority=5, limit=0, **kw) -> Reading:
    base = Reading(
        key=key, name=key, phase=1, priority=priority, available=True, power=float(limit),
        charge_limit=0, discharge_limit=limit, charge_cap=3000, discharge_cap=3000,
        full=False, empty=False, soc=50.0, capacity_kwh=8.0, response_s=2.0,
    )
    return replace(base, **kw)


def running(d: Distributor):
    """A group discharging 4 kW: p primary, a and b secondaries."""
    group = [reading("p", priority=6, limit=2500), reading("a", limit=800), reading("b", limit=800)]
    decision = d.decide(group, SETTINGS, grid=0.0, now=0.0)
    assert decision.roles["p"].role == ROLE_PRIMARY
    assert decision.roles["a"].role == ROLE_SECONDARY and decision.roles["a"].limit > 0
    return group, decision


def test_a_quiet_secondary_keeps_its_role_and_gets_no_write():
    d = Distributor()
    group, before = running(d)
    quiet = [group[0], replace(group[1], quiet=True), group[2]]
    after = d.decide(quiet, SETTINGS, grid=1500.0, now=40.0)
    assert after.roles["a"] == before.roles["a"]
    assert "a" not in after.changed
    assert "b" in after.changed, "the others are split again as usual"


def test_without_the_quiet_mark_the_same_round_writes_it():
    d = Distributor()
    group, before = running(d)
    after = d.decide(group, SETTINGS, grid=1500.0, now=40.0)
    assert after.roles["a"] != before.roles["a"] and "a" in after.changed


def test_a_quiet_primary_stays_primary_and_nothing_stops():
    d = Distributor()
    group, before = running(d)
    quiet = [replace(group[0], quiet=True), group[1], group[2]]
    after = d.decide(quiet, SETTINGS, grid=0.0, now=10.0)
    assert after.primary == "p" and after.roles["p"] == before.roles["p"]
    assert "takes over" not in after.reason
    assert after.roles["a"].role == ROLE_SECONDARY and after.roles["a"].limit > 0


def test_after_the_quiet_time_it_leaves_as_before():
    d = Distributor()
    group, _ = running(d)
    gone = [replace(group[0], available=False), group[1], group[2]]
    after = d.decide(gone, SETTINGS, grid=0.0, now=10.0)
    assert after.roles["p"].role == ROLE_STANDBY
    assert after.primary != "p"


def test_a_quiet_battery_is_not_made_primary():
    d = Distributor()
    group, _ = running(d)
    # The primary is gone; the battery with the highest priority missed its poll.
    gone = [replace(group[0], available=False), replace(group[1], priority=9, quiet=True), group[2]]
    after = d.decide(gone, SETTINGS, grid=0.0, now=10.0)
    assert after.primary == "b"


def test_standby_of_the_group_still_reaches_a_quiet_battery():
    d = Distributor()
    group, _ = running(d)
    quiet = [group[0], replace(group[1], quiet=True), group[2]]
    after = d.decide(quiet, replace(SETTINGS, mode=STANDBY), grid=0.0, now=10.0)
    assert after.roles["a"].role == ROLE_STANDBY


# ── The member: when a missed poll counts as quiet ─────────────────────────


def member(monkeypatch, poll_s=10, age_s=5.0, ok=False):
    clock = {"now": T0}
    monkeypatch.setattr(M.dt_util, "utcnow", lambda: clock["now"])
    co = make_coordinator()
    co.update_interval = timedelta(seconds=poll_s)
    co.data = {"outputLimit": 800, "inputLimit": 0, "electricLevel": 50, "acMode": 2}
    co.updated_at = T0 - age_s * S
    co.last_update_success = ok
    c = make_controller("smart_matching", co)
    c._unloaded = False
    c._full_latch = c._empty_latch = False
    c._battery_power = lambda data: 800.0
    c._cap = lambda data, charging: 3000
    c.waiting_for = "none"
    own = MagicMock()
    own.get_bool.return_value = True
    m = ZendureMember("a", "a", {}, c, MagicMock(), own)
    return m, co, clock


def test_a_missed_poll_shortly_after_an_answer_is_quiet(monkeypatch):
    m, co, clock = member(monkeypatch, age_s=5.0)
    r = m.reading()
    assert r.available and r.quiet
    assert m.quiet_s() == 23.0


def test_past_two_polls_and_three_seconds_it_is_unavailable(monkeypatch):
    m, co, clock = member(monkeypatch, age_s=23.0)
    r = m.reading()
    assert not r.available and not r.quiet


def test_a_poll_that_works_is_never_quiet(monkeypatch):
    m, co, clock = member(monkeypatch, ok=True)
    r = m.reading()
    assert r.available and not r.quiet


def test_a_fast_poll_has_a_short_quiet_time(monkeypatch):
    m, co, clock = member(monkeypatch, poll_s=1, age_s=4.9)
    assert m.quiet_s() == 5.0 and m.reading().quiet
    clock["now"] = T0 + 0.2 * S
    assert not m.reading().available


def test_a_quiet_spell_is_counted_once(monkeypatch):
    m, co, clock = member(monkeypatch, age_s=2.0)
    m.reading()
    clock["now"] = T0 + 5 * S
    m.reading()
    day = m.controller.measure.control.today
    assert day.member_quiet == 1
    co.last_update_success = True
    m.reading()
    co.last_update_success = False
    co.updated_at = clock["now"]
    m.reading()
    assert day.member_quiet == 2
