"""The battery dashboard in seven tabs (v1.10.0).

Battery, Economics, Price Control, History, Profiling, Settings and Device; a
tab left without a section for this device is not made, and no tab, section
or chart is left empty.
"""

import json
import re

from custom_components.zendure_restapi import dashboard as D

TABS = ["Battery", "Economics", "Price Control", "History", "Profiling", "Settings", "Device"]
ICONS = ["mdi:home-battery", "mdi:cash-multiple", "mdi:cash-clock", "mdi:chart-timeline-variant",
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
    known = {e for e in everything() if "price_control" not in e
             and not e.endswith(("control_cost", "relay_cost", "cost_price"))}
    titles = [v["title"] for v in build(known)["views"]]
    assert "Price Control" not in titles and "Economics" not in titles
    assert titles[0] == "Battery" and "Settings" in titles and "Device" in titles


def test_the_settings_of_the_control_are_on_settings_not_on_the_first_tab():
    views = {v["title"]: v for v in build(everything())["views"]}
    def entities(view):
        return {c.get("entity") for s in view["sections"] for c in s["cards"]}
    first, settings = entities(views["Battery"]), entities(views["Settings"])
    for key in ("number.{b}charge_buffer", "select.{b}meter_source", "number.{b}trim_strength",
                "switch.{b}trace_recording", "switch.{b}keep_converter_ready"):
        entity = key.format(b=D.TEMPLATE_BATTERY)
        assert entity in settings and entity not in first, entity


def test_tables_carry_no_explanation_only_an_empty_one_says_why():
    profiling = next(v for v in build(everything())["views"] if v["title"] == "Profiling")
    texts = [c["content"] for s in profiling["sections"] for c in s["cards"] if c.get("type") == "markdown"]
    assert texts
    assert not any("Reference: measured" in t or "Spot efficiency" in t for t in texts)
    # Without data the table gives way to one short line.
    assert any("appears once" in t for t in texts)
