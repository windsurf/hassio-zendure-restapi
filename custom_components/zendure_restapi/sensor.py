"""Sensor platform for the Zendure RestAPI integration."""

from __future__ import annotations

import logging
import time
from dataclasses import dataclass
from datetime import datetime, timedelta
from typing import Any

from homeassistant.components.sensor import (
    SensorDeviceClass,
    SensorEntity,
    SensorEntityDescription,
    SensorStateClass,
)
from homeassistant.config_entries import ConfigEntry
from homeassistant.const import (
    PERCENTAGE,
    SIGNAL_STRENGTH_DECIBELS_MILLIWATT,
    EntityCategory,
    UnitOfApparentPower,
    UnitOfElectricCurrent,
    UnitOfElectricPotential,
    UnitOfEnergy,
    UnitOfPower,
    UnitOfTemperature,
    UnitOfTime,
)
from homeassistant.const import EVENT_HOMEASSISTANT_STOP
from homeassistant.core import Event, HomeAssistant, callback
from homeassistant.helpers.device_registry import DeviceInfo
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from homeassistant.helpers.event import async_track_time_interval
from homeassistant.helpers.restore_state import RestoreEntity
from homeassistant.util import dt as dt_util

from .const import (
    INTEGRATION_VERSION,
    CONF_MODEL,
    DEVICE_TYPE_METER,
    DOMAIN,
    EXTERNAL_DEVICE_NAME,
    EXTERNAL_STATUS_LIVE,
    EXTERNAL_STATUS_STALE,
    EXTERNAL_STATUS_UNREACHABLE,
    EXTERNAL_KIND_LABELS,
    CONF_DEVICE_NAME,
    PACK_PREFIX,
)
from .p1meter import ExternalMeter
from .registry import pack_model
from .energy import EnergyAccumulator, WriteGate, split_signed
from .coordinator import ZendureCoordinator
from .running import since_reset
from .entity import align_entity_ids, device_prefix, TranslatedName, ZendureEntity, entity_shows_values
from .properties import (
    AC_STATUS_MAP,
    DC_STATUS_MAP,
    FAN_SPEED_MAP,
    PACK_STATE_MAP,
    PV_STATUS_MAP,
    SOC_LIMIT_MAP,
    SOC_STATUS_MAP,
    convert,
    decode_ac_coupling,
    map_enum,
)

from homeassistant.const import Platform
from .const import CONF_DEVICE_TYPE, DEVICE_TYPE_CLUSTER, DEVICE_TYPE_PRICE, DEVICE_TYPE_VIRTUAL
from .economics import at_cost as economics_at_cost
from .economics import benefit as economics_benefit
from .economics import discharge_value as economics_discharge_value
from .economics import efficiency as economics_efficiency
from .economics import grid_balance as economics_grid_balance
from .economics import grid_cost as economics_grid_cost
from . import payback as payback_figures
from .cluster_entities import cluster_entities
from .price_entities import price_entities
_LOGGER = logging.getLogger(__name__)


@dataclass(frozen=True, kw_only=True)
class ZendureSensorDescription(SensorEntityDescription):
    """Sensor description with a named value converter."""

    converter: str = "identity"
    enum_map: dict[int, str] | None = None


def _power(key: str, name: str, **kwargs: Any) -> ZendureSensorDescription:
    return ZendureSensorDescription(
        key=key,
        name=name,
        native_unit_of_measurement=UnitOfPower.WATT,
        device_class=SensorDeviceClass.POWER,
        state_class=SensorStateClass.MEASUREMENT,
        **kwargs,
    )


def _diag(key: str, name: str, enabled: bool = False, icon: str | None = None) -> ZendureSensorDescription:
    return ZendureSensorDescription(
        key=key,
        name=name,
        icon=icon,
        entity_category=EntityCategory.DIAGNOSTIC,
        entity_registry_enabled_default=enabled,
    )


DEVICE_SENSORS: tuple[ZendureSensorDescription, ...] = (
    # ── Energy flow ──────────────────────────────────────────────────────
    ZendureSensorDescription(
        key="electricLevel",
        name="State of charge",
        native_unit_of_measurement=PERCENTAGE,
        device_class=SensorDeviceClass.BATTERY,
        state_class=SensorStateClass.MEASUREMENT,
    ),
    _power("packInputPower", "Battery discharge power"),
    _power("outputPackPower", "Battery charge power"),
    _power("outputHomePower", "Home output power"),
    _power("gridInputPower", "Grid input power"),
    _power("solarInputPower", "PV input power"),
    _power("gridOffPower", "Backup output power"),
    _power("gridOffPower2", "Backup output power 2"),
    _power("solarPower1", "PV string 1"),
    _power("solarPower2", "PV string 2"),
    _power("solarPower3", "PV string 3"),
    _power("solarPower4", "PV string 4"),
    _power("solarPower5", "PV string 5"),
    _power("solarPower6", "PV string 6"),
    ZendureSensorDescription(
        key="remainOutTime",
        name="Remaining discharge time",
        converter="remain_minutes",
        native_unit_of_measurement=UnitOfTime.MINUTES,
        device_class=SensorDeviceClass.DURATION,
        icon="mdi:battery-clock",
    ),
    # ── Electrical ───────────────────────────────────────────────────────
    ZendureSensorDescription(
        key="BatVolt",
        name="DC bus voltage",
        native_unit_of_measurement=UnitOfElectricPotential.VOLT,
        device_class=SensorDeviceClass.VOLTAGE,
        state_class=SensorStateClass.MEASUREMENT,
        suggested_display_precision=1,
        converter="centi",
    ),
    ZendureSensorDescription(
        key="hvBatVolt",
        name="HV battery voltage (raw)",
        icon="mdi:flash",
        entity_category=EntityCategory.DIAGNOSTIC,
        entity_registry_enabled_default=False,
    ),
    ZendureSensorDescription(
        key="FMVolt",
        name="Activation voltage",
        native_unit_of_measurement=UnitOfElectricPotential.VOLT,
        device_class=SensorDeviceClass.VOLTAGE,
        entity_category=EntityCategory.DIAGNOSTIC,
        entity_registry_enabled_default=False,
    ),
    # ── Thermal and RF ───────────────────────────────────────────────────
    ZendureSensorDescription(
        key="hyperTmp",
        name="Enclosure temperature",
        native_unit_of_measurement=UnitOfTemperature.CELSIUS,
        device_class=SensorDeviceClass.TEMPERATURE,
        state_class=SensorStateClass.MEASUREMENT,
        converter="decikelvin",
    ),
    ZendureSensorDescription(
        key="rssi",
        name="Signal strength",
        native_unit_of_measurement=SIGNAL_STRENGTH_DECIBELS_MILLIWATT,
        device_class=SensorDeviceClass.SIGNAL_STRENGTH,
        state_class=SensorStateClass.MEASUREMENT,
        entity_category=EntityCategory.DIAGNOSTIC,
    ),
    ZendureSensorDescription(
        key="Fanspeed",
        translation_key="fan_speed_step",
        name="Fan speed step",
        device_class=SensorDeviceClass.ENUM,
        options=list(FAN_SPEED_MAP.values()),
        enum_map=FAN_SPEED_MAP,
        icon="mdi:fan",
        entity_category=EntityCategory.DIAGNOSTIC,
    ),
    ZendureSensorDescription(
        key="fanSpeed",
        name="Fan level",
        icon="mdi:fan",
        entity_category=EntityCategory.DIAGNOSTIC,
    ),
    # ── State enumerations ───────────────────────────────────────────────
    ZendureSensorDescription(
        key="packState",
        translation_key="battery_state",
        name="Battery state",
        device_class=SensorDeviceClass.ENUM,
        options=list(PACK_STATE_MAP.values()),
        enum_map=PACK_STATE_MAP,
        icon="mdi:battery-sync",
    ),
    ZendureSensorDescription(
        key="dcStatus",
        translation_key="dc_state",
        name="DC state",
        device_class=SensorDeviceClass.ENUM,
        options=list(DC_STATUS_MAP.values()),
        enum_map=DC_STATUS_MAP,
        entity_category=EntityCategory.DIAGNOSTIC,
    ),
    ZendureSensorDescription(
        key="acStatus",
        translation_key="ac_state",
        name="AC state",
        device_class=SensorDeviceClass.ENUM,
        options=list(AC_STATUS_MAP.values()),
        enum_map=AC_STATUS_MAP,
        entity_category=EntityCategory.DIAGNOSTIC,
    ),
    ZendureSensorDescription(
        key="pvStatus",
        translation_key="pv_state",
        name="PV state",
        device_class=SensorDeviceClass.ENUM,
        options=list(PV_STATUS_MAP.values()),
        enum_map=PV_STATUS_MAP,
        entity_category=EntityCategory.DIAGNOSTIC,
    ),
    ZendureSensorDescription(
        key="socLimit",
        translation_key="soc_limit_status",
        name="SOC limit status",
        icon="mdi:battery-alert-variant-outline",
        device_class=SensorDeviceClass.ENUM,
        options=list(SOC_LIMIT_MAP.values()),
        enum_map=SOC_LIMIT_MAP,
        entity_category=EntityCategory.DIAGNOSTIC,
    ),
    ZendureSensorDescription(
        key="socStatus",
        translation_key="soc_calibration_status",
        name="SOC calibration status",
        device_class=SensorDeviceClass.ENUM,
        options=list(SOC_STATUS_MAP.values()),
        enum_map=SOC_STATUS_MAP,
        entity_category=EntityCategory.DIAGNOSTIC,
    ),
    ZendureSensorDescription(
        key="packNum",
        name="Pack count",              # "Battery module count" until v1.6.5
        icon="mdi:numeric",
        entity_category=EntityCategory.DIAGNOSTIC,
    ),
    ZendureSensorDescription(
        key="acCouplingState",
        name="AC coupling status",
        icon="mdi:transmission-tower",
        entity_category=EntityCategory.DIAGNOSTIC,
    ),
    ZendureSensorDescription(
        key="faultLevel",
        name="Fault level",
        icon="mdi:alert-circle-outline",
        entity_category=EntityCategory.DIAGNOSTIC,
    ),
    # ── Diagnostics, undocumented or low value ───────────────────────────
    _diag("IOTState", "IoT connection state", icon="mdi:cloud-check-outline"),
    _diag("OTAState", "OTA state", icon="mdi:update"),
    _diag("LCNState", "LCN state", icon="mdi:lan"),
    _diag("bindstate", "Bind state", icon="mdi:link-variant"),
    _diag("factoryModeState", "Factory mode state", icon="mdi:factory"),
    _diag("VoltWakeup", "Voltage wake-up", icon="mdi:sleep-off"),
    _diag("oldMode", "Legacy mode", icon="mdi:history"),
    _diag("phaseSwitch", "Phase switch", icon="mdi:sine-wave"),
    _diag("gridHdStatus", "Grid HD status", icon="mdi:transmission-tower"),
    _diag("offGridState", "Off-grid state", icon="mdi:power-plug-off-outline"),
    _diag("powerhubStatus", "Powerhub status", icon="mdi:hub-outline"),
    _diag("slaveAddr", "Slave address", icon="mdi:identifier"),
    _diag("writeRsp", "Write response", icon="mdi:reply-outline"),
    _diag("tsZone", "Timezone offset", icon="mdi:map-clock-outline"),
    _diag("ts", "Device timestamp", icon="mdi:clock-outline"),
    _diag("timestamp", "Report timestamp", icon="mdi:clock-check-outline"),
    _diag("messageId", "Message id", icon="mdi:counter"),
    _diag("timeZone", "Timezone", icon="mdi:map-clock"),
)


METER_SENSORS: tuple[ZendureSensorDescription, ...] = (
    ZendureSensorDescription(
        key="total_power",
        name="Grid power total",
        native_unit_of_measurement=UnitOfPower.WATT,
        device_class=SensorDeviceClass.POWER,
        state_class=SensorStateClass.MEASUREMENT,
        icon="mdi:transmission-tower",
    ),
    ZendureSensorDescription(
        key="a_aprt_power",
        name="Phase A apparent power",
        native_unit_of_measurement=UnitOfApparentPower.VOLT_AMPERE,
        device_class=SensorDeviceClass.APPARENT_POWER,
        state_class=SensorStateClass.MEASUREMENT,
    ),
    ZendureSensorDescription(
        key="b_aprt_power",
        name="Phase B apparent power",
        native_unit_of_measurement=UnitOfApparentPower.VOLT_AMPERE,
        device_class=SensorDeviceClass.APPARENT_POWER,
        state_class=SensorStateClass.MEASUREMENT,
    ),
    ZendureSensorDescription(
        key="c_aprt_power",
        name="Phase C apparent power",
        native_unit_of_measurement=UnitOfApparentPower.VOLT_AMPERE,
        device_class=SensorDeviceClass.APPARENT_POWER,
        state_class=SensorStateClass.MEASUREMENT,
    ),
    _diag("meterType", "Meter type", enabled=True, icon="mdi:meter-electric-outline"),
    _diag("protocolType", "Protocol type", icon="mdi:protocol"),
)


PACK_SENSORS: tuple[ZendureSensorDescription, ...] = (
    ZendureSensorDescription(
        key="socLevel",
        name="State of charge",
        native_unit_of_measurement=PERCENTAGE,
        device_class=SensorDeviceClass.BATTERY,
        state_class=SensorStateClass.MEASUREMENT,
    ),
    _power("power", "Power"),
    ZendureSensorDescription(
        key="state",
        translation_key="pack_state",
        name="State",
        device_class=SensorDeviceClass.ENUM,
        options=list(PACK_STATE_MAP.values()),
        enum_map=PACK_STATE_MAP,
    ),
    ZendureSensorDescription(
        key="maxTemp",
        name="Temperature",
        native_unit_of_measurement=UnitOfTemperature.CELSIUS,
        device_class=SensorDeviceClass.TEMPERATURE,
        state_class=SensorStateClass.MEASUREMENT,
        converter="decikelvin",
    ),
    ZendureSensorDescription(
        key="totalVol",
        name="Voltage",
        native_unit_of_measurement=UnitOfElectricPotential.VOLT,
        device_class=SensorDeviceClass.VOLTAGE,
        state_class=SensorStateClass.MEASUREMENT,
        suggested_display_precision=1,
        converter="centi",
    ),
    ZendureSensorDescription(
        key="batcur",
        name="Current",
        native_unit_of_measurement=UnitOfElectricCurrent.AMPERE,
        device_class=SensorDeviceClass.CURRENT,
        state_class=SensorStateClass.MEASUREMENT,
        converter="signed_deci_amp",
    ),
    ZendureSensorDescription(
        key="maxVol",
        name="Max cell voltage",
        native_unit_of_measurement=UnitOfElectricPotential.VOLT,
        device_class=SensorDeviceClass.VOLTAGE,
        suggested_display_precision=2,
        converter="centi",
        entity_category=EntityCategory.DIAGNOSTIC,
    ),
    ZendureSensorDescription(
        key="minVol",
        name="Min cell voltage",
        native_unit_of_measurement=UnitOfElectricPotential.VOLT,
        device_class=SensorDeviceClass.VOLTAGE,
        suggested_display_precision=2,
        converter="centi",
        entity_category=EntityCategory.DIAGNOSTIC,
    ),
    _diag("sn", "Serial number", icon="mdi:barcode"),
    _diag("softVersion", "Firmware version", icon="mdi:chip"),
    _diag("packType", "Type", icon="mdi:battery-outline"),          # "Pack type" until v1.6.5: Pack N Type
)


async def async_setup_entry(
    hass: HomeAssistant,
    entry: ConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    """Create sensors for every reported key."""
    if entry.data.get(CONF_DEVICE_TYPE) == DEVICE_TYPE_PRICE:
        async_add_entities(price_entities(Platform.SENSOR, hass, entry))
        return
    if entry.data.get(CONF_DEVICE_TYPE) == DEVICE_TYPE_CLUSTER:
        async_add_entities(cluster_entities(Platform.SENSOR, hass, entry))
        return
    if entry.data.get(CONF_DEVICE_TYPE) == DEVICE_TYPE_VIRTUAL:
        from .virtual.entities import virtual_entities

        async_add_entities(virtual_entities(Platform.SENSOR, hass, entry))
        return
    stored = hass.data[DOMAIN][entry.entry_id]
    if isinstance(stored, ExternalMeter):
        async_add_entities(_external_sensors(stored, entry))
        return
    coordinator: ZendureCoordinator = stored
    device_id = coordinator.device_id or entry.unique_id or entry.entry_id
    model = entry.data.get(CONF_MODEL) or "SolarFlow"
    data = coordinator.data or {}

    all_descriptions = DEVICE_SENSORS + METER_SENSORS
    coordinator.register_known_keys({d.key for d in all_descriptions})
    coordinator.register_known_keys({d.key for d in PACK_SENSORS})

    entities: list[SensorEntity] = [
        ZendureSensor(coordinator, description, device_id, model)
        for description in all_descriptions
        if description.key in data
    ]

    for index in range(1, coordinator.pack_count + 1):
        for description in PACK_SENSORS:
            data_key = f"{PACK_PREFIX}{index}.{description.key}"
            if data_key not in data:
                continue
            entities.append(
                ZendurePackSensor(coordinator, description, device_id, model, index, data_key)
            )

        # Model and capacity are derived from the serial, so the entity exists
        # wherever a pack reports one.
        if f"{PACK_PREFIX}{index}.sn" in data:
            entities.append(
                ZendurePackModelSensor(coordinator, PACK_MODEL_DESCRIPTION, device_id, model, index)
            )

    runtime = hass.data[DOMAIN].get(f"{entry.entry_id}_runtime")
    if runtime is not None:
        entities.append(
            ZendureControllerSensor(
                coordinator, CONTROLLER_DESCRIPTION, device_id, model,
                runtime["controller"],
            )
        )

    if "packInputPower" in data and "outputPackPower" in data:
        entities.append(
            ZendureBatteryPowerSensor(
                coordinator, BATTERY_POWER_DESCRIPTION, device_id, model
            )
        )

    entities += _energy_sensors(coordinator, device_id, model)
    entities += _efficiency_sensors(coordinator, device_id, model)
    if runtime is not None:
        entities += _measure_sensors(coordinator, device_id, model, runtime["controller"])

    _LOGGER.debug("Adding %d sensors (%d packs)", len(entities), coordinator.pack_count)
    align_entity_ids(hass, "sensor", entities, device_prefix(hass, device_id))
    async_add_entities(entities)


def _energy_sensors(
    coordinator: ZendureCoordinator, device_id: str, model: str
) -> list[SensorEntity]:
    """Energy counters, so the device can feed the Energy dashboard.

    The device publishes no cumulative counters of its own, so these are
    integrated from power. Sources are AC-side fields: that is the side the
    meter shares a connection point with, and the side the Energy dashboard
    reasons about. Conversion loss is therefore visible as the gap between the
    grid figures and the battery figures, rather than absorbed into them.
    """
    data = coordinator.data or {}
    descriptions = (
        METER_ENERGY_SENSORS
        if coordinator.device_type == DEVICE_TYPE_METER
        else BATTERY_ENERGY_SENSORS
    )
    return [
        ZendureEnergySensor(coordinator, d, device_id, model)
        for d in descriptions
        if d.source in data
    ]


class ZendureSensor(ZendureEntity, SensorEntity):
    """A single device-level sensor."""

    entity_description: ZendureSensorDescription

    @property
    def native_value(self) -> Any:
        value = self.raw_value
        if value is None:
            return None

        description = self.entity_description
        if description.enum_map is not None:
            return map_enum(description.enum_map, value)
        if description.key == "acCouplingState":
            flags = decode_ac_coupling(value)
            return ", ".join(flags) if flags else "none"
        return convert(description.converter, value)

    @property
    def extra_state_attributes(self) -> dict[str, Any] | None:
        if self.entity_description.key != "acCouplingState":
            return None
        return {"raw": self.raw_value, "flags": decode_ac_coupling(self.raw_value)}


class ZendurePackSensor(ZendureSensor):
    """A sensor scoped to one battery pack.

    Terms (v1.6.5): *battery* is the SolarFlow itself, with its inverter; a
    *pack* is one entry of packData in the zenSDK report, numbered 1 to N.
    """

    def __init__(
        self,
        coordinator: ZendureCoordinator,
        description: ZendureSensorDescription,
        device_id: str,
        model: str,
        index: int,
        data_key: str,
    ) -> None:
        super().__init__(coordinator, description, device_id, model, data_key)
        self._attr_unique_id = f"{device_id}_{PACK_PREFIX}{index}_{description.key}"
        # "Pack {index} …" (v1.6.5): shown through the translations, and in
        # English as suggested_object_id, so the entity ids read pack_N_ in
        # every language. Ids from before v1.6.5 (battery_N_) are moved over
        # once by migrate_pack_entity_ids.
        self._set_name(description, "pack_")
        self._set_pack(coordinator, device_id, model, index, str(description.name))


PACK_MODEL_DESCRIPTION = ZendureSensorDescription(
    key="model",
    name="Model",
    icon="mdi:battery-heart-variant",
    entity_category=EntityCategory.DIAGNOSTIC,
)


class ZendurePackModelSensor(ZendureSensor):
    """Which battery pack this is, derived from its serial and packType.

    The pack reports no model name of its own. The derivation lives in
    registry.pack_model; the nominal capacity travels as an attribute so the
    state stays a short label.
    """

    def __init__(
        self,
        coordinator: ZendureCoordinator,
        description: ZendureSensorDescription,
        device_id: str,
        model: str,
        index: int,
    ) -> None:
        self._prefix = f"{PACK_PREFIX}{index}."
        super().__init__(coordinator, description, device_id, model, f"{self._prefix}sn")
        self._attr_unique_id = f"{device_id}_{PACK_PREFIX}{index}_model"
        # "Pack {index} …" (v1.6.5): shown through the translations, and in
        # English as suggested_object_id, so the entity ids read pack_N_ in
        # every language. Ids from before v1.6.5 (battery_N_) are moved over
        # once by migrate_pack_entity_ids.
        self._set_name(description, "pack_")
        self._set_pack(coordinator, device_id, model, index, "Model")

    def _derived(self) -> tuple[str, float | None]:
        data = self.coordinator.data or {}
        return pack_model(data.get(f"{self._prefix}sn"), data.get(f"{self._prefix}packType"))

    @property
    def native_value(self) -> str:
        return self._derived()[0]

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        name, kwh = self._derived()
        return {"capacity_kwh": kwh}


# ── Controller status ────────────────────────────────────────────────────

CONTROLLER_DESCRIPTION = ZendureSensorDescription(
    key="controller_status",
    translation_key="controller_status",
    name="Controller status",
    icon="mdi:cog-sync-outline",
)


class ZendureControllerSensor(ZendureSensor):
    """What the controller last decided, with the reasoning as attributes.

    This is the entity to look at when the battery does something unexpected:
    the state says what happened, the attributes say why. It also carries the
    version of the integration that runs (v1.6.9): HACS shows the version it
    last downloaded, which differs after a manual install.
    """

    _unrecorded_attributes = frozenset({"integration_version"})

    def __init__(
        self,
        coordinator: ZendureCoordinator,
        description: ZendureSensorDescription,
        device_id: str,
        model: str,
        controller,
    ) -> None:
        super().__init__(coordinator, description, device_id, model)
        self._controller = controller

    @property
    def available(self) -> bool:
        return entity_shows_values(self.coordinator)

    @property
    def native_value(self):
        return self._controller.state.status

    @property
    def extra_state_attributes(self):
        return {**self._controller.state.attributes, "integration_version": INTEGRATION_VERSION}


# ── Derived power ────────────────────────────────────────────────────────


BATTERY_POWER_DESCRIPTION = SensorEntityDescription(
    key="battery_power",
    name="Battery power",
    native_unit_of_measurement=UnitOfPower.WATT,
    device_class=SensorDeviceClass.POWER,
    state_class=SensorStateClass.MEASUREMENT,
    icon="mdi:battery-charging-50",
)


class ZendureBatteryPowerSensor(ZendureEntity, SensorEntity):
    """Battery power as one signed figure: discharge minus charge.

    The device reports the two directions as separate positive readings, which
    the Energy dashboard accepts, but a single signed sensor is what its power
    flow needs. Selecting "two sensors" there makes Home Assistant derive the
    same figure into a helper with a 118-character entity id; this is that
    calculation, done once, under a readable name.

    Positive is discharging, matching the battery_power attribute on the
    controller status sensor. Two sensors of the same name with opposite signs
    is a trap worth not setting.
    """

    def __init__(
        self,
        coordinator: ZendureCoordinator,
        description: SensorEntityDescription,
        device_id: str,
        model: str,
    ) -> None:
        super().__init__(coordinator, description, device_id, model)

    @property
    def available(self) -> bool:
        # Not backed by a single coordinator key, so the base check does not
        # apply. Without this override the base class looks for a key named
        # "battery_power" in the device payload, which cannot exist: the value
        # is computed from packInputPower and outputPackPower. The entity was
        # therefore created and then reported unavailable for its whole life,
        # which hides it from the entity pickers rather than showing an error.
        return entity_shows_values(self.coordinator)

    @property
    def native_value(self) -> float | None:
        data = self.coordinator.data or {}
        discharge = data.get("packInputPower")
        charge = data.get("outputPackPower")
        if discharge is None or charge is None:
            return None
        try:
            return float(discharge) - float(charge)
        except (TypeError, ValueError):
            return None


# ── Energy counters ──────────────────────────────────────────────────────


@dataclass(frozen=True, kw_only=True)
class ZendureEnergyDescription(SensorEntityDescription):
    """An energy counter integrated from a power reading.

    ``source`` is the coordinator key holding the watts; ``positive`` picks
    which side of a signed reading this counter accumulates, and is ignored
    for sources that are already one-directional.
    """

    source: str
    positive: bool = True


def _energy(key: str, name: str, source: str, positive: bool, icon: str) -> ZendureEnergyDescription:
    return ZendureEnergyDescription(
        key=key,
        name=name,
        source=source,
        positive=positive,
        icon=icon,
        native_unit_of_measurement=UnitOfEnergy.KILO_WATT_HOUR,
        device_class=SensorDeviceClass.ENERGY,
        state_class=SensorStateClass.TOTAL_INCREASING,
        suggested_display_precision=3,
    )


BATTERY_ENERGY_SENSORS: tuple[ZendureEnergyDescription, ...] = (
    _energy("energy_charged", "Energy charged", "outputPackPower", True, "mdi:battery-plus-variant"),
    _energy("energy_discharged", "Energy discharged", "packInputPower", True, "mdi:battery-minus-variant"),
    _energy("energy_pv", "PV energy", "solarInputPower", True, "mdi:solar-power-variant"),
)

METER_ENERGY_SENSORS: tuple[ZendureEnergyDescription, ...] = (
    _energy("energy_imported", "Energy imported", "total_power", True, "mdi:transmission-tower-import"),
    _energy("energy_exported", "Energy exported", "total_power", False, "mdi:transmission-tower-export"),
)


class ZendureEnergySensor(ZendureEntity, SensorEntity, RestoreEntity):
    """A kWh counter built by integrating a power reading over time."""

    entity_description: ZendureEnergyDescription

    def __init__(
        self,
        coordinator: ZendureCoordinator,
        description: ZendureEnergyDescription,
        device_id: str,
        model: str,
    ) -> None:
        super().__init__(coordinator, description, device_id, model)
        self._accumulator = EnergyAccumulator()
        self._gate = WriteGate()

    async def async_added_to_hass(self) -> None:
        """Pick up where the previous run left off."""
        await super().async_added_to_hass()
        last = await self.async_get_last_state()
        if last is not None and last.state not in (None, "unknown", "unavailable"):
            try:
                self._accumulator.restore(float(last.state))
            except (TypeError, ValueError):
                _LOGGER.debug("Could not restore %s from %r", self.entity_id, last.state)
        # Fold in the reading that is already present, so the first poll after a
        # restart does not start from a blank previous value.
        self._accumulate()
        # The total between two spaced writes must not be lost on a stop.
        self.async_on_remove(
            self.hass.bus.async_listen_once(EVENT_HOMEASSISTANT_STOP, self._flush)
        )

    @callback
    def _flush(self, _event: Event | None = None) -> None:
        self._gate.mark(self.native_value, self.available, time.monotonic())
        self.async_write_ha_state()

    async def async_internal_will_remove_from_hass(self) -> None:
        # A reload: the restore data is taken from the state written last.
        self._flush()
        await super().async_internal_will_remove_from_hass()

    @property
    def available(self) -> bool:
        # Not backed by a single coordinator key, so the base check does not apply.
        return entity_shows_values(self.coordinator)

    @property
    def native_value(self) -> float:
        return round(self._accumulator.total_kwh, 6)

    @callback
    def _handle_coordinator_update(self) -> None:
        # Accumulated on every poll, written in steps (v1.6.7).
        self._accumulate()
        now = time.monotonic()
        if self._gate.due(self.native_value, self.available, now):
            self._gate.mark(self.native_value, self.available, now)
            self.async_write_ha_state()

    def _accumulate(self) -> None:
        watts = self._current_power()
        if watts is not None:
            self._accumulator.add(watts)

    def _current_power(self) -> float | None:
        """The magnitude, in watts, that this counter accumulates.

        Sources are AC-side properties, matching the side the meter is on and
        the side the Energy dashboard reasons about. The DC pack reading is
        deliberately not used here: it differs from the AC side by the
        converter's own consumption, so DC-based counters would quietly absorb
        the conversion loss instead of leaving it visible between the two.

        The loss is surfaced separately, as an efficiency percentage.
        """
        data = self.coordinator.data or {}
        description = self.entity_description

        raw = data.get(description.source)
        if raw is None:
            return None

        # A signed source (the meter) splits into two counters by direction;
        # an unsigned one (the device's own power fields) is taken as is.
        if description.source == "total_power":
            return split_signed(raw, description.positive)

        try:
            return max(0.0, float(raw))
        except (TypeError, ValueError):
            return None


# ── Conversion efficiency ────────────────────────────────────────────────
# The AC and DC readings differ by whatever the converter spends on itself and
# on conversion. Rather than let that vanish between two counters, it is shown
# as a percentage. Charging compares what reached the cells against what came
# off the grid; discharging compares what reached the house against what left
# the cells.


@dataclass(frozen=True, kw_only=True)
class ZendureEfficiencyDescription(SensorEntityDescription):
    """Ratio of two power readings, expressed as a percentage."""

    ac_key: str
    pack_state: int


EFFICIENCY_SENSORS: tuple[ZendureEfficiencyDescription, ...] = (
    ZendureEfficiencyDescription(
        key="charge_efficiency",
        name="Charge efficiency",
        ac_key="outputPackPower",
        pack_state=1,
        native_unit_of_measurement=PERCENTAGE,
        state_class=SensorStateClass.MEASUREMENT,
        suggested_display_precision=1,
        icon="mdi:percent-outline",
        entity_category=EntityCategory.DIAGNOSTIC,
    ),
    ZendureEfficiencyDescription(
        key="discharge_efficiency",
        name="Discharge efficiency",
        ac_key="packInputPower",
        pack_state=2,
        native_unit_of_measurement=PERCENTAGE,
        state_class=SensorStateClass.MEASUREMENT,
        suggested_display_precision=1,
        icon="mdi:percent-outline",
        entity_category=EntityCategory.DIAGNOSTIC,
    ),
)


def _efficiency_sensors(
    coordinator: ZendureCoordinator, device_id: str, model: str
) -> list[SensorEntity]:
    """Efficiency needs both an AC field and pack data to compare."""
    data = coordinator.data or {}
    if coordinator.device_type == DEVICE_TYPE_METER or "pack1.power" not in data:
        return []
    return [
        ZendureEfficiencySensor(coordinator, d, device_id, model)
        for d in EFFICIENCY_SENSORS
        if d.ac_key in data
    ]


class ZendureEfficiencySensor(ZendureEntity, SensorEntity):
    """Conversion efficiency for one direction, in percent."""

    entity_description: ZendureEfficiencyDescription

    @property
    def available(self) -> bool:
        return entity_shows_values(self.coordinator)

    @property
    def native_value(self) -> float | None:
        data = self.coordinator.data or {}
        description = self.entity_description

        try:
            ac = float(data.get(description.ac_key) or 0)
        except (TypeError, ValueError):
            return None

        # Only packs in the matching state contribute, so a mixed bank does not
        # dilute the ratio with cells that are doing nothing.
        dc = 0.0
        for index in range(1, self.coordinator.pack_count + 1):
            if data.get(f"{PACK_PREFIX}{index}.state") != description.pack_state:
                continue
            try:
                dc += abs(float(data.get(f"{PACK_PREFIX}{index}.power") or 0))
            except (TypeError, ValueError):
                continue

        if ac <= 0 or dc <= 0:
            return None

        # Charging: the cells receive less than the grid delivered.
        # Discharging: the house receives less than the cells gave up.
        ratio = (dc / ac) if description.pack_state == 1 else (ac / dc)
        return round(min(100.0, max(0.0, ratio * 100.0)), 1)



# ── Measured diagnostics (v1.6.3) ────────────────────────────────────────
# What the battery actually does, measured while it runs: see measure.py. The
# two sensors above are a single moment of the converter; these are whole
# blocks, cycles and days, to check the settings of price control against.


@dataclass(frozen=True, kw_only=True)
class ZendureMeasureDescription(SensorEntityDescription):
    """A figure of the battery's BatteryMeasure, and its basis."""

    value: Any = None
    attributes: Any = None
    # In the currency Home Assistant is set to (v1.9.4).
    currency: bool = False
    # An amount since a start (v1.10.3): monetary with the start as its last
    # reset, so Home Assistant shows the currency sign and its statistics make
    # the bars per day, week and month. A function of the measure giving the
    # day it started.
    since: Any = None


def _blocks(direction: str):
    # The efficiency per band of power and its fit since v1.8.7 (profiles.py).
    return lambda m: {
        "blocks": list(m.blocks[direction]),
        "basis": "AC/DC per block of at least 1 kWh, last 5",
        **m.curve_attributes(direction),
    }


MEASURE_SENSORS: tuple[ZendureMeasureDescription, ...] = (
    ZendureMeasureDescription(
        key="measured_charge_efficiency",
        name="Measured charge efficiency",
        native_unit_of_measurement=PERCENTAGE,
        state_class=SensorStateClass.MEASUREMENT,
        suggested_display_precision=1,
        icon="mdi:battery-arrow-up-outline",
        value=lambda m: m.block_efficiency("charge"),
        attributes=_blocks("charge"),
    ),
    ZendureMeasureDescription(
        key="measured_discharge_efficiency",
        name="Measured discharge efficiency",
        native_unit_of_measurement=PERCENTAGE,
        state_class=SensorStateClass.MEASUREMENT,
        suggested_display_precision=1,
        icon="mdi:battery-arrow-down-outline",
        value=lambda m: m.block_efficiency("discharge"),
        attributes=_blocks("discharge"),
    ),
    ZendureMeasureDescription(
        key="round_trip_ac",
        name="Round trip efficiency AC",
        native_unit_of_measurement=PERCENTAGE,
        state_class=SensorStateClass.MEASUREMENT,
        suggested_display_precision=1,
        icon="mdi:battery-sync-outline",
        value=lambda m: m.round_trip("ac"),
        # v1.10.4: the whole round trip with what it is made of, for a planner to read.
        attributes=lambda m: m.round_trip_attributes(),
    ),
    ZendureMeasureDescription(
        key="round_trip_dc",
        name="Round trip efficiency DC",
        native_unit_of_measurement=PERCENTAGE,
        state_class=SensorStateClass.MEASUREMENT,
        suggested_display_precision=1,
        icon="mdi:battery-sync",
        value=lambda m: m.round_trip("dc"),
        attributes=lambda m: {"cycles": len(m.cycles), "basis": "DC out / DC in over the same cycles: cells and battery management"},
    ),
    ZendureMeasureDescription(
        key="usable_capacity",
        name="Usable capacity",
        native_unit_of_measurement=UnitOfEnergy.KILO_WATT_HOUR,
        device_class=SensorDeviceClass.ENERGY_STORAGE,
        state_class=SensorStateClass.MEASUREMENT,
        suggested_display_precision=2,
        icon="mdi:battery-high",
        value=lambda m: m.usable_capacity,
        attributes=lambda m: {
            "measurements": list(m.capacities),
            "nominal_kwh": m.capacity_kwh,
            "basis": "DC out from the upper to the lower SOC bound in one discharge",
        },
    ),
    ZendureMeasureDescription(
        key="full_cycles",
        name="Full cycles",
        state_class=SensorStateClass.TOTAL_INCREASING,
        suggested_display_precision=2,
        icon="mdi:counter",
        value=lambda m: m.full_cycles,
        attributes=lambda m: {
            "dc_out_kwh": round(m.dc_out, 2),
            "nominal_kwh": m.capacity_kwh,
            "since": m.since,
        },
    ),
    ZendureMeasureDescription(
        key="standby_draw",
        name="Standby draw",
        native_unit_of_measurement=UnitOfPower.WATT,
        device_class=SensorDeviceClass.POWER,
        state_class=SensorStateClass.MEASUREMENT,
        icon="mdi:sleep",
        value=lambda m: m.standby_draw,
        attributes=lambda m: {
            "rest_hours": round(m.standby.seconds() / 3600, 1),
            "p90_w": m.standby.quantile(0.9),
            "too_high": m.standby_alert,
            "basis": "median DC draw at rest (both limits 0), last 24 h, by time",
        },
    ),
    ZendureMeasureDescription(
        key="response_time",
        name="Response time",
        native_unit_of_measurement=UnitOfTime.SECONDS,
        device_class=SensorDeviceClass.DURATION,
        state_class=SensorStateClass.MEASUREMENT,
        suggested_display_precision=1,
        icon="mdi:timer-outline",
        value=lambda m: m.response_time,
        attributes=lambda m: {
            "start_s": m.response_median("start"),
            "stop_s": m.response_median("stop"),
            "steps": len(m.responses),
            "timeouts": m.response_timeouts,
            "basis": "limit write of 200 W or more until the grid has moved 90 % of it, median of the last 20",
        },
    ),
    ZendureMeasureDescription(
        key="lost_writes",
        name="Lost writes",
        state_class=SensorStateClass.TOTAL_INCREASING,
        icon="mdi:email-remove-outline",
        value=lambda m: m.lost_writes,
        attributes=lambda m: {
            "checked": m.checked_writes,
            # A copy: Home Assistant sends the frontend only the attributes that
            # changed, and a dict changed in place compares equal to itself.
            "by_gap": {gap: dict(counts) for gap, counts in m.writes.items()},
            "recent": list(m.lost_recent),
            "echo_delay_s": m.echo_delay,
            "echo_delay_low_s": m.echo_delay_bounds[0],
            "echo_delay_high_s": m.echo_delay_bounds[1],
            "echo_delay_recent": [list(w) for w in m.echo_windows],
            "stale_reports": m.stale_reports,
            "basis": "a limit write the device's report does not show once fetched 3 s or more after it, by the time since the command before it; echo_delay_s: median seconds until a report showed the write, the middle between the last report without it (echo_delay_low_s) and the first with it (echo_delay_high_s); stale_reports: reports fetched too soon after an own write, in which the written value was kept",
        },
    ),
    ZendureMeasureDescription(
        key="skipped_peaks",
        name="Skipped peaks",
        state_class=SensorStateClass.TOTAL_INCREASING,
        icon="mdi:chart-bell-curve",
        value=lambda m: m.skipped_peaks,
        attributes=lambda m: {
            **{k: v for k, v in m.switching.get("skipped", {}).items() if k != "total"},
            "day": m.switching.get("day"),
            "basis": "starts that Start after held back and that never came: the demand fell back in time (v1.7.4); "
                     "since v1.8.3 also raises of at least 500 W of a running discharge that Raise after held back (while_running_today)",
        },
    ),
    ZendureMeasureDescription(
        key="followed_peaks",
        name="Followed peaks",
        state_class=SensorStateClass.TOTAL_INCREASING,
        icon="mdi:chart-bell-curve-cumulative",
        value=lambda m: m.followed_peaks,
        attributes=lambda m: {
            **{k: v for k, v in m.switching.get("followed", {}).items() if k != "total"},
            "day": m.switching.get("day"),
            "basis": "raises of at least 500 W of a running discharge that fell back within a minute: the "
                     "battery followed a short peak; import at its start, export as it came back down (v1.8.3)",
        },
    ),
    ZendureMeasureDescription(
        key="relay_switches",
        name="Relay switches",
        state_class=SensorStateClass.TOTAL_INCREASING,
        icon="mdi:electric-switch",
        value=lambda m: m.relay_switches,
        attributes=lambda m: {
            **{k: v for k, v in m.switching.get("relay", {}).items() if k != "total"},
            "day": m.switching.get("day"),
            "basis": "starts from standstill and changes of direction ordered by the integration; "
                     "short: stopped or turned again within 2 minutes (v1.7.4)",
        },
    ),
    # What the control costs, per day (v1.9.4).
    ZendureMeasureDescription(
        key="control_cost",
        name="Control cost",
        device_class=SensorDeviceClass.MONETARY,
        state_class=SensorStateClass.TOTAL,
        icon="mdi:cash-clock",
        currency=True,
        since=lambda m: m.control.running.since,
        value=lambda m: m.control.value,
        attributes=lambda m: {
            **m.control.attributes(),
            "basis": "today, what the control could have avoided: grid import the battery could still have "
                     "covered and export it gave or could have taken, at Price Control's price of the moment "
                     "(else Cost price), export at the import price; plus Relay cost per relay close (AC state "
                     "off to on) and the conversion loss above the draw at rest while the converter is on. "
                     "out_of_reach: the rest of the grid exchange (above the battery's power, empty or full, "
                     "outside the smart modes). grid_net_metering and grid_no_net_metering: the grid share per "
                     "regime, with net metering only the import, without it the import plus the export at the "
                     "import price less what an export earns",
        },
    ),
    ZendureMeasureDescription(
        key="grid_tracking_error",
        name="Grid tracking error",
        native_unit_of_measurement=UnitOfPower.WATT,
        device_class=SensorDeviceClass.POWER,
        state_class=SensorStateClass.MEASUREMENT,
        icon="mdi:target",
        value=lambda m: m.tracking_error,
        attributes=lambda m: {
            "p90_w": m.tracking.quantile(0.9),
            "hours": round(m.tracking.seconds() / 3600, 1),
            "basis": "median |grid - buffer| while a smart mode balances and the battery can follow, last 24 h, by time",
        },
    ),
    # Profiles of the battery's own use (v1.8.7).
    ZendureMeasureDescription(
        key="house_load_profile",
        name="House load profile",
        native_unit_of_measurement=UnitOfPower.WATT,
        device_class=SensorDeviceClass.POWER,
        state_class=SensorStateClass.MEASUREMENT,
        icon="mdi:home-clock-outline",
        value=lambda m: m.expected_house_load(),
        attributes=lambda m: {
            **m.house.attributes(),
            "expected_from": m.expected_house_from(),
            "basis": "house load (grid + battery) per quarter of the day, workdays and weekends apart; base = the low "
                     "quartile within the quarter; coverable = stretches above Stop discharging below that lasted "
                     "Start after or longer; covered = what the battery gave to the house; older days count less; "
                     "expected = this quarter, else this quarter of the other kind of day, else the last quarter "
                     "filled in the two hours before",
        },
    ),
    ZendureMeasureDescription(
        key="usage_profile",
        name="Usage profile",
        native_unit_of_measurement=UnitOfEnergy.KILO_WATT_HOUR,
        device_class=SensorDeviceClass.ENERGY,
        state_class=SensorStateClass.TOTAL,
        suggested_display_precision=2,
        icon="mdi:battery-clock-outline",
        value=lambda m: round(m.usage.today["discharged_kwh"], 2),
        attributes=lambda m: {
            **m.usage.attributes(),
            "basis": "AC charged and discharged per hour of the day, as a share of the day; older days count less",
        },
    ),
)


# ── The books (v1.10.1) ─────────────────────────────────────────────────
# Energy flows and what they are worth: see economics.py. Not diagnostics: the result of the
# battery. Prices from Price Control, else Cost price.

def _flow(key: str, name: str, icon: str, enabled: bool = True) -> ZendureMeasureDescription:
    return ZendureMeasureDescription(
        key=key, name=name, icon=icon,
        native_unit_of_measurement=UnitOfEnergy.KILO_WATT_HOUR,
        device_class=SensorDeviceClass.ENERGY,
        state_class=SensorStateClass.TOTAL_INCREASING,
        suggested_display_precision=2,
        entity_registry_enabled_default=enabled,
        value=lambda m, k=key: round(m.economics.total[k], 3),
        attributes=lambda m, k=key: {
            "today": round(m.economics.today[k], 3),
            "yesterday": None if m.economics.yesterday is None else round(m.economics.yesterday[k], 3),
            "this_month": round(m.economics.this_month[k], 3),
            "since": m.economics.since,
        },
    )


def _money(key: str, name: str, icon: str, enabled: bool = False) -> ZendureMeasureDescription:
    return ZendureMeasureDescription(
        key=key, name=name, icon=icon, currency=True, since=lambda m: m.economics.since,
        device_class=SensorDeviceClass.MONETARY, state_class=SensorStateClass.TOTAL,
        suggested_display_precision=2,
        entity_registry_enabled_default=enabled,
        # Since the start (v1.10.3; today's until then).
        value=lambda m, k=key: round(m.economics.total[k], 2) + 0.0,
        attributes=lambda m, k=key: {
            "today": round(m.economics.today[k], 2),
            "yesterday": None if m.economics.yesterday is None else round(m.economics.yesterday[k], 2),
            "this_month": round(m.economics.this_month[k], 2),
            "since": m.economics.since,
            "price_source": m.economics.source,
        },
    )


def _benefit_attributes(m: Any) -> dict[str, Any]:
    e = m.economics
    return {
        "including_stored_at_cost": round(economics_at_cost(e.today), 2),
        "today": e.balance(e.today),
        "yesterday": None if e.yesterday is None else e.balance(e.yesterday),
        "this_month": e.balance(e.this_month),
        "since_start": e.balance(e.total),
        "since": e.since,
        "price_source": e.source,
        "basis": "avoided grid cost + feed-in revenue - grid charging cost - PV opportunity cost, since the "
                 "start; today, yesterday and this month in their attributes; a day that charges for tomorrow "
                 "can be negative. "
                 "including_stored_at_cost: each discharge against what the stored energy cost instead",
    }


GRID_COST_BASIS = (
    "what the house paid the grid for electricity at the prices of the moment; without_battery: what it would "
    "have paid without the battery. Not the bill: no fixed charges, tax refund or contract bonuses"
)


def _grid_cost_attributes(m: Any) -> dict[str, Any]:
    e = m.economics
    return {
        "today": economics_grid_balance(e.today, e.grid_whole("today")),
        "yesterday": None if e.yesterday is None else economics_grid_balance(e.yesterday, e.grid_whole("yesterday")),
        "this_month": economics_grid_balance(e.this_month, e.grid_whole("this_month")),
        "since_start": economics_grid_balance(e.total, e.grid_whole("total")),
        "since": e.grid_since,
        "price_source": e.source,
        "basis": GRID_COST_BASIS,
    }


def _payback(m: Any) -> tuple[float | None, dict[str, Any]]:
    """Payback from the books since their start and the Investment (v1.10.4)."""
    e = m.economics
    investment = m.investment() if m.investment is not None else 0.0
    benefit = economics_benefit(e.total) if e.since else None
    capacity = m.usable_capacity or m.capacity_kwh
    cycles, source = m.rated_cycles() if m.rated_cycles is not None else (6000, "default")
    return payback_figures.figures(investment, benefit, e.since, dt_util.now().date(), capacity, cycles, source,
                                   cycled=bool(m.cycles))


PAYBACK_BASIS = (
    "how long until the battery has earned the Investment, at what it earned per day so far; from a full day "
    "of books or the first whole round trip, settled after 30 days. wear_cost_advice: what a kWh through the "
    "battery costs in wear, advice only"
)


ECONOMICS_SENSORS: tuple[ZendureMeasureDescription, ...] = (
    _flow("grid_to_battery", "Grid to battery", "mdi:transmission-tower-export"),
    _flow("pv_to_battery", "PV to battery", "mdi:solar-power"),
    _flow("battery_to_home", "Battery to home", "mdi:home-battery"),
    _flow("battery_to_grid", "Battery to grid", "mdi:transmission-tower-import"),
    _flow("grid_export", "Grid export", "mdi:transmission-tower-import", enabled=False),
    _flow("grid_while_empty", "Grid while empty", "mdi:battery-alert-variant-outline", enabled=False),
    # Battery benefit since the start, as a running total: Home Assistant's
    # statistics turn it into the benefit per day, week and month. Until
    # v1.10.2 named "Battery benefit since start", next to a sensor of today's
    # benefit; that one is gone and this one took its entity id (v1.10.3).
    ZendureMeasureDescription(
        key="battery_benefit_total", name="Battery benefit", icon="mdi:cash-plus", currency=True,
        since=lambda m: m.economics.since,
        device_class=SensorDeviceClass.MONETARY, state_class=SensorStateClass.TOTAL, suggested_display_precision=2,
        value=lambda m: round(economics_benefit(m.economics.total), 2) + 0.0,
        attributes=_benefit_attributes,
    ),
    # What the house paid the grid (v1.10.4), and without the battery as an attribute.
    ZendureMeasureDescription(
        key="grid_cost", name="Grid cost", icon="mdi:transmission-tower", currency=True,
        since=lambda m: m.economics.grid_since,
        device_class=SensorDeviceClass.MONETARY, state_class=SensorStateClass.TOTAL, suggested_display_precision=2,
        value=lambda m: None if m.economics.grid_since is None else round(economics_grid_cost(m.economics.total), 2) + 0.0,
        attributes=_grid_cost_attributes,
    ),
    # v1.10.4: what a kWh through the battery costs in wear, from the
    # Investment and the rated cycles; advice for Wear cost, never set.
    ZendureMeasureDescription(
        key="wear_cost_advice", name="Wear cost advice", icon="mdi:battery-heart-variant", currency=True,
        # Four decimals, as Wear cost under Price Control is set.
        state_class=SensorStateClass.MEASUREMENT, suggested_display_precision=4,
        value=lambda m: (_payback(m)[1]["wear_cost_advice"] or {}).get("per_kwh"),
        attributes=lambda m: {**(_payback(m)[1]["wear_cost_advice"] or {}),
                              "basis": "Investment / (usable capacity x rated cycles x 0.85): what a kWh through "
                                       "the battery costs in wear. Advice for Wear cost under Price Control; "
                                       "nothing is set"},
    ),
    # v1.10.4: how long until the battery has earned what it cost.
    ZendureMeasureDescription(
        key="payback", name="Payback", icon="mdi:piggy-bank-outline",
        native_unit_of_measurement=UnitOfTime.YEARS, state_class=SensorStateClass.MEASUREMENT,
        suggested_display_precision=1,
        value=lambda m: _payback(m)[0],
        attributes=lambda m: {**_payback(m)[1], "basis": PAYBACK_BASIS},
    ),
    _money("grid_charging_cost", "Grid charging cost", "mdi:cash-minus"),
    _money("pv_opportunity_cost", "PV opportunity cost", "mdi:solar-power-variant-outline"),
    _money("avoided_grid_cost", "Avoided grid cost", "mdi:cash-check"),
    _money("feed_in_revenue", "Feed-in revenue", "mdi:cash-refund"),
    ZendureMeasureDescription(
        key="economic_efficiency", name="Economic efficiency", icon="mdi:scale-balance",
        native_unit_of_measurement=PERCENTAGE, state_class=SensorStateClass.MEASUREMENT,
        suggested_display_precision=0,
        value=lambda m: economics_efficiency(m.economics.total),
        attributes=lambda m: {
            "since": m.economics.since,
            "basis": "(avoided grid cost + feed-in revenue) / (grid charging cost + PV opportunity cost) since the "
                     "start; 100 % is break-even; shown as soon as energy went both ways, settling as the books grow",
        },
    ),
    ZendureMeasureDescription(
        key="stored_energy_cost", name="Stored energy cost", icon="mdi:battery-heart-variant", currency=True,
        state_class=SensorStateClass.MEASUREMENT, suggested_display_precision=3,
        value=lambda m: None if m.economics.stored_cost() is None else round(m.economics.stored_cost(), 4),
        attributes=lambda m: {
            "stored_kwh": round(m.economics.stock_kwh, 2),
            "share_from_pv": round(m.economics.stock_pv_kwh / m.economics.stock_kwh, 2)
            if m.economics.stock_kwh > 0.05 else None,
            "average_price_today": None if m.economics.average_price_today() is None
            else round(m.economics.average_price_today(), 4),
            "break_even_price": None if m.economics.break_even_price() is None
            else round(m.economics.break_even_price(), 4),
            "price_source": m.economics.source,
            "basis": "what a kWh in the cells cost: from the grid at the import price, from PV at the export "
                     "value not earned, weighted; break_even_price: from this import price on discharging the "
                     "stock brings something (with Price Control: after its discharge efficiency and wear)",
        },
    ),
    ZendureMeasureDescription(
        key="discharge_value", name="Discharge value", icon="mdi:battery-arrow-down", currency=True,
        state_class=SensorStateClass.MEASUREMENT, suggested_display_precision=3,
        value=lambda m: economics_discharge_value(m.economics.total),
        attributes=lambda m: {"since": m.economics.since,
                              "basis": "(avoided grid cost + feed-in revenue) per kWh discharged, since the start"},
    ),
)
PER_KWH = {"stored_energy_cost", "discharge_value", "wear_cost_advice"}


def _measure_sensors(
    coordinator: ZendureCoordinator, device_id: str, model: str, controller
) -> list[SensorEntity]:
    """Measured diagnostics need pack data, like the efficiency sensors."""
    data = coordinator.data or {}
    if coordinator.device_type == DEVICE_TYPE_METER or "pack1.power" not in data:
        return []
    return [ZendureMeasureSensor(coordinator, d, device_id, model, controller) for d in MEASURE_SENSORS] + [
        ZendureEconomicsSensor(coordinator, d, device_id, model, controller) for d in ECONOMICS_SENSORS
    ]


class ZendureMeasureSensor(ZendureEntity, SensorEntity):
    """One measured diagnostic: unknown until there is something to measure."""

    entity_description: ZendureMeasureDescription
    _attr_entity_category = EntityCategory.DIAGNOSTIC
    _unrecorded_attributes = frozenset({
        "blocks", "cycles", "measurements", "basis", "recent", "curve", "stages", "loss_fit",
        "workday_w", "weekend_w", "workday_base_w", "weekend_base_w", "today", "yesterday",
        "charge_share_by_hour", "discharge_share_by_hour",
        "returns_by_hour", "demand_episodes", "returns_after_stop", "this_month", "since_start",
    })

    def __init__(self, coordinator, description, device_id, model, controller) -> None:
        super().__init__(coordinator, description, device_id, model)
        self._controller = controller

    @property
    def available(self) -> bool:
        return entity_shows_values(self.coordinator)

    @property
    def native_value(self) -> Any:
        return self.entity_description.value(self._controller.measure)

    @property
    def native_unit_of_measurement(self) -> str | None:
        if self.entity_description.currency:
            return getattr(getattr(self.hass, "config", None), "currency", None)
        return self.entity_description.native_unit_of_measurement

    @property
    def last_reset(self) -> datetime | None:
        """The start of an amount since a start (v1.10.3); Reset economics starts a new one."""
        since = self.entity_description.since
        return since_reset(since(self._controller.measure)) if since else None

    @property
    def extra_state_attributes(self) -> dict[str, Any] | None:
        attributes = self.entity_description.attributes
        return attributes(self._controller.measure) if attributes else None


class ZendureEconomicsSensor(ZendureMeasureSensor):
    """One figure of the books: not a diagnostic, the battery's result."""

    _attr_entity_category = None

    @property
    def native_unit_of_measurement(self) -> str | None:
        unit = super().native_unit_of_measurement
        if unit and self.entity_description.key in PER_KWH:
            return f"{unit}/{UnitOfEnergy.KILO_WATT_HOUR}"
        return unit


# ── External P1 meter ────────────────────────────────────────────────────
# One device per external meter entry, always named EXTERNAL_DEVICE_NAME, so
# the entity ids are sensor.external_p1_meter_* whatever the reader is and the
# dashboards need no editing per meter type.

EXTERNAL_TICK = timedelta(seconds=5)


@dataclass(frozen=True, kw_only=True)
class ExternalSensorDescription(SensorEntityDescription):
    """Description with the function that reads the value off the meter."""

    value: Any = None
    live_only: bool = False


EXTERNAL_SENSORS: tuple[ExternalSensorDescription, ...] = (
    ExternalSensorDescription(
        key="power",
        name="Power",
        native_unit_of_measurement=UnitOfPower.WATT,
        device_class=SensorDeviceClass.POWER,
        state_class=SensorStateClass.MEASUREMENT,
        icon="mdi:transmission-tower",
        value=lambda m: m.recent_power(10**9),
        live_only=True,
    ),
    ExternalSensorDescription(
        key="energy_imported",
        name="Energy imported",
        native_unit_of_measurement=UnitOfEnergy.KILO_WATT_HOUR,
        device_class=SensorDeviceClass.ENERGY,
        state_class=SensorStateClass.TOTAL_INCREASING,
        suggested_display_precision=3,
        value=lambda m: m.energy()[0],
    ),
    ExternalSensorDescription(
        key="energy_exported",
        name="Energy exported",
        native_unit_of_measurement=UnitOfEnergy.KILO_WATT_HOUR,
        device_class=SensorDeviceClass.ENERGY,
        state_class=SensorStateClass.TOTAL_INCREASING,
        suggested_display_precision=3,
        value=lambda m: m.energy()[1],
    ),
    ExternalSensorDescription(
        key="status",
        name="Status",
        translation_key="external_status",
        device_class=SensorDeviceClass.ENUM,
        options=[EXTERNAL_STATUS_LIVE, EXTERNAL_STATUS_STALE, EXTERNAL_STATUS_UNREACHABLE],
        icon="mdi:access-point-check",
        value=lambda m: m.status,
    ),
)

# Readers that report cumulative registers. The others get no energy sensors
# rather than two that are unavailable for ever.
_ENERGY_TYPES = {"youless", "homewizard_v1"}


def _external_sensors(meter: ExternalMeter, entry: ConfigEntry) -> list[SensorEntity]:
    return [
        ExternalMeterSensor(meter, entry, description)
        for description in EXTERNAL_SENSORS
        if not description.key.startswith("energy_") or meter.kind in _ENERGY_TYPES
    ]


class ExternalMeterSensor(TranslatedName, SensorEntity):
    """One reading of an external P1 meter.

    Updated on every new telegram, and every five seconds besides, so the
    status keeps moving while the meter is silent — which is when it matters.
    The energy registers are written in steps (v1.6.7); the age of the last
    telegram is in the diagnostics download, no longer a sensor.
    """

    _attr_has_entity_name = True
    _attr_should_poll = False
    entity_description: ExternalSensorDescription
    # The phases change with every reading; the history needs only the total.
    _unrecorded_attributes = frozenset({"phase_1_w", "phase_2_w", "phase_3_w"})

    def __init__(
        self, meter: ExternalMeter, entry: ConfigEntry, description: ExternalSensorDescription
    ) -> None:
        self.entity_description = description
        self._meter = meter
        self._gate = WriteGate() if description.key.startswith("energy_") else None
        self._attr_unique_id = f"{entry.entry_id}_{description.key}"
        self._set_name(description, "external_")
        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, f"external_{entry.entry_id}")},
            # Entries from v1.5.2 have no stored name; they were the only one.
            name=entry.data.get(CONF_DEVICE_NAME, EXTERNAL_DEVICE_NAME),
            manufacturer=meter.manufacturer,
            model=EXTERNAL_KIND_LABELS.get(meter.kind, meter.kind),
            configuration_url=meter.configuration_url,
        )

    async def async_added_to_hass(self) -> None:
        self.async_on_remove(self._meter.async_add_listener(self._refresh))
        self.async_on_remove(
            async_track_time_interval(self.hass, self._tick, EXTERNAL_TICK)
        )

    @callback
    def _refresh(self) -> None:
        self._write()

    @callback
    def _tick(self, _now: Any) -> None:
        self._write()

    @callback
    def _write(self) -> None:
        """Every reading for power and status; a meter register in steps (v1.6.7)."""
        if self._gate is not None:
            now = time.monotonic()
            value, available = self.native_value, self.available
            if not self._gate.due(value, available, now):
                return
            self._gate.mark(value, available, now)
        self.async_write_ha_state()

    @property
    def available(self) -> bool:
        if self.entity_description.live_only:
            return self._meter.status == EXTERNAL_STATUS_LIVE
        return self.native_value is not None

    @property
    def native_value(self) -> Any:
        return self.entity_description.value(self._meter)

    @property
    def extra_state_attributes(self) -> dict[str, Any] | None:
        """Status: how often the meter really reports. Power: its phases (v1.6.5)."""
        key = self.entity_description.key
        if key == "status":
            interval = self._meter.update_interval
            return {"update_interval": round(interval, 1) if interval is not None else None}
        if key == "power":
            phases = {
                k: v for k, v in (self._meter.data or {}).items()
                if k.startswith("phase_") and k.endswith("_w")
            }
            return phases or None
        return None
