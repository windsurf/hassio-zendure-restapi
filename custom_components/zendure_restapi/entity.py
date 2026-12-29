"""Shared entity base for the Zendure RestAPI integration."""

from __future__ import annotations

import logging
import re
from typing import Any

from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers import entity_registry as er
from homeassistant.helpers.device_registry import DeviceInfo
from homeassistant.util import slugify
from homeassistant.helpers.entity import Entity, EntityDescription
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .const import DOMAIN, MANUFACTURER, PACK_PREFIX
from .coordinator import ZendureCoordinator

_LOGGER = logging.getLogger(__name__)

# A pack entity can be added before the battery's own device exists; it then
# links once more after this many seconds.
PACK_LINK_RETRY_S = 5


def name_key(key: str) -> str:
    """Translation key for an entity name, derived from its description key.

    camelCase and leading acronyms become snake_case: `electricLevel` →
    `electric_level`, `IOTState` → `iot_state`, `hvBatVolt` → `hv_bat_volt`.
    """
    text = re.sub(r"([a-z0-9])([A-Z])", r"\1_\2", key)
    text = re.sub(r"([A-Z]+)([A-Z][a-z])", r"\1_\2", text)
    return re.sub(r"[^a-z0-9]+", "_", text.lower()).strip("_")


class TranslatedName(Entity):
    """Entity names follow the language of Home Assistant; entity ids do not.

    The name comes from strings.json (entity.<platform>.<key>.name) and the
    translation files. Home Assistant builds a new entity id from the name in
    the system language for most Latin-script languages, so a Dutch or German
    installation would get Dutch or German entity ids — and the dashboard,
    the documentation and every example would stop matching. The English name
    from the entity description is therefore kept for the entity id, in every
    language. Existing entity ids are never touched: Home Assistant keeps
    them in its registry.
    """

    _object_id_name: str | None = None

    def _set_name(
        self,
        description: EntityDescription,
        prefix: str = "",
        placeholders: dict[str, str] | None = None,
        english: str | None = None,
    ) -> None:
        """Pick the translation key and remember the English name.

        A description that already carries a translation key (for translated
        states) keeps it; the name sits under the same key.
        """
        # A nameless entity takes the device name; a translation key would
        # give it a name of its own.
        if description.translation_key is None and description.name is not None:
            self._attr_translation_key = prefix + name_key(description.key)
        if placeholders:
            self._attr_translation_placeholders = placeholders
        name = english if english is not None else description.name
        self._object_id_name = name if isinstance(name, str) else None
        self._align_name = self._object_id_name

    def _set_pack(self, coordinator: Any, device_id: str, model: str, index: int, name: str) -> None:
        """A pack's entity on a device of its own, under the battery (v1.10.1).

        The device is named after the battery with "Pack N" behind it, and the
        entity only after what it measures ("Voltage"), so the dashboard shows
        no "Pack 1" in front of every name. The entity id is unchanged: device
        name plus entity name reads <battery>_pack_N_voltage as before, and the
        alignment of new entity ids keeps the whole "Pack N Voltage". The pack
        device is put under the battery once the entity is added (link_pack),
        not with DeviceInfo["via_device"], which Home Assistant deprecated and
        stops supporting in 2027.8.
        """
        self._object_id_name = name
        self._align_name = f"Pack {index} {name}"
        child = (DOMAIN, f"{device_id}_pack_{index}")
        self._pack_link = (child, (DOMAIN, device_id))
        self._attr_device_info = DeviceInfo(
            identifiers={child},
            manufacturer=MANUFACTURER,
            model="Battery pack",
            name=f"Zendure {model} Pack {index}",
        )

    async def async_added_to_hass(self) -> None:
        await super().async_added_to_hass()
        self.link_pack()

    @callback
    def link_pack(self, _now: Any = None) -> None:
        """Show a pack device under its battery; once more a little later if the battery is not there yet."""
        link = getattr(self, "_pack_link", None)
        entry = self.registry_entry
        if link is None or entry is None or entry.config_entry_id is None:
            return
        from homeassistant.helpers import device_registry as dr

        from .compat import link_under

        if link_under(dr.async_get(self.hass), link[0], link[1], entry.config_entry_id):
            return
        if not getattr(self, "_pack_link_retried", False):
            from homeassistant.helpers.event import async_call_later

            self._pack_link_retried = True
            self.async_on_remove(async_call_later(self.hass, PACK_LINK_RETRY_S, self.link_pack))

    @property
    def suggested_object_id(self) -> str | None:
        """The English name, so entity ids are the same in every language."""
        if self._object_id_name:
            return self._object_id_name
        return super().suggested_object_id


class ZendureEntity(TranslatedName, CoordinatorEntity[ZendureCoordinator]):
    """Base class binding an entity to one coordinator key."""

    _attr_has_entity_name = True

    def __init__(
        self,
        coordinator: ZendureCoordinator,
        description: EntityDescription,
        device_id: str,
        model: str,
        data_key: str | None = None,
    ) -> None:
        super().__init__(coordinator)
        self.entity_description = description
        self._device_id = device_id
        self._model = model
        self._data_key = data_key or description.key
        self._attr_unique_id = f"{device_id}_{description.key}"
        self._set_name(description)

        # Meters have no serial number, so serial_number is only set when the
        # device actually reported one.
        serial = coordinator.api.sn
        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, device_id)},
            manufacturer=MANUFACTURER,
            model=model,
            name=f"Zendure {model}",
            serial_number=serial,
            sw_version=coordinator.firmware,
            configuration_url=coordinator.api.base_url,
        )

    @property
    def raw_value(self) -> Any:
        """Unconverted value straight from the last poll."""
        return (self.coordinator.data or {}).get(self._data_key)

    async def async_added_to_hass(self) -> None:
        await super().async_added_to_hass()
        hold = getattr(self.coordinator, "async_add_hold_listener", None)
        if hold is not None:
            self.async_on_remove(hold(self.async_write_ha_state))

    @property
    def available(self) -> bool:
        """Available while the key is reported and the last poll is recent enough (v1.9.13).

        A failed poll keeps the last values for a while (the coordinator's hold
        time) instead of showing unavailable at once.
        """
        return entity_shows_values(self.coordinator) and self._data_key in (self.coordinator.data or {})


def entity_shows_values(coordinator) -> bool:
    """The coordinator's hold rule, or plain success for one without it."""
    shows = getattr(type(coordinator), "shows_values", None)
    if isinstance(shows, property):
        return bool(coordinator.shows_values)
    return bool(coordinator.last_update_success)


# ── Entity ids that follow the device (v1.6.3) ───────────────────────────
# Newer Home Assistant releases put the area name in front of the entity id
# of an entity that is new, so after an update the new entities of a device in
# an area ("Storage room") read sensor.storage_room_zendure_solarflow_..., next
# to the existing sensor.zendure_solarflow_... ones. The dashboard and every
# example then miss them. A new entity is therefore given the prefix its
# device's existing entities have; on a fresh installation there are none yet
# and Home Assistant chooses as usual. Existing entity ids are never changed,
# except the ones v1.6.2 to v1.6.4 created with such an area prefix.

ALIGN_KEYS = (
    "second_controller",
    "measured_charge_efficiency", "measured_discharge_efficiency",
    "round_trip_ac", "round_trip_dc", "usable_capacity", "full_cycles",
    "standby_draw", "response_time", "grid_tracking_error", "lost_writes",
    "take_part",
)


def device_prefix(hass: HomeAssistant, device_id: str) -> str | None:
    """The entity id prefix of a battery, read off its controller status."""
    entity_id = er.async_get(hass).async_get_entity_id("sensor", DOMAIN, f"{device_id}_controller_status")
    if entity_id is None:
        return None
    object_id = entity_id.split(".", 1)[1]
    return object_id[: -len("controller_status")] if object_id.endswith("controller_status") else None


def align_entity_ids(hass: HomeAssistant, domain: str, entities: list[Any], prefix: str | None) -> None:
    """Give new entities the device's prefix; repair the ones v1.6.2/v1.6.3 got wrong."""
    if not prefix:
        return
    registry = er.async_get(hass)
    for entity in entities:
        name = getattr(entity, "_align_name", None) or getattr(entity, "_object_id_name", None)
        unique_id = getattr(entity, "unique_id", None)
        if not name or not unique_id:
            continue
        wanted = f"{domain}.{prefix}{slugify(name)}"
        current = registry.async_get_entity_id(domain, DOMAIN, unique_id)
        free = not registry.async_is_registered(wanted) and hass.states.get(wanted) is None
        if current is None:
            if free:
                entity.entity_id = wanted
        elif (
            current != wanted
            and free
            and unique_id.endswith(ALIGN_KEYS)
            and current.endswith("_" + wanted.split(".", 1)[1])
        ):
            registry.async_update_entity(current, new_entity_id=wanted)


# Pack entities were named "Battery N …" until v1.6.5, so their ids read
# …_battery_N_…; from v1.6.5 they are "Pack N …" and …_pack_N_…. Moved over
# once per entity when the battery is set up: the recorder carries the history
# to the new id. Only ids still in the integration's own form are moved; one
# renamed by hand, or a target that is taken, stays as it is.
_OLD_PACK_ID = re.compile(r"^(sensor|binary_sensor)\.(.+)_(?:battery|pack)_(\d+)_(.+)$")
# Names that changed with the move, by the end of the old id: Pack N Type (was
# Pack type), Pack count (was Battery module count).
_RENAMED_TAILS = {"pack_type": "type"}
_RENAMED_IDS = {"_battery_module_count": "_pack_count"}


# A name set in the registry wins over the integration's own. One that is
# still the old "Battery N …" form kept a pack entity on its old name after the
# move (v1.6.6); it is cleared, a name chosen otherwise stays.
_OLD_PACK_NAME = re.compile(r"^(?:Battery|Batterij|Batterie) (\d+) (.+)$")
_OLD_NAMES = {"_packNum": ("Battery module count",)}


def _old_pack_name(entity: er.RegistryEntry) -> bool:
    name = entity.name or ""
    unique_id = entity.unique_id or ""
    for suffix, names in _OLD_NAMES.items():
        if unique_id.endswith(suffix):
            return name in names
    match = _OLD_PACK_NAME.match(name)
    if match is None or f"_{PACK_PREFIX}{match.group(1)}_" not in unique_id:
        return False
    original = re.sub(r"^(?:Pack|Battery) \d+ ", "", entity.original_name or "")
    return match.group(2) in {original, "Pack type" if original == "Type" else original}


def migrate_pack_entity_ids(hass: HomeAssistant, entry_id: str) -> int:
    """Rename …_battery_N_… pack entities to …_pack_N_…; the number moved."""
    registry = er.async_get(hass)
    moved = 0
    for entity in er.async_entries_for_config_entry(registry, entry_id):
        if entity.name and _old_pack_name(entity):
            registry.async_update_entity(entity.entity_id, name=None)
            _LOGGER.info("Cleared the old name '%s' of %s", entity.name, entity.entity_id)
        old = next((o for o in _RENAMED_IDS if entity.entity_id.endswith(o)), None)
        if old is not None and (entity.unique_id or "").endswith("_packNum"):
            wanted = entity.entity_id[: -len(old)] + _RENAMED_IDS[old]
            if not registry.async_is_registered(wanted) and hass.states.get(wanted) is None:
                registry.async_update_entity(entity.entity_id, new_entity_id=wanted)
                moved += 1
            continue
        match = _OLD_PACK_ID.match(entity.entity_id)
        if match is None or f"_{PACK_PREFIX}{match.group(3)}_" not in (entity.unique_id or ""):
            continue
        domain, head, number, tail = match.groups()
        wanted = f"{domain}.{head}_pack_{number}_{_RENAMED_TAILS.get(tail, tail)}"
        if wanted == entity.entity_id:
            continue
        if registry.async_is_registered(wanted) or hass.states.get(wanted) is not None:
            _LOGGER.warning("Not renaming %s: %s is already in use", entity.entity_id, wanted)
            continue
        registry.async_update_entity(entity.entity_id, new_entity_id=wanted)
        moved += 1
    if moved:
        _LOGGER.info(
            "Renamed %d pack entities from battery_N_ to pack_N_ (v1.6.5); "
            "history is kept, dashboards that name the old ids need updating", moved,
        )
    return moved
