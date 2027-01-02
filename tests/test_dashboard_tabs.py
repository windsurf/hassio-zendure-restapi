"""The battery dashboard in seven tabs (v1.10.0).

Battery, Price Control, History, Economics, Profiling, Settings and Device
(Economics after History since v1.10.1); a
tab left without a section for this device is not made, and no tab, section
or chart is left empty.
"""

import json
import re

from custom_components.zendure_restapi import dashboard as D

TABS = ["Battery", "Price Control", "History", "Economics", "Profiling", "Settings", "Device"]
ICONS = ["mdi:home-battery", "mdi:cash-clock", "mdi:chart-timeline-variant", "mdi:cash-multiple",
         "mdi:account-clock-outline", "mdi:tune", "mdi:chip"]


def build(known: set[str]) -> dict:
    template = json.loads(D.TEMPLATE.read_text(encoding="utf-8"))
    return D.build_config(template, known=known, battery=D.TEMPLATE_BATTERY, meter=D.TEMPLATE_P1,
                          external=False, ceiling=D.TEMPLATE_CEILING, price=D.TEMPLATE_PRICE)


def everything() -> set[str]:
    return set(re.findall(r"\b[a-z_]+\.[a-z0-9_]+", D.TEMPLATE.read_text(encoding="utf-8")))


def test_seven_tabs_with_their_icons():
    views = build(everything())["views"]
    assert [v["title"] for v in views] == TABS
    assert [v["icon"] for v in views] == ICONS
    assert views[0]["path"] == "zendure-restapi"


def test_no_empty_tab_section_or_chart():
    for view in build(everything())["views"]:
        assert view["sections"], view["title"]
        for section in view["sections"]:
            assert any(c.get("type") != "heading" for c in section["cards"])
            for card in section["cards"]:
                if "series" in card:
                    assert card["series"]


def test_a_tab_without_any_section_goes():
    # Without Price Control and without its amounts: no Price Control tab, no Economics tab.
    books = ("control_cost", "relay_cost", "cost_price", "battery_benefit", "battery_benefit_since_start", "economic_efficiency",
             "stored_energy_cost", "discharge_value", "grid_to_battery", "pv_to_battery", "battery_to_home",
             "battery_to_grid", "investment", "rated_cycles", "wear_cost_advice", "payback", "grid_cost",
             "round_trip_efficiency_ac")
    known = {e for e in everything() if "price_control" not in e and not e.endswith(books)}
    titles = [v["title"] for v in build(known)["views"]]
    assert "Price Control" not in titles and "Economics" not in titles
    assert titles[0] == "Battery" and "Settings" in titles and "Device" in titles


def test_the_settings_of_the_control_are_on_settings_not_on_the_first_tab():
    views = {v["title"]: v for v in build(everything())["views"]}
    def entities(view):
        return {c.get("entity") for s in view["sections"] for c in s["cards"]}
    first, settings = entities(views["Battery"]), entities(views["Settings"])
    for key in ("number.{b}charge_buffer", "select.{b}meter_source", "number.{b}trim_strength",
                "switch.{b}keep_converter_ready"):
        entity = key.format(b=D.TEMPLATE_BATTERY)
        assert entity in settings and entity not in first, entity
    # v1.10.3: Trace recording next to the controller status as well, as on a cluster.
    trace = f"switch.{D.TEMPLATE_BATTERY}trace_recording"
    assert trace in settings and trace in first


def test_tables_carry_no_explanation_only_an_empty_one_says_why():
    profiling = next(v for v in build(everything())["views"] if v["title"] == "Profiling")
    texts = [c["content"] for s in profiling["sections"] for c in s["cards"] if c.get("type") == "markdown"]
    assert texts
    assert not any("Reference: measured" in t or "Spot efficiency" in t for t in texts)
    # Without data the table gives way to one short line.
    assert any("appears once" in t for t in texts)


def _cards(node):
    if isinstance(node, dict):
        yield node
        for value in node.values():
            yield from _cards(value)
    elif isinstance(node, list):
        for value in node:
            yield from _cards(value)


def test_cards_follow_the_entity_and_leave_out_the_defaults():
    # v1.10.1: a card with an entity shows the entity's own icon, unless it shows
    # an attribute; features at the bottom is the default and is not written.
    import yaml
    from pathlib import Path
    for name in ("zendure_restapi", "battery_cluster", "virtual_cluster"):
        config = yaml.safe_load((Path(D.TEMPLATE).parents[3] / "dashboard" / f"{name}.yaml").read_text(encoding="utf-8"))
        for card in _cards(config):
            assert card.get("features_position") != "bottom", name
            if isinstance(card.get("entity"), str) and card.get("type") != "heading" and "icon" in card:
                # The one exception: the external solar sensor, named after its device.
                solar = card.get("name") == [{"type": "device"}, {"type": "entity"}]
                assert solar or "state_content" in card or "attribute" in card, (name, card["entity"])


def test_the_power_of_each_pack_on_the_first_tab_names_its_pack():
    # The pack is a device of its own: on Power flow, outside the pack's own
    # section, its power reads "Pack N Power" instead of a bare "Power". The
    # grid meter's energy keeps the entity's name.
    known = everything() | {f"sensor.{D.TEMPLATE_BATTERY}pack_2_power"}
    first = build(known)["views"][0]
    tiles = [c for c in _cards(first) if isinstance(c.get("entity"), str) and c["entity"].endswith("_power")
             and "_pack_" in c["entity"]]
    assert [c["entity"].rsplit(".", 1)[1].replace(D.TEMPLATE_BATTERY, "") for c in tiles] == ["pack_1_power", "pack_2_power"]
    for n, card in enumerate(tiles, start=1):
        assert card["name"] == [{"type": "text", "text": f"Pack {n}"}, {"type": "entity"}]
    for card in _cards(first):
        if isinstance(card.get("entity"), str) and card["entity"].startswith(f"sensor.{D.TEMPLATE_P1}energy"):
            assert card.get("name") == {"type": "entity"}


def test_the_solar_forecast_source_is_chosen_on_the_tile():
    # As Decision above it: a select on the tile itself, inline, a full row.
    config = build(everything())
    tiles = [c for c in _cards(config) if c.get("entity", "").endswith("solar_forecast_source")]
    assert tiles
    for card in tiles:
        assert card["features"] == [{"type": "select-options"}]
        assert card["features_position"] == "inline" and card["grid_options"] == {"columns": 12, "rows": 1}
