"""Payback: how long until the battery has earned what it cost.

Shown from 30 days of books, from the battery benefit since the start and the
Investment; next to it a wear cost per kWh as advice, never used by the plan.
"""

from datetime import date
from pathlib import Path
from types import SimpleNamespace

import pytest

from custom_components.zendure_restapi import cluster_entities as CE
from custom_components.zendure_restapi import economics as E
from custom_components.zendure_restapi import payback as P
from custom_components.zendure_restapi.measure import BatteryMeasure
from custom_components.zendure_restapi.sensor import ECONOMICS_SENSORS

TODAY = date(2030, 3, 30)


def test_payback_from_a_year_of_benefit():
    # €100 in 100 days: €365 a year; €3,650 invested pays back in 10 years.
    years, a = P.figures(3650.0, 100.0, "2029-12-21", TODAY, 8.0, 10000, "model")
    assert a["days"] == 100 and a["benefit_per_year"] == pytest.approx(365.0)
    assert years == 10.0
    assert a["earned_share"] == pytest.approx(2.7, abs=0.05)
    # 10,000 cycles until 70 %: on average 85 % of 8 kWh moves each cycle.
    assert a["wear_cost_advice"] == {"per_kwh": round(3650 / (8 * 10000 * 0.85), 4), "capacity_kwh": 8.0,
                                     "rated_cycles": 10000, "cycles_from": "model", "average_capacity": 0.85}


def test_from_a_full_day_or_the_first_round_trip_settled_after_thirty():
    # v1.10.4: shown as soon as there is something to go on.
    years, a = P.figures(3650.0, 2.0, "2030-03-30", TODAY, 8.0)
    assert a["days"] == 1 and years is None and a["benefit_per_year"] is None
    assert a["earned"] == 2.0 and a["earned_share"] is not None
    years, a = P.figures(3650.0, 2.0, "2030-03-30", TODAY, 8.0, cycled=True)
    assert years is not None and not a["settled"]
    years, a = P.figures(3650.0, 20.0, "2030-03-10", TODAY, 8.0)
    assert a["days"] == 21 and years is not None and not a["settled"]
    _years, a = P.figures(3650.0, 100.0, "2029-12-21", TODAY, 8.0)
    assert a["settled"]


def test_nothing_without_an_investment():
    years, a = P.figures(0.0, 100.0, "2029-12-21", TODAY, 8.0)
    assert years is None and a["earned_share"] is None and a["wear_cost_advice"] is None


def test_no_payback_while_the_battery_loses():
    years, _a = P.figures(3650.0, -5.0, "2029-12-21", TODAY, 8.0)
    assert years is None


def test_the_battery_sensor_reads_the_books_and_the_investment():
    d = next(d for d in ECONOMICS_SENSORS if d.key == "payback")
    m = BatteryMeasure()
    m.investment = lambda: 3650.0
    assert d.value(m) is None
    m.economics.since = "2020-01-01"
    m.economics.total["avoided_grid_cost"] = 500.0
    assert d.value(m) is not None and d.value(m) > 0
    assert d.attributes(m)["investment"] == 3650.0


def test_the_group_has_its_own_investment():
    own = E.Economics()
    own.since = "2020-01-01"
    own.total["avoided_grid_cost"] = 500.0
    cluster = SimpleNamespace(economics=own, cluster=SimpleNamespace(members={}))
    entry = SimpleNamespace(options={"investment": 3650.0})
    years, a = CE._payback(entry, cluster)
    assert years is not None and a["investment"] == 3650.0
    assert CE._payback(SimpleNamespace(options={}), cluster)[0] is None


def test_reset_economics_clears_the_payback_history_too():
    from custom_components.zendure_restapi.books_reset import battery_book_keys, cluster_book_keys

    assert "payback" in battery_book_keys() and "group_payback" in cluster_book_keys()


def test_history_shows_temperature_next_to_power():
    import json

    from custom_components.zendure_restapi import dashboard as D

    template = json.loads(D.TEMPLATE.read_text(encoding="utf-8"))
    history = next(v for v in template["views"] if v["path"] == "history")
    section = next(s for s in history["sections"]
                   if s["cards"][0].get("heading") == "Temperature, last 24 hours")
    chart = section["cards"][1]
    names = [s["name"] for s in chart["series"]]
    assert names == ["Discharging", "Charging", "Enclosure", "Pack 1"]
    assert [a["id"] for a in chart["yaxis"]] == ["power", "temp"]
    assert chart["graph_span"] == "24h"


def test_rated_cycles_per_model():
    from custom_components.zendure_restapi import battery_profiles as BP

    assert BP.rated_cycles("SolarFlow 3000 Mix AC+") == (10000, "model")
    assert BP.rated_cycles("SolarFlow 4000 Mix Pro") == (10000, "model")
    assert BP.rated_cycles("SolarFlow 2400 AC+") == (6000, "default")
    assert BP.rated_cycles(None) == (6000, "default")


def test_the_battery_uses_its_setting_before_its_model():
    from types import SimpleNamespace

    from custom_components.zendure_restapi.controller import ZendureController

    ctl = ZendureController.__new__(ZendureController)
    ctl.coordinator = SimpleNamespace(config_entry=SimpleNamespace(data={"model": "SolarFlow 3000 Mix AC+"}))
    ctl.settings = SimpleNamespace(get_int=lambda key: 0)
    assert ctl._rated_cycles() == (10000, "model")
    ctl.settings = SimpleNamespace(get_int=lambda key: 8000)
    assert ctl._rated_cycles() == (8000, "setting")


def test_a_group_weighs_its_batteries_by_capacity():
    big = SimpleNamespace(rated_cycles=lambda: (10000, "model"), usable_capacity=None, capacity_kwh=8.0)
    small = SimpleNamespace(rated_cycles=lambda: (6000, "default"), usable_capacity=2.0, capacity_kwh=2.4)
    cluster = SimpleNamespace(cluster=SimpleNamespace(members={
        "a": SimpleNamespace(controller=SimpleNamespace(measure=big)),
        "b": SimpleNamespace(controller=SimpleNamespace(measure=small)),
    }))
    assert CE._rated_cycles(cluster, 0) == (9200, "default")
    assert CE._rated_cycles(cluster, 7000) == (7000, "setting")


def test_the_wear_cost_advice_is_a_figure_of_its_own():
    d = next(d for d in ECONOMICS_SENSORS if d.key == "wear_cost_advice")
    m = BatteryMeasure()
    m.investment = lambda: 2016.95
    m.capacity_kwh = 7.79
    m.rated_cycles = lambda: (10000, "model")
    assert d.value(m) == round(2016.95 / (7.79 * 10000 * 0.85), 4)
    assert d.attributes(m)["cycles_from"] == "model"
    m.investment = lambda: 0.0
    assert d.value(m) is None


def test_history_shows_price_next_to_power():
    import json

    from custom_components.zendure_restapi import dashboard as D

    template = json.loads(D.TEMPLATE.read_text(encoding="utf-8"))
    history = next(v for v in template["views"] if v["path"] == "history")
    section = next(s for s in history["sections"] if s["cards"][0].get("heading") == "Import/export pricing, last 24 hours")
    chart = section["cards"][1]
    assert [s["name"] for s in chart["series"]] == ["Discharging", "Charging", "Import price", "Export price"]
    assert chart["zendure"] == {"needs": "sensor.price_control_import_price"}
    assert all(s["curve"] == "stepline" for s in chart["series"][2:])
    built = D.build_config(template, known={e for e in _known(template)} - {"sensor.price_control_import_price"},
                           battery=D.TEMPLATE_BATTERY, meter=None, external=False, ceiling=3000)
    headings = [s["cards"][0].get("heading") for v in built["views"] for s in v.get("sections", []) if s.get("cards")]
    assert "Import/export pricing, last 24 hours" not in headings


def _known(template):
    import json
    import re

    return set(re.findall(r"\b(?:sensor|number|select|switch|binary_sensor)\.[a-z0-9_]+", json.dumps(template)))


def test_a_battery_cluster_has_both_day_charts_a_virtual_cluster_the_prices():
    from custom_components.zendure_restapi import cluster_dashboard as CD

    group = {"power": "sensor.bc_battery_power", "import_price": "sensor.pc_import_price",
             "export_price": "sensor.pc_export_price"}
    members = [{"name": "A", "temperature": "sensor.a_enclosure_temperature",
                "pack_temperature": "sensor.a_pack_1_temperature"}]
    headings = [s["cards"][0]["heading"] for s in CD.day_extras(group, members) if s]
    assert headings == ["Import/export pricing, last 24 hours", "Temperature, last 24 hours"]
    # v1.10.8: all solid.
    lines = [x for s in CD.day_extras(group, members) if s for c in s["cards"] for x in c.get("series", [])
             if x.get("yaxis_id") in ("temp", "price")]
    assert [(x["name"], x.get("stroke_dash")) for x in lines] == [
        ("Import price", None), ("Export price", None), ("Enclosure", None), ("Pack 1", None)]
    # The copies of a Virtual cluster report no temperature: only the prices.
    copies = [{"name": "Copy 1"}]
    headings = [s["cards"][0]["heading"] for s in CD.day_extras(group, copies) if s]
    assert headings == ["Import/export pricing, last 24 hours"]
    assert CD.day_extras({"power": "sensor.bc_battery_power"}, copies) == []


def test_the_wear_cost_advice_shows_four_decimals():
    """As Wear cost under Price Control is set: 0.0305, not 0.031."""
    from custom_components.zendure_restapi import cluster_entities as CE
    from custom_components.zendure_restapi import sensor as S

    own = next(d for d in S.ECONOMICS_SENSORS if d.key == "wear_cost_advice")
    assert own.suggested_display_precision == 4
    assert CE.GROUP_WEAR_ADVICE.suggested_display_precision == 4


def test_on_history_the_prices_come_before_the_temperature():
    import json

    template = json.loads((Path(__file__).parent.parent / "custom_components" / "zendure_restapi" / "templates"
                           / "dashboard_zendure_restapi.json").read_text(encoding="utf-8"))
    history = next(v for v in template["views"] if v["path"] == "history")
    headings = [s["cards"][0].get("heading") for s in history["sections"]]
    assert headings.index("Import/export pricing, last 24 hours") + 1 == headings.index("Temperature, last 24 hours")

