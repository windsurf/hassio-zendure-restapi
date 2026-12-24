"""No restart is recognised where something else steers or the counter goes round.

An energy manager on the device or in the app can steer the battery while this
integration only watches it in standby. It switches between charging and
discharging every half minute or so, with smartMode going from 1 to 0 and back
and messageId counting on. Those are not restarts: no warning, no record and no
repair. A smartMode that falls back counts only when the 1 was this
integration's own, while it steers.

messageId has no fixed meaning: it steps with every request and can turn over
between two polls while the integration writes. A lower number is a restart
only after a failed poll.
"""

import logging
from collections import deque
from datetime import timedelta
from unittest.mock import MagicMock

from custom_components.zendure_restapi import controller as C

from .helpers import T0, make_controller, make_coordinator, sent
from .test_restart import issues, report  # noqa: F401  (fixture)

S = timedelta(seconds=1)
DISCHARGE = {"messageId": 253, "acMode": 2, "inputLimit": 0, "outputLimit": 4, "smartMode": 1,
             "electricLevel": 41, "socLimit": 0, "socStatus": 0, "faultLevel": 0}
CHARGE = {**DISCHARGE, "messageId": 254, "acMode": 1, "inputLimit": 12, "outputLimit": 0, "smartMode": 0}


def _battery(mode):
    co = make_coordinator()
    co.config_entry = MagicMock(entry_id="entry1", title="Test battery")
    return co, make_controller(mode, co)


def test_a_manager_switching_in_standby_is_no_restart(issues, caplog):
    created, _ = issues
    co, c = _battery(C.MODE_STANDBY)
    caplog.set_level(logging.WARNING)
    at = T0
    message_id = 250
    for _ in range(8):  # eight switches in about five minutes
        message_id = (message_id + 1) % 256
        report(co, {**DISCHARGE, "messageId": message_id}, at)
        c._watch_writers()
        at += 20 * S
        message_id = (message_id + 1) % 256
        report(co, {**CHARGE, "messageId": message_id}, at)
        c._watch_writers()
        at += 20 * S
    assert co.restart_seq == 0 and list(co.restarts) == []
    assert created == [] and sent(c) == []
    assert "restarted" not in caplog.text


def test_a_foreign_one_while_steering_after_an_own_zero_is_no_restart():
    co, c = _battery(C.MODE_SMART_MATCHING)
    c._last_written = {"smartMode": deque([(0, "mode"), (1, "mode")])}
    report(co, {**DISCHARGE, "messageId": None}, T0)
    c._watch_writers()
    report(co, {**CHARGE, "messageId": None}, T0 + 120 * S)
    c._watch_writers()
    assert co.restart_seq == 0


def test_an_own_one_that_falls_back_while_steering_is_still_a_restart():
    co, c = _battery(C.MODE_SMART_MATCHING)
    c._last_written = {"smartMode": deque([(1, "mode")])}
    report(co, {**DISCHARGE, "messageId": None}, T0)
    c._watch_writers()
    report(co, {**CHARGE, "messageId": None}, T0 + 120 * S)
    c._watch_writers()
    assert co.restart_seq == 1 and co.restarts[0]["cause"] == "smartMode"


def test_a_restart_in_standby_after_a_gap_still_raises_the_repair(issues):
    created, _ = issues
    co, c = _battery(C.MODE_STANDBY)
    report(co, {**CHARGE, "messageId": 120, "inputLimit": 0}, T0)
    c._watch_writers()
    co._failing_since = T0 + 10 * S
    report(co, {**CHARGE, "messageId": 9, "inputLimit": 3000}, T0 + 285 * S)
    c._watch_writers()
    assert co.restart_seq == 1 and co.restarts[0]["unreachable_s"] == 275
    assert [i for i, _ in created] == ["restart_limits_entry1"]


def test_the_counter_turning_over_while_writing_is_no_restart(caplog):
    # Seven own writes between two polls: 253 -> 6 is nine steps in 10 s.
    co = make_coordinator()
    caplog.set_level(logging.INFO)
    report(co, {**DISCHARGE, "inputLimit": 133}, T0)
    report(co, {**DISCHARGE, "messageId": 6, "inputLimit": 868}, T0 + 10 * S)
    assert co.restart_seq == 0 and list(co.restarts) == []
    assert "restarted" not in caplog.text
    assert "started its messageId again" not in caplog.text, "logged at debug only"


def test_the_counter_turning_over_during_a_turn_of_direction_is_no_restart():
    co = make_coordinator()
    report(co, DISCHARGE, T0)
    report(co, {**CHARGE, "messageId": 4, "inputLimit": 300}, T0 + 3 * S)
    assert co.restart_seq == 0


def test_a_lower_counter_after_a_failed_poll_is_a_restart():
    co = make_coordinator()
    report(co, {**DISCHARGE, "messageId": 250}, T0)
    co._failing_since = T0 + 5 * S
    report(co, {**DISCHARGE, "messageId": 3, "outputLimit": 0}, T0 + 23 * S)
    assert co.restart_seq == 1 and co.restarts[0]["cause"] == "messageId"
