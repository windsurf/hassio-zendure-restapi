"""Second and third batteries: Home Assistant's `_2`/`_3` disambiguator.

With more than one battery, Home Assistant appends `_2`/`_3` at the *end*
of every entity id (`sensor.<prefix>state_of_charge_2`), not after the
prefix. The dashboard must therefore build its ids from the prefix plus
the disambiguator, and only use an entity that actually exists. Before
the fix, `_prefix` stripped the suffix and every battery dashboard
showed the first battery's entities.
"""

import json
from types import SimpleNamespace

import custom_components.zendure_restapi as I
from custom_components.zendure_restapi import cluster_dashboard as CD
from custom_components.zendure_restapi import dashboard as D

BATTERY = D.TEMPLATE_BATTERY


def _template():
    return json.loads(D.TEMPLATE.read_text())


def _template_entities():
    template = _template()
    return {
        c.get("entity") for v in template["views"] for s in v["sections"] for c in s["cards"] if c.get("entity")
    }


def _disambiguated_known(disambiguator):
    """The registry of a second/third battery: every template entity of
    this battery exists only with the disambiguator, plus a pack 2."""
    known = set()
    for entity in _template_entities():
        if "." in entity and entity.split(".", 1)[1].startswith(BATTERY):
            known.add(entity + disambiguator)
        else:
            known.add(entity)
    for key in ("state_of_charge", "battery_power", "temperature"):
        known.add(f"sensor.{BATTERY}pack_2_{key}{disambiguator}")
    return known


def _all_entities(config):
    found = set()
    for view in config["views"]:
        for section in view["sections"]:
            for card in section["cards"]:
                if card.get("entity"):
                    found.add(card["entity"])
                found.update(b.get("entity") for b in card.get("badges", []) if isinstance(b, dict))
                found.update(
                    row if isinstance(row, str) else row.get("entity")
                    for row in card.get("entities", [])
                )
                found.update(item.get("entity") for item in card.get("series", []))
    return found


def test_build_config_uses_disambiguated_ids():
    config = D.build_config(
        _template(), known=_disambiguated_known("_2"), battery=BATTERY,
        meter=None, external=False, ceiling=3000, battery_disambiguator="_2",
    )
    entities = _all_entities(config)
    # The second battery's own ids, never the first battery's.
    assert f"sensor.{BATTERY}state_of_charge_2" in entities
    assert f"sensor.{BATTERY}battery_power_2" in entities
    assert not any(
        "." in e and e.split(".", 1)[1].startswith(BATTERY) and not e.endswith("_2")
        for e in entities
    ), [e for e in entities if e.startswith(f"sensor.{BATTERY}") and not e.endswith("_2")]


def test_build_config_without_disambiguator_is_unchanged():
    config = D.build_config(
        _template(), known=_template_entities(), battery=BATTERY,
        meter=None, external=False, ceiling=3000,
    )
    entities = _all_entities(config)
    assert f"sensor.{BATTERY}state_of_charge" in entities
    assert f"sensor.{BATTERY}state_of_charge_2" not in entities


def test_pack_sections_follow_the_disambiguator():
    config = D.build_config(
        _template(), known=_disambiguated_known("_3"), battery=BATTERY,
        meter=None, external=False, ceiling=3000, battery_disambiguator="_3",
    )
    headings = {
        c.get("heading") for v in config["views"] for s in v["sections"] for c in s["cards"]
    }
    assert "Pack 2" in headings
    assert f"sensor.{BATTERY}pack_2_state_of_charge_3" in _all_entities(config)


def test_solar_swap_knows_the_disambiguated_pv_ids():
    config = D.build_config(
        _template(), known=_disambiguated_known("_2"), battery=BATTERY,
        meter=None, external=False, ceiling=3000, battery_disambiguator="_2",
        solar_power="sensor.external_pv_power", solar_energy="sensor.external_pv_energy",
        own_pv=True,
    )
    entities = _all_entities(config)
    # Own PV stays, with the disambiguator; the external sensor follows it.
    assert f"sensor.{BATTERY}{D.PV_POWER}_2" in entities
    assert "sensor.external_pv_power" in entities


class _Registry:
    def __init__(self, by_unique_id):
        self.by_unique_id = by_unique_id

    def async_get_entity_id(self, domain, platform, unique_id):
        return self.by_unique_id.get((domain, platform, unique_id))


def test_prefix_and_disambiguator():
    registry = _Registry({
        ("sensor", I.DOMAIN, "dev1_controller_status"): "sensor.zendure_solarflow_2400_ac_controller_status",
        ("sensor", I.DOMAIN, "dev2_controller_status"): "sensor.zendure_solarflow_2400_ac_controller_status_2",
        ("sensor", I.DOMAIN, "dev3_controller_status"): "sensor.zendure_solarflow_2400_ac_controller_status_3",
        ("sensor", I.DOMAIN, "devx_controller_status"): "sensor.other_controller_status",
    })
    assert I._prefix_and_disambiguator(registry, "dev1_controller_status", "controller_status") == (
        "zendure_solarflow_2400_ac_", "")
    assert I._prefix_and_disambiguator(registry, "dev2_controller_status", "controller_status") == (
        "zendure_solarflow_2400_ac_", "_2")
    assert I._prefix_and_disambiguator(registry, "dev3_controller_status", "controller_status") == (
        "zendure_solarflow_2400_ac_", "_3")
    assert I._prefix_and_disambiguator(registry, "missing_controller_status", "controller_status") is None


def test_clone_prefix_split():
    assert CD._prefix_and_disambiguator(
        "sensor.virtual_copy_2_controller_status", "controller_status") == ("virtual_copy_2_", "")
    assert CD._prefix_and_disambiguator(
        "sensor.virtual_copy_2_controller_status_2", "controller_status") == ("virtual_copy_2_", "_2")
    assert CD._prefix_and_disambiguator("sensor.other", "controller_status") is None


def test_clone_view_uses_disambiguated_ids():
    known = {
        f"sensor.virtual_copy_2_{key}_2" for key in
        ("state_of_charge", "battery_power", "controller_status", "charge_limit", "discharge_limit", "response_time")
    }
    group = SimpleNamespace()
    view = CD.clone_view("virtual_copy_2_", 2, "Virtual copy 2", {}, known, disambiguator="_2")
    text = json.dumps(view)
    assert "sensor.virtual_copy_2_state_of_charge_2" in text
    assert "sensor.virtual_copy_2_controller_status_2" in text
    assert "sensor.virtual_copy_2_state_of_charge\"" not in text
