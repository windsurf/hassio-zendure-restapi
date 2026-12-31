"""Diagnostics support for the Zendure RestAPI integration.

The download contains the device report alongside the list of keys this version
has no entity for, and the measured diagnostics with what they rest on. Since
v1.10.3 also the last 15 minutes of the control (``recent_trace``), kept in
memory whether or not *Trace recording* is on, the controller status and, when
a Price Control steers this entry, its status and plan. That list is the fastest route from "my model is not fully
supported" to a precise issue report.

Diagnostics files get attached to public issues, so everything that identifies a
device or its owner is stripped first. Two things make that harder than a set of
key names. The report is flattened before it reaches the entities, which turns
``packData[0].sn`` into ``pack1.sn`` and puts it out of reach of an exact-match
redaction. And the MQTT status is an RPC response whose contents are not
documented, so it is summarised rather than copied.
"""

from __future__ import annotations

import dataclasses

import re
from typing import Any

from homeassistant.components.diagnostics import async_redact_data
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant

from .cluster.runtime import ClusterCoordinator
from .const import CONF_EXTERNAL_HOST, CONF_HOST, DOMAIN, INTEGRATION_VERSION
from .coordinator import ZendureCoordinator
from .p1meter import ExternalMeter
from .pricecontrol import PriceControl
from .registry import pack_model

REDACT = {
    "sn", "deviceId", "deviceKey", "productKey", "password", "username",
    CONF_HOST, CONF_EXTERNAL_HOST,
}

# Matches the flattened per-pack form of anything in REDACT: pack1.sn, pack2.sn
# and so on. Without this the battery serial travels in flat_data untouched.
_FLAT_SENSITIVE = re.compile(
    r"^\w+\d+\.(" + "|".join(re.escape(k) for k in sorted(REDACT)) + r")$"
)


def _redact_flat(data: dict[str, Any]) -> dict[str, Any]:
    """Redact both plain and flattened forms of the sensitive keys."""
    cleaned = async_redact_data(dict(data), REDACT)
    return {
        key: ("**REDACTED**" if _FLAT_SENSITIVE.match(key) else value)
        for key, value in cleaned.items()
    }


def _summarise_mqtt(status: Any) -> Any:
    """Report whether MQTT answered, not what it said.

    The RPC response is undocumented and may carry a broker address, a client
    identifier or a device key. Reporting its shape is enough to tell whether
    the endpoint works, and cannot leak what has not been read.
    """
    if isinstance(status, str):
        return status
    if isinstance(status, dict):
        return {"responded": True, "keys": sorted(status)}
    return {"responded": status is not None}


async def async_get_config_entry_diagnostics(
    hass: HomeAssistant, entry: ConfigEntry
) -> dict[str, Any]:
    """Return diagnostics for a config entry."""
    stored = hass.data[DOMAIN][entry.entry_id]
    if isinstance(stored, ClusterCoordinator):
        # The battery cluster (v1.7.0): what it decided and what it read.
        return {
            "integration_version": INTEGRATION_VERSION,
            "entry": {"data": dict(entry.data), "options": dict(entry.options)},
            "batteries": [
                {"title": sub.title, "data": dict(sub.data)} for sub in entry.subentries.values()
            ],
            "status": stored.status,
            "attributes": stored.attributes,
            "grid": stored.grid,
            "readings": [dataclasses.asdict(r) for r in stored.readings],
            "recent_trace": _recent(stored),
            "price_control": _price(hass, entry),
        }
    if hasattr(stored, "clones") and hasattr(stored, "cluster"):
        # A Virtual cluster (v1.7.1): the copies, the virtual P1 and the group.
        return {
            "integration_version": INTEGRATION_VERSION,
            "entry": {"data": dict(entry.data), "options": dict(entry.options)},
            "virtual_cluster": stored.diagnostics(),
            "status": stored.status,
            "attributes": stored.attributes,
            "readings": [dataclasses.asdict(r) for r in stored.readings],
            "recent_trace": _recent(getattr(stored, "cluster", None)),
            "price_control": _price(hass, entry),
        }
    if isinstance(stored, PriceControl):
        # Price Control's own entry (v1.10.3): until now it fell through to the
        # battery branch and the download failed.
        return {
            "integration_version": INTEGRATION_VERSION,
            "entry": {"data": dict(entry.data), "options": dict(entry.options)},
            "status": stored.status,
            "attributes": stored.attributes,
            "plan": stored.plan_attributes,
        }
    if isinstance(stored, ExternalMeter):
        return {
            "integration_version": INTEGRATION_VERSION,
            "entry": {
                "data": async_redact_data(dict(entry.data), REDACT),
                "options": dict(entry.options),
            },
            "external_meter": stored.diagnostics(),
        }
    coordinator: ZendureCoordinator = stored

    mqtt_status: Any
    try:
        mqtt_status = await coordinator.api.async_get_mqtt_status()
    except Exception as err:  # noqa: BLE001 - diagnostics must never fail hard
        mqtt_status = f"unavailable: {err}"

    return {
        "integration_version": INTEGRATION_VERSION,
        "entry": {
            "data": async_redact_data(dict(entry.data), REDACT),
            "options": async_redact_data(dict(entry.options), REDACT),
        },
        "device_type": coordinator.device_type,
        "product": coordinator.product,
        "firmware": coordinator.firmware,
        "pack_count": coordinator.pack_count,
        "packs": _packs(coordinator.data or {}, coordinator.pack_count),
        "unknown_keys": sorted(coordinator.unknown_keys),
        "unknown_keys_first_seen": dict(sorted(coordinator.first_seen.items())),
        "restarts": list(coordinator.restarts),
        "message_id_resets": list(coordinator.message_id_resets),
        "missed_polls_today": getattr(coordinator, "missed_polls_today", 0),
        "missed_polls_total": getattr(coordinator, "missed_polls_total", 0),
        "flat_data": _redact_flat(coordinator.data or {}),
        "raw_report": async_redact_data(dict(coordinator.raw or {}), REDACT),
        "mqtt_status": _summarise_mqtt(mqtt_status),
        "external_meter": _external(hass, entry),
        "measured": _measured(hass, entry),
        "controller_status": _controller_status(hass, entry),
        "recent_trace": _recent(_controller(hass, entry)),
        "price_control": _price(hass, entry),
    }


def _packs(data: dict[str, Any], count: int) -> list[dict[str, Any]]:
    """Per pack what the model is read from, without the serial (v1.6.4).

    The pack model follows from the first and fourth character of the serial
    and from packType. Those two characters name a product line, not a unit,
    so they go in the report while the serial itself stays redacted.
    """
    packs = []
    for index in range(1, count + 1):
        serial = data.get(f"pack{index}.sn")
        pack_type = data.get(f"pack{index}.packType")
        chars = (
            f"{serial[0]}..{serial[3]}"
            if isinstance(serial, str) and len(serial) >= 4 else None
        )
        model, kwh = pack_model(serial, pack_type)
        packs.append({
            "pack": index,
            "serial_chars_1_and_4": chars,
            "packType": pack_type,
            "model": model,
            "nominal_kwh": kwh,
        })
    return packs


def _measured(hass: HomeAssistant, entry: ConfigEntry) -> Any:
    """Measured diagnostics with their basis: the last blocks, cycles and
    capacities (v1.6.3). Energy and timings only, nothing that identifies."""
    runtime = hass.data.get(DOMAIN, {}).get(f"{entry.entry_id}_runtime")
    return runtime["controller"].measure.diagnostics() if runtime else None


def _external(hass: HomeAssistant, entry: ConfigEntry) -> Any:
    """Counters of the external meter linked to this battery, if any."""
    runtime = hass.data.get(DOMAIN, {}).get(f"{entry.entry_id}_runtime")
    meter = runtime["controller"].external if runtime else None
    return meter.diagnostics() if meter is not None else None


def _controller(hass: HomeAssistant, entry: ConfigEntry) -> Any:
    runtime = hass.data.get(DOMAIN, {}).get(f"{entry.entry_id}_runtime")
    return runtime["controller"] if runtime else None


def _recent(owner: Any) -> Any:
    """The last minutes of the trace in memory (v1.10.3), or None without one."""
    trace = getattr(owner, "trace", None)
    return trace.recent() if trace is not None else None


# The trace file name ends in the last characters of the serial number.
_STATUS_LEFT_OUT = {"trace_file"}


def _controller_status(hass: HomeAssistant, entry: ConfigEntry) -> Any:
    """Status, reason and attributes of *Controller status* (v1.10.3)."""
    controller = _controller(hass, entry)
    if controller is None:
        return None
    state = controller.state
    attributes = {
        key: value for key, value in (getattr(state, "attributes", None) or {}).items()
        if key not in _STATUS_LEFT_OUT
    }
    return {"status": state.status, "reason": state.reason, **attributes}


def _price(hass: HomeAssistant, entry: ConfigEntry) -> Any:
    """The Price Control that steers this entry, if any (v1.10.3): status, settings, plan."""
    for stored in hass.data.get(DOMAIN, {}).values():
        if isinstance(stored, PriceControl) and getattr(stored, "_battery_entry_id", None) == entry.entry_id:
            return {
                "status": stored.status,
                "attributes": stored.attributes,
                "plan": stored.plan_attributes,
            }
    return None
