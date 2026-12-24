"""The device info of a Virtual cluster and its copies is replaced, not changed
in place: newer Home Assistant makes DeviceInfo a dataclass whose fields can no
longer be set as items."""

from __future__ import annotations

import dataclasses
from types import SimpleNamespace

from custom_components.zendure_restapi.virtual import entities as VE


@dataclasses.dataclass
class _DataclassInfo:
    """Stands in for DeviceInfo as a dataclass; item assignment fails."""

    identifiers: set
    name: str | None = None
    model: str | None = None
    configuration_url: str | None = None

    def __setitem__(self, key, value):
        raise AssertionError(f"item assignment of {key}")


def _clone():
    return SimpleNamespace(name="Virtual copy 1", model="SolarFlow 3000 Mix AC+")


def test_a_dict_device_info_is_replaced_not_changed():
    shared = {"identifiers": {("zendure_restapi", "x")}, "name": "Battery", "model": "M",
              "configuration_url": "http://device"}
    entity = SimpleNamespace(_attr_device_info=shared)
    VE._clone_device(entity, _clone())
    assert entity._attr_device_info["name"] == "Virtual copy 1"
    assert entity._attr_device_info["model"] == "SolarFlow 3000 Mix AC+ (simulated)"
    assert entity._attr_device_info["configuration_url"] is None
    assert shared["name"] == "Battery" and shared["configuration_url"] == "http://device"


def test_a_dataclass_device_info_is_replaced_without_item_assignment():
    entity = SimpleNamespace(_attr_device_info=_DataclassInfo({("zendure_restapi", "x")}, "Battery", "M", "u"))
    VE._clone_device(entity, _clone())
    info = entity._attr_device_info
    assert (info.name, info.model, info.configuration_url) == (
        "Virtual copy 1", "SolarFlow 3000 Mix AC+ (simulated)", None)
    other = SimpleNamespace(_attr_device_info=_DataclassInfo({("zendure_restapi", "v")}, "Virtual cluster"))
    VE._virtual_device(other)
    assert other._attr_device_info.model == VE.VIRTUAL_MODEL


def test_no_device_info_stays_none():
    entity = SimpleNamespace(_attr_device_info=None)
    VE._clone_device(entity, _clone())
    VE._virtual_device(entity)
    assert entity._attr_device_info is None
