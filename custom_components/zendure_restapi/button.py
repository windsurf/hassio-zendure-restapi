"""Buttons: Rebuild dashboard on a cluster, Reset and Rebuild on a Virtual cluster (v1.7.1),
Reset economics on a battery (v1.10.1)."""

from __future__ import annotations

from typing import Any

from homeassistant.components.button import ButtonEntity, ButtonEntityDescription
from homeassistant.config_entries import ConfigEntry
from homeassistant.const import EntityCategory, Platform
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from .const import CONF_DEVICE_TYPE, CONF_MODEL, DEVICE_TYPE_CLUSTER, DEVICE_TYPE_VIRTUAL, DOMAIN
from .entity import ZendureEntity, entity_shows_values

RESET_ECONOMICS_DESCRIPTION = ButtonEntityDescription(
    key="reset_economics", name="Reset economics", icon="mdi:cash-refund",
    entity_category=EntityCategory.CONFIG,
)


async def async_setup_entry(
    hass: HomeAssistant,
    entry: ConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    kind = entry.data.get(CONF_DEVICE_TYPE)
    if kind == DEVICE_TYPE_CLUSTER:
        from .cluster_entities import cluster_entities

        async_add_entities(cluster_entities(Platform.BUTTON, hass, entry))
    elif kind == DEVICE_TYPE_VIRTUAL:
        from .virtual.entities import virtual_entities

        async_add_entities(virtual_entities(Platform.BUTTON, hass, entry))
    else:
        # A battery: its books start afresh on request (v1.10.1).
        runtime = hass.data.get(DOMAIN, {}).get(f"{entry.entry_id}_runtime")
        coordinator = hass.data.get(DOMAIN, {}).get(entry.entry_id)
        if runtime is None or coordinator is None or not hasattr(coordinator, "device_id"):
            return
        device_id = coordinator.device_id or entry.unique_id or entry.entry_id
        model = entry.data.get(CONF_MODEL) or "SolarFlow"
        async_add_entities([ResetEconomicsButton(coordinator, RESET_ECONOMICS_DESCRIPTION, device_id, model,
                                                 runtime["controller"])])


class ResetEconomicsButton(ZendureEntity, ButtonEntity):
    """Start the battery's books afresh: flows, balances and the stored cost."""

    def __init__(self, coordinator: Any, description: ButtonEntityDescription, device_id: str, model: str,
                 controller: Any) -> None:
        super().__init__(coordinator, description, device_id, model)
        self._controller = controller

    @property
    def available(self) -> bool:
        # The books are the integration's own: the button does not depend on a
        # key in the device report, only on the battery being reached (held
        # through a missed poll, as every other entity of the battery).
        return entity_shows_values(self.coordinator)

    async def async_press(self) -> None:
        self._controller.measure.economics.reset()
        await self._controller.async_save_measure()
