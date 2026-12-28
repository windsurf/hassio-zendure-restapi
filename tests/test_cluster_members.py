"""A battery cluster's dashboard and what its batteries have (since v1.10.0).

A member's tab leaves out the settings that come from the cluster while the
battery takes part, with one line that says where they are. History ends with
a section per battery: its energy and its measurements. The Price Control tab
of a cluster has no Battery and grid since v1.10.0: it is on the Cluster tab.
"""

import json
import re

from custom_components.zendure_restapi import cluster_dashboard as CD
from custom_components.zendure_restapi.const import COORDINATED_KEYS
from custom_components.zendure_restapi.dashboard import TEMPLATE

from .test_cluster_dashboard import group

PREFIX = "zendure_solarflow_3000_mix_ac_"
ARGS = {"battery": PREFIX, "meter": None, "external": False, "ceiling": 3000, "price": None}


def template() -> dict:
    return json.loads(TEMPLATE.read_text(encoding="utf-8"))


def known() -> set:
    return set(re.findall(r'"((?:[a-z_]+)\.[a-z0-9_]+)"', TEMPLATE.read_text(encoding="utf-8")))


def entities(view: dict) -> set:
    return {c.get("entity") for s in view["sections"] for c in s.get("cards", []) if c.get("entity")}


def test_every_setting_from_the_cluster_has_its_entity():
    assert set(CD.COORDINATED_ENTITIES) == set(COORDINATED_KEYS)
    names = known()
    for entity in CD.COORDINATED_ENTITIES.values():
        assert entity.format(battery=PREFIX) in names, entity


def test_a_member_tab_leaves_out_the_settings_from_the_cluster():
    view = CD.battery_view(template(), {**ARGS, "known": known()}, "Battery A", "battery-a", None)
    shown = entities(view)
    for entity in CD.COORDINATED_ENTITIES.values():
        assert entity.format(battery=PREFIX) not in shown
    # What stays per battery stays.
    assert f"number.{PREFIX}max_charge_power" in shown
    assert f"number.{PREFIX}trim_threshold" in shown


def test_no_text_where_the_section_has_settings():
    # v1.10.0: no explanation on the tab; the settings from the cluster are on its Settings tab.
    view = CD.battery_view(template(), {**ARGS, "known": known()}, "Battery A", "battery-a", None)
    (section,) = [s for s in view["sections"] if any(c.get("heading") == "Controller settings" for c in s["cards"])]
    assert not any(c.get("type") == "markdown" for c in section["cards"])


def test_the_battery_dashboard_itself_keeps_them():
    from custom_components.zendure_restapi.dashboard import build_config
    config = build_config(template(), known=known(), battery=PREFIX, meter=None, external=False, ceiling=3000,
                          price=None, custom_cards=None, card_naming=True)
    # On the tab Settings since v1.10.0.
    shown = set().union(*(entities(v) for v in config["views"]))
    assert f"number.{PREFIX}charge_buffer" in shown


def test_a_section_per_battery_with_its_energy_and_measurements():
    section = CD.member_section(template(), {**ARGS, "known": known()}, "Battery A", None)
    assert section["cards"][0]["heading"] == "Battery A"
    shown = {c.get("entity") for c in section["cards"]}
    for key in ("energy_charged", "energy_discharged", "measured_charge_efficiency", "usable_capacity",
                "full_cycles", "response_time", "lost_writes", "relay_switches"):
        assert f"sensor.{PREFIX}{key}" in shown, key
    # Control cost is on Economics since v1.10.0; the cluster has its own, with each battery as an attribute.
    assert f"sensor.{PREFIX}control_cost" not in shown
    assert f"sensor.{PREFIX}house_load_profile" not in shown


def test_history_ends_with_the_member_sections():
    section = CD.member_section(template(), {**ARGS, "known": known()}, "Battery A", None)
    view = CD.history_view(group(), [], [], False, None, None, [section])
    assert view["sections"][-1] is section


def test_without_member_entities_no_section():
    assert CD.member_section(template(), {**ARGS, "known": set()}, "Battery A", None) is None


def price_known() -> set:
    return {e for e in known() if e.split(".", 1)[1].startswith("price_control_")}


def test_battery_and_grid_for_the_group_on_the_first_tab():
    # v1.10.0: from the Price Control tab to the Cluster tab, as on a battery.
    g = group()
    view = CD.price_view(template(), "price_control_", g, price_known(), None, "sensor.grid", 1, False)
    assert not any(s["cards"][0].get("heading") == "Battery and grid" for s in view["sections"])
    section = CD.battery_and_grid(g, "sensor.grid", False)
    assert section["cards"][0]["heading"] == "Battery and grid"
    assert [c["entity"] for c in section["cards"][1:]] == [g["soc"], g["power"], "sensor.grid", g["status"]]
    cluster = CD.cluster_view(g, [], [{"entity": "sensor.grid", "name": "Grid"}], False)
    assert [s["cards"][0]["heading"] for s in cluster["sections"]][3] == "Battery and grid"


def test_battery_and_grid_of_a_virtual_cluster_adds_house_and_real_grid():
    g = group()
    shown = [c["entity"] for c in CD.battery_and_grid(g, g["virtual_grid"], True)["cards"][1:]]
    assert shown == [g["soc"], g["power"], g["virtual_grid"], g["house_load"], g["real_grid"], g["status"]]
