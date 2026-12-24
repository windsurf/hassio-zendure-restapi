"""Control cost without the device's AC state.

Firmware that no longer reports acStatus counts no relay: unknown, not 0. The
conversion loss and the time the converter is on come from the power the
firmware still reports.
"""

from datetime import datetime, timedelta, timezone

from custom_components.zendure_restapi import cluster_entities as CE
from custom_components.zendure_restapi.controlcost import ControlCost

T0 = datetime(2030, 1, 15, 12, 0, 0, tzinfo=timezone.utc)
DAY = "2030-01-15"


def at(seconds):
    return T0 + timedelta(seconds=seconds)


def test_without_ac_state_the_relay_is_unknown_and_not_0():
    c = ControlCost()
    for n in range(361):
        c.battery_sample(at(10 * n), DAY, None, 30.0, 54.0, 0.005, 0.25)
    s = c.today.summary()
    for key in ("relay_closes", "relay_opens", "relay_flips", "relay"):
        assert s[key] is None, key
    assert s["relay_note"] == "the device no longer reports its AC state"
    assert s["converter_on_h"] == 1.0 and s["loss_wh"] == 19.0, "loss and time from the power"
    assert s["control_error"] == round(s["grid"] + s["loss"], 3)


def test_without_ac_state_no_power_means_the_converter_is_off():
    c = ControlCost()
    for n in range(10):
        c.battery_sample(at(10 * n), DAY, None, 0.0, 5.0, 0.005, 0.25)
    s = c.today.summary()
    assert s["converter_on_h"] == 0.0 and s["loss_wh"] == 0.0


def test_with_ac_state_nothing_changes():
    c = ControlCost()
    for n, status in enumerate([0, 0, 1, 1, 0]):
        c.battery_sample(at(10 * n), DAY, status, 0.0, None, 0.005, 0.25)
    s = c.today.summary()
    assert (s["relay_closes"], s["relay_opens"]) == (1, 1) and "relay_note" not in s


def test_a_day_without_ac_state_survives_a_restart():
    c = ControlCost()
    c.battery_sample(at(0), DAY, None, 30.0, 54.0, 0.005, 0.25)
    again = ControlCost()
    again.load(c.to_dict())
    assert again.today.summary()["relay_closes"] is None


def test_the_cluster_does_not_add_an_unknown_relay_as_0():
    days = [{"day": DAY, "relay_closes": 2, "relay": 0.01, "loss_wh": 5.0},
            {"day": DAY, "relay_closes": None, "relay": None, "loss_wh": 3.0}]
    total = CE._add_up(days)
    assert total["relay_closes"] is None and total["relay"] is None
    assert total["loss_wh"] == 8.0
