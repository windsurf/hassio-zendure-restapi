"""The entity contract (since v1.10.0): tests/entity_contract.json is what the code creates.

An entity that disappears, gets another unique id (its history would be lost),
another name, unit, device class, state class or category, or is now off by
default, fails here with the difference in words. A new entity fails too, so
that it is added on purpose. When the change is meant, run
scripts/build_entity_contract.py and review the diff of the contract.
"""

import importlib.util
import json
from pathlib import Path

ROOT = Path(__file__).parent.parent
SCRIPT = ROOT / "scripts" / "build_entity_contract.py"


def load_script():
    spec = importlib.util.spec_from_file_location("build_entity_contract", SCRIPT)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_the_entities_are_those_of_the_contract():
    script = load_script()
    current = json.loads(script.CONTRACT.read_text(encoding="utf-8"))
    wanted = json.loads(script.render())
    lines = script.differences(current, wanted)
    assert not lines, "run scripts/build_entity_contract.py if this is meant:\n" + "\n".join(lines)


def test_the_contract_covers_battery_cluster_virtual_cluster_and_price_control():
    contract = json.loads(load_script().CONTRACT.read_text(encoding="utf-8"))
    modules = {ident.split("[", 1)[0].rsplit(".", 1)[0] for ident in contract["descriptions"]}
    assert {"sensor", "number", "select", "switch", "binary_sensor", "price_entities",
            "cluster_entities", "virtual.entities"} <= modules
    kinds = {ident.split(":", 1)[0] for ident in contract["entities"]}
    assert kinds == {"cluster", "virtual"}
    assert all(row.get("entity_id") for row in contract["entities"].values())


def test_a_difference_is_named():
    script = load_script()
    old = {"descriptions": {"a[x]": {"key": "x", "native_unit_of_measurement": "W"}, "b[y]": {"key": "y"}},
           "entities": {}}
    new = {"descriptions": {"a[x]": {"key": "x", "native_unit_of_measurement": "kW"}, "c[z]": {"key": "z"}},
           "entities": {}}
    lines = script.differences(old, new)
    assert "descriptions: b[y] is gone" in lines
    assert "descriptions: c[z] is new" in lines
    assert "descriptions: a[x] native_unit_of_measurement: 'W' -> 'kW'" in lines
