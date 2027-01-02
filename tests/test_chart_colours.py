"""Prices and temperatures on History: calm, solid lines, one price line with net metering (v1.10.8)."""
from custom_components.zendure_restapi import cluster_dashboard as CD

GROUP = {"power": "sensor.vc_battery_power", "soc": "sensor.vc_soc", "virtual_grid": "sensor.vc_grid",
         "import_price": "sensor.pc_import_price", "export_price": "sensor.pc_export_price"}


def _prices(group):
    (section,) = [s for s in CD.day_extras(group, [{"name": "Copy 1"}]) if s]
    return [x for x in section["cards"][1]["series"] if x.get("yaxis_id") == "price"]


def test_import_and_export_price_solid_and_thin():
    assert [(x["name"], x["color"], x.get("stroke_dash"), x["stroke_width"]) for x in _prices(GROUP)] == [
        ("Import price", "#488FC2", None, 1.5), ("Export price", "#8353D1", None, 1.5)]


def test_net_metering_draws_one_price_line_in_the_import_colour():
    series = _prices({**GROUP, "net_metering": True})
    assert [(x["name"], x["entity"], x["color"]) for x in series] == [
        ("Import/Export price", "sensor.pc_import_price", "#488FC2")]


def test_net_metering_on_reads_the_switch():
    from types import SimpleNamespace
    from custom_components.zendure_restapi import dashboard as D
    states = {"switch.cluster_price_control_net_metering": "on", "switch.other_price_control_net_metering": "off"}
    hass = SimpleNamespace(states=SimpleNamespace(
        get=lambda e: SimpleNamespace(state=states[e]) if e in states else None))
    assert D.net_metering_on(hass, "cluster_price_control_")
    assert not D.net_metering_on(hass, "other_price_control_")
    assert not D.net_metering_on(hass, "missing_")
    assert not D.net_metering_on(hass, None)


def test_battery_dashboard_merges_the_prices_with_net_metering():
    import json
    from pathlib import Path
    from custom_components.zendure_restapi import dashboard as D
    root = Path(D.__file__).parent / "templates" / "dashboard_zendure_restapi.json"
    template = json.loads(root.read_text(encoding="utf-8"))
    known = {s["entity"] for v in template["views"] for sec in v.get("sections", [])
             for c in sec.get("cards", []) for s in c.get("series", []) if s.get("entity")}

    def names(net):
        cfg = D.build_config(template, known=known, battery="zendure_solarflow_3000_mix_ac_", meter=None,
                             external=False, ceiling=3000, price="price_control_", net_metering=net)
        return [s["name"] for v in cfg["views"] for sec in v["sections"] for c in sec["cards"]
                for s in c.get("series", []) if s.get("yaxis_id") == "price"]
    assert names(False) == ["Import price", "Export price"]
    assert names(True) == ["Import/Export price"]


def test_temperature_shades_gold_and_blue():
    assert CD.ENCLOSURE_SHADES[0] == "#C99000" and CD.PACK_SHADES[0] == "#4269D0"
    assert len(set(CD.ENCLOSURE_SHADES)) == len(set(CD.PACK_SHADES)) == 6


def test_lines_in_the_colours_of_the_energy_dashboard():
    """Areas keep their colours; the lines follow the Energy dashboard (v1.10.8)."""
    import json
    from pathlib import Path
    from custom_components.zendure_restapi import dashboard as D
    assert CD.SOC_COLOR == "#0F9D58" and CD.SOC_SHADES[0] == "#66BB6A"
    assert CD._solar_forecast_series("sensor.x")["color"] == "#FF9800"
    template = json.loads((Path(D.__file__).parent / "templates" / "dashboard_zendure_restapi.json").read_text(encoding="utf-8"))
    lines, areas = {}, {}
    for v in template["views"]:
        for sec in v.get("sections", []):
            for c in sec.get("cards", []):
                for x in c.get("series", []):
                    (areas if x.get("type") == "area" else lines).setdefault(x["name"], set()).add(x["color"])
    assert lines["SoC"] == {"#0F9D58"} and lines["PV forecast"] == {"#FF9800"}
    assert areas["Grid"] == {"#1E88E5"} and areas["Charging"] == {"#E53935"}
    assert areas["Discharging"] == {"#4CAF50"} and areas["PV"] == {"#FFB300"}
