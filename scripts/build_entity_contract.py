"""The entity contract in tests/entity_contract.json (since v1.10.0).

What the integration promises about its entities, written down once so that a
change shows up in a test instead of on someone's dashboard: an entity that
disappears, a unique id that changes (Home Assistant then starts it again
without its history), another name (another entity id on a new installation),
another unit, device class, state class or category, or one that is now off by
default.

Two parts:

    descriptions   every entity description in the platform modules, by its
                   table and key: what a battery, a meter, a pack and a Price
                   Control get
    entities       every entity a battery cluster and a Virtual cluster create,
                   on the stand-in of Home Assistant of
                   scripts/build_dashboard_yaml.py: unique id, entity id and
                   the same fields

    python scripts/build_entity_contract.py          # write the contract
    python scripts/build_entity_contract.py --check  # exit 1 when it differs

tests/test_entity_contract.py runs the check and names each difference. A
deliberate change is made by running the script: the difference is then in
the diff of tests/entity_contract.json for review.
"""

from __future__ import annotations

import importlib
import importlib.util
import json
import sys
from enum import Enum
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from homeassistant.helpers.entity import EntityDescription  # noqa: E402

CONTRACT = ROOT / "tests" / "entity_contract.json"
PACKAGE = "custom_components.zendure_restapi"
MODULES = (
    "binary_sensor", "button", "number", "select", "sensor", "switch",
    "price_entities", "cluster_entities", "virtual.entities",
)
FIELDS = (
    "translation_key", "name", "native_unit_of_measurement", "unit_of_measurement",
    "device_class", "state_class", "entity_category", "entity_registry_enabled_default",
)


def is_description(value: Any) -> bool:
    """An entity description of any platform.

    Read by its fields: a platform's description class does not always pass
    isinstance against EntityDescription after Home Assistant's frozen
    dataclass rewrite.
    """
    return isinstance(value, EntityDescription) or (
        hasattr(value, "key") and hasattr(value, "entity_registry_enabled_default")
        and hasattr(value, "translation_key")
    )


def _plain(value: Any) -> Any:
    if isinstance(value, Enum):
        return value.value
    if isinstance(value, (str, int, float, bool)) or value is None:
        return value
    return None


def describe(description: Any, option: str | None = None) -> dict[str, Any]:
    """The fields of one description that make up its contract."""
    record: dict[str, Any] = {"key": description.key}
    for field in FIELDS:
        value = _plain(getattr(description, field, None))
        if value is not None:
            record[field] = value
    if option:
        record["option"] = option
    return record


def _items(value: Any) -> list[tuple[Any, str | None]]:
    """The descriptions in a module-level value: one, a table of them, or (description, option key) pairs."""
    if is_description(value):
        return [(value, None)]
    found: list[tuple[Any, str | None]] = []
    if isinstance(value, (tuple, list)):
        for item in value:
            if is_description(item):
                found.append((item, None))
            elif isinstance(item, tuple) and item and is_description(item[0]):
                option = item[1] if len(item) > 1 and isinstance(item[1], str) else None
                found.append((item[0], option))
    return found


def descriptions() -> dict[str, dict[str, Any]]:
    """Every entity description in the platform modules, by module, table and key."""
    out: dict[str, dict[str, Any]] = {}
    for name in MODULES:
        module = importlib.import_module(f"{PACKAGE}.{name}")
        for attr, value in sorted(vars(module).items()):
            if attr.startswith("_"):
                continue
            for description, option in _items(value):
                ident = f"{name}.{attr}[{description.key}]"
                while ident in out:
                    ident += "+"
                out[ident] = describe(description, option)
    return out


def _load_samples() -> Any:
    spec = importlib.util.spec_from_file_location("build_dashboard_yaml", ROOT / "scripts" / "build_dashboard_yaml.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def entities() -> dict[str, dict[str, Any]]:
    """Every entity of a battery cluster and a Virtual cluster, as their own code creates them."""
    samples = _load_samples()
    found: dict[str, dict[str, Any]] = {}
    register = samples._register

    def record(registry: Any, platform: Any, created: list[Any]) -> None:
        register(registry, platform, created)
        for entity in created:
            unique_id = str(entity.unique_id)
            entity_id = registry.async_get_entity_id(platform.value, "", unique_id)
            row: dict[str, Any] = {"entity_id": entity_id}
            description = getattr(entity, "entity_description", None)
            if is_description(description):
                row.update(describe(description))
            found[f"{kind}:{unique_id}"] = row

    samples._register = record
    try:
        kind = "cluster"
        samples.build_cluster()
        kind = "virtual"
        samples.build_virtual()
    finally:
        samples._register = register
    return dict(sorted(found.items()))


def build() -> dict[str, Any]:
    return {"descriptions": descriptions(), "entities": entities()}


def render() -> str:
    return json.dumps(build(), indent=1, sort_keys=True, ensure_ascii=False) + "\n"


def differences(current: dict[str, Any], wanted: dict[str, Any]) -> list[str]:
    """Each difference in words: gone, new, or a field that changed."""
    lines: list[str] = []
    for part in ("descriptions", "entities"):
        old, new = current.get(part, {}), wanted.get(part, {})
        for ident in sorted(set(old) - set(new)):
            lines.append(f"{part}: {ident} is gone")
        for ident in sorted(set(new) - set(old)):
            lines.append(f"{part}: {ident} is new")
        for ident in sorted(set(old) & set(new)):
            for field in sorted(set(old[ident]) | set(new[ident])):
                if old[ident].get(field) != new[ident].get(field):
                    lines.append(f"{part}: {ident} {field}: {old[ident].get(field)!r} -> {new[ident].get(field)!r}")
    return lines


def main(argv: list[str]) -> int:
    wanted = render()
    current = CONTRACT.read_text(encoding="utf-8") if CONTRACT.exists() else ""
    if "--check" in argv:
        if current == wanted:
            return 0
        for line in differences(json.loads(current or "{}"), json.loads(wanted)):
            print(line)
        print(f"{CONTRACT.relative_to(ROOT)} differs; run {Path(__file__).name} if the change is meant")
        return 1
    if current != wanted:
        CONTRACT.write_text(wanted, encoding="utf-8")
        print(f"{CONTRACT.relative_to(ROOT)} written")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
