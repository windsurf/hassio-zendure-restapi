"""A messageId that starts again while the battery steers is no restart (v1.9.12).

A battery renumbers its reports about once a day without a restart. That was
recognised only when every control key stayed the same. While the control
follows the house it moves the running limit every few seconds, so a
renumbering between two such reports (24 -> 1, outputLimit 194 -> 168, the
rest equal) was recorded as a restart. In the same direction the limits no
longer count. A lower number is a restart only after a failed poll; without
one it is a new numbering, and a restart without a gap shows in smartMode.
"""

from datetime import timedelta

from .helpers import T0, make_coordinator

S = timedelta(seconds=1)
RUN = {"messageId": 24, "acMode": 2, "inputLimit": 0, "outputLimit": 194, "smartMode": 1,
       "electricLevel": 13, "socLimit": 0, "socStatus": 0, "faultLevel": 0}


def two(before, after, failed=False):
    co = make_coordinator()
    co.updated_at = T0
    co._watch_restart(before, T0)
    if failed:
        co._failing_since = T0 + 2 * S
    co.updated_at = T0 + 6 * S
    co._watch_restart(after, T0 + 6 * S)
    return co


def test_a_renumbering_while_discharging_is_a_reset():
    co = two(RUN, {**RUN, "messageId": 1, "outputLimit": 168})
    assert co.restart_seq == 0 and list(co.restarts) == []
    assert len(co.message_id_resets) == 1


def test_a_renumbering_while_charging_is_a_reset():
    charge = {**RUN, "acMode": 1, "inputLimit": 800, "outputLimit": 0}
    co = two(charge, {**charge, "messageId": 1, "inputLimit": 650})
    assert co.restart_seq == 0 and len(co.message_id_resets) == 1


def test_a_renumbering_at_rest_is_still_a_reset():
    rest = {**RUN, "messageId": 154, "outputLimit": 0}
    co = two(rest, {**rest, "messageId": 1})
    assert co.restart_seq == 0 and len(co.message_id_resets) == 1


def test_another_mode_or_smartmode_or_limits_at_0_without_a_failed_poll_is_a_reset():
    # Only a gap in the reports makes a lower messageId a restart.
    for after in (
        {**RUN, "messageId": 1, "smartMode": 0},
        {**RUN, "messageId": 1, "acMode": 1},
        {**RUN, "messageId": 1, "outputLimit": 0},
    ):
        co = two(RUN, after)
        assert co.restart_seq == 0 and len(co.message_id_resets) == 1, after
        co = two(RUN, after, failed=True)
        assert co.restart_seq == 1, after


def test_a_renumbering_after_a_failed_poll_is_a_restart():
    co = two(RUN, {**RUN, "messageId": 1, "outputLimit": 168}, failed=True)
    assert co.restart_seq == 1


def test_a_turn_of_direction_between_the_reports_is_no_restart_without_a_failed_poll():
    turn = {**RUN, "messageId": 1, "acMode": 2, "inputLimit": 300, "outputLimit": 0}
    assert two(RUN, turn).restart_seq == 0
    assert two(RUN, turn, failed=True).restart_seq == 1


def test_the_counter_turning_over_is_still_no_restart():
    co = two({**RUN, "messageId": 253}, {**RUN, "messageId": 1, "outputLimit": 180})
    assert co.restart_seq == 0 and list(co.message_id_resets) == []
