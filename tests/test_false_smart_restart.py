"""No false restart when a device takes a start later than the settle time (v1.9.12).

A start from rest writes smartMode 1. A report fetched within REPORT_SETTLE_S of
that write gets the own value back (keep_own_writes), so the loops do not read
the start as nothing running. A device that takes the write later than the
settle time (a battery with a measured echo of 5 s, a Virtual cluster copy with
an extra response time of 3 s) still shows its real smartMode 0 in the next
report. The restart watch read the 1 it had been given back, then the 0, and
recorded a restart that never happened. It now reads each report as the device
sent it; the loops keep the own value as before.
"""

from datetime import timedelta

from custom_components.zendure_restapi import controller as C

from .helpers import T0, make_controller, make_coordinator

S = timedelta(seconds=1)
REST = {"messageId": None, "acMode": 1, "inputLimit": 0, "outputLimit": 0, "smartMode": 0,
        "electricLevel": 60, "socLimit": 0, "socStatus": 0, "faultLevel": 0}
RUNNING = {**REST, "acMode": 2, "outputLimit": 250, "smartMode": 1}


def arrive(co, c, flat, fetched_s, updated_s=None):
    """A report fetched `fetched_s` after T0 arrives; the listener runs as in Home Assistant."""
    at = T0 + (fetched_s if updated_s is None else updated_s) * S
    co.updated_at = at
    co.fetch_started_at = T0 + fetched_s * S
    co.data = dict(flat)
    c.keep_own_writes()
    c._watch_writers()


def start_from_rest(fetched_before=-10):
    co = make_coordinator()
    c = make_controller(C.MODE_SMART_MATCHING, co)
    arrive(co, c, REST, fetched_before)
    # The start at T0: direction, limit and smartMode 1 in one request.
    c._own_writes = {"acMode": (2, T0), "outputLimit": (250, T0), "smartMode": (1, T0)}
    return co, c


def test_a_copy_that_takes_the_start_after_4_8_s_is_no_restart():
    co, c = start_from_rest()
    arrive(co, c, REST, 1.7)      # within the settle time: own values kept
    assert co.data["smartMode"] == 1 and co.data["outputLimit"] == 250
    arrive(co, c, REST, 3.0)      # the confirming report: the device still shows 0
    arrive(co, c, RUNNING, 10.0)  # the device has taken the start
    assert co.restart_seq == 0 and list(co.restarts) == []


def test_a_battery_with_an_echo_of_5_s_is_no_restart():
    co, c = start_from_rest()
    arrive(co, c, REST, 2.0)
    arrive(co, c, REST, 3.1)
    arrive(co, c, RUNNING, 12.0)
    assert co.restart_seq == 0


def test_the_loops_still_read_the_own_value_within_the_settle_time():
    co, c = start_from_rest()
    arrive(co, c, REST, 1.0)
    assert co.data["smartMode"] == 1 and co.data["acMode"] == 2
    assert c._reported == (co.updated_at, {"acMode": 1, "outputLimit": 0, "smartMode": 0})


def test_a_device_dropping_smartmode_by_itself_is_still_a_restart():
    co = make_coordinator()
    c = make_controller(C.MODE_SMART_MATCHING, co)
    arrive(co, c, RUNNING, 0)
    arrive(co, c, {**RUNNING, "smartMode": 0}, 10)
    assert co.restart_seq == 1 and co.restarts[0]["cause"] == "smartMode"


def test_a_restart_after_the_device_took_the_start_is_still_seen():
    co, c = start_from_rest()
    arrive(co, c, REST, 1.7)
    arrive(co, c, RUNNING, 6.0)                       # reported 1 by the device itself
    arrive(co, c, {**RUNNING, "smartMode": 0}, 70.0)  # later 0 without an own 0: a restart
    assert co.restart_seq == 1 and co.restarts[0]["cause"] == "smartMode"


def test_the_reported_values_belong_to_their_own_report_only():
    co, c = start_from_rest()
    arrive(co, c, REST, 1.0)
    first = co.updated_at
    assert c._as_reported(co.data, first)["smartMode"] == 0
    assert c._as_reported(co.data, first + S)["smartMode"] == 1
