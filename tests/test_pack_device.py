"""A pack on a device of its own (v1.10.1): no "Pack 1" before every name, the same entity ids."""

import ast
import json
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import MagicMock, patch

from homeassistant.util import slugify

from custom_components.zendure_restapi import binary_sensor as BS
from custom_components.zendure_restapi import sensor as S
from custom_components.zendure_restapi.const import DOMAIN

from .helpers import make_coordinator

MODEL = "SolarFlow 3000 Mix AC+"
BATTERY = "zendure_solarflow_3000_mix_ac_"


def _coordinator():
    co = make_coordinator()
    co.firmware = None
    return co


def _object_id(entity) -> str:
    # Home Assistant: device name, then the entity's own name.
    return slugify(f"{entity.device_info['name']} {entity.suggested_object_id}")


def test_a_pack_sensor_sits_on_the_pack_device_and_keeps_its_entity_id():
    voltage = next(d for d in S.PACK_SENSORS if d.key == "totalVol")
    entity = S.ZendurePackSensor(_coordinator(), voltage, "dev1", MODEL, 2, "pack2.totalVol")
    info = entity.device_info
    assert info["name"] == f"Zendure {MODEL} Pack 2"
    assert (DOMAIN, "dev1_pack_2") in info["identifiers"]
    assert "via_device" not in info
    assert entity._pack_link == ((DOMAIN, "dev1_pack_2"), (DOMAIN, "dev1"))
    assert entity.suggested_object_id == "Voltage"
    assert _object_id(entity) == f"{BATTERY}pack_2_voltage"
    assert entity._align_name == "Pack 2 Voltage"
    assert entity.unique_id == "dev1_pack2_totalVol"


def test_the_pack_model_and_the_binary_sensors_too():
    model = S.ZendurePackModelSensor(_coordinator(), S.PACK_MODEL_DESCRIPTION, "dev1", MODEL, 1)
    assert _object_id(model) == f"{BATTERY}pack_1_model"
    description = BS.PACK_BINARY_SENSORS[0]
    entity = BS.ZendureBinarySensor(_coordinator(), description, "dev1", MODEL, f"pack1.{description.key}")
    entity.override_identity(1)
    assert entity.device_info["name"] == f"Zendure {MODEL} Pack 1"
    assert _object_id(entity) == f"{BATTERY}pack_1_{slugify(str(description.name))}"


def test_no_pack_number_left_in_the_names():
    folder = Path(S.__file__).parent
    for path in [folder / "strings.json", *sorted((folder / "translations").glob("*.json"))]:
        text = path.read_text(encoding="utf-8")
        assert "{index}" not in text, path.name
        names = json.loads(text)["entity"]["sensor"]
        assert names["pack_total_vol"]["name"][0].isupper(), path.name


def test_no_device_info_with_via_device_anywhere():
    """DeviceInfo["via_device"] is deprecated (gone in Home Assistant 2027.8): devices link with link_under."""
    folder = Path(S.__file__).parent
    found = []
    for path in sorted(folder.rglob("*.py")):
        tree = ast.parse(path.read_text(encoding="utf-8"))
        for node in ast.walk(tree):
            if isinstance(node, ast.Call) and any(k.arg == "via_device" for k in node.keywords):
                found.append(f"{path.name}:{node.lineno}")
            if isinstance(node, ast.Dict) and any(
                isinstance(k, ast.Constant) and k.value == "via_device" for k in node.keys
            ):
                found.append(f"{path.name}:{node.lineno}")
    assert found == []


def test_a_pack_device_is_linked_under_the_battery_once_added():
    voltage = next(d for d in S.PACK_SENSORS if d.key == "totalVol")
    entity = S.ZendurePackSensor(_coordinator(), voltage, "dev1", MODEL, 1, "pack1.totalVol")
    entity.hass = MagicMock()
    entity.registry_entry = SimpleNamespace(config_entry_id="entry1")
    with patch("homeassistant.helpers.device_registry.async_get") as registry, patch(
        "custom_components.zendure_restapi.compat.link_under", return_value=True
    ) as link:
        entity.link_pack()
    link.assert_called_once_with(registry.return_value, (DOMAIN, "dev1_pack_1"), (DOMAIN, "dev1"), "entry1")


def test_a_pack_links_once_more_when_the_battery_device_is_not_there_yet():
    voltage = next(d for d in S.PACK_SENSORS if d.key == "totalVol")
    entity = S.ZendurePackSensor(_coordinator(), voltage, "dev1", MODEL, 1, "pack1.totalVol")
    entity.hass = MagicMock()
    entity.registry_entry = SimpleNamespace(config_entry_id="entry1")
    entity.async_on_remove = MagicMock()
    with patch("homeassistant.helpers.device_registry.async_get"), patch(
        "custom_components.zendure_restapi.compat.link_under", return_value=False
    ), patch("homeassistant.helpers.event.async_call_later") as later:
        entity.link_pack()
        entity.link_pack()
    later.assert_called_once()
    assert later.call_args.args[1] == 5


def test_a_battery_entity_links_nothing():
    entity = S.ZendureSensor(_coordinator(), S.DEVICE_SENSORS[0], "dev1", MODEL)
    entity.hass = MagicMock()
    entity.registry_entry = SimpleNamespace(config_entry_id="entry1")
    with patch("custom_components.zendure_restapi.compat.link_under") as link:
        entity.link_pack()
    link.assert_not_called()
