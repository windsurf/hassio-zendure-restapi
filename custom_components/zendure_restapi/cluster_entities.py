"""Entities of the battery cluster entry: one device, the group (v1.7.0).

Like Price Control the device is a service of this integration, not
hardware. Its settings are the ones that steer a single battery — Operation
mode, buffers, start thresholds, meter — now for the group, plus the two of
the cluster itself. Entity ids read select.battery_cluster_operation_mode,
sensor.battery_cluster_status and so on.
"""

from __future__ import annotations

import logging
import time
from typing import Any

from homeassistant.components.switch import SwitchEntity, SwitchEntityDescription
from homeassistant.components.number import NumberDeviceClass, NumberEntity, NumberEntityDescription, NumberMode
from homeassistant.components.select import SelectEntity, SelectEntityDescription
from homeassistant.components.sensor import (
    SensorDeviceClass,
    SensorEntity,
    SensorEntityDescription,
    SensorStateClass,
)
from homeassistant.config_entries import ConfigEntry
from homeassistant.const import PERCENTAGE, EntityCategory, Platform, UnitOfEnergy, UnitOfPower, UnitOfTime
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers.device_registry import DeviceEntryType, DeviceInfo
from homeassistant.helpers.dispatcher import async_dispatcher_connect
from homeassistant.util import dt as dt_util

from .const import (
    CONF_DEVICE_NAME,
    CLUSTER_DEVICE_NAME,
    CLUSTER_MODEL,
    CLUSTER_MODES,
    CLUSTER_SOC_PROTECT_MODES,
    CLUSTER_STATUSES,
    DOMAIN,
    INTEGRATION_VERSION,
    METER_SOURCES,
    OPT_CHARGE_BUFFER,
    OPT_CONCENTRATE_BELOW,
    OPT_DISCHARGE_BUFFER,
    OPT_KEEP_READY,
    OPT_METER_SOURCE,
    OPT_OPERATION_MODE,
    OPT_RAISE_AFTER,
    OPT_SOFT_START_ABOVE,
    OPT_SOFT_START_AFTER,
    OPT_REDISTRIBUTE,
    OPT_RELAY_COST,
    OPT_COST_PRICE,
    OPT_INVESTMENT,
    OPT_RATED_CYCLES,
    OPT_SOC_BALANCE,
    OPT_PROFILE,
    OPT_SOC_PROTECTION,
    OPT_START_CHARGE_AT,
    OPT_START_DISCHARGE_AT,
    OPT_START_AFTER,
    OPT_STOP_AFTER,
    OPT_STOP_CHARGE_BELOW,
    OPT_STOP_DISCHARGE_BELOW,
)
from . import economics as E
from .energy import WriteGate
from .properties import SOC_LIMIT_MAP
from .entity import TranslatedName
from .cluster.runtime import ClusterCoordinator
from .running import since_reset
from .settings import ZendureSettings
from .profiles import sum_usage

_LOGGER = logging.getLogger(__name__)

# At most this long between two writes of a cluster figure that keeps moving.
WRITE_INTERVAL = 60.0


def _watts(key: str, name: str, low: int, high: int, step: int, icon: str, category: bool = True) -> NumberEntityDescription:
    return NumberEntityDescription(
        key=key, name=name, native_unit_of_measurement=UnitOfPower.WATT,
        device_class=NumberDeviceClass.POWER, native_min_value=low, native_max_value=high,
        native_step=step, mode=NumberMode.BOX, icon=icon,
        entity_category=EntityCategory.CONFIG if category else None,
    )


CLUSTER_NUMBERS: tuple[tuple[NumberEntityDescription, str], ...] = (
    (_watts("charge_buffer", "Charge buffer", 0, 200, 5, "mdi:target"), OPT_CHARGE_BUFFER),
    (_watts("discharge_buffer", "Discharge buffer", 0, 200, 5, "mdi:target"), OPT_DISCHARGE_BUFFER),
    (_watts("start_discharge_at", "Start discharging at import", 0, 200, 5, "mdi:transmission-tower-import"),
     OPT_START_DISCHARGE_AT),
    (_watts("start_charge_at", "Start charging at export", 0, 200, 5, "mdi:transmission-tower-export"),
     OPT_START_CHARGE_AT),
    (_watts("stop_charge_below", "Stop charging below", 0, 500, 5, "mdi:battery-arrow-down-outline"),
     OPT_STOP_CHARGE_BELOW),
    (_watts("stop_discharge_below", "Stop discharging below", 0, 500, 5, "mdi:battery-arrow-up-outline"),
     OPT_STOP_DISCHARGE_BELOW),
    (NumberEntityDescription(
        key="stop_after", name="Stop after", native_unit_of_measurement=UnitOfTime.SECONDS,
        native_min_value=10, native_max_value=120, native_step=5, mode=NumberMode.BOX,
        entity_category=EntityCategory.CONFIG, icon="mdi:timer-stop-outline",
    ), OPT_STOP_AFTER),
    (NumberEntityDescription(
        key="start_after", name="Start after", native_unit_of_measurement=UnitOfTime.SECONDS,
        native_min_value=10, native_max_value=120, native_step=5, mode=NumberMode.BOX,
        entity_category=EntityCategory.CONFIG, icon="mdi:timer-play-outline",
    ), OPT_START_AFTER),
    # v1.8.3: how long a running discharge waits before it follows a rise, for
    # every battery taking part, the copies of a Virtual cluster included.
    (NumberEntityDescription(
        key="raise_after", name="Raise after", native_unit_of_measurement=UnitOfTime.SECONDS,
        native_min_value=0, native_max_value=120, native_step=5, mode=NumberMode.BOX,
        entity_category=EntityCategory.CONFIG, icon="mdi:timer-plus-outline",
    ), OPT_RAISE_AFTER),
    # v1.9.3: the soft start from standstill, for every battery taking part.
    (NumberEntityDescription(
        key="soft_start_after", name="Soft start after", native_unit_of_measurement=UnitOfTime.SECONDS,
        native_min_value=0, native_max_value=30, native_step=1, mode=NumberMode.BOX,
        entity_category=EntityCategory.CONFIG, icon="mdi:timer-play",
    ), OPT_SOFT_START_AFTER),
    (_watts("soft_start_above", "Soft start above", 0, 500, 10, "mdi:flash-triangle-outline"), OPT_SOFT_START_ABOVE),
    (_watts("concentrate_below", "Concentrate below", 0, 1000, 50, "mdi:arrow-collapse-horizontal", category=False),
     OPT_CONCENTRATE_BELOW),
    (NumberEntityDescription(
        key="redistribute_every", name="Redistribute every", native_unit_of_measurement=UnitOfTime.SECONDS,
        native_min_value=10, native_max_value=120, native_step=5, mode=NumberMode.BOX,
        entity_category=EntityCategory.CONFIG, icon="mdi:timer-sync-outline",
    ), OPT_REDISTRIBUTE),
    # v1.8.5: points of SoC by which another battery must lead before it takes
    # over as primary at the start of a direction; 0 = the choice of v1.8.4.
    (NumberEntityDescription(
        key="soc_balance", name="SoC balance", native_unit_of_measurement=PERCENTAGE,
        native_min_value=0, native_max_value=50, native_step=5, mode=NumberMode.BOX,
        entity_category=EntityCategory.CONFIG, icon="mdi:scale-balance",
    ), OPT_SOC_BALANCE),
)

# What the control cost and the books of the group count with (v1.10.3): the
# same keys, names and ranges as on a battery. A battery that takes part uses
# the cluster's, the copies of a Virtual cluster too; the books of a Virtual
# cluster use its Cost price when its own Price Control has no price.
CLUSTER_COST_NUMBERS: tuple[tuple[NumberEntityDescription, str, str], ...] = (
    (NumberEntityDescription(
        key="relay_cost", name="Relay cost", native_min_value=0, native_max_value=0.1, native_step=0.001,
        device_class=NumberDeviceClass.MONETARY,
        mode=NumberMode.BOX, entity_category=EntityCategory.CONFIG, icon="mdi:electric-switch-closed",
    ), OPT_RELAY_COST, ""),
    (NumberEntityDescription(
        key="cost_price", name="Cost price", native_min_value=0, native_max_value=2, native_step=0.01,
        mode=NumberMode.BOX, entity_category=EntityCategory.CONFIG, icon="mdi:cash",
    ), OPT_COST_PRICE, "/kWh"),
    # v1.10.4: what the group cost, for its payback; the cluster's own.
    (NumberEntityDescription(
        key="investment", name="Investment", native_min_value=0, native_max_value=100000, native_step=10,
        device_class=NumberDeviceClass.MONETARY,
        mode=NumberMode.BOX, entity_category=EntityCategory.CONFIG, icon="mdi:piggy-bank-outline",
    ), OPT_INVESTMENT, ""),
    (NumberEntityDescription(
        key="rated_cycles", name="Rated cycles", native_min_value=0, native_max_value=20000, native_step=100,
        mode=NumberMode.BOX, entity_category=EntityCategory.CONFIG, icon="mdi:battery-sync-outline",
    ), OPT_RATED_CYCLES, None),
)

CLUSTER_SELECTS: tuple[tuple[SelectEntityDescription, str], ...] = (
    # The mode names stay untranslated, like the Operation mode of a battery.
    (SelectEntityDescription(
        key="operation_mode", name="Operation mode", options=list(CLUSTER_MODES), icon="mdi:state-machine",
    ), OPT_OPERATION_MODE),
    (SelectEntityDescription(
        key="meter_source", translation_key="meter_source", name="Meter source",
        options=list(METER_SOURCES), icon="mdi:meter-electric-outline", entity_category=EntityCategory.CONFIG,
    ), OPT_METER_SOURCE),
    # SOC protection of the group (v1.7.6): the same key, and so the same name
    # in every language, as on a battery. direct by default: with every battery
    # under its lower SOC limit the cluster charges them all from the grid,
    # each to its limit + 5. price_control since v1.8.1: in the cheapest period
    # of the cluster's own Price Control, directly without one.
    (SelectEntityDescription(
        key="soc_protection", translation_key="soc_protection", name="SOC protection",
        options=list(CLUSTER_SOC_PROTECT_MODES), icon="mdi:battery-lock",
        entity_category=EntityCategory.CONFIG,
    ), OPT_SOC_PROTECTION),
)

# Controller status since v1.10.3, as on a battery (Status until v1.10.2);
# the key, and so the unique id, stays.
STATUS_DESCRIPTION = SensorEntityDescription(
    key="cluster_status", translation_key="cluster_status", name="Controller status",
    device_class=SensorDeviceClass.ENUM, options=list(CLUSTER_STATUSES), icon="mdi:battery-sync",
)
POWER_DESCRIPTION = SensorEntityDescription(
    key="group_power", name="Battery power", native_unit_of_measurement=UnitOfPower.WATT,
    device_class=SensorDeviceClass.POWER, state_class=SensorStateClass.MEASUREMENT, icon="mdi:home-battery",
)
SOC_DESCRIPTION = SensorEntityDescription(
    key="group_state_of_charge", name="State of charge", native_unit_of_measurement=PERCENTAGE,
    device_class=SensorDeviceClass.BATTERY, state_class=SensorStateClass.MEASUREMENT,
    # Whole percent as on a battery (v1.8.10); the value keeps its decimal.
    suggested_display_precision=0,
)
# Since v1.7.3 the power and state of charge of the cluster are named as on a
# battery, Battery power and State of charge; the device says it is the
# cluster. Until v1.7.2 Group power and Group state of charge: the keys, and so
# the unique ids, stay; migrate_group_ids() moves the entity ids once.
GROUP_ID_TAILS = {"_group_power": "_battery_power", "_group_state_of_charge": "_state_of_charge"}
# v1.10.3: Status became Controller status, as on a battery: …_status → …_controller_status.
STATUS_ID_TAIL = ("cluster_status", "_status", "_controller_status")

# Keep converter ready of the group (v1.9.9): the same key, and so the same
# name in every language, as on a battery. The primary holds the floor with it;
# the secondaries go to 0 W without an order, as before.
KEEP_READY_DESCRIPTION = SwitchEntityDescription(
    key="keep_ready",
    name="Keep converter ready",
    icon="mdi:power-plug-battery-outline",
    entity_category=EntityCategory.CONFIG,
)

# Control cost of the group (v1.9.9): the same key as on a battery; its
# batteries added up.
CONTROL_COST_DESCRIPTION = SensorEntityDescription(
    key="control_cost", name="Control cost", device_class=SensorDeviceClass.MONETARY,
    state_class=SensorStateClass.TOTAL, icon="mdi:cash-clock",
)

MEMBERS_DESCRIPTION = SensorEntityDescription(
    key="members", name="Batteries taking part", state_class=SensorStateClass.MEASUREMENT,
    icon="mdi:battery-sync-outline",
)


# ── The group as one battery (v1.10.1) ────────────────────────────────────
# Sums over the batteries of the group, for what a single battery shows:
# energy, relay switches, lost writes, remaining time, the SOC limit, and the
# books (economics.py). Control cost of the group comes with the control.

def _measures(cluster: Any) -> list[Any]:
    runtime = getattr(cluster, "cluster", cluster)
    members = getattr(runtime, "members", None) or {}
    return [
        member.controller.measure for member in members.values()
        if getattr(getattr(member, "controller", None), "measure", None) is not None
    ]


def _sum(attr: str, digits: int = 3):
    def value(cluster: Any) -> float | None:
        measures = _measures(cluster)
        return round(sum(float(getattr(m, attr) or 0) for m in measures), digits) if measures else None
    return value


def _remaining(cluster: Any, charging: bool) -> int | None:
    """Minutes until the group is empty (discharging) or full (charging) at its present power."""
    power = getattr(cluster, "group_power", None)
    if power is None or (power >= -50 if charging else power <= 50):
        return None
    kwh = 0.0
    runtime = getattr(cluster, "cluster", cluster)
    members = getattr(runtime, "members", None) or {}
    for reading in getattr(cluster, "readings", []) or []:
        if not reading.available or reading.soc is None or not reading.capacity_kwh:
            continue
        if charging:
            member = members.get(reading.key)
            last = getattr(getattr(getattr(member, "controller", None), "measure", None), "_last", None)
            ceiling = getattr(last, "soc_ceiling", None) or 100.0
            kwh += reading.capacity_kwh * max(0.0, ceiling - reading.soc) / 100
        else:
            kwh += reading.capacity_kwh * max(0.0, reading.soc - (reading.floor or 0.0)) / 100
    return round(kwh * 60_000 / abs(power)) if kwh > 0 else 0


def _soc_limit(cluster: Any) -> str | None:
    """Full when every battery taking part is full, empty when every one is empty."""
    readings = [r for r in getattr(cluster, "readings", []) or [] if r.available]
    if not readings:
        return None
    if all(r.full for r in readings):
        return SOC_LIMIT_MAP[1]
    if all(r.empty for r in readings):
        return SOC_LIMIT_MAP[2]
    return SOC_LIMIT_MAP[0]


def _economies(cluster: Any) -> list[Any]:
    """The books of the group: the Virtual cluster keeps one set of its own, on
    its virtual P1 (v1.10.1); a battery cluster adds up its batteries."""
    own = getattr(cluster, "economics", None)
    if own is not None:
        return [own]
    return [m.economics for m in _measures(cluster)]


def _books(cluster: Any, period: str) -> dict[str, float] | None:
    books = _economies(cluster)
    # A period none of the books has (yesterday right after Reset economics)
    # is empty, as on a battery, not a day of zeros (v1.10.3).
    parts = [p for p in (getattr(e, period) for e in books) if p is not None]
    if not parts:
        return None
    total = E.add(parts)
    # The batteries of a battery cluster read the same meter: the grid once,
    # as their average, not their sum (v1.10.4).
    for key in E.GRID_KEYS:
        total[key] /= len(parts)
    return total


def _capacity(cluster: Any) -> float | None:
    """The usable capacity of the batteries or copies together, measured where it is (v1.10.4)."""
    total = sum(float(m.usable_capacity or m.capacity_kwh or 0) for m in _measures(cluster))
    return total or None


def _payback(entry: ConfigEntry, cluster: Any) -> tuple[float | None, dict[str, Any]]:
    """The group's payback (v1.10.4): its Investment against its books since their start."""
    from . import payback

    total = _books(cluster, "total")
    benefit = None if total is None else E.benefit(total)
    options = getattr(entry, "options", None) or {}
    investment = float(options.get(OPT_INVESTMENT) or 0.0)
    cycles, source = _rated_cycles(cluster, int(options.get(OPT_RATED_CYCLES) or 0))
    cycled = any(getattr(m, "cycles", None) for m in _measures(cluster))
    return payback.figures(investment, benefit, _since(cluster), dt_util.now().date(), _capacity(cluster),
                           cycles, source, cycled=cycled)


def _rated_cycles(cluster: Any, own: int) -> tuple[int, str]:
    """The group's rated cycles: its own setting, else its batteries' weighted by capacity (v1.10.4)."""
    from .battery_profiles import DEFAULT_CYCLES

    if own > 0:
        return own, "setting"
    rated = [(m.rated_cycles(), float(m.usable_capacity or m.capacity_kwh or 0)) for m in _measures(cluster)
             if getattr(m, "rated_cycles", None) is not None]
    weight = sum(c for _, c in rated)
    if not rated or not weight:
        return DEFAULT_CYCLES, "default"
    cycles = round(sum(r[0] * c for r, c in rated) / weight)
    return cycles, "model" if all(r[1] != "default" for r, _ in rated) else "default"


def _grid_since(cluster: Any) -> str | None:
    """The day the group's grid was first booked (v1.10.4)."""
    days = [e.grid_since for e in _economies(cluster) if isinstance(getattr(e, "grid_since", None), str)]
    return max(days) if days else None


def _grid_balance(cluster: Any, period: str) -> dict[str, Any] | None:
    books = _books(cluster, period)
    if books is None:
        return None
    whole = all(e.grid_whole(period) for e in _economies(cluster) if hasattr(e, "grid_whole"))
    return E.grid_balance(books, whole)


def _since(cluster: Any) -> str | None:
    """The day the group's books started: the earliest of its books (v1.10.3)."""
    days = [e.since for e in _economies(cluster) if isinstance(getattr(e, "since", None), str)]
    return min(days) if days else None


def _period_flow(cluster: Any, period: str, key: str) -> float | None:
    books = _books(cluster, period)
    return None if books is None or key not in books else round(books[key], 3)


def _group_stored_cost(cluster: Any) -> float | None:
    books = _economies(cluster)
    kwh = sum(e.stock_kwh for e in books)
    return round(sum(e.stock_cost for e in books) / kwh, 4) if kwh >= 0.05 else None


GROUP_ENERGY = (
    (SensorEntityDescription(
        key="group_energy_charged", name="Energy charged", icon="mdi:battery-arrow-up",
        native_unit_of_measurement=UnitOfEnergy.KILO_WATT_HOUR, device_class=SensorDeviceClass.ENERGY,
        state_class=SensorStateClass.TOTAL_INCREASING, suggested_display_precision=2,
    ), _sum("ac_in")),
    (SensorEntityDescription(
        key="group_energy_discharged", name="Energy discharged", icon="mdi:battery-arrow-down",
        native_unit_of_measurement=UnitOfEnergy.KILO_WATT_HOUR, device_class=SensorDeviceClass.ENERGY,
        state_class=SensorStateClass.TOTAL_INCREASING, suggested_display_precision=2,
    ), _sum("ac_out")),
    (SensorEntityDescription(
        key="group_relay_switches", name="Relay switches", icon="mdi:electric-switch",
        state_class=SensorStateClass.TOTAL_INCREASING, entity_category=EntityCategory.DIAGNOSTIC,
    ), _sum("relay_switches", 0)),
    (SensorEntityDescription(
        key="group_lost_writes", name="Lost writes", icon="mdi:message-alert-outline",
        state_class=SensorStateClass.TOTAL_INCREASING, entity_category=EntityCategory.DIAGNOSTIC,
    ), _sum("lost_writes", 0)),
)
def _round_trip(cluster: Any) -> tuple[float, float, int]:
    """AC in and out over the batteries' whole cycles, and how many (v1.10.4)."""
    cycles = [c for m in _measures(cluster) for c in getattr(m, "cycles", [])]
    return (sum(c["ac_in_kwh"] for c in cycles), sum(c["ac_out_kwh"] for c in cycles), len(cycles))


def _round_trip_value(cluster: Any) -> float | None:
    into, out, _ = _round_trip(cluster)
    return round(out / into * 100, 1) if into else None


GROUP_ROUND_TRIP = SensorEntityDescription(
    key="group_round_trip_ac", name="Round trip efficiency AC", icon="mdi:battery-sync-outline",
    native_unit_of_measurement=PERCENTAGE, state_class=SensorStateClass.MEASUREMENT, suggested_display_precision=1,
    entity_category=EntityCategory.DIAGNOSTIC,
)
GROUP_ROUND_TRIP_ATTRIBUTES = {
    "cycle_count": lambda c: _round_trip(c)[2],
    "ac_in_kwh": lambda c: round(_round_trip(c)[0], 3),
    "ac_out_kwh": lambda c: round(_round_trip(c)[1], 3),
}

GROUP_OPTIONAL = (
    (SensorEntityDescription(
        key="group_remaining_discharge_time", name="Remaining discharge time", icon="mdi:battery-clock",
        native_unit_of_measurement=UnitOfTime.MINUTES, device_class=SensorDeviceClass.DURATION,
    ), lambda c: _remaining(c, False)),
    (SensorEntityDescription(
        key="group_remaining_charge_time", name="Remaining charge time", icon="mdi:battery-clock-outline",
        native_unit_of_measurement=UnitOfTime.MINUTES, device_class=SensorDeviceClass.DURATION,
    ), lambda c: _remaining(c, True)),
    (SensorEntityDescription(
        key="group_soc_limit_status", translation_key="soc_limit_status", name="SOC limit status", icon="mdi:battery-alert-variant-outline",
        device_class=SensorDeviceClass.ENUM, options=list(SOC_LIMIT_MAP.values()),
        entity_category=EntityCategory.DIAGNOSTIC,
    ), _soc_limit),
)


def _flow_description(key: str, name: str, icon: str, enabled: bool = True) -> SensorEntityDescription:
    return SensorEntityDescription(
        key=f"group_{key}", name=name, icon=icon, native_unit_of_measurement=UnitOfEnergy.KILO_WATT_HOUR,
        device_class=SensorDeviceClass.ENERGY, state_class=SensorStateClass.TOTAL_INCREASING,
        suggested_display_precision=2, entity_registry_enabled_default=enabled,
    )


def _flow_value(key: str):
    def value(cluster: Any) -> float | None:
        total = _books(cluster, "total")
        return None if total is None else round(total[key], 3)
    return value


GROUP_FLOWS = (
    (_flow_description("grid_to_battery", "Grid to battery", "mdi:transmission-tower-export"),
     _flow_value("grid_to_battery")),
    (_flow_description("pv_to_battery", "PV to battery", "mdi:solar-power"), _flow_value("pv_to_battery")),
    (_flow_description("battery_to_home", "Battery to home", "mdi:home-battery"), _flow_value("battery_to_home")),
    (_flow_description("battery_to_grid", "Battery to grid", "mdi:transmission-tower-import"),
     _flow_value("battery_to_grid")),
)
# Battery benefit since the start, as on a battery (v1.10.3): monetary, its
# start as last reset; today, yesterday and this month as attributes. Until
# v1.10.2 "Battery benefit since start" next to a sensor of today's benefit
# (key group_battery_benefit); that one is gone and this one took its id.
GROUP_BENEFIT_TOTAL = SensorEntityDescription(
    key="group_battery_benefit_total", name="Battery benefit", icon="mdi:cash-plus",
    device_class=SensorDeviceClass.MONETARY, state_class=SensorStateClass.TOTAL, suggested_display_precision=2,
)
GROUP_EFFICIENCY = SensorEntityDescription(
    key="group_economic_efficiency", name="Economic efficiency", icon="mdi:scale-balance",
    native_unit_of_measurement=PERCENTAGE, state_class=SensorStateClass.MEASUREMENT, suggested_display_precision=0,
)
GROUP_GRID_COST = SensorEntityDescription(
    key="group_grid_cost", name="Grid cost", icon="mdi:transmission-tower",
    device_class=SensorDeviceClass.MONETARY, state_class=SensorStateClass.TOTAL, suggested_display_precision=2,
)
GROUP_WEAR_ADVICE = SensorEntityDescription(
    key="group_wear_cost_advice", name="Wear cost advice", icon="mdi:battery-heart-variant",
    state_class=SensorStateClass.MEASUREMENT, suggested_display_precision=4,
)
PAYBACK_KEYS = ("investment", "earned", "earned_share", "benefit_per_year", "days", "since", "settled",
                "wear_cost_advice")
GROUP_PAYBACK = SensorEntityDescription(
    key="group_payback", name="Payback", icon="mdi:piggy-bank-outline",
    native_unit_of_measurement=UnitOfTime.YEARS, state_class=SensorStateClass.MEASUREMENT,
    suggested_display_precision=1,
)
GROUP_STORED_COST = SensorEntityDescription(
    key="group_stored_energy_cost", name="Stored energy cost", icon="mdi:battery-heart-variant",
    state_class=SensorStateClass.MEASUREMENT, suggested_display_precision=3,
)


def _balance(p: dict[str, float] | None) -> dict[str, Any] | None:
    if p is None:
        return None
    return {
        "benefit": round(E.benefit(p), 2), "including_stored_at_cost": round(E.at_cost(p), 2),
        "grid_charging_cost": round(p["grid_charging_cost"], 2),
        "pv_opportunity_cost": round(p["pv_opportunity_cost"], 2),
        "avoided_grid_cost": round(p["avoided_grid_cost"], 2), "feed_in_revenue": round(p["feed_in_revenue"], 2),
    }


def book_sensors(entry: ConfigEntry, cluster: Any) -> list[Any]:
    """The group's books as a battery has them (v1.10.1): the flows, the benefit, the efficiency
    and the stored cost. A battery cluster adds up its batteries; a Virtual cluster has its own."""
    def benefit_total(c: Any) -> float | None:
        total = _books(c, "total")
        return None if total is None else round(E.benefit(total), 2) + 0.0

    def grid_cost(c: Any) -> float | None:
        total = _books(c, "total")
        return None if total is None or _grid_since(c) is None else round(E.grid_cost(total), 2) + 0.0

    def efficiency(c: Any) -> float | None:
        total = _books(c, "total")
        return None if total is None else E.efficiency(total)

    # Today, yesterday and this month as attributes, as on a battery (v1.10.3):
    # the Economics tab shows the flows per period, and the day the books
    # started heads its last column.
    entities: list[Any] = [
        ClusterFlow(entry, cluster, d, fn, {
            **{period: (lambda c, k=d.key[len("group_"):], p=period: _period_flow(c, p, k))
               for period in ("today", "yesterday", "this_month")},
            "since": _since,
        }, step=0.01)
        for d, fn in GROUP_FLOWS
    ]
    entities += [
        ClusterMoney(entry, cluster, GROUP_BENEFIT_TOTAL, benefit_total, {
            "today": lambda c: _balance(_books(c, "today")),
            "yesterday": lambda c: _balance(_books(c, "yesterday")),
            "this_month": lambda c: _balance(_books(c, "this_month")),
            "since_start": lambda c: _balance(_books(c, "total")),
            "since": _since,
        }, step=0.01),
        ClusterMoney(entry, cluster, GROUP_GRID_COST, grid_cost, {
            "today": lambda c: _grid_balance(c, "today"),
            "yesterday": lambda c: _grid_balance(c, "yesterday"),
            "this_month": lambda c: _grid_balance(c, "this_month"),
            "since_start": lambda c: _grid_balance(c, "total"),
            "since": _grid_since,
        }, step=0.01, since=_grid_since),
        ClusterOptional(entry, cluster, GROUP_EFFICIENCY, efficiency, {"since": _since}),
        ClusterMoney(entry, cluster, GROUP_STORED_COST, _group_stored_cost, per_kwh=True, step=0.001),
        # v1.10.4: what a kWh through the group costs in wear; advice only.
        ClusterMoney(entry, cluster, GROUP_WEAR_ADVICE,
                     lambda c: (_payback(entry, c)[1]["wear_cost_advice"] or {}).get("per_kwh"),
                     {k: (lambda c, k=k: (_payback(entry, c)[1]["wear_cost_advice"] or {}).get(k))
                      for k in ("capacity_kwh", "rated_cycles", "cycles_from", "average_capacity")},
                     per_kwh=True, step=0.001),
        # v1.10.4: how long until the group has earned what it cost.
        ClusterOptional(entry, cluster, GROUP_PAYBACK, lambda c: _payback(entry, c)[0],
                        {k: (lambda c, k=k: _payback(entry, c)[1][k]) for k in PAYBACK_KEYS}),
        # v1.10.4: the whole round trip of the batteries or copies together.
        ClusterOptional(entry, cluster, GROUP_ROUND_TRIP, _round_trip_value, GROUP_ROUND_TRIP_ATTRIBUTES),
    ]
    return entities


def group_sensors(entry: ConfigEntry, cluster: Any) -> list[Any]:
    """The group's sums as a battery has them (v1.10.1)."""
    entities: list[Any] = [ClusterValue(entry, cluster, d, fn, step=0.01) for d, fn in GROUP_ENERGY]
    entities += [ClusterOptional(entry, cluster, d, fn) for d, fn in GROUP_OPTIONAL]
    entities += book_sensors(entry, cluster)
    return entities


def cluster_entities(platform: Platform, hass: HomeAssistant, entry: ConfigEntry) -> list[Any]:
    """The entities of one platform for the cluster entry."""
    cluster: ClusterCoordinator = hass.data[DOMAIN][entry.entry_id]
    settings = ZendureSettings(hass, entry)
    if platform == Platform.SELECT:
        return [ClusterSelect(entry, cluster, d, settings, key) for d, key in CLUSTER_SELECTS]
    if platform == Platform.NUMBER:
        return [ClusterNumber(entry, cluster, d, settings, key) for d, key in CLUSTER_NUMBERS] + cost_numbers(
            entry, cluster, settings)
    if platform == Platform.SWITCH:
        return [
            ClusterTraceSwitch(entry, cluster, TRACE_DESCRIPTION, cluster.trace),
            ClusterSwitch(entry, cluster, KEEP_READY_DESCRIPTION, settings, OPT_KEEP_READY),
        ]
    if platform == Platform.SENSOR:
        return [
            ClusterStatus(entry, cluster, STATUS_DESCRIPTION),
            ClusterControlCost(entry, cluster, CONTROL_COST_DESCRIPTION),
            ClusterValue(entry, cluster, POWER_DESCRIPTION, lambda f: f.group_power, step=50),
            ClusterValue(entry, cluster, SOC_DESCRIPTION, lambda f: f.group_soc, {"spread": lambda f: f.soc_spread}, step=0.5),
            ClusterValue(
                entry, cluster, MEMBERS_DESCRIPTION,
                lambda f: sum(1 for r in f.readings if r.available),
                {
                    "configured": lambda f: len(f.members),
                    "batteries": lambda f: [
                        {"name": r.name, "phase": f"L{r.phase}", "available": r.available}
                        for r in f.readings
                    ],
                },
            ),
            *group_sensors(entry, cluster),
        ]
    return []


class ClusterEntity(TranslatedName):
    """Shared: the device, and an update after every decision."""

    _attr_has_entity_name = True
    _attr_should_poll = False

    def __init__(self, entry: ConfigEntry, cluster: ClusterCoordinator, description: Any) -> None:
        self.entity_description = description
        self._cluster = cluster
        self._entry = entry
        self._attr_unique_id = f"{entry.entry_id}_{description.key}"
        self._set_name(description)
        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, f"cluster_{entry.entry_id}")},
            name=entry.data.get(CONF_DEVICE_NAME, CLUSTER_DEVICE_NAME),
            model=CLUSTER_MODEL,
            entry_type=DeviceEntryType.SERVICE,
        )

    async def async_added_to_hass(self) -> None:
        await super().async_added_to_hass()
        self.async_on_remove(
            async_dispatcher_connect(self.hass, self._cluster.signal, self._on_decision)
        )

    @callback
    def _on_decision(self) -> None:
        if self._due():
            self.async_write_ha_state()

    def _due(self) -> bool:
        """Whether this decision is worth a state write. Settings: always (no change, no row)."""
        return True


class _Setting(ClusterEntity):
    def __init__(self, entry, cluster, description, settings: ZendureSettings, key: str) -> None:
        super().__init__(entry, cluster, description)
        self._settings = settings
        self._key = key


class ClusterSelect(_Setting, SelectEntity):
    """The group's Operation mode, or the meter it steers on."""

    @property
    def current_option(self) -> str | None:
        value = self._settings.get(self._key)
        options = self.entity_description.options or ()
        # An option the select does not offer falls back to the last one.
        return value if value in options or not options else options[-1]

    async def async_select_option(self, option: str) -> None:
        if option not in (self.entity_description.options or ()):
            _LOGGER.error("Option %s not allowed for %s", option, self._key)
            return
        self._settings.set(self._key, option)
        self.async_write_ha_state()


class ClusterNumber(_Setting, NumberEntity):
    """A setting of the group."""

    @property
    def native_value(self) -> float:
        return float(self._settings.get_int(self._key))

    async def async_set_native_value(self, value: float) -> None:
        self._settings.set(self._key, int(value))
        self.async_write_ha_state()


class ClusterCostNumber(ClusterNumber):
    """Relay cost or Cost price of the group, in the currency of Home Assistant (v1.10.3)."""

    def __init__(self, entry, cluster, description, settings: ZendureSettings, key: str, suffix: str) -> None:
        super().__init__(entry, cluster, description, settings, key)
        self._suffix = suffix

    @property
    def native_unit_of_measurement(self) -> str | None:
        if self._suffix is None:
            # Not an amount (Rated cycles, v1.10.4).
            return None
        currency = getattr(getattr(self.hass, "config", None), "currency", None)
        return f"{currency}{self._suffix}" if currency else None

    @property
    def native_value(self) -> float:
        return float(self._settings.get_float(self._key))

    async def async_set_native_value(self, value: float) -> None:
        self._settings.set(self._key, round(float(value), 4))
        self.async_write_ha_state()


def cost_numbers(entry, cluster, settings: ZendureSettings) -> list[ClusterCostNumber]:
    """Relay cost and Cost price of a battery cluster or a Virtual cluster (v1.10.3)."""
    return [ClusterCostNumber(entry, cluster, d, settings, key, suffix) for d, key, suffix in CLUSTER_COST_NUMBERS]


class ClusterSwitch(_Setting, SwitchEntity):
    """A setting of the group that is on or off (v1.9.9)."""

    @property
    def is_on(self) -> bool:
        return self._settings.get(self._key) is True

    async def async_turn_on(self, **kwargs: Any) -> None:
        self._settings.set(self._key, True)
        self.async_write_ha_state()

    async def async_turn_off(self, **kwargs: Any) -> None:
        self._settings.set(self._key, False)
        self.async_write_ha_state()


class ClusterStatus(ClusterEntity, SensorEntity):
    """What the group does, with the role and limit per battery as attributes.

    The decision is taken every 2 s and its demand and grid figures move each
    time; written as they come that is a database row every 2 s. The state is
    written when the status, the primary or a battery's role or limit changes,
    and otherwise once a minute at most (v1.7.0, in line with v1.6.7).
    """

    _signature: Any = None
    _written_at = 0.0
    # The version is for the dashboard tile, not for the history (v1.7.3).
    _unrecorded_attributes = frozenset({"integration_version", "charge_share_by_hour", "discharge_share_by_hour"})

    def _due(self) -> bool:
        attributes = self._cluster.attributes
        signature = (self._cluster.status, attributes.get("primary"), repr(attributes.get("batteries")))
        now = time.monotonic()
        if signature != self._signature or now - self._written_at >= WRITE_INTERVAL:
            self._signature, self._written_at = signature, now
            return True
        return False

    @property
    def native_value(self) -> str:
        return self._cluster.status

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        return {
            **self._cluster.attributes, **peak_totals(self._cluster), **usage_totals(self._cluster),
            "integration_version": INTEGRATION_VERSION,
            # The profile applied under Configure (v1.10.2), or None.
            "profile": (getattr(self._entry, "options", None) or {}).get(OPT_PROFILE),
        }


def peak_totals(cluster: Any) -> dict[str, int]:
    """Skipped and followed peaks of the group: the sum over its batteries (v1.8.3).

    Each battery counts its own; a cluster has no counter of its own, so the
    status carries the totals, for a battery cluster and a Virtual cluster alike.
    """
    runtime = getattr(cluster, "cluster", cluster)
    members = getattr(runtime, "members", None) or {}
    today = dt_util.now().date().isoformat()
    keys = ("skipped_peaks", "skipped_peaks_today", "followed_peaks", "followed_peaks_today")
    totals = dict.fromkeys(keys, 0)
    for member in members.values():
        measure = getattr(getattr(member, "controller", None), "measure", None)
        if measure is None:
            continue
        summary = measure.switching_summary(today)
        for key in keys:
            totals[key] += int(summary.get(key, 0))
    return totals


# The figures of Control cost that add up over the batteries (v1.9.9).
CONTROL_COST_SUMS = (
    "control_error", "grid", "grid_net_metering", "grid_no_net_metering", "relay", "loss",
    "out_of_reach", "total", "avoidable_import_wh", "avoidable_export_wh", "out_of_reach_import_wh",
    "out_of_reach_export_wh", "relay_closes", "relay_opens", "relay_flips", "converter_on_h", "loss_wh",
    "stop_spikes", "floor_drops", "meter_holds", "meter_out_s", "meter_quiet", "member_quiet",
)


def _add_up(days: list[dict[str, Any]]) -> dict[str, Any] | None:
    if not days:
        return None
    out: dict[str, Any] = {"day": next((d.get("day") for d in days if d.get("day")), None)}
    for key in CONTROL_COST_SUMS:
        if any(key in d and d.get(key) is None for d in days):
            # One battery without its relay (v1.9.14): the group's is unknown too.
            out[key] = None
            continue
        values = [d.get(key) for d in days if isinstance(d.get(key), (int, float))]
        if not values:
            continue
        total = sum(values)
        out[key] = total if all(isinstance(v, int) for v in values) else round(total, 3)
    return out


def control_cost_totals(cluster: Any) -> dict[str, Any]:
    """Control cost of the group: its batteries added up, today and yesterday (v1.9.9).

    The grid share is sampled by the battery that runs the loop, the primary;
    a secondary adds its relay closes and conversion loss, which count as
    control while the cluster steers in a smart mode.
    """
    runtime = getattr(cluster, "cluster", cluster)
    members = getattr(runtime, "members", None) or {}
    today: list[dict[str, Any]] = []
    yesterday: list[dict[str, Any]] = []
    batteries: list[dict[str, Any]] = []
    for member in members.values():
        measure = getattr(getattr(member, "controller", None), "measure", None)
        control = getattr(measure, "control", None)
        if control is None:
            continue
        day = control.today.summary() if control.today is not None else None
        if day:
            today.append(day)
            batteries.append({
                "name": getattr(member, "name", None),
                "control_error": day.get("control_error"),
                "relay_closes": day.get("relay_closes"),
            })
        if isinstance(control.yesterday, dict):
            yesterday.append(control.yesterday)
    summed = _add_up(today) or {}
    return {**summed, "batteries": batteries, "yesterday": _add_up(yesterday)}


def control_cost_running(cluster: Any) -> dict[str, Any]:
    """Control cost of the group since the start (v1.10.3).

    A Virtual cluster keeps the running total itself, as its copies keep
    nothing across a restart; a battery cluster adds up its batteries'.
    """
    today = control_cost_totals(cluster).get("control_error")
    own = getattr(cluster, "control_running", None)
    if own is not None:
        own.observe(dt_util.now().date().isoformat(), today)
        if own.since is None:
            return {"total": None, "today": None, "this_month": None, "since": None}
        return {"total": own.total(), "today": round(own.today(), 3) + 0.0,
                "this_month": own.this_month(own.day), "since": own.since}
    runtime = getattr(cluster, "cluster", cluster)
    members = getattr(runtime, "members", None) or {}
    controls = [getattr(getattr(getattr(m, "controller", None), "measure", None), "control", None)
                for m in members.values()]
    controls = [c for c in controls if c is not None and c.value is not None]
    if not controls:
        return {"total": None, "today": None, "this_month": None, "since": None}
    periods = [c.periods() for c in controls]
    days = [p["since"] for p in periods if p.get("since")]
    todays = [p["today"] for p in periods if isinstance(p.get("today"), (int, float))]
    return {"total": round(sum(c.value for c in controls), 3) + 0.0,
            "today": round(sum(todays), 3) + 0.0 if todays else today,
            "this_month": round(sum(p["this_month"] for p in periods), 3) + 0.0,
            "since": min(days) if days else None}


class ClusterControlCost(ClusterEntity, SensorEntity):
    """Control cost of the group, in the currency of Home Assistant (v1.9.9)."""

    _unrecorded_attributes = frozenset({"batteries", "yesterday"})

    def __init__(self, entry, cluster, description) -> None:
        super().__init__(entry, cluster, description)
        self._gate = WriteGate(0.001, WRITE_INTERVAL)
        self._attributes = AttributeGate()

    @property
    def native_unit_of_measurement(self) -> str | None:
        return getattr(getattr(self.hass, "config", None), "currency", None)

    @property
    def last_reset(self) -> Any:
        """The start of the running total (v1.10.3)."""
        return since_reset(control_cost_running(self._cluster).get("since"))

    def _value(self) -> float | None:
        """Since the start (v1.10.3; today's until then)."""
        return control_cost_running(self._cluster).get("total")

    def _due(self) -> bool:
        value = self._value()
        available = value is not None
        now = time.monotonic()
        if self._gate.due(value, available, now):
            self._gate.mark(value, available, now)
            self._attributes.mark(control_cost_totals(self._cluster), now)
            return True
        # v1.10.3: the day, the relay closes and yesterday move while the
        # control cost itself stays 0, in the quick modes above all.
        return self._attributes.due(lambda: control_cost_totals(self._cluster), now)

    @property
    def available(self) -> bool:
        return self._value() is not None

    @property
    def native_value(self) -> Any:
        return self._value()

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        running = control_cost_running(self._cluster)
        return {
            **control_cost_totals(self._cluster),
            "today": running.get("today"), "this_month": running.get("this_month"), "since": running.get("since"),
            "basis": "since the start, today's in today; the batteries of the cluster added up: the grid share sampled by the primary, which runs "
                     "the loop; relay closes and conversion loss of every battery, of a secondary too while the "
                     "cluster steers in a smart mode",
        }


def usage_totals(cluster: Any) -> dict[str, Any]:
    """Charging and discharging per hour of the group: its batteries added up (v1.8.7)."""
    runtime = getattr(cluster, "cluster", cluster)
    members = getattr(runtime, "members", None) or {}
    profiles = [
        member.controller.measure.usage for member in members.values()
        if getattr(getattr(member, "controller", None), "measure", None) is not None
    ]
    return sum_usage(profiles) if profiles else {}


class AttributeGate:
    """Whether the attributes of a figure changed while its value did not (v1.10.3).

    A total that stands still keeps its periods: after midnight its today was
    still yesterday's until the total moved again. Checked at most once a
    minute; due when they differ from what was last written.
    """

    def __init__(self, interval: float = WRITE_INTERVAL) -> None:
        self._interval = interval
        self._written: str | None = None
        self._at = 0.0

    def mark(self, attributes: Any, now: float) -> None:
        self._written, self._at = repr(attributes), now

    def due(self, attributes: Any, now: float) -> bool:
        if now - self._at < self._interval:
            return False
        printed = repr(attributes())
        self._at = now
        if printed == self._written:
            return False
        self._written = printed
        return True


class ClusterValue(ClusterEntity, SensorEntity):
    """One number about the group."""

    def __init__(self, entry, cluster, description, value, attributes: dict[str, Any] | None = None, step: float = 1) -> None:
        super().__init__(entry, cluster, description)
        self._value = value
        self._extra = attributes or {}
        # Written per step or once a minute when it moved, like the energy counters (v1.6.7).
        self._gate = WriteGate(step, WRITE_INTERVAL)
        self._attributes = AttributeGate()

    def _due(self) -> bool:
        value = self._value(self._cluster)
        available = value is not None
        now = time.monotonic()
        if self._gate.due(value, available, now):
            self._gate.mark(value, available, now)
            self._attributes.mark(self.extra_state_attributes, now)
            return True
        # v1.10.3: the periods move without the value, at midnight above all.
        return bool(self._extra) and self._attributes.due(lambda: self.extra_state_attributes, now)

    @property
    def available(self) -> bool:
        return self._value(self._cluster) is not None

    @property
    def native_value(self) -> Any:
        return self._value(self._cluster)

    @property
    def extra_state_attributes(self) -> dict[str, Any] | None:
        if not self._extra:
            return None
        return {key: fn(self._cluster) for key, fn in self._extra.items()}


class ClusterFlow(ClusterValue):
    """A flow of the group with its periods; the periods stay out of the recorder (v1.10.3)."""

    _unrecorded_attributes = frozenset({"today", "yesterday", "this_month"})


class ClusterOptional(ClusterValue):
    """A group figure that may have no value at the moment (unknown, not unavailable)."""

    @property
    def available(self) -> bool:
        return True


class ClusterMoney(ClusterOptional):
    """A group figure in Home Assistant's currency (v1.10.1)."""

    _unrecorded_attributes = frozenset({"today", "yesterday", "this_month", "since_start"})

    def __init__(self, entry, cluster, description, value, attributes=None, per_kwh: bool = False,
                 step: float = 0.01, since: Any = None) -> None:
        super().__init__(entry, cluster, description, value, attributes, step=step)
        self._per_kwh = per_kwh
        # The start of a running total of its own (v1.10.4: Grid cost).
        self._since = since

    @property
    def last_reset(self) -> Any:
        """The start of a running total (v1.10.3); Reset economics starts a new one.
        Battery benefit: the start of the books."""
        since = getattr(self, "_since", None) or (_since if self.entity_description is GROUP_BENEFIT_TOTAL else None)
        return since_reset(since(self._cluster)) if since is not None else None

    @property
    def native_unit_of_measurement(self) -> str | None:
        currency = getattr(getattr(self.hass, "config", None), "currency", None)
        if currency and self._per_kwh:
            return f"{currency}/{UnitOfEnergy.KILO_WATT_HOUR}"
        return currency


# Trace recording of the cluster (v1.7.5): the same key, and so the same
# name in every language, as on a battery.
TRACE_DESCRIPTION = SwitchEntityDescription(
    key="trace_recording",
    name="Trace recording",
    icon="mdi:record-rec",
    entity_category=EntityCategory.DIAGNOSTIC,
)


class ClusterTraceSwitch(ClusterEntity, SwitchEntity):
    """Starts and stops the cluster trace: one CSV row per decision (v1.7.5).

    Off after a restart, whatever it was before, as on a battery. The file is
    trace_cluster_<stamp>_<nnn>.csv in the same folder as the batteries' traces.
    """

    # The row count follows every flush (v1.7.5); it is not worth a history.
    _unrecorded_attributes = frozenset({"rows"})

    def __init__(self, entry: ConfigEntry, cluster: Any, description: SwitchEntityDescription, trace: Any) -> None:
        super().__init__(entry, cluster, description)
        self._trace = trace

    async def async_added_to_hass(self) -> None:
        await super().async_added_to_hass()
        # The recorder stops itself on a write failure: the switch follows it.
        self.async_on_remove(self._trace.add_listener(self.async_write_ha_state))

    def _due(self) -> bool:
        # No state write per decision (every 2 s); the switch follows the
        # recorder on start, stop, every flush (30 rows), rollover and failure.
        return False

    @property
    def is_on(self) -> bool:
        return self._trace.wanted

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        return {"file": self._trace.path, "rows": self._trace.rows}

    async def async_turn_on(self, **kwargs: Any) -> None:
        await self._trace.async_start()
        self.async_write_ha_state()

    async def async_turn_off(self, **kwargs: Any) -> None:
        await self._trace.async_stop()
        self.async_write_ha_state()


def migrate_group_ids(hass: HomeAssistant, entry: ConfigEntry) -> int:
    """sensor.…_group_power → …_battery_power, …_group_state_of_charge → …_state_of_charge (v1.7.3).

    For a battery cluster and a Virtual cluster alike, once: only an id that
    still ends in the old name and whose new id is free. The recorder carries
    the history to the new id.
    """
    from homeassistant.helpers import entity_registry as er

    registry = er.async_get(hass)
    moved = 0
    for key, tail in (("group_power", "_group_power"), ("group_state_of_charge", "_group_state_of_charge")):
        current = registry.async_get_entity_id("sensor", DOMAIN, f"{entry.entry_id}_{key}")
        if current is None or not current.endswith(tail):
            continue
        wanted = current[: -len(tail)] + GROUP_ID_TAILS[tail]
        if registry.async_is_registered(wanted) or hass.states.get(wanted) is not None:
            _LOGGER.warning("Not renaming %s: %s is already in use", current, wanted)
            continue
        registry.async_update_entity(current, new_entity_id=wanted)
        moved += 1
    if moved:
        _LOGGER.info("%s: renamed %d entity ids to Battery power / State of charge (v1.7.3); history is kept",
                     entry.title, moved)
    # v1.10.3: Status → Controller status, once; an id renamed by hand stays.
    key, tail, new_tail = STATUS_ID_TAIL
    current = registry.async_get_entity_id("sensor", DOMAIN, f"{entry.entry_id}_{key}")
    if current is not None and current.endswith(tail) and not current.endswith(new_tail):
        wanted = current[: -len(tail)] + new_tail
        if registry.async_is_registered(wanted) or hass.states.get(wanted) is not None:
            _LOGGER.warning("Not renaming %s: %s is already in use", current, wanted)
        else:
            registry.async_update_entity(current, new_entity_id=wanted)
            _LOGGER.warning("%s: %s is now %s (Controller status, as on a battery); history is kept, "
                            "an automation or template that reads the old id needs the new one",
                            entry.title, current, wanted)
            moved += 1
    return moved
