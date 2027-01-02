"""Round trip margin: the figures behind the day plan's choice, shown and never steered on.

Per kWh out of the battery: the break-even spread with the efficiencies and
wear the plan uses, the spread of the next round trip in the plan, the best
executable spread over the prices ahead (buying before selling), and the
margin above break-even as the state.
"""

from datetime import datetime, timedelta, timezone

import pytest

from custom_components.zendure_restapi import roundtrip as R
from custom_components.zendure_restapi.dayplan import (
    ACTION_CHARGE,
    ACTION_DISCHARGE,
    ACTION_FOLLOW,
    ACTION_IDLE,
    Battery,
    Period,
    Plan,
    Tariff,
    make_plan,
)

T0 = datetime(2030, 3, 4, 0, 0, tzinfo=timezone.utc)
Q = timedelta(minutes=15)


def curve(imports, exports=None):
    exports = exports or imports
    return [(T0 + k * Q, imp, exp) for k, (imp, exp) in enumerate(zip(imports, exports))]


def plan_of(actions, charge, discharge, imp, exp=None):
    exp = exp or imp
    periods = [Period(T0 + k * Q, T0 + (k + 1) * Q, imp[k]) for k in range(len(actions))]
    return Plan(periods, actions, charge, discharge, imp, exp, 0.0, 0.0, 5.0)


HOME = Battery(usable_kwh=5.0, stored_kwh=0.0, charge_kw=2.0, discharge_kw=2.0, house_kw=2.0)


def test_break_even_is_the_loss_on_buying_plus_wear():
    # 0.95 x 0.95: 10.8 % of what was bought is lost on the way.
    assert R.break_even(0.20, 0.95, 0.95, 0.0) == pytest.approx(0.20 * (1 / 0.9025 - 1))
    assert R.break_even(0.20, 0.95, 0.95, 0.02) == pytest.approx(0.20 * (1 / 0.9025 - 1) + 0.02 / 0.95)
    assert R.break_even(0.20, 1.0, 1.0, 0.0) == 0.0


def test_the_best_spread_buys_before_it_sells():
    # The highest price comes first: selling then would need a time machine.
    rows = curve([0.40, 0.10, 0.25, 0.05, 0.20])
    best = R.best_spread(rows, 1)
    assert best["buy"] == 0.05 and best["sell"] == 0.20
    assert best["spread"] == pytest.approx(0.15)
    assert best["buy_at"] == (T0 + 3 * Q).isoformat() and best["sell_at"] == (T0 + 4 * Q).isoformat()
    assert R.best_spread(curve([0.30]), 1) is None


def test_to_the_grid_sells_at_the_export_value():
    rows = curve([0.10, 0.30], [0.02, 0.12])
    assert R.best_spread(rows, 2)["spread"] == pytest.approx(0.12 - 0.10)
    assert R.best_spread(rows, 1)["spread"] == pytest.approx(0.20)


def test_the_next_round_trip_comes_from_the_plan():
    imp = [0.10, 0.10, 0.20, 0.35, 0.35]
    plan = plan_of([ACTION_CHARGE, ACTION_CHARGE, ACTION_IDLE, ACTION_DISCHARGE, ACTION_DISCHARGE],
                   [0.5, 0.5, 0, 0, 0], [0, 0, 0, 0.4, 0.4], imp)
    f = R.figures(curve(imp), plan, HOME, 0.95, 0.95, 0.0, 0.0)
    trip = f["next_round_trip"]
    assert (trip["buy"], trip["sell"], trip["spread"]) == (0.10, 0.35, 0.25)
    assert trip["buy_from"] == T0.isoformat() and trip["sell_from"] == (T0 + 3 * Q).isoformat()
    assert f["source"] == R.SOURCE_PLANNED
    assert f["state"] == pytest.approx(0.25 - R.break_even(0.10, 0.95, 0.95, 0.0), abs=1e-4)
    assert f["raw_spread"] == pytest.approx(0.25)


def test_the_hurdle_adds_the_minimum_margin():
    imp = [0.10, 0.35]
    f = R.figures(curve(imp), None, None, 0.95, 0.95, 0.02, 0.03)
    assert f["hurdle"] - f["break_even"] == pytest.approx(0.03 / 0.95, abs=1e-4)


def test_without_a_round_trip_in_the_plan_the_best_spread_speaks():
    imp = [0.20, 0.21, 0.22]
    plan = plan_of([ACTION_IDLE] * 3, [0.0] * 3, [0.0] * 3, imp)
    f = R.figures(curve(imp), plan, HOME, 0.95, 0.95, 0.02, 0.0)
    assert f["next_round_trip"] is None and f["source"] == R.SOURCE_BEST
    # 2 cents spread does not cover 2 cents loss plus 2 cents wear: negative.
    assert f["state"] < 0


def test_net_metering_makes_home_and_grid_equal():
    tariff = Tariff(import_factor=1.0, import_surcharge=0.15, export_factor=1.0, export_surcharge=0.0,
                    net_metering=True, contains="spot")
    rows = [(T0 + k * Q, tariff.import_price(s), tariff.export_value(s)) for k, s in enumerate([0.01, 0.20])]
    f = R.figures(rows, None, None, 0.95, 0.95, 0.0, 0.0)
    assert f["best_spread_home"]["spread"] == f["best_spread_grid"]["spread"]


def test_without_prices_ahead_only_the_break_even_of_now():
    f = R.figures([], None, None, 0.95, 0.95, 0.02, 0.0, import_price=0.25)
    assert f["state"] is None and f["source"] is None
    assert f["break_even"] == pytest.approx(R.break_even(0.25, 0.95, 0.95, 0.02), abs=1e-4)
    assert f["best_spread_home"] is None and f["raw_spread"] is None


def test_measured_is_the_whole_round_trip():
    """Over whole cycles the cells and the battery management lose too: the
    measured round trip (here 84.6 %) is below the inverter alone (90.6 %)."""
    imp = [0.10, 0.35]
    measured = {"round_trip": 0.846, "cycles": 5, "inverter_charge": 0.953, "inverter_discharge": 0.951}
    f = R.figures(curve(imp), None, None, 0.95, 0.95, 0.02, 0.02, measured=measured)
    m = f["measured"]
    assert m["basis"] == "cycles" and m["round_trip"] == 0.846 and m["cycles"] == 5
    assert m["break_even"] == pytest.approx(R.break_even_round_trip(0.10, 0.846, 0.02, 0.95), abs=1e-4)
    assert m["hurdle"] == pytest.approx(m["break_even"] + 0.02 / 0.95, abs=1e-4)
    assert m["margin"] < f["state"]
    assert R.figures(curve(imp), None, None, 0.95, 0.95, 0.0, 0.0)["measured"] is None


def test_without_a_whole_cycle_the_inverter_is_measured():
    imp = [0.10, 0.35]
    measured = {"round_trip": None, "cycles": 0, "inverter_charge": 0.953, "inverter_discharge": 0.951}
    m = R.figures(curve(imp), None, None, 0.95, 0.95, 0.0, 0.0, measured=measured)["measured"]
    assert m["basis"] == "inverter" and m["round_trip"] == pytest.approx(0.953 * 0.951, abs=1e-3)
    assert m["break_even"] == pytest.approx(R.break_even(0.10, 0.953, 0.951, 0.0), abs=1e-4)


def test_the_attributes_are_grouped_so_no_decimal_is_lost():
    imp = [0.10, 0.35]
    f = R.figures(curve(imp), None, None, 0.95, 0.95, 0.02, 0.02)
    a = R.attributes(f)
    assert set(a) == {"source", "with_settings", "measured", "next_round_trip", "best_spread_home",
                      "best_spread_grid", "ahead"}
    w = a["with_settings"]
    assert w["break_even"] == f["break_even"] and w["hurdle"] == f["hurdle"] and w["margin"] == f["state"]
    assert w["round_trip"] == 0.902
    assert not any(isinstance(v, float) for v in a.values())


def test_following_the_meter_after_charging_is_a_round_trip():
    """Day plan with solar: charge in the afternoon, then follow the meter
    while the battery covers the house in the evening peak."""
    imp = [0.30, 0.31, 0.42, 0.40]
    plan = plan_of([ACTION_CHARGE, ACTION_FOLLOW, ACTION_FOLLOW, ACTION_FOLLOW],
                   [0.75, 0, 0, 0], [0, 0.0, 0.2, 0.2], imp, [0.25, 0.26, 0.26, 0.25])
    f = R.figures(curve(imp), plan, HOME, 0.95, 0.95, 0.02, 0.02)
    trip = f["next_round_trip"]
    assert f["source"] == R.SOURCE_PLANNED
    assert trip["sell_from"] == (T0 + 2 * Q).isoformat()
    assert trip["sell"] == pytest.approx(0.41)      # the house: the import price, not the export value
    assert f["next_discharge_from"] == (T0 + 2 * Q).isoformat()
    sentence = R.explanation(ACTION_FOLLOW, f, "EUR")
    assert sentence.startswith("Following the meter; charging from ")
    assert "to cover the house from " in sentence


def test_following_the_meter_without_a_round_trip():
    imp = [0.20, 0.20]
    plan = plan_of([ACTION_FOLLOW, ACTION_FOLLOW], [0, 0], [0.1, 0.1], imp)
    f = R.figures(curve(imp), plan, HOME, 0.95, 0.95, 0.02, 0.02)
    assert f["next_round_trip"] is None
    assert R.explanation(ACTION_FOLLOW, f).startswith("Following the meter: the sun and the house decide")


def test_the_figures_explain_a_real_plan():
    """The day plan charges at night and sells in the evening peak: the round
    trip it plans clears the hurdle, as the state shows."""
    spot = [0.02] * 8 + [0.10] * 8 + [0.30] * 8
    periods = [Period(T0 + k * Q, T0 + (k + 1) * Q, s) for k, s in enumerate(spot)]
    tariff = Tariff(import_factor=1.0, import_surcharge=0.0, export_factor=1.0, export_surcharge=0.0,
                    net_metering=True, contains="spot")
    battery = Battery(usable_kwh=2.0, stored_kwh=0.0, charge_kw=2.0, discharge_kw=2.0, house_kw=2.0)
    plan = make_plan(periods, tariff, battery, 0.02, 0.01)
    rows = [(p.start, tariff.import_price(p.value), tariff.export_value(p.value)) for p in periods]
    f = R.figures(rows, plan, battery, 0.95, 0.95, 0.02, 0.01)
    assert f["source"] == R.SOURCE_PLANNED
    assert f["state"] >= f["hurdle"] - f["break_even"]
    assert f["next_round_trip"]["buy"] == pytest.approx(0.02)
    assert f["next_round_trip"]["sell"] == pytest.approx(0.30)


# ── The reason in one sentence ─────────────────────────────────────

def test_one_sentence_per_action():
    imp = [0.10, 0.35]
    plan = plan_of([ACTION_CHARGE, ACTION_DISCHARGE], [0.5, 0], [0, 0.4], imp)
    f = R.figures(curve(imp), plan, HOME, 0.95, 0.95, 0.0, 0.0)
    assert R.explanation(ACTION_CHARGE, f, "€").startswith("Charging: selling from ")
    assert "€ 0.2" in R.explanation(ACTION_CHARGE, f, "€")
    assert R.explanation(ACTION_DISCHARGE, f).startswith("Discharging:")
    assert R.explanation(ACTION_FOLLOW, f).startswith("Following the meter; charging from ")
    assert R.explanation(ACTION_IDLE, None) is None


def test_waiting_says_why():
    flat = [0.20, 0.21, 0.22]
    plan = plan_of([ACTION_IDLE] * 3, [0.0] * 3, [0.0] * 3, flat)
    f = R.figures(curve(flat), plan, HOME, 0.95, 0.95, 0.02, 0.0)
    assert R.explanation(ACTION_IDLE, f).startswith("Waiting: the best round trip ahead stays ")
    assert "below break-even" in R.explanation(ACTION_IDLE, f)
    small = [0.10, 0.13]
    f = R.figures(curve(small), plan_of([ACTION_IDLE] * 2, [0.0] * 2, [0.0] * 2, small), HOME,
                  0.95, 0.95, 0.0, 0.05)
    assert "below the minimum margin" in R.explanation(ACTION_IDLE, f)


def test_holding_the_stock_for_later():
    imp = [0.20, 0.20, 0.35]
    plan = plan_of([ACTION_IDLE, ACTION_IDLE, ACTION_DISCHARGE], [0.0] * 3, [0, 0, 0.4], imp)
    f = R.figures(curve(imp), plan, HOME, 0.95, 0.95, 0.0, 0.0)
    assert f["next_discharge_from"] == (T0 + 2 * Q).isoformat()
    assert R.explanation(ACTION_IDLE, f).startswith("Holding: the stored energy is worth more from ")


# ── On Price Control ───────────────────────────────────────────────

class _Settings:
    def __init__(self, **values):
        self.values = dict(values)

    def get(self, key):
        return self.values.get(key)

    def get_float(self, key):
        return float(self.values.get(key) or 0)


def _price_control(decision="day_plan", status="between"):
    from types import SimpleNamespace

    from custom_components.zendure_restapi import const as C
    from custom_components.zendure_restapi.pricecontrol import PriceControl

    pc = PriceControl.__new__(PriceControl)
    settings = _Settings(**{C.OPT_PRICE_DECISION: decision})
    for key, value in ((C.OPT_CHARGE_EFFICIENCY, 95.0), (C.OPT_DISCHARGE_EFFICIENCY, 95.0),
                       (C.OPT_WEAR_COST, 0.02), (C.OPT_MIN_MARGIN, 0.0)):
        settings.values[key] = value
    pc._settings = settings
    pc.group = False
    pc.hass = SimpleNamespace(config=SimpleNamespace(currency="EUR"), data={})
    pc._battery_entry_id = "battery"
    pc.status = status
    pc.price = 0.25
    pc.import_price = 0.25
    imp = [0.20, 0.21, 0.22]
    pc.price_curve = curve(imp)
    pc.plan = plan_of([ACTION_IDLE] * 3, [0.0] * 3, [0.0] * 3, imp)
    pc.plan_battery = HOME
    return pc


def test_price_control_shows_the_figures_with_its_own_settings():
    pc = _price_control()
    f = pc.round_trip
    assert f["eta_charge"] == 0.95 and f["wear"] == 0.02 and f["measured"] is None
    assert f["source"] == R.SOURCE_BEST and f["state"] < 0
    assert pc.explanation().startswith("Waiting: the best round trip ahead stays EUR ")


def test_price_control_explains_the_bands_and_the_states_without_a_plan():
    from custom_components.zendure_restapi import const as C

    pc = _price_control(decision=C.DECISION_BANDS, status=C.PRICE_STATUS_CHEAP)
    assert pc.explanation().startswith("Cheap: the price 0.25")
    pc.status = C.PRICE_STATUS_OFF
    assert pc.explanation() is None
    pc.status = C.PRICE_STATUS_NO_PRICE
    assert pc.explanation().startswith("No price:")
    pc.status = C.PRICE_STATUS_PAUSED
    assert pc.explanation().startswith("Paused:")


def test_the_price_tab_shows_the_figures_as_a_table():
    import json
    from pathlib import Path

    from custom_components.zendure_restapi import books_cards as BC

    root = Path(__file__).parent.parent / "custom_components" / "zendure_restapi" / "templates"
    template = json.loads((root / "dashboard_zendure_restapi.json").read_text(encoding="utf-8"))
    view = next(v for v in template["views"] if v["path"] == "price-control")
    # The two tables side by side in a section of their own, under the plan
    # with its chart, which follows Plan and result.
    index = next(i for i, s in enumerate(view["sections"]) if s["cards"][0].get("heading") == "Plan and result")
    assert all(c["type"] != "markdown" for c in view["sections"][index]["cards"])
    assert any(c["type"] == "custom:apexcharts-card" for c in view["sections"][index + 1]["cards"])
    block = view["sections"][index + 2]
    assert block["column_span"] == 4
    figures, spreads = block["cards"]
    entity = "sensor.price_control_round_trip_margin"
    # Two blocks side by side: the figures per kWh and the spreads.
    assert figures["content"] == BC.round_trip_table(entity)
    assert spreads["content"] == BC.round_trip_spreads(entity)
    for card in (figures, spreads):
        assert card["type"] == "markdown"
        assert card["zendure"] == {"needs": entity}
        assert card["grid_options"]["columns"] == 24
    for row in ("| Round trip |", "| Break-even |", "| Hurdle |", "| **Margin** |"):
        assert row in figures["content"]
    for row in ("| Next round trip |", "| Best to the house |", "| Best to the grid |"):
        assert row in spreads["content"]


def test_prices_and_temperatures_are_solid_and_thin():
    import json
    from pathlib import Path

    root = Path(__file__).parent.parent / "custom_components" / "zendure_restapi" / "templates"
    template = json.loads((root / "dashboard_zendure_restapi.json").read_text(encoding="utf-8"))
    history = next(v for v in template["views"] if v["path"] == "history")
    dashed = [s for sec in history["sections"] for c in sec["cards"] for s in c.get("series", [])
              if s.get("yaxis_id") in ("temp", "price")]
    assert len(dashed) == 4
    # v1.10.8: solid, as thin as the other lines, in light tints.
    assert [(s["name"], s.get("color"), s.get("stroke_dash"), s.get("stroke_width")) for s in dashed] == [
        ("Import price", "#488FC2", None, 1.5), ("Export price", "#8353D1", None, 1.5),
        ("Enclosure", "#C99000", None, 1.5), ("Pack 1", "#4269D0", None, 1.5)]


def test_times_are_shown_to_the_minute():
    """The plan starts at the moment it is made: the attributes show that to
    the minute, the calculation keeps the moment."""
    from custom_components.zendure_restapi.dayplan import stamp

    now = T0 + timedelta(minutes=9, seconds=7, microseconds=905417)
    assert stamp(now) == (T0 + timedelta(minutes=9)).isoformat()
    imp = [0.30, 0.42]
    periods = [Period(now, T0 + Q, imp[0]), Period(T0 + Q, T0 + 2 * Q, imp[1])]
    plan = Plan(periods, [ACTION_FOLLOW, ACTION_FOLLOW], [0, 0], [0.1, 0.1], imp, imp, 0.0, 0.0, 5.0)
    assert plan.ranges(ACTION_FOLLOW)[0]["start"] == (T0 + timedelta(minutes=9)).isoformat()
    f = R.figures([(p.start, v, v) for p, v in zip(periods, imp)], plan, HOME, 0.95, 0.95, 0.0, 0.0)
    assert f["next_discharge_from"] == (T0 + timedelta(minutes=9)).isoformat()
    assert f["best_spread_home"]["buy_at"] == (T0 + timedelta(minutes=9)).isoformat()


# ── What Expected margin is made of ────────────────────────────────

def _identity(plan):
    b = plan.breakdown
    return b["revenue"] - b["cost"] - b["wear"] + b["stock_value"]


def test_the_plan_margin_is_its_parts():
    spot = [0.02] * 8 + [0.10] * 8 + [0.30] * 8
    periods = [Period(T0 + k * Q, T0 + (k + 1) * Q, s) for k, s in enumerate(spot)]
    tariff = Tariff(import_factor=1.21, import_surcharge=0.13, export_factor=1.0, export_surcharge=0.02,
                    net_metering=False, contains="spot")
    battery = Battery(usable_kwh=2.0, stored_kwh=0.5, charge_kw=2.0, discharge_kw=2.0, house_kw=0.5, sell=True)
    plan = make_plan(periods, tariff, battery, 0.02, 0.01)
    b = plan.breakdown
    assert _identity(plan) == pytest.approx(plan.margin, abs=1e-9)
    assert b["charged_from_grid_kwh"] == pytest.approx(sum(plan.charge_kwh))
    assert b["discharged_to_house_kwh"] + b["discharged_to_grid_kwh"] == pytest.approx(sum(plan.discharge_kwh))
    assert b["discharged_to_grid_kwh"] > 0 and b["charged_from_surplus_kwh"] == 0.0
    assert b["full_cycles"] > 0


def test_the_solar_plan_margin_is_its_parts():
    spot = [0.10] * 8 + [0.05] * 8 + [0.30] * 8
    periods = [Period(T0 + k * Q, T0 + (k + 1) * Q, s) for k, s in enumerate(spot)]
    tariff = Tariff(import_factor=1.21, import_surcharge=0.13, export_factor=1.0, export_surcharge=0.02,
                    net_metering=False, contains="spot")
    battery = Battery(usable_kwh=3.0, stored_kwh=0.5, charge_kw=2.0, discharge_kw=2.0, house_kw=0.4)
    sun = [0.0] * 8 + [0.5] * 8 + [0.0] * 8
    plan = make_plan(periods, tariff, battery, 0.02, 0.01, sun_kwh=sun)
    b = plan.breakdown
    assert _identity(plan) == pytest.approx(plan.margin, abs=1e-9)
    assert b["charged_from_surplus_kwh"] > 0            # the sun at midday
    assert b["discharged_to_house_kwh"] > 0             # the evening


def test_expected_margin_shows_its_parts():
    from types import SimpleNamespace

    from custom_components.zendure_restapi.price_entities import MarginSensor

    spot = [0.02] * 4 + [0.30] * 4
    periods = [Period(T0 + k * Q, T0 + (k + 1) * Q, s) for k, s in enumerate(spot)]
    tariff = Tariff(import_factor=1.0, import_surcharge=0.0, export_factor=1.0, export_surcharge=0.0,
                    net_metering=True, contains="spot")
    battery = Battery(usable_kwh=1.0, stored_kwh=0.0, charge_kw=2.0, discharge_kw=2.0, house_kw=2.0)
    sensor = MarginSensor.__new__(MarginSensor)
    sensor._price = SimpleNamespace(plan=make_plan(periods, tariff, battery, 0.0, 0.0))
    a = sensor.extra_state_attributes
    assert {"revenue", "cost", "wear", "stock_value", "stock_change_kwh", "charged_from_grid_kwh",
            "discharged_to_house_kwh", "discharged_to_grid_kwh", "full_cycles", "stock", "plan_until"} <= set(a)
    assert a["revenue"] - a["cost"] - a["wear"] + a["stock_value"] == pytest.approx(sensor.native_value, abs=0.02)
    assert set(a["stock"]) == {"valued_at", "kwh_now"}
