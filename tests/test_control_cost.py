"""What the control costs, per day (v1.9.4): measured, never steering.

The grid on every meter sample against what the battery could still have
given or taken; a relay close, open or flip from the device's AC state; the
conversion loss above the draw at rest; how long after a stop of its own the
demand comes back; how long a demand from standstill lasts; and a one-second
meter spike just after a stop.
"""

from datetime import datetime, timedelta, timezone

from custom_components.zendure_restapi.const import DEFAULTS, OPT_COST_PRICE, OPT_RELAY_COST
from custom_components.zendure_restapi.controlcost import ControlCost
from custom_components.zendure_restapi.measure import BatteryMeasure

T0 = datetime(2030, 1, 15, 12, 0, 0, tzinfo=timezone.utc)
DAY = "2030-01-15"


def at(seconds):
    return T0 + timedelta(seconds=seconds)


def grid(cost, seconds, w, battery=0.0, room_dis=0.0, room_ch=0.0, balancing=True, price=0.25, day=DAY):
    """One sample per second for `seconds` seconds, after the last one."""
    t = getattr(cost, "_t", None)
    if t is None:
        cost.grid_sample(at(0), day, w, battery, room_dis, room_ch, balancing, price, False)
        t = 0
    for s in range(1, seconds + 1):
        cost.grid_sample(at(t + s), day, w, battery, room_dis, room_ch, balancing, price, False)
    cost._t = t + seconds


def test_the_defaults():
    assert DEFAULTS[OPT_RELAY_COST] == 0.005 and DEFAULTS[OPT_COST_PRICE] == 0.25


def test_import_the_battery_could_have_covered_is_a_control_error():
    c = ControlCost()
    grid(c, 3600, 100.0, battery=0.0, room_dis=800.0)
    s = c.today.summary()
    assert s["avoidable_import_wh"] == 100.0 and s["out_of_reach_import_wh"] == 0.0
    assert s["grid"] == 0.025


def test_import_above_the_power_of_the_battery_is_out_of_reach():
    c = ControlCost()
    grid(c, 3600, 300.0, battery=800.0, room_dis=0.0)
    s = c.today.summary()
    assert s["avoidable_import_wh"] == 0.0 and s["out_of_reach_import_wh"] == 300.0
    assert s["control_error"] == 0.0 and s["out_of_reach"] == 0.075


def test_export_the_battery_gave_counts_at_the_import_price():
    c = ControlCost()
    grid(c, 3600, -40.0, battery=40.0, room_ch=0.0)
    s = c.today.summary()
    assert s["avoidable_export_wh"] == 40.0 and s["grid"] == 0.01


def test_nothing_is_the_controls_doing_outside_the_smart_modes():
    c = ControlCost()
    grid(c, 3600, 200.0, room_dis=800.0, balancing=False)
    s = c.today.summary()
    assert s["control_error"] == 0.0 and s["out_of_reach_import_wh"] == 200.0


def test_a_relay_close_costs_the_relay_cost_and_a_flip_costs_nothing():
    c = ControlCost()
    states = [0, 0, 1, 1, 2, 2, 0, 1]   # close, flip, open, close
    for n, status in enumerate(states):
        c.battery_sample(at(10 * n), DAY, status, 0.0, None, 0.005, 0.25)
    s = c.today.summary()
    assert (s["relay_closes"], s["relay_flips"], s["relay_opens"]) == (2, 1, 1)
    assert s["relay"] == 0.01
    assert c.closes_total == 2 and c.flips_total == 1


def test_the_loss_is_measured_above_the_draw_at_rest():
    c = ControlCost()
    # discharging 30 W on the AC side with 54 W from the pack: 24 W loss, 19 W above rest
    for n in range(361):
        c.battery_sample(at(10 * n), DAY, 1, 30.0, 54.0, 0.005, 0.25)
    s = c.today.summary()
    assert s["converter_on_h"] == 1.0
    assert s["loss_wh"] == 19.0


def test_charging_on_the_floor_is_all_loss():
    c = ControlCost()
    for n in range(361):
        c.battery_sample(at(10 * n), DAY, 2, -30.0, 0.0, 0.005, 0.25)
    assert c.today.summary()["loss_wh"] == 25.0


def test_no_loss_while_the_relay_is_open():
    c = ControlCost()
    for n in range(10):
        c.battery_sample(at(10 * n), DAY, 0, 0.0, 5.0, 0.005, 0.25)
    assert c.today.summary()["converter_on_h"] == 0.0 and c.today.summary()["loss_wh"] == 0.0


def test_how_long_after_a_stop_the_demand_comes_back():
    c = ControlCost()
    c.on_own_stop(at(0), "discharge")
    c.on_demand_begins(at(200), "discharge", 14)
    c.on_own_stop(at(1000), "discharge")
    c.on_demand_begins(at(1030), "discharge", 14)
    c.on_demand_begins(at(2000), "discharge", 15)     # no stop before: not counted
    assert c.returns == {"14": {"1-5 min": 1, "<1 min": 1}}
    assert c.returns_total()["1-5 min"] == 1 and c.returns_total()[">50 min"] == 0


def test_a_return_in_the_other_direction_leaves_the_stop_waiting():
    c = ControlCost()
    c.on_own_stop(at(0), "charge")
    c.on_demand_begins(at(30), "discharge", 9)
    c.on_demand_begins(at(400), "charge", 9)
    assert c.returns == {"9": {"5-15 min": 1}}


def test_demand_episodes_by_size_and_length():
    c = ControlCost()
    c.on_demand_episode(4.0, 2200.0, False)
    c.on_demand_episode(25.0, 120.0, False)
    c.on_demand_episode(10.0, 250.0, True)
    assert c.episodes == {">300 W": {"<10 s": 1}, "<150 W": {"10-30 s": 1}, "150-300 W": {"started": 1}}


def test_a_meter_spike_just_after_a_stop_is_counted():
    c = ControlCost()
    c.on_limits_zero(at(0))
    for n, w in enumerate((-5.0, 1588.0, 172.0, 177.0)):
        c.grid_sample(at(n + 1), DAY, w, 0.0, 0.0, 0.0, False, 0.25, False)
    assert c.today.stop_spikes == 1 and c.stop_spikes_total == 1


def test_a_kettle_is_no_spike():
    c = ControlCost()
    c.on_limits_zero(at(0))
    for n, w in enumerate((170.0, 2200.0, 2210.0, 2190.0)):
        c.grid_sample(at(n + 1), DAY, w, 0.0, 0.0, 0.0, False, 0.25, False)
    assert c.stop_spikes_total == 0


def test_the_share_within_20_w():
    c = ControlCost()
    c.grid_sample(at(0), DAY, 0.0, 0.0, 0.0, 0.0, True, 0.25, False)
    for n, error in enumerate((5.0, -12.0, 40.0, None)):
        c.tracking_sample(1.0, error)
    assert c.today.summary()["within_20w"] == round(2 / 3, 3)


def test_a_new_day_keeps_yesterday():
    c = ControlCost()
    grid(c, 10, 100.0, room_dis=800.0)
    c.grid_sample(at(11), "2030-01-16", 50.0, 0.0, 800.0, 0.0, True, 0.25, False)
    assert c.today.day == "2030-01-16"
    assert c.yesterday["day"] == DAY and c.yesterday["avoidable_import_wh"] > 0


def test_the_value_is_the_control_error_of_today():
    c = ControlCost()
    assert c.value is None
    grid(c, 3600, 100.0, room_dis=800.0)
    c.battery_sample(at(0), DAY, 0, 0.0, None, 0.005, 0.25)
    c.battery_sample(at(10), DAY, 1, 0.0, None, 0.005, 0.25)
    assert c.value == 0.03


def test_stored_and_loaded_with_the_measurement():
    m = BatteryMeasure()
    c = m.control
    grid(c, 60, 100.0, room_dis=800.0)
    c.on_own_stop(at(0), "discharge")
    c.on_demand_begins(at(30), "discharge", 12)
    c.on_demand_episode(4.0, 2200.0, False)
    stored = m.to_dict()
    again = BatteryMeasure()
    again.load(stored)
    assert again.control.today.summary() == c.today.summary()
    assert again.control.returns == c.returns and again.control.episodes == c.episodes
    assert again.diagnostics()["control_cost"]["day"] == DAY


def test_an_old_store_without_it_loads():
    m = BatteryMeasure()
    m.load({"version": 1})
    assert m.control.today is None and m.control.value is None
