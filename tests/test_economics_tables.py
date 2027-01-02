"""The Economics tab as tables (v1.10.3).

The books show as three tables: the result with its four parts per period,
the energy flows per period with what is stored now, and the prices per kWh.
No tiles for the books and no bar charts. The battery template holds the text
these functions give, and a cluster gets the same tables for its own sensors.
"""

from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path
from types import SimpleNamespace

import jinja2

from custom_components.zendure_restapi import books_cards as BC
from custom_components.zendure_restapi import cluster_dashboard as CD
from custom_components.zendure_restapi import cluster_entities as CE

ROOT = Path(__file__).resolve().parents[1] / "custom_components" / "zendure_restapi"
B = "sensor.zendure_solarflow_3000_mix_ac_"

STATES = {
    B + "battery_benefit": ("-0.63", {
        "unit_of_measurement": "EUR", "since": "2026-11-08",
        "today": {"benefit": -0.63, "including_stored_at_cost": -0.02, "grid_charging_cost": 1.2,
                  "pv_opportunity_cost": 0.28, "avoided_grid_cost": 0.54, "feed_in_revenue": 0.31},
        "yesterday": None,
        "since_start": {"benefit": -3.37, "including_stored_at_cost": 0.0, "grid_charging_cost": 4.88,
                        "pv_opportunity_cost": 0.28, "avoided_grid_cost": 1.46, "feed_in_revenue": 0.32},
    }),
    B + "grid_to_battery": ("12.417", {"today": 2.893, "yesterday": 9.524, "since": "2026-11-08"}),
    B + "pv_to_battery": ("0.768", {"today": 0.762, "yesterday": 0.005}),
    B + "battery_to_home": ("3.148", {"today": 1.167, "yesterday": 1.981}),
    B + "battery_to_grid": ("unavailable", {}),
    B + "stored_energy_cost": ("0.4136", {"unit_of_measurement": "EUR/kWh", "stored_kwh": 8.21,
                                           "share_from_pv": 0.09, "break_even_price": 0.4554}),
    B + "discharge_value": ("0.4565", {"unit_of_measurement": "EUR/kWh", "since": "2026-11-08"}),
    B + "economic_efficiency": ("34.6", {}),
}


def render(text: str) -> str:
    """Render as Home Assistant would, with just the functions the tables use."""
    env = jinja2.Environment()
    env.globals["states"] = lambda e: STATES.get(e, ("unknown", {}))[0]
    env.globals["state_attr"] = lambda e, k: STATES.get(e, ("", {}))[1].get(k)
    env.globals["as_timestamp"] = lambda v: datetime.fromisoformat(v).replace(tzinfo=timezone.utc).timestamp()
    env.filters["timestamp_custom"] = lambda ts, fmt: datetime.fromtimestamp(ts, timezone.utc).strftime(fmt)
    return env.from_string(text).render()


def test_the_result_shows_the_parts_per_period():
    text = render(BC.result_table(B + "battery_benefit"))
    assert "EUR" not in text and "since start" not in text, "the sign in each cell, the day in the column head"
    assert text.lstrip().startswith("| | Today | Yesterday | Overall |")
    assert "| Avoided grid cost | +€0.54 | – | +€1.46 |" in text
    assert "| Grid charging cost | -€1.20 | – | -€4.88 |" in text, "a cost counts negative"
    assert "| **Battery benefit** | **-€0.63** | **–** | **-€3.37** |" in text
    assert "| With the stored energy at cost | -€0.02 | – | €0.00 |" in text


def test_the_energy_flows_per_period_and_what_is_stored():
    text = render(BC.energy_table({k: B + k for k, _ in BC.FLOW_NAMES}, B + "stored_energy_cost"))
    assert text.startswith("| | Today | Yesterday | Overall |"), "no unit line above the table"
    assert "| Grid to battery | 2.89 kWh | 9.52 kWh | 12.42 kWh |" in text
    assert "| Battery to grid | – | – | – |" in text
    assert "Stock in the books: 8.21 kWh, 9 % from solar" in text


def test_per_kwh_leaves_out_what_is_not_there():
    text = render(BC.per_kwh_table(B + "stored_energy_cost", B + "discharge_value", B + "economic_efficiency"))
    lines = [line for line in text.splitlines() if line.startswith("|")]
    assert lines[0] == "| | Value |", "a header with a name: no empty first row"
    assert "| Stored energy cost, now | €0.414/kWh |" in lines
    assert "| Break-even price, now | €0.455/kWh |" in lines
    assert not any("Average import price" in line for line in lines)
    assert "| Discharge value, overall | €0.457/kWh |" in lines
    assert "| Economic efficiency, overall | 34.6 % |" in lines, "without a day the start"


def test_a_missing_value_is_a_dash_without_a_unit():
    STATES[B + "discharge_value"] = ("unknown", {"unit_of_measurement": "EUR/kWh"})
    try:
        text = render(BC.per_kwh_table(None, B + "discharge_value", None))
    finally:
        STATES[B + "discharge_value"] = ("0.4565", {"unit_of_measurement": "EUR/kWh", "since": "2026-11-08"})
    assert "| Discharge value, overall | \u2013 |" in text
    assert "\n\n|" not in text.split("|:--|--:|", 1)[1], "no empty line inside the table"


def _economics_view() -> dict:
    template = json.loads((ROOT / "templates" / "dashboard_zendure_restapi.json").read_text(encoding="utf-8"))
    return next(v for v in template["views"] if v["path"] == "economics")


def test_the_battery_tab_is_tables_without_charts():
    view = _economics_view()
    headings = [c["heading"] for s in view["sections"] for c in s["cards"] if c["type"] == "heading"]
    assert headings == ["Control and prices", "Result", "Energy flows", "Per kWh",
                        "Margins", "Grid and payback", "Overall", "Energy overall"]
    kinds = {c["type"] for s in view["sections"] for c in s["cards"]}
    assert "statistics-graph" not in kinds and "custom:apexcharts-card" not in kinds
    books = [c for s in view["sections"][1:4] for c in s["cards"] if c["type"] != "heading"]
    assert all(c["type"] == "markdown" for c in books)


def test_the_template_holds_what_the_functions_give():
    cards = [c for s in _economics_view()["sections"][1:4] for c in s["cards"] if c["type"] == "markdown"]
    assert [c["content"] for c in cards] == [
        BC.result_table(B + "battery_benefit", B + "grid_cost"),
        BC.energy_table({k: B + k for k, _ in BC.FLOW_NAMES}, B + "stored_energy_cost"),
        BC.per_kwh_table(B + "stored_energy_cost", B + "discharge_value", B + "economic_efficiency",
                         B + "round_trip_efficiency_ac"),
    ]
    assert [c["zendure"]["needs"] for c in cards] == [
        B + "battery_benefit", B + "grid_to_battery", B + "stored_energy_cost"]


def test_a_cluster_gets_the_same_tables_for_its_own_sensors():
    g = "sensor.virtual_cluster_"
    group = {"control_cost": g + "control_cost", "battery_benefit": g + "battery_benefit",
             "stored_energy_cost": g + "stored_energy_cost", "economic_efficiency": g + "economic_efficiency",
             **{k: g + k for k, _ in BC.FLOW_NAMES}}
    view = CD.economics_view(group)
    headings = [c["heading"] for s in view["sections"] for c in s["cards"] if c["type"] == "heading"]
    assert headings == ["Control and prices", "Result", "Energy flows", "Per kWh",
                        "Margins", "Overall", "Energy overall"]
    text = json.dumps(view)
    assert "statistics-graph" not in text and "Discharge value" not in text
    assert g + "battery_benefit" in text and g + "grid_to_battery" in text


def test_a_cluster_without_books_has_no_tables():
    view = CD.economics_view({"control_cost": "sensor.x_control_cost"})
    assert [s["cards"][0]["heading"] for s in view["sections"]] == ["Control and prices"]


def test_the_group_flows_carry_their_periods():
    books = SimpleNamespace(today={"grid_to_battery": 1.25}, yesterday=None, this_month={"grid_to_battery": 3.5})
    cluster = SimpleNamespace()
    original = CE._economies
    CE._economies = lambda c: [books]
    try:
        assert CE._period_flow(cluster, "today", "grid_to_battery") == 1.25
        assert CE._period_flow(cluster, "this_month", "grid_to_battery") == 3.5
        # Without a yesterday in any of the books the group has none either
        # (v1.10.3; a day of zeros until then); one without counts as nothing.
        assert CE._period_flow(cluster, "yesterday", "grid_to_battery") is None
        CE._economies = lambda c: [books, SimpleNamespace(yesterday={"grid_to_battery": 0.5})]
        assert CE._period_flow(cluster, "yesterday", "grid_to_battery") == 0.5
    finally:
        CE._economies = original


def test_another_currency_shows_its_code():
    STATES[B + "battery_benefit"][1]["unit_of_measurement"] = "CHF"
    try:
        text = render(BC.result_table(B + "battery_benefit"))
    finally:
        STATES[B + "battery_benefit"][1]["unit_of_measurement"] = "EUR"
    assert "| Avoided grid cost | +CHF 0.54 |" in text


def test_the_control_and_prices_tiles_as_on_the_cluster():
    view = _economics_view()
    entities = [c.get("entity") for c in view["sections"][0]["cards"][1:]]
    # v1.10.4: Investment and Payback between the prices and the control cost.
    assert entities == ["number." + B[7:] + "relay_cost", "number." + B[7:] + "cost_price",
                        "number." + B[7:] + "investment", "number." + B[7:] + "rated_cycles", B + "wear_cost_advice",
                        B + "payback",
                        B + "control_cost"]
    wide = view["sections"][0]["cards"][-1]
    assert wide["grid_options"] == {"columns": 12, "rows": 2} and wide["features"][0]["type"] == "trend-graph"
    assert "realized_margin" not in json.dumps(view["sections"][0]), "the margins are under the tables"


def test_the_group_books_name_the_day_they_started():
    books = [SimpleNamespace(since="2026-11-09"), SimpleNamespace(since="2026-11-07"), SimpleNamespace(since=None)]
    original = CE._economies
    CE._economies = lambda c: books
    try:
        assert CE._since(SimpleNamespace()) == "2026-11-07"
        CE._economies = lambda c: [SimpleNamespace(since=None)]
        assert CE._since(SimpleNamespace()) is None
    finally:
        CE._economies = original


def test_the_trends_under_the_tables_as_on_profiling():
    view = _economics_view()
    groups = {s["cards"][0]["heading"]: [c["entity"] for c in s["cards"][1:]] for s in view["sections"][4:]}
    assert groups["Margins"] == ["sensor.price_control_expected_margin", "sensor.price_control_realized_margin",
                                 "sensor.price_control_round_trip_margin", B + "battery_benefit"]
    # v1.10.4: Grid and payback; the round trip since the start.
    assert groups["Grid and payback"] == [B + "grid_cost", B + "wear_cost_advice", B + "payback"]
    assert groups["Overall"] == [B + "economic_efficiency", B + "discharge_value", B + "stored_energy_cost",
                                     B + "round_trip_efficiency_ac"]
    assert groups["Energy overall"] == [B + k for k, _ in BC.FLOW_NAMES]
    for s in view["sections"][4:]:
        for c in s["cards"][1:]:
            assert c["grid_options"] == {"columns": 12, "rows": 2}
            assert c["features"] == [{"type": "trend-graph", "hours_to_show": 168}]


def test_a_cluster_shows_the_margins_of_its_price_control():
    g = "sensor.virtual_cluster_"
    group = {"battery_benefit": g + "battery_benefit", "expected_margin": "sensor.pc_expected_margin",
             "realized_margin": "sensor.pc_realized_margin", "battery_benefit_total": g + "battery_benefit_total"}
    view = CD.economics_view(group)
    margins = next(s for s in view["sections"] if s["cards"][0]["heading"] == "Margins")
    assert [c["entity"] for c in margins["cards"][1:]] == ["sensor.pc_expected_margin", "sensor.pc_realized_margin",
                                                           g + "battery_benefit"]
