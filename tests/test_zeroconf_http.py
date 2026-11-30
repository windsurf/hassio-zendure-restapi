"""A battery that announces itself as `_http._tcp` is discovered too.

Some batteries announce `_http._tcp` instead of `_zendure._tcp`, with a service
name starting with Zendure. The manifest matches that type, bounded by the
name, and the discovery step treats it as any Zendure device: model and
identity come from the report, the name is only a fallback.
"""

import asyncio
import json
from fnmatch import fnmatch
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock, patch

import pytest
from homeassistant.data_entry_flow import AbortFlow

from custom_components.zendure_restapi import config_flow as CF
from custom_components.zendure_restapi.registry import parse_service_name

MANIFEST = Path(__file__).resolve().parent.parent / "custom_components" / "zendure_restapi" / "manifest.json"
SERVICE = "Zendure-solarFlow3000MixAC+-ABC123._http._tcp.local."
BATTERY = {
    "timestamp": 1761206400,
    "messageId": 12,
    "sn": "TESTSERIAL0001",
    "product": "solarFlow3000MixAC+",
    "properties": {"electricLevel": 50, "outputHomePower": 0},
    "packData": [{"sn": "TESTPACK0001", "socLevel": 50}],
}


def _http_matcher() -> dict:
    zeroconf = json.loads(MANIFEST.read_text())["zeroconf"]
    (matcher,) = [m for m in zeroconf if isinstance(m, dict) and m.get("type") == "_http._tcp.local."]
    return matcher


def _discovery(name: str = SERVICE, port: int | None = 80):
    return SimpleNamespace(type="_http._tcp.local.", name=name, host="battery.local", port=port)


def _flow():
    flow = CF.ZendureConfigFlow()
    flow.hass = MagicMock()
    flow.context = {}
    flow.async_set_unique_id = AsyncMock()
    flow._abort_if_unique_id_configured = MagicMock()
    flow.async_step_confirm = AsyncMock(return_value={"type": "form", "step_id": "confirm"})
    return flow


def test_the_manifest_matches_http_bounded_by_the_name():
    matcher = _http_matcher()
    assert matcher["name"] == matcher["name"].lower()
    # Home Assistant compares the lower-cased service name with the pattern.
    assert fnmatch(SERVICE.lower(), matcher["name"])
    assert not fnmatch("printer-office._http._tcp.local.", matcher["name"])
    zeroconf = json.loads(MANIFEST.read_text())["zeroconf"]
    assert "_zendure._tcp.local." in zeroconf and "_hwenergy._tcp.local." in zeroconf


def test_the_http_service_name_still_parses():
    token, serial = parse_service_name(SERVICE)
    assert (token, serial) == ("solarFlow3000MixAC+", "ABC123")


def test_a_battery_found_over_http_is_offered_with_the_model_and_id_of_its_report():
    flow = _flow()
    with patch.object(CF, "_probe", AsyncMock(return_value=CF.ProbeResult(BATTERY))) as probe:
        result = asyncio.run(flow.async_step_zeroconf(_discovery()))
    probe.assert_awaited_once()
    assert probe.await_args.args[1:] == ("battery.local", 80)
    assert result["step_id"] == "confirm"
    flow.async_set_unique_id.assert_awaited_once_with("TESTSERIAL0001")
    assert flow.context["title_placeholders"]["name"] == "SolarFlow 3000 Mix AC+"


def test_a_missing_port_falls_back_to_80():
    flow = _flow()
    with patch.object(CF, "_probe", AsyncMock(return_value=CF.ProbeResult(BATTERY))) as probe:
        asyncio.run(flow.async_step_zeroconf(_discovery(port=None)))
    assert probe.await_args.args[2] == 80


def test_a_battery_already_set_up_aborts_and_gets_its_new_address():
    flow = _flow()
    flow._abort_if_unique_id_configured = MagicMock(side_effect=AbortFlow("already_configured"))
    with patch.object(CF, "_probe", AsyncMock(return_value=CF.ProbeResult(BATTERY))):
        with pytest.raises(AbortFlow) as err:
            asyncio.run(flow.async_step_zeroconf(_discovery()))
    assert err.value.reason == "already_configured"
    updates = flow._abort_if_unique_id_configured.call_args.kwargs["updates"]
    assert updates == {CF.CONF_HOST: "battery.local", CF.CONF_PORT: 80}
