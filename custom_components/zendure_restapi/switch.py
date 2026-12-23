"""Switch platform for the Zendure RestAPI integration."""

from __future__ import annotations

import logging

from homeassistant.components.switch import SwitchEntity, SwitchEntityDescription
from homeassistant.config_entries import ConfigEntry
from homeassistant.const import EntityCategory
from homeassistant.core import HomeAssistant
from homeassistant.helpers import entity_registry as er
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from .api import ZendureApiError
from .const import CONF_MODEL, DOMAIN, OPT_KEEP_READY, OPT_TAKE_PART
from .controller import ZendureController
from .coordinator import ZendureCoordinator
from .entity import ZendureEntity, entity_shows_values
from .settings import ZendureSettings

from homeassistant.const import Platform
from .const import CONF_DEVICE_TYPE, DEVICE_TYPE_CLUSTER, DEVICE_TYPE_PRICE, DEVICE_TYPE_VIRTUAL
from .price_entities import price_entities
_LOGGER = logging.getLogger(__name__)

SWITCHES: tuple[SwitchEntityDescription, ...] = (
    SwitchEntityDescription(
        key="smartMode",
        name="Skip flash write",
        icon="mdi:flash-off",
        entity_category=EntityCategory.CONFIG,
    ),
    SwitchEntityDescription(
        key="Fanmode",
        name="Fan forced on",
        icon="mdi:fan",
        entity_category=EntityCategory.CONFIG,
        entity_registry_enabled_default=False,
    ),
)


async def async_setup_entry(
    hass: HomeAssistant,
    entry: ConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    """Create switches for every reported writable boolean key."""
    if entry.data.get(CONF_DEVICE_TYPE) == DEVICE_TYPE_PRICE:
        async_add_entities(price_entities(Platform.SWITCH, hass, entry))
        return
    if entry.data.get(CONF_DEVICE_TYPE) == DEVICE_TYPE_CLUSTER:
        from .cluster_entities import cluster_entities

        async_add_entities(cluster_entities(Platform.SWITCH, hass, entry))
        return
    if entry.data.get(CONF_DEVICE_TYPE) == DEVICE_TYPE_VIRTUAL:
        from .virtual.entities import virtual_entities

        async_add_entities(virtual_entities(Platform.SWITCH, hass, entry))
        return
    coordinator: ZendureCoordinator = hass.data[DOMAIN][entry.entry_id]
    device_id = coordinator.device_id or entry.unique_id or entry.entry_id
    model = entry.data.get(CONF_MODEL) or "SolarFlow"
    data = coordinator.data or {}

    coordinator.register_known_keys({d.key for d in SWITCHES})

    entities: list[SwitchEntity] = [
        ZendureSwitch(coordinator, description, device_id, model)
        for description in SWITCHES
        if description.key in data
    ]

    runtime = hass.data[DOMAIN].get(f"{entry.entry_id}_runtime")
    if runtime is not None:
        entities += [
            ZendureSettingSwitch(coordinator, d, device_id, model, runtime["settings"], key)
            for d, key in SETTING_SWITCHES
        ]
        entities.append(
            ZendureTraceSwitch(coordinator, TRACE_SWITCH, device_id, model, runtime["controller"])
        )
        # Only on a battery under the battery cluster (v1.7.0); the entry
        # is reloaded when it joins or leaves, so the switch comes and goes.
        from . import is_member  # the package imports this module
        if runtime.get("take_part", is_member(hass, entry.entry_id)):
            entities.append(
                ZendureSettingSwitch(coordinator, TAKE_PART_SWITCH, device_id, model, runtime["settings"], OPT_TAKE_PART)
            )
        else:
            # Left the cluster: the switch goes from the registry too.
            registry = er.async_get(hass)
            stale = registry.async_get_entity_id("switch", DOMAIN, f"{device_id}_{TAKE_PART_SWITCH.key}")
            if stale is not None:
                registry.async_remove(stale)

    async_add_entities(entities)


class ZendureSwitch(ZendureEntity, SwitchEntity):
    """Writable 0/1 property."""

    entity_description: SwitchEntityDescription

    @property
    def is_on(self) -> bool | None:
        value = self.raw_value
        if value is None:
            return None
        try:
            return int(value) != 0
        except (TypeError, ValueError):
            return None

    async def async_turn_on(self, **kwargs) -> None:
        await self._write(1)

    async def async_turn_off(self, **kwargs) -> None:
        await self._write(0)

    async def _write(self, value: int) -> None:
        try:
            await self.coordinator.async_write(self.entity_description.key, value)
        except ZendureApiError as err:
            _LOGGER.error(
                "Failed to write %s=%s: %s", self.entity_description.key, value, err
            )
            raise


# ── Controller settings ──────────────────────────────────────────────────

# SOC protection was the only one until v1.7.5; since v1.7.6 it is a select
# (select.py). Kept for a setting that is on or off.
# Keep converter ready (v1.9.5): on, a direction with nothing to do holds
# the floor and turns via the floor, so the relay stays closed; off is the
# behaviour until v1.9.4.
SETTING_SWITCHES: tuple[tuple[SwitchEntityDescription, str], ...] = (
    (SwitchEntityDescription(
        key="keep_ready",
        name="Keep converter ready",
        icon="mdi:power-plug-battery-outline",
        entity_category=EntityCategory.CONFIG,
    ), OPT_KEEP_READY),
)


# Off takes the battery out of the battery cluster's group for a while,
# in standby, without deleting its subentry (v1.7.0).
TAKE_PART_SWITCH = SwitchEntityDescription(
    key="take_part",
    name="Take part",
    icon="mdi:battery-sync",
)


# ── Trace recording ──────────────────────────────────────────────────────

TRACE_SWITCH = SwitchEntityDescription(
    key="trace_recording",
    name="Trace recording",
    icon="mdi:record-rec",
    entity_category=EntityCategory.DIAGNOSTIC,
)


class ZendureTraceSwitch(ZendureEntity, SwitchEntity):
    """Starts and stops the per-sample CSV trace.

    Deliberately not restored across a restart: the recorder reports off when
    Home Assistant comes back, whatever it was doing before. A measurement that
    silently resumes is worse than one that has to be started by hand, and a
    file left open for weeks is worse than both.
    """

    entity_description: SwitchEntityDescription
    # The row count follows every flush (v1.7.5); it is not worth a history.
    _unrecorded_attributes = frozenset({"rows"})

    def __init__(
        self,
        coordinator: ZendureCoordinator,
        description: SwitchEntityDescription,
        device_id: str,
        model: str,
        controller: ZendureController,
    ) -> None:
        super().__init__(coordinator, description, device_id, model)
        self._controller = controller

    async def async_added_to_hass(self) -> None:
        await super().async_added_to_hass()
        # The recorder can stop itself, on a write failure or a rollover, so
        # the entity follows it rather than assuming its own last command holds.
        self.async_on_remove(
            self._controller.trace.add_listener(self.async_write_ha_state)
        )

    @property
    def available(self) -> bool:
        return True

    @property
    def is_on(self) -> bool:
        return self._controller.trace.wanted

    @property
    def extra_state_attributes(self) -> dict[str, str | int | None]:
        trace = self._controller.trace
        return {"file": trace.path, "rows": trace.rows}

    async def async_turn_on(self, **kwargs) -> None:
        await self._controller.trace.async_start()
        self.async_write_ha_state()

    async def async_turn_off(self, **kwargs) -> None:
        await self._controller.trace.async_stop()
        self.async_write_ha_state()


class ZendureSettingSwitch(ZendureEntity, SwitchEntity):
    """A controller setting, stored in the config entry rather than on the device."""

    entity_description: SwitchEntityDescription

    def __init__(
        self,
        coordinator: ZendureCoordinator,
        description: SwitchEntityDescription,
        device_id: str,
        model: str,
        settings: ZendureSettings,
        option_key: str,
    ) -> None:
        super().__init__(coordinator, description, device_id, model)
        self._settings = settings
        self._option_key = option_key

    @property
    def available(self) -> bool:
        return entity_shows_values(self.coordinator)

    @property
    def is_on(self) -> bool | None:
        return self._settings.get_bool(self._option_key)

    async def async_turn_on(self, **kwargs) -> None:
        self._settings.set(self._option_key, True)
        self.async_write_ha_state()

    async def async_turn_off(self, **kwargs) -> None:
        self._settings.set(self._option_key, False)
        self.async_write_ha_state()
