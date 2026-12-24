"""A device restart: recognised, recorded and shown, never answered with a write,
with one exception since v1.7.4: in standby, limits that this integration wrote
itself are answered once with its last own setting, after a stable poll and with
no update running.

Modelled on a firmware upgrade of a SolarFlow 3000 Mix AC+: 275 s without a
report, then messageId starting again, smartMode 0, and the limits the device
kept in flash (acMode 1, inputLimit 3000) while the integration was in standby.
messageId counts in 8 bits, so its turn from 255 to 0 is not a restart.
"""

import asyncio
from collections import deque
from datetime import timedelta
from unittest.mock import MagicMock

import pytest

from custom_components.zendure_restapi import controller as C
from custom_components.zendure_restapi import coordinator as CO
from custom_components.zendure_restapi.properties import convert

from .helpers import T0, make_controller, make_coordinator, sent

BEFORE = {"messageId": 120, "acMode": 1, "inputLimit": 0, "outputLimit": 0, "smartMode": 0,
          "electricLevel": 94, "socLimit": 0, "socStatus": 0, "faultLevel": 0}
AFTER = {"messageId": 9, "acMode": 1, "inputLimit": 3000, "outputLimit": 0, "smartMode": 0,
         "electricLevel": 94, "socLimit": 2, "socStatus": 0, "faultLevel": 0}


@pytest.fixture
def issues(monkeypatch):
    created, deleted = [], []
    monkeypatch.setattr(C.ir, "async_create_issue", lambda hass, domain, issue_id, **kw: created.append((issue_id, kw)))
    monkeypatch.setattr(C.ir, "async_delete_issue", lambda hass, domain, issue_id: deleted.append(issue_id))
    monkeypatch.setattr(CO.ir, "async_create_issue", lambda hass, domain, issue_id, **kw: created.append((issue_id, kw)))
    return created, deleted


def report(co, flat, at):
    co.updated_at = at
    co._watch_restart(flat, at)
    co.data = flat


def test_messageid_starting_again_is_a_restart():
    co = make_coordinator()
    report(co, BEFORE, T0)
    co._failing_since = T0 + timedelta(seconds=10)
    report(co, AFTER, T0 + timedelta(seconds=285))
    assert co.restart_seq == 1
    record = co.restarts[0]
    assert record["cause"] == "messageId" and record["unreachable_s"] == 275
    assert record["before"]["inputLimit"] == 0 and record["after"]["inputLimit"] == 3000
    assert record["after"]["faultLevel"] == 0


def test_a_late_report_that_keeps_counting_is_not_a_restart():
    co = make_coordinator()
    report(co, BEFORE, T0)
    co._failing_since = T0 + timedelta(seconds=10)
    report(co, {**BEFORE, "messageId": 121}, T0 + timedelta(seconds=38))
    assert co.restart_seq == 0 and not co.restarts


def test_messageid_turning_over_is_not_a_restart():
    co = make_coordinator()
    report(co, {**BEFORE, "messageId": 250}, T0)
    report(co, {**BEFORE, "messageId": 3}, T0 + timedelta(seconds=60))
    assert co.restart_seq == 0 and not co.restarts


def test_a_low_drop_after_time_unreachable_is_a_restart():
    co = make_coordinator()
    report(co, {**BEFORE, "messageId": 120}, T0)
    co._failing_since = T0 + timedelta(seconds=10)
    report(co, {**AFTER, "messageId": 9}, T0 + timedelta(seconds=280))
    assert co.restart_seq == 1 and co.restarts[0]["unreachable_s"] == 270


def test_a_drop_from_high_after_time_unreachable_is_a_restart():
    co = make_coordinator()
    report(co, {**BEFORE, "messageId": 250}, T0)
    co._failing_since = T0 + timedelta(seconds=10)
    report(co, {**AFTER, "messageId": 3}, T0 + timedelta(seconds=280))
    assert co.restart_seq == 1


# ── messageId starting again without a restart (v1.7.2) ───────────
# Measured on the 3000 Mix AC+: 154 -> 1, no failed poll, every key equal.
RUNNING = {"messageId": 154, "acMode": 1, "inputLimit": 0, "outputLimit": 0, "smartMode": 0,
           "electricLevel": 62, "socLimit": 0, "socStatus": 0, "faultLevel": 0, "remainOutTime": 58470}


def test_messageid_starting_again_on_a_running_battery_is_no_restart():
    co = make_coordinator()
    report(co, RUNNING, T0)
    report(co, {**RUNNING, "messageId": 1}, T0 + timedelta(seconds=10))
    assert co.restart_seq == 0 and not co.restarts
    record = co.message_id_resets[0]
    assert record["from"] == 154 and record["to"] == 1 and record["state"]["electricLevel"] == 62


def test_messageid_starting_again_with_another_state_and_no_failed_poll_is_no_restart():
    # The counter has no fixed meaning; without a gap in the reports a lower
    # number is a new numbering, whatever the state. A restart without a gap
    # shows in smartMode instead.
    co = make_coordinator()
    report(co, RUNNING, T0)
    report(co, {**RUNNING, "messageId": 1, "inputLimit": 3000}, T0 + timedelta(seconds=10))
    assert co.restart_seq == 0 and len(co.message_id_resets) == 1


def test_messageid_starting_again_after_a_failed_poll_is_a_restart():
    co = make_coordinator()
    report(co, RUNNING, T0)
    co._failing_since = T0 + timedelta(seconds=10)
    report(co, {**RUNNING, "messageId": 1}, T0 + timedelta(seconds=20))
    assert co.restart_seq == 1 and not co.message_id_resets


METER = {"messageId": 3519, "acMode": None, "inputLimit": None, "outputLimit": None, "smartMode": None}


def test_a_meter_starting_its_messageid_again_without_a_failed_poll_is_no_restart():
    # v1.7.3: the P1 meter does this every 15 to 19 hours while it keeps reporting.
    co = make_coordinator()
    report(co, METER, T0)
    report(co, {**METER, "messageId": 2}, T0 + timedelta(seconds=1))
    assert co.restart_seq == 0 and not co.restarts
    assert co.message_id_resets[0]["from"] == 3519 and co.message_id_resets[0]["to"] == 2


def test_a_meter_starting_its_messageid_again_after_a_failed_poll_is_a_restart():
    co = make_coordinator()
    report(co, METER, T0)
    co._failing_since = T0 + timedelta(seconds=1)
    report(co, {**METER, "messageId": 2}, T0 + timedelta(seconds=30))
    assert co.restart_seq == 1 and not co.message_id_resets


def test_standby_restart_writes_nothing_and_raises_one_repair(issues):
    created, deleted = issues
    co = make_coordinator()
    co.config_entry = MagicMock(entry_id="entry1", title="Test battery")
    c = make_controller(C.MODE_STANDBY, co)
    report(co, BEFORE, T0)
    c._watch_writers()
    co._failing_since = T0 + timedelta(seconds=10)  # the restart: no report for 275 s
    report(co, AFTER, T0 + timedelta(seconds=285))
    c._watch_writers()
    assert c._writer == "restart" and c._foreign_writes == 0
    assert sent(c) == []
    assert [i for i, _ in created] == ["restart_limits_entry1"]
    assert created[0][1]["translation_placeholders"]["input"] == "3000"
    # still holding: no second repair, no write
    c._watch_writers()
    c._restart_check(co.data)
    assert len(created) == 1 and sent(c) == []
    # the user chooses standby again: the command goes out, the repair clears
    c.reapply_mode()
    asyncio.run(c._apply_standby(co.data))
    assert sent(c) == [[("inputLimit", 0)]]
    c._restart_check(co.data)
    assert deleted == ["restart_limits_entry1"]


def test_restart_in_an_active_mode_raises_no_repair(issues):
    created, _ = issues
    co = make_coordinator()
    co.config_entry = MagicMock(entry_id="entry1", title="Test battery")
    c = make_controller(C.MODE_SMART_MATCHING, co)
    report(co, BEFORE, T0)
    c._watch_writers()
    co._failing_since = T0 + timedelta(seconds=10)  # the restart: no report for 275 s
    report(co, AFTER, T0 + timedelta(seconds=285))
    c._watch_writers()
    assert c._writer == "restart" and created == []


def test_smartmode_dropping_by_itself_is_a_restart():
    co = make_coordinator()
    c = make_controller(C.MODE_SMART_MATCHING, co)
    report(co, {**BEFORE, "smartMode": 1, "messageId": None}, T0)
    c._watch_writers()
    report(co, {**BEFORE, "smartMode": 0, "messageId": None}, T0 + timedelta(seconds=10))
    c._watch_writers()
    assert co.restart_seq == 1 and co.restarts[0]["cause"] == "smartMode"


def test_smartmode_zero_written_by_standby_is_not_a_restart():
    co = make_coordinator()
    c = make_controller(C.MODE_STANDBY, co)
    report(co, {**BEFORE, "smartMode": 1, "inputLimit": 800, "messageId": None}, T0)
    c._watch_writers()
    asyncio.run(c._apply_standby(dict(co.data)))
    report(co, {**BEFORE, "smartMode": 0, "messageId": None}, T0 + timedelta(seconds=10))
    c._smart_off_at = T0 + timedelta(seconds=5)
    c._watch_writers()
    assert co.restart_seq == 0


def test_remaining_time_placeholder_reads_as_unknown():
    assert convert("remain_minutes", 59940) is None
    assert convert("remain_minutes", 4590) == 4590


def test_first_run_records_keys_silently_then_new_keys_raise_a_repair(issues):
    created, _ = issues
    co = make_coordinator()
    co._seen_store = MagicMock()
    co._known_keys = {"electricLevel"}
    co._track_unknown({"electricLevel": 50, "firstKey": 0})
    assert "firstKey" in co.first_seen and created == []
    co._reported_unknown.clear()
    co._track_unknown({"electricLevel": 50, "firstKey": 0, "testKey": 0})
    assert [i for i, _ in created] == ["new_property_entry1"]
    assert created[0][1]["translation_placeholders"]["keys"] == "testKey"


# Fresh copies: a test that writes the standby command changes the report it
# was handed, and the module-level AFTER is shared between tests.
BEFORE_HELD = dict(BEFORE)
_AFTER_HELD = {"messageId": 9, "acMode": 1, "inputLimit": 3000, "outputLimit": 0, "smartMode": 0,
               "electricLevel": 94, "socLimit": 2, "socStatus": 0, "faultLevel": 0}


def after_held():
    return dict(_AFTER_HELD)


def own_history(c):
    # quick_charge wrote 3000 W, then standby stopped it: the last own setting is 0, 0, smartMode 0
    c._last_written = {
        "inputLimit": deque([(0, "mode"), (3000, "mode")]),
        "outputLimit": deque([(0, "mode")]),
        "smartMode": deque([(0, "mode"), (1, "mode")]),
    }


def test_own_limit_after_a_restart_in_standby_goes_back_to_the_last_own_setting(issues):
    created, _ = issues
    co = make_coordinator()
    co.config_entry = MagicMock(entry_id="entry1", title="Test battery")
    c = make_controller(C.MODE_STANDBY, co)
    own_history(c)
    report(co, dict(BEFORE_HELD), T0)
    c._watch_writers()
    co._failing_since = T0 + timedelta(seconds=10)  # the restart: no report for 275 s
    report(co, after_held(), T0 + timedelta(seconds=285))
    c._watch_writers()
    assert created == [], "no repair: the limit is our own"
    assert c._restore == {"inputLimit": 0, "outputLimit": 0, "smartMode": 0}
    # same poll: one stable poll first
    asyncio.run(c._apply_standby(co.data))
    assert sent(c) == []
    report(co, after_held(), T0 + timedelta(seconds=295))
    asyncio.run(c._apply_standby(co.data))
    assert sent(c) == [[("inputLimit", 0), ("outputLimit", 0), ("smartMode", 0)]]
    assert c._restore is None
    assert "restored after a restart" in c._set_state.call_args.args[1]
    # once: the next standby cycle is passive again
    asyncio.run(c._apply_standby(co.data))
    assert len(sent(c)) == 1


def test_an_update_still_running_holds_the_restore(issues):
    co = make_coordinator()
    co.config_entry = MagicMock(entry_id="entry1", title="Test battery")
    c = make_controller(C.MODE_STANDBY, co)
    own_history(c)
    report(co, dict(BEFORE_HELD), T0)
    c._watch_writers()
    co._failing_since = T0 + timedelta(seconds=10)  # the restart: no report for 275 s
    report(co, after_held(), T0 + timedelta(seconds=285))
    c._watch_writers()
    report(co, {**after_held(), "OTAState": 1}, T0 + timedelta(seconds=295))
    asyncio.run(c._apply_standby(co.data))
    assert sent(c) == [] and c._restore is not None
    report(co, {**after_held(), "OTAState": 0}, T0 + timedelta(seconds=305))
    asyncio.run(c._apply_standby(co.data))
    assert len(sent(c)) == 1


def test_a_limit_that_is_not_our_own_gets_the_repair_and_no_write(issues):
    created, _ = issues
    co = make_coordinator()
    co.config_entry = MagicMock(entry_id="entry1", title="Test battery")
    c = make_controller(C.MODE_STANDBY, co)
    # we only ever wrote 0: the 3000 W came from someone else (set by hand)
    c._last_written = {"inputLimit": deque([(0, "mode")]), "outputLimit": deque([(0, "mode")])}
    c._standby_sent = True  # the standby command went out before the restart
    report(co, dict(BEFORE_HELD), T0)
    c._watch_writers()
    co._failing_since = T0 + timedelta(seconds=10)  # the restart: no report for 275 s
    report(co, after_held(), T0 + timedelta(seconds=285))
    c._watch_writers()
    assert [i for i, _ in created] == ["restart_limits_entry1"] and c._restore is None
    report(co, after_held(), T0 + timedelta(seconds=295))
    asyncio.run(c._apply_standby(co.data))
    assert sent(c) == []
