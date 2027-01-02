"""Entities of a Price Control entry: one device, linked to its battery.

The device is a service of this integration, not hardware, and carries no
manufacturer: price control is this integration's own steering. Its main
switch takes the device name, so the entity ids read switch.price_control,
sensor.price_control_status, number.price_control_cheap_price and so on.
"""

from __future__ import annotations

import logging
from datetime import datetime, timedelta
from typing import Any

from homeassistant.components.number import NumberEntity, NumberEntityDescription, NumberMode
from homeassistant.components.select import SelectEntity, SelectEntityDescription
from homeassistant.components.sensor import (
    SensorDeviceClass,
    SensorEntity,
    SensorEntityDescription,
    SensorStateClass,
)
from homeassistant.components.switch import SwitchEntity, SwitchEntityDescription
from homeassistant.config_entries import ConfigEntry
from homeassistant.const import Platform
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers.device_registry import DeviceEntryType, DeviceInfo
from homeassistant.helpers.dispatcher import async_dispatcher_connect
from homeassistant.helpers.event import async_track_time_interval
from homeassistant.util import dt as dt_util

from homeassistant.const import PERCENTAGE, UnitOfPower, UnitOfTime

from .const import (
    CONF_BATTERY_ENTRY,
    CONF_DEVICE_NAME,
    DOMAIN,
    OPT_CHARGE_EFFICIENCY,
    OPT_DISCHARGE_EFFICIENCY,
    OPT_EXPORT_FACTOR,
    OPT_EXPORT_SURCHARGE,
    OPT_FIXED_EXPORT_PRICE,
    OPT_FIXED_IMPORT_PRICE,
    OPT_HOUSE_LOAD,
    OPT_IMPORT_FACTOR,
    OPT_IMPORT_SURCHARGE,
    OPT_MIN_MARGIN,
    OPT_NET_METERING,
    OPT_PRICE_BETWEEN_MODE,
    OPT_PRICE_CHEAP,
    OPT_PRICE_CHEAP_MODE,
    OPT_PRICE_CONTROL,
    OPT_PRICE_DECISION,
    OPT_PRICE_EXPENSIVE,
    OPT_PRICE_EXPENSIVE_MODE,
    OPT_SOLAR_FORECAST,
    OPT_SUNRISE_MODE,
    OPT_SUNRISE_OFFSET,
    OPT_SUNSET_MODE,
    OPT_SUNSET_OFFSET,
    OPT_WEAR_COST,
    PLAN_ACTIONS,
    PRICE_DECISIONS,
    PRICE_DEVICE_NAME,
    PRICE_MODE_OPTIONS,
    PRICE_MODEL,
    PRICE_STATUSES,
    SOLAR_FORECAST_OPTIONS,
    SOLAR_FORECAST_SOLCAST,
    DECISION_BANDS,
    DECISION_PLAN,
    DECISION_TARIFF,
    PRICE_STATUS_NO_PLAN,
    PRICE_STATUS_NO_PRICE,
    PRICE_STATUS_OFF,
    PRICE_STATUS_PAUSED,
    decision_choice,
    PLAN_NONE,
)
from .entity import TranslatedName
from . import roundtrip
from .dayplan import stamp
from .pricecontrol import PriceControl
from .running import since_reset
from .settings import ZendureSettings
from .solarforecast import solcast_installed

_LOGGER = logging.getLogger(__name__)

PRICE_SWITCHES: tuple[tuple[SwitchEntityDescription, str], ...] = (
    # No name: the main entity of the device takes the device name.
    (SwitchEntityDescription(key="price_control", name=None, icon="mdi:cash-clock"), OPT_PRICE_CONTROL),
    # Net metering: a kWh sent to the grid is worth the import price. Dutch
    # rule (salderen) until the end of 2026; elsewhere in Europe exports earn
    # their own price (net billing), so off there and in the Netherlands from
    # 2027. The entity id stays switch.<device>_net_metering (OBJECT_ID_NAMES).
    (SwitchEntityDescription(
        key="net_metering", name="Net metering (export = import price)", icon="mdi:swap-horizontal",
    ), OPT_NET_METERING),
)

PRICE_SENSORS: tuple[SensorEntityDescription, ...] = (
    SensorEntityDescription(
        key="price_control_status",
        translation_key="price_control_status",
        name="Status",
        device_class=SensorDeviceClass.ENUM,
        options=list(PRICE_STATUSES),
        icon="mdi:cash-sync",
    ),
    SensorEntityDescription(
        key="electricity_price",
        name="Electricity price",
        state_class=SensorStateClass.MEASUREMENT,
        icon="mdi:cash",
    ),
    SensorEntityDescription(
        key="import_price",
        name="Import price",
        state_class=SensorStateClass.MEASUREMENT,
        icon="mdi:transmission-tower-import",
    ),
    SensorEntityDescription(
        key="export_price",
        name="Export price",
        state_class=SensorStateClass.MEASUREMENT,
        icon="mdi:transmission-tower-export",
    ),
    SensorEntityDescription(
        key="plan",
        translation_key="plan",
        name="Plan",
        device_class=SensorDeviceClass.ENUM,
        options=list(PLAN_ACTIONS),
        icon="mdi:calendar-clock",
    ),
    SensorEntityDescription(
        key="expected_margin",
        name="Expected margin",
        device_class=SensorDeviceClass.MONETARY,
        suggested_display_precision=2,
        icon="mdi:cash-check",
    ),
)

PRICE_NUMBERS: tuple[tuple[NumberEntityDescription, str], ...] = (
    (NumberEntityDescription(
        key="cheap_price", name="Cheap price", native_min_value=-0.5, native_max_value=1,
        native_step=0.005, mode=NumberMode.BOX, icon="mdi:cash-minus",
    ), OPT_PRICE_CHEAP),
    (NumberEntityDescription(
        key="expensive_price", name="Expensive price", native_min_value=-0.5, native_max_value=1,
        native_step=0.005, mode=NumberMode.BOX, icon="mdi:cash-plus",
    ), OPT_PRICE_EXPENSIVE),
    # The day plan: tariff, losses, wear and the margin a cycle must make.
    (NumberEntityDescription(
        key="import_factor", name="Import factor", native_min_value=0, native_max_value=3,
        native_step=0.001, mode=NumberMode.BOX, icon="mdi:multiplication",
    ), OPT_IMPORT_FACTOR),
    (NumberEntityDescription(
        key="import_surcharge", name="Import surcharge", native_min_value=-1, native_max_value=1,
        native_step=0.0000001, mode=NumberMode.BOX, icon="mdi:cash-plus",
    ), OPT_IMPORT_SURCHARGE),
    (NumberEntityDescription(
        key="export_factor", name="Export factor", native_min_value=0, native_max_value=3,
        native_step=0.001, mode=NumberMode.BOX, icon="mdi:multiplication",
    ), OPT_EXPORT_FACTOR),
    (NumberEntityDescription(
        key="export_surcharge", name="Export surcharge", native_min_value=-1, native_max_value=1,
        native_step=0.0000001, mode=NumberMode.BOX, icon="mdi:cash-minus",
    ), OPT_EXPORT_SURCHARGE),
    (NumberEntityDescription(
        key="wear_cost", name="Wear cost", native_min_value=0, native_max_value=0.2,
        native_step=0.001, mode=NumberMode.BOX, icon="mdi:battery-heart-variant",
    ), OPT_WEAR_COST),
    (NumberEntityDescription(
        key="minimum_margin", name="Minimum margin", native_min_value=0, native_max_value=0.2,
        native_step=0.001, mode=NumberMode.BOX, icon="mdi:cash-check",
    ), OPT_MIN_MARGIN),
    (NumberEntityDescription(
        key="expected_house_load", name="Expected house load", native_min_value=0,
        native_max_value=3000, native_step=10, mode=NumberMode.BOX,
        native_unit_of_measurement=UnitOfPower.WATT, icon="mdi:home-lightning-bolt",
    ), OPT_HOUSE_LOAD),
    (NumberEntityDescription(
        key="charge_efficiency", name="Charge efficiency", native_min_value=70,
        native_max_value=100, native_step=0.1, mode=NumberMode.BOX,
        native_unit_of_measurement=PERCENTAGE, icon="mdi:battery-arrow-up-outline",
    ), OPT_CHARGE_EFFICIENCY),
    (NumberEntityDescription(
        key="discharge_efficiency", name="Discharge efficiency", native_min_value=70,
        native_max_value=100, native_step=0.1, mode=NumberMode.BOX,
        native_unit_of_measurement=PERCENTAGE, icon="mdi:battery-arrow-down-outline",
    ), OPT_DISCHARGE_EFFICIENCY),
    # Fixed tariff (v1.8.2): the two prices of the contract and the offsets
    # of the day from sunrise and sunset.
    (NumberEntityDescription(
        key="fixed_import_price", name="Fixed import price", native_min_value=0, native_max_value=1,
        native_step=0.0000001, mode=NumberMode.BOX, icon="mdi:transmission-tower-import",
    ), OPT_FIXED_IMPORT_PRICE),
    (NumberEntityDescription(
        key="fixed_export_price", name="Fixed export price", native_min_value=-0.5, native_max_value=0.5,
        native_step=0.0000001, mode=NumberMode.BOX, icon="mdi:transmission-tower-export",
    ), OPT_FIXED_EXPORT_PRICE),
    (NumberEntityDescription(
        key="sunrise_offset", name="Sunrise offset", native_min_value=-180, native_max_value=240,
        native_step=5, mode=NumberMode.BOX, native_unit_of_measurement=UnitOfTime.MINUTES,
        icon="mdi:weather-sunset-up",
    ), OPT_SUNRISE_OFFSET),
    (NumberEntityDescription(
        key="sunset_offset", name="Sunset offset", native_min_value=-240, native_max_value=180,
        native_step=5, mode=NumberMode.BOX, native_unit_of_measurement=UnitOfTime.MINUTES,
        icon="mdi:weather-sunset-down",
    ), OPT_SUNSET_OFFSET),
)
# Day plan with solar (v1.10.0): the expected sun, and where it comes from.
SOLAR_FORECAST_SENSOR = SensorEntityDescription(
    key="solar_forecast",
    translation_key="solar_forecast",
    name="Solar forecast",
    native_unit_of_measurement="kWh",
    device_class=SensorDeviceClass.ENERGY,
    suggested_display_precision=2,
    icon="mdi:solar-power-variant-outline",
)
SOLAR_FORECAST_SELECT = SelectEntityDescription(
    key="solar_forecast_source", translation_key="solar_forecast_source", name="Solar forecast source",
    options=list(SOLAR_FORECAST_OPTIONS), icon="mdi:weather-sunny",
)

# Plain factors carry no unit; the others without a unit of their own are an
# amount per kWh in the currency Home Assistant is set to.
UNITLESS = {"import_factor", "export_factor"}
# Entity ids without the remark in the name.
OBJECT_ID_NAMES = {"net_metering": "Net metering"}

# The options are Operation mode names and stay untranslated, like the
# Operation mode itself.
PRICE_SELECTS: tuple[tuple[SelectEntityDescription, str], ...] = (
    # How to decide; its options are translated, unlike the mode names.
    (SelectEntityDescription(
        key="price_decision", translation_key="price_decision", name="Decision",
        options=list(PRICE_DECISIONS), icon="mdi:source-branch",
    ), OPT_PRICE_DECISION),
    (SelectEntityDescription(
        key="cheap_price_mode", name="Cheap price mode",
        options=list(PRICE_MODE_OPTIONS[OPT_PRICE_CHEAP_MODE]), icon="mdi:battery-arrow-up",
    ), OPT_PRICE_CHEAP_MODE),
    (SelectEntityDescription(
        key="expensive_price_mode", name="Expensive price mode",
        options=list(PRICE_MODE_OPTIONS[OPT_PRICE_EXPENSIVE_MODE]), icon="mdi:battery-arrow-down",
    ), OPT_PRICE_EXPENSIVE_MODE),
    (SelectEntityDescription(
        key="in_between_mode", name="In-between mode",
        options=list(PRICE_MODE_OPTIONS[OPT_PRICE_BETWEEN_MODE]), icon="mdi:scale-balance",
    ), OPT_PRICE_BETWEEN_MODE),
    # Fixed tariff (v1.8.2): the mode of the day and of the night.
    (SelectEntityDescription(
        key="sunrise_mode", name="Sunrise mode",
        options=list(PRICE_MODE_OPTIONS[OPT_SUNRISE_MODE]), icon="mdi:weather-sunset-up",
    ), OPT_SUNRISE_MODE),
    (SelectEntityDescription(
        key="sunset_mode", name="Sunset mode",
        options=list(PRICE_MODE_OPTIONS[OPT_SUNSET_MODE]), icon="mdi:weather-sunset-down",
    ), OPT_SUNSET_MODE),
)


def price_entities(platform: Platform, hass: HomeAssistant, entry: ConfigEntry) -> list[Any]:
    """The entities of one platform for a Price Control entry."""
    price: PriceControl = hass.data[DOMAIN][entry.entry_id]
    settings = ZendureSettings(hass, entry)
    if platform == Platform.SWITCH:
        return [PriceSwitch(entry, price, d, settings, key) for d, key in PRICE_SWITCHES]
    if platform == Platform.SENSOR:
        status, value, imp, exp, plan, margin = PRICE_SENSORS
        return [
            PriceStatusSensor(entry, price, status),
            PriceValueSensor(entry, price, value),
            PriceFormulaSensor(entry, price, imp, "import_price"),
            PriceFormulaSensor(entry, price, exp, "export_value"),
            PlanSensor(entry, price, plan),
            MarginSensor(entry, price, margin),
            RoundTripMarginSensor(entry, price, ROUND_TRIP_MARGIN_DESCRIPTION),
            # On a cluster its batteries or copies added up (v1.10.3).
            RealizedMarginSensor(entry, price, REALIZED_MARGIN_DESCRIPTION),
            SolarForecastSensor(entry, price, SOLAR_FORECAST_SENSOR),
        ]
    if platform == Platform.NUMBER:
        return [PriceNumber(entry, price, d, settings, key) for d, key in PRICE_NUMBERS]
    if platform == Platform.SELECT:
        return [
            *(PriceModeSelect(entry, price, d, settings, key) for d, key in PRICE_SELECTS),
            SolarSourceSelect(entry, price, SOLAR_FORECAST_SELECT, settings, OPT_SOLAR_FORECAST),
        ]
    return []


def _currency(hass: HomeAssistant | None) -> str | None:
    return getattr(getattr(hass, "config", None), "currency", None)


def _per_kwh(hass: HomeAssistant | None) -> str | None:
    currency = _currency(hass)
    return f"{currency}/kWh" if currency else None


# A battery or cluster set up after its Price Control: try the link once more.
PRICE_LINK_RETRY_S = 5

class PriceEntity(TranslatedName):
    """Shared: the device, and an update after every price decision."""

    _attr_has_entity_name = True
    _attr_should_poll = False

    def __init__(self, entry: ConfigEntry, price: PriceControl, description: Any) -> None:
        self.entity_description = description
        self._price = price
        self._attr_unique_id = f"{entry.entry_id}_{description.key}"
        self._set_name(description, english=OBJECT_ID_NAMES.get(description.key))
        self._entry_id = entry.entry_id
        self._target_entry_id = str(entry.data.get(CONF_BATTERY_ENTRY) or "")
        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, f"price_{entry.entry_id}")},
            name=entry.data.get(CONF_DEVICE_NAME, PRICE_DEVICE_NAME),
            model=PRICE_MODEL,
            entry_type=DeviceEntryType.SERVICE,
        )

    async def async_added_to_hass(self) -> None:
        await super().async_added_to_hass()
        self.async_on_remove(
            async_dispatcher_connect(self.hass, self._price.signal, self.async_write_ha_state)
        )


class _Setting(PriceEntity):
    def __init__(self, entry, price, description, settings: ZendureSettings, key: str) -> None:
        super().__init__(entry, price, description)
        self._settings = settings
        self._key = key


class PriceSwitch(_Setting, SwitchEntity):
    """Price control on or off; it also links the Price Control device under what it steers."""

    async def async_added_to_hass(self) -> None:
        await super().async_added_to_hass()
        if self.entity_description.key == "price_control":
            self.link_target()

    @callback
    def link_target(self, _now: Any = None) -> None:
        """Show this Price Control under the battery or cluster it steers (v1.10.1).

        The Price Control is an entry of its own, so Home Assistant lists it
        apart; on the device page it then reads "connected via" its battery or
        cluster. Once more a little later if that device is not there yet.
        """
        if not self._target_entry_id or self.hass is None:
            return
        from homeassistant.helpers import device_registry as dr

        from .compat import link_under_entry

        if link_under_entry(
            dr.async_get(self.hass), (DOMAIN, f"price_{self._entry_id}"), self._entry_id, self._target_entry_id
        ):
            return
        if not getattr(self, "_target_link_retried", False):
            from homeassistant.helpers.event import async_call_later

            self._target_link_retried = True
            self.async_on_remove(async_call_later(self.hass, PRICE_LINK_RETRY_S, self.link_target))

    @property
    def is_on(self) -> bool:
        return self._settings.get_bool(self._key)

    async def async_turn_on(self, **kwargs: Any) -> None:
        self._settings.set(self._key, True)
        self.async_write_ha_state()

    async def async_turn_off(self, **kwargs: Any) -> None:
        self._settings.set(self._key, False)
        self.async_write_ha_state()


class PriceNumber(_Setting, NumberEntity):
    """A price limit, in the currency Home Assistant is set to."""

    @property
    def native_unit_of_measurement(self) -> str | None:
        if self.entity_description.native_unit_of_measurement:
            return self.entity_description.native_unit_of_measurement
        if self.entity_description.key in UNITLESS:
            return None
        return _per_kwh(self.hass)

    @property
    def native_value(self) -> float:
        return self._settings.get_float(self._key)

    async def async_set_native_value(self, value: float) -> None:
        # Seven decimals: an energy tax such as 0.1108481 is entered exactly
        # (the step since v1.7.6; until v1.8.1 the value was rounded to five).
        self._settings.set(self._key, round(float(value), 7))
        self.async_write_ha_state()


class PriceModeSelect(_Setting, SelectEntity):
    """How to decide, or the Operation mode price control uses in one band."""

    @property
    def current_option(self) -> str | None:
        return self._settings.get(self._key)

    async def async_select_option(self, option: str) -> None:
        if option not in (self.entity_description.options or ()):
            _LOGGER.error("Option %s not allowed for %s", option, self._key)
            return
        self._settings.set(self._key, option)
        self.async_write_ha_state()


class SolarSourceSelect(PriceModeSelect):
    """Where Day plan with solar reads the expected sun (v1.10.0).

    Solcast is offered only while the Solcast integration is installed; a
    choice of it that no longer applies reads as the Energy dashboard.
    """

    @property
    def options(self) -> list[str]:
        installed = self.hass is not None and solcast_installed(self.hass)
        return [o for o in SOLAR_FORECAST_OPTIONS if o != SOLAR_FORECAST_SOLCAST or installed]

    @property
    def current_option(self) -> str | None:
        value = self._settings.get(self._key)
        return value if value in self.options else SOLAR_FORECAST_OPTIONS[0]

    async def async_select_option(self, option: str) -> None:
        if option not in self.options:
            _LOGGER.error("Option %s not allowed for %s", option, self._key)
            return
        self._settings.set(self._key, option)
        self.async_write_ha_state()


class SolarForecastSensor(PriceEntity, SensorEntity):
    """The sun expected for the rest of today; the forecast and its accuracy as attributes (v1.10.0)."""

    _unrecorded_attributes = frozenset({"forecast"})

    @property
    def native_value(self) -> float | None:
        return round(self._price.solar.remaining_kwh(dt_util.now()), 2) if self._price.solar.slots else None

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        return self._price.solar.attributes(dt_util.now())


class PriceStatusSensor(PriceEntity, SensorEntity):
    """Which price band applies, with the target mode as attribute."""

    @property
    def native_value(self) -> str:
        return self._price.status

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        # v1.10.4: the reason for the mode of now, in one sentence.
        return {**self._price.attributes, "explanation": self._price.explanation()}


class PriceValueSensor(PriceEntity, SensorEntity):
    """The price as price control reads it."""

    @property
    def available(self) -> bool:
        return self._price.price is not None

    @property
    def native_value(self) -> float | None:
        return self._price.price

    @property
    def native_unit_of_measurement(self) -> str | None:
        # Always the currency of Home Assistant per kWh, so the statistics
        # keep one unit when the price sensor is changed.
        return _per_kwh(self.hass) or self._price.unit


class PriceFormulaSensor(PriceEntity, SensorEntity):
    """The import price or export value now, from the formulas.

    The attribute `prices` holds the same figure for every period of the price
    list, today and tomorrow, as [start, value] pairs (v1.6.6), for automations
    and dashboards. It changes every quarter and is not recorded.
    """

    _unrecorded_attributes = frozenset({"prices"})

    def __init__(self, entry, price, description, attribute: str) -> None:
        super().__init__(entry, price, description)
        self._attribute = attribute
        self._column = 1 if attribute == "import_price" else 2

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        return {
            "prices": [
                [row[0].isoformat(), row[self._column]] for row in self._price.price_curve
            ]
        }

    @property
    def available(self) -> bool:
        return getattr(self._price, self._attribute) is not None

    @property
    def native_value(self) -> float | None:
        return getattr(self._price, self._attribute)

    @property
    def native_unit_of_measurement(self) -> str | None:
        return _per_kwh(self.hass)


class PlanSensor(PriceEntity, SensorEntity):
    """What the day plan does now; the periods ahead as attributes."""

    # The periods change every quarter; the history needs only the action.
    _unrecorded_attributes = frozenset(
        {"charge_periods", "discharge_periods", "follow_periods", "next_change", "plan_until"}
    )

    # Always there (v1.8.10): without a day plan the state is "none" with the
    # reason, instead of unavailable, which read as a fault.
    @property
    def available(self) -> bool:
        return True

    @property
    def native_value(self) -> str:
        return self._price.plan.action if self._price.plan else PLAN_NONE

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        if self._price.plan:
            return self._price.plan_attributes
        return {"reason": self._no_plan_reason()}

    def _no_plan_reason(self) -> str:
        """Why there is no plan: a decision that makes none, or the status."""
        settings = getattr(self._price, "_settings", None)
        decision = decision_choice(settings.get(OPT_PRICE_DECISION)) if settings is not None else DECISION_PLAN
        if decision in (DECISION_BANDS, DECISION_TARIFF):
            return decision
        status = getattr(self._price, "status", None)
        if status in (PRICE_STATUS_NO_PRICE, PRICE_STATUS_NO_PLAN, PRICE_STATUS_OFF, PRICE_STATUS_PAUSED):
            return status
        return "planning"


class MarginSensor(PriceEntity, SensorEntity):
    """What the planned cycles earn over the prices known, after losses and wear."""

    @property
    def available(self) -> bool:
        return self._price.plan is not None

    @property
    def native_value(self) -> float | None:
        return round(self._price.plan.margin, 2) if self._price.plan else None

    @property
    def extra_state_attributes(self) -> dict[str, Any] | None:
        """What the margin is made of (v1.10.4), with the names of Realized
        margin: revenue - cost - wear + stock_value."""
        plan = self._price.plan
        if plan is None or not plan.breakdown:
            return None
        b = plan.breakdown
        return {
            **{k: round(b[k], 2) + 0.0 for k in ("revenue", "cost", "wear", "stock_value")},
            **{k: round(b[k], 2) + 0.0 for k in (
                "stock_change_kwh", "charged_from_grid_kwh", "charged_from_surplus_kwh",
                "discharged_to_house_kwh", "discharged_to_grid_kwh", "full_cycles")},
            # A price per kWh: grouped, so every decimal shows.
            "stock": {"valued_at": round(b["stock_valued_at"], 4), "kwh_now": round(plan.stored_kwh, 2)},
            "plan_until": stamp(plan.periods[-1].end) if plan.periods else None,
        }

    @property
    def native_unit_of_measurement(self) -> str | None:
        return _currency(self.hass)


# The figures of a round trip (v1.10.4): see roundtrip.py. Shown, never
# steered on; per kWh out of the battery.
ROUND_TRIP_MARGIN_DESCRIPTION = SensorEntityDescription(
    key="round_trip_margin",
    name="Round trip margin",
    state_class=SensorStateClass.MEASUREMENT,
    suggested_display_precision=3,
    icon="mdi:swap-vertical-circle-outline",
)


class RoundTripMarginSensor(PriceEntity, SensorEntity):
    """What the next round trip brings above break-even, per kWh; the figures behind it as attributes."""

    _unrecorded_attributes = frozenset({
        "next_round_trip", "best_spread_home", "best_spread_grid", "measured", "with_settings", "ahead", "basis",
    })

    @property
    def available(self) -> bool:
        return self._price.round_trip is not None

    @property
    def native_value(self) -> float | None:
        figures = self._price.round_trip
        return None if figures is None else figures["state"]

    @property
    def native_unit_of_measurement(self) -> str | None:
        currency = _currency(self.hass)
        return f"{currency}/kWh" if currency else None

    @property
    def extra_state_attributes(self) -> dict[str, Any] | None:
        figures = self._price.round_trip
        if figures is None:
            return None
        return {
            **roundtrip.attributes(figures),
            # v1.10.4: what it is, not how it is worked out (that is in the docs).
            "basis": "per kWh out of the battery: how far the next round trip lies above what it must bring. "
                     "with_settings is what the plan uses, measured what the battery measured",
        }


# What the battery earned today, measured (v1.6.3): see measure.py. Measured
# whether or not price control steers, so another planner can be judged on the
# same yardstick.
REALIZED_MARGIN_DESCRIPTION = SensorEntityDescription(
    key="realized_margin",
    name="Realized margin",
    device_class=SensorDeviceClass.MONETARY,
    state_class=SensorStateClass.TOTAL,
    suggested_display_precision=2,
    icon="mdi:cash-check",
)

REFRESH = timedelta(minutes=1)


class RealizedMarginSensor(PriceEntity, SensorEntity):
    """Today's result of the battery at the prices of each moment; on a
    cluster, its batteries or copies added up (v1.10.3)."""

    _unrecorded_attributes = frozenset({"yesterday"})

    async def async_added_to_hass(self) -> None:
        await super().async_added_to_hass()
        self.async_on_remove(
            async_track_time_interval(self.hass, self._refresh, REFRESH)
        )

    @callback
    def _refresh(self, _now: datetime) -> None:
        self.async_write_ha_state()

    @property
    def available(self) -> bool:
        return self._price.measure is not None

    @property
    def native_value(self) -> float | None:
        """Since the start (v1.10.3; today's until then): Home Assistant's
        statistics make the bars per day, week and month."""
        measure = self._price.measure
        return measure.realized_margin_total if measure is not None else None

    @property
    def native_unit_of_measurement(self) -> str | None:
        return _currency(self.hass)

    @property
    def last_reset(self) -> datetime | None:
        """The start of the running total; Reset economics starts a new one."""
        measure = self._price.measure
        return since_reset(measure.margin_periods().get("since")) if measure is not None else None

    @property
    def extra_state_attributes(self) -> dict[str, Any] | None:
        measure = self._price.measure
        if measure is None:
            return None
        if hasattr(measure, "today"):
            today = measure.today() or {}
        else:
            today = measure.margin.summary() if measure.margin is not None else {}
        today = dict(today)
        today.pop("day", None)
        return {**today, "yesterday": measure.margin_yesterday, **measure.margin_periods()}
