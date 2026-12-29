"""The Price Control device under the battery or cluster it steers (v1.10.1)."""

from types import SimpleNamespace
from unittest.mock import MagicMock, patch

from custom_components.zendure_restapi import compat
from custom_components.zendure_restapi import price_entities as P
from custom_components.zendure_restapi.const import CONF_BATTERY_ENTRY, DOMAIN


def _device(id_, *names, via=None):
    return SimpleNamespace(id=id_, identifiers={(DOMAIN, n) for n in names}, via_device_id=via)


def _registry(by_entry):
    devices = MagicMock()
    return devices, patch.object(compat.dr, "async_entries_for_config_entry", side_effect=lambda _r, e: by_entry.get(e, []))


def test_the_main_device_of_a_virtual_cluster_is_the_cluster():
    devices, entries = _registry({"vc": [_device("c1", "copy_1"), _device("p1", "virtual_p1_vc"), _device("c", "cluster_vc")]})
    with entries:
        assert compat.main_device(devices, "vc").id == "c"


def test_the_main_device_of_a_battery_leaves_out_packs_and_the_external_meter():
    devices, entries = _registry({"bat": [
        _device("pack", "dev1_pack_1", via="b"), _device("ext", "external_bat"), _device("b", "dev1"),
    ]})
    with entries:
        assert compat.main_device(devices, "bat").id == "b"


def test_linked_under_the_target_once():
    devices, entries = _registry({"bat": [_device("b", "dev1")]})
    child = _device("pc", "price_pc")
    with entries, patch.object(compat, "device_by_identifier", return_value=child):
        assert compat.link_under_entry(devices, (DOMAIN, "price_pc"), "pc", "bat")
    devices.async_update_device.assert_called_once_with("pc", via_device_id="b")
    child.via_device_id = "b"
    devices.async_update_device.reset_mock()
    with entries, patch.object(compat, "device_by_identifier", return_value=child):
        assert compat.link_under_entry(devices, (DOMAIN, "price_pc"), "pc", "bat")
    devices.async_update_device.assert_not_called()


def test_not_linked_while_the_target_is_missing():
    devices, entries = _registry({})
    with entries, patch.object(compat, "device_by_identifier", return_value=_device("pc", "price_pc")):
        assert not compat.link_under_entry(devices, (DOMAIN, "price_pc"), "pc", "bat")
    devices.async_update_device.assert_not_called()


def _switch(target="vc"):
    entry = SimpleNamespace(entry_id="pc", data={CONF_BATTERY_ENTRY: target})
    description, key = P.PRICE_SWITCHES[0]
    switch = P.PriceSwitch(entry, MagicMock(), description, MagicMock(), key)
    switch.hass = MagicMock()
    switch.async_on_remove = MagicMock()
    return switch


def test_the_switch_links_its_device_under_the_target():
    switch = _switch()
    with patch("homeassistant.helpers.device_registry.async_get") as registry, patch(
        "custom_components.zendure_restapi.compat.link_under_entry", return_value=True
    ) as link:
        switch.link_target()
    link.assert_called_once_with(registry.return_value, (DOMAIN, "price_pc"), "pc", "vc")


def test_once_more_later_when_the_target_is_not_there_yet():
    switch = _switch()
    with patch("homeassistant.helpers.device_registry.async_get"), patch(
        "custom_components.zendure_restapi.compat.link_under_entry", return_value=False
    ), patch("homeassistant.helpers.event.async_call_later") as later:
        switch.link_target()
        switch.link_target()
    later.assert_called_once()
    assert later.call_args.args[1] == P.PRICE_LINK_RETRY_S


def test_without_a_target_nothing_is_linked():
    switch = _switch(target="")
    with patch("custom_components.zendure_restapi.compat.link_under_entry") as link:
        switch.link_target()
    link.assert_not_called()
