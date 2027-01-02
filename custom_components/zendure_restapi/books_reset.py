"""Reset economics clears the history of the books too (v1.10.3).

The books start afresh; what Home Assistant recorded of them before would show
the old figures in every trend and in the statistics. So their history and
long-term statistics go with them: the sensors of the books and the
*Expected margin* and *Realized margin* of the Price Control that steers this
battery or cluster, so the margins start at the reset as well.
"""

from __future__ import annotations

import logging
from typing import Any

from homeassistant.core import HomeAssistant
from homeassistant.helpers import entity_registry as er

from .const import DOMAIN

_LOGGER = logging.getLogger(__name__)


def battery_book_keys() -> tuple[str, ...]:
    from .sensor import ECONOMICS_SENSORS

    return (*(d.key for d in ECONOMICS_SENSORS), "control_cost")


def cluster_book_keys() -> tuple[str, ...]:
    from .cluster_entities import (CONTROL_COST_DESCRIPTION, GROUP_BENEFIT_TOTAL, GROUP_EFFICIENCY, GROUP_FLOWS,
                                   GROUP_GRID_COST, GROUP_PAYBACK, GROUP_STORED_COST,
                                   GROUP_WEAR_ADVICE)

    return (*(d.key for d, _ in GROUP_FLOWS), GROUP_BENEFIT_TOTAL.key, GROUP_GRID_COST.key, GROUP_PAYBACK.key, GROUP_WEAR_ADVICE.key, GROUP_EFFICIENCY.key,
            GROUP_STORED_COST.key, CONTROL_COST_DESCRIPTION.key)


def book_entity_ids(hass: HomeAssistant, unique_prefix: str, entry_id: str, keys: tuple[str, ...]) -> list[str]:
    """The entity ids of the books, and the margins of its Price Control."""
    from .pricecontrol import PriceControl

    registry = er.async_get(hass)
    unique_ids = [f"{unique_prefix}_{key}" for key in keys]
    for item in hass.data.get(DOMAIN, {}).values():
        if isinstance(item, PriceControl) and item.battery_entry_id == entry_id:
            unique_ids += [f"{item._entry.entry_id}_{key}" for key in ("expected_margin", "realized_margin")]
    found = (registry.async_get_entity_id("sensor", DOMAIN, u) for u in unique_ids)
    return [e for e in found if e is not None]


async def async_forget(hass: HomeAssistant, entity_ids: list[str]) -> None:
    """Clear the recorded history and the long-term statistics of these entities."""
    if not entity_ids:
        return
    if hass.services.has_service("recorder", "purge_entities"):
        try:
            await hass.services.async_call(
                "recorder", "purge_entities", {"entity_id": list(entity_ids), "keep_days": 0}, blocking=True
            )
        except Exception:  # noqa: BLE001 - the history is kept rather than the reset stopped
            _LOGGER.warning("Could not clear the history of %s", ", ".join(entity_ids), exc_info=True)
    try:
        from homeassistant.components.recorder import get_instance

        get_instance(hass).async_clear_statistics(list(entity_ids))
    except Exception:  # noqa: BLE001 - without a recorder there is nothing to clear
        _LOGGER.debug("No statistics cleared for %s", entity_ids)


async def async_forget_books(hass: HomeAssistant, unique_prefix: str, entry_id: str, keys: tuple[str, ...],
                             title: Any) -> list[str]:
    entity_ids = book_entity_ids(hass, unique_prefix, entry_id, keys)
    await async_forget(hass, entity_ids)
    if entity_ids:
        _LOGGER.info("%s: Reset economics cleared the history and statistics of %s", title, ", ".join(entity_ids))
    return entity_ids


async def async_reset_battery_economics(hass: HomeAssistant, entry: Any) -> bool:
    """Reset economics of a battery, from Configure (v1.10.3; a button until then).

    The history and statistics of the books go first, so the trends start at
    the reset; then the books, the realized margin and the control cost start
    afresh, without what today had before the reset.
    """
    from homeassistant.util import dt as dt_util

    data = hass.data.get(DOMAIN, {})
    runtime = data.get(f"{entry.entry_id}_runtime")
    coordinator = data.get(entry.entry_id)
    if runtime is None or coordinator is None:
        _LOGGER.warning("%s: Reset economics skipped, the battery is not running", entry.title)
        return False
    controller = runtime["controller"]
    device_id = getattr(coordinator, "device_id", None) or entry.unique_id or entry.entry_id
    await async_forget_books(hass, device_id, entry.entry_id, battery_book_keys(), entry.title)
    today = dt_util.now().date().isoformat()
    measure = controller.measure
    measure.economics.reset()
    measure.reset_margin(today)
    measure.control.reset(today)
    await controller.async_save_measure()
    _LOGGER.info("%s: Reset economics, the books start afresh", entry.title)
    return True
