"""The solar forecast for Day plan with solar (v1.10.0).

Where it comes from:

* **Energy dashboard** (the default): the forecast Home Assistant's Energy
  dashboard shows, from every integration set there as the solar forecast
  (Forecast.Solar, Solcast and others). It is read the way the dashboard
  reads it: each integration's energy platform returns Wh per hour or per
  half hour. Two sources are added up, as the dashboard does.
* **Solcast**: the Solcast integration directly, when it is installed, also
  when it is not set on the Energy dashboard.
* **None**: no sun; the plan is the day plan without it.

None of this is a promise of Home Assistant to other integrations: any error
gives no forecast, and the plan goes on without the sun.

How much of it is used (v1.10.3): an energy platform may return its whole
history with the forecast. Solcast keeps up to two years by default, some
23,000 half hours, and spreading all of them over each quarter of the plan held
Home Assistant's event loop for seconds every quarter. Only the slots from the
start of yesterday on are kept, they are read outside the event loop, and each
quarter looks only at the slots that can overlap it.

How good it is: each day the forecast of the morning is kept next to what the
solar panels produced (the energy sensor of the Energy dashboard's solar
source), for the last 14 days. The ratio and the mean error are shown; the
plan does not use them.
"""

from __future__ import annotations

import logging
from bisect import bisect_left
from datetime import date, datetime, timedelta
from typing import Any

from homeassistant.core import HomeAssistant
from homeassistant.util import dt as dt_util

from .const import SOLAR_FORECAST_ENERGY, SOLAR_FORECAST_SOLCAST, SOLCAST_DOMAIN

_LOGGER = logging.getLogger(__name__)

# The forecast of a day is taken as it stands from this hour (local time):
# after the night's update, before the sun.
MORNING_HOUR = 6
ACCURACY_DAYS = 14
STATUS_OK = "ok"
STATUS_NO_FORECAST = "no_forecast"
STATUS_OFF = "off"


def per_period(slots: dict[datetime, float], starts_ends: list[tuple[datetime, datetime]]) -> list[float]:
    """kWh per period from kWh per slot, spread evenly over each slot.

    The slot length is the smallest step between slots (an hour, or half an
    hour), an hour when there is only one. Each period looks only at the slots
    that can overlap it (v1.10.3): a sorted search instead of every slot.
    """
    if not slots:
        return [0.0] * len(starts_ends)
    keys = sorted(slots)
    steps = [(b - a).total_seconds() for a, b in zip(keys, keys[1:]) if b > a]
    length = min(steps) if steps else 3600.0
    span = timedelta(seconds=length)
    out = []
    for start, end in starts_ends:
        total = 0.0
        # The first slot that can overlap starts at most one slot length before the period.
        index = bisect_left(keys, start - span)
        while index < len(keys) and keys[index] < end:
            key = keys[index]
            index += 1
            slot_end = key + span
            if slot_end <= start:
                continue
            overlap = (min(end, slot_end) - max(start, key)).total_seconds()
            total += slots[key] * overlap / length
        out.append(total)
    return out


def merge(forecasts: list[dict[str, Any] | None]) -> dict[datetime, float]:
    """kWh per slot start from the Wh per hour of one or more energy platforms."""
    merged: dict[datetime, float] = {}
    for forecast in forecasts:
        for key, wh in ((forecast or {}).get("wh_hours") or {}).items():
            moment = dt_util.parse_datetime(str(key))
            if moment is None:
                continue
            if moment.tzinfo is None:
                moment = moment.replace(tzinfo=dt_util.DEFAULT_TIME_ZONE)
            try:
                merged[moment] = merged.get(moment, 0.0) + float(wh) / 1000
            except (TypeError, ValueError):
                continue
    return merged


def recent(slots: dict[datetime, float], now: datetime) -> dict[datetime, float]:
    """The slots from the start of yesterday (local time) on (v1.10.3).

    Yesterday stays for the accuracy of the day that just ended; older slots
    are history the plan never uses.
    """
    cutoff = dt_util.start_of_local_day(dt_util.as_local(now)) - timedelta(days=1)
    return {moment: kwh for moment, kwh in slots.items() if moment >= cutoff}


def merge_recent(forecasts: list[dict[str, Any] | None], now: datetime) -> dict[datetime, float]:
    """merge() and recent() together, for the executor: no event loop time for a long history."""
    return recent(merge(forecasts), now)


def day_total(slots: dict[datetime, float], day: date) -> float:
    return sum(kwh for moment, kwh in slots.items() if dt_util.as_local(moment).date() == day)


def solar_sources(prefs: dict[str, Any] | None) -> list[dict[str, Any]]:
    """The solar sources of the Energy dashboard's preferences.

    Before Home Assistant 2027.1 they are in `energy_sources` with type
    `solar`; from 2027.1 in `sources` with resource `electricity` and type
    `production`. The keys of a source are the same in both.
    """
    prefs = prefs or {}
    if "sources" in prefs:
        return [
            source for source in prefs["sources"]
            if source.get("resource") == "electricity" and source.get("type") == "production"
        ]
    return [source for source in prefs.get("energy_sources", []) if source.get("type") == "solar"]


async def async_energy_entries(hass: HomeAssistant) -> tuple[list[str], str | None]:
    """The forecast entries of the Energy dashboard's solar sources, and the energy sensor of the first."""
    from homeassistant.components.energy.data import async_get_manager

    manager = await async_get_manager(hass)
    entries: list[str] = []
    produced: str | None = None
    for source in solar_sources(manager.data):
        produced = produced or source.get("stat_energy_from")
        for entry_id in source.get("config_entry_solar_forecast") or []:
            if entry_id not in entries:
                entries.append(entry_id)
    return entries, produced


async def async_read(hass: HomeAssistant, source: str) -> tuple[dict[datetime, float], str | None]:
    """kWh per slot from the chosen source, and the energy sensor of the solar panels; empty on any error."""
    try:
        from homeassistant.components.energy.websocket_api import async_get_energy_platforms

        entries, produced = await async_energy_entries(hass)
        if source == SOLAR_FORECAST_SOLCAST:
            # Solcast removed since it was chosen: the Energy dashboard, as the select shows.
            entries = [e.entry_id for e in hass.config_entries.async_entries(SOLCAST_DOMAIN)] or entries
        elif source != SOLAR_FORECAST_ENERGY:
            return {}, produced
        platforms = await async_get_energy_platforms(hass)
        forecasts = []
        for entry_id in entries:
            entry = hass.config_entries.async_get_entry(entry_id)
            if entry is None or entry.domain not in platforms:
                continue
            forecasts.append(await platforms[entry.domain](hass, entry_id))
        # Out of the event loop: a platform's set can hold years of history (v1.10.3).
        slots = await hass.async_add_executor_job(merge_recent, forecasts, dt_util.utcnow())
        return slots, produced
    except Exception as err:  # noqa: BLE001 - no forecast, never a broken plan
        _LOGGER.debug("Solar forecast not available: %s", err)
        return {}, None


async def async_energy_solar_power(hass: HomeAssistant) -> list[str]:
    """The power sensors (stat_rate) of the Energy dashboard's solar sources,
    leaving out this integration's own (a battery's own PV is in its AC power
    already). Empty on any error."""
    try:
        from homeassistant.components.energy.data import async_get_manager
        from homeassistant.helpers import entity_registry as er

        from .const import DOMAIN

        manager = await async_get_manager(hass)
        registry = er.async_get(hass)
        found: list[str] = []
        for source in solar_sources(manager.data):
            rate = source.get("stat_rate")
            if not rate or rate in found:
                continue
            entry = registry.async_get(rate)
            if entry is not None and entry.platform == DOMAIN:
                continue
            found.append(rate)
        return found
    except Exception as err:  # noqa: BLE001 - no solar sensor, the house load as before
        _LOGGER.debug("Solar power of the Energy dashboard not available: %s", err)
        return []


POWER_FACTORS = {"W": 1.0, "kW": 1000.0, "MW": 1_000_000.0}


def power_w(hass: HomeAssistant, entity_ids: list[str] | set[str]) -> float:
    """The sum of the power sensors in W; one that is off, unknown or in an
    unknown unit counts as 0 (a micro inverter goes offline at night)."""
    total = 0.0
    for entity_id in entity_ids:
        state = hass.states.get(entity_id)
        if state is None:
            continue
        factor = POWER_FACTORS.get(str(state.attributes.get("unit_of_measurement") or "W"))
        try:
            value = float(state.state)
        except (TypeError, ValueError):
            continue
        if factor is not None and value > 0:
            total += value * factor
    return total


def solcast_installed(hass: HomeAssistant) -> bool:
    return bool(hass.config_entries.async_entries(SOLCAST_DOMAIN))


class Accuracy:
    """The morning forecast of each day next to what was produced, 14 days."""

    def __init__(self) -> None:
        self.days: list[dict[str, Any]] = []      # {"day", "forecast", "produced"}
        self._today: dict[str, Any] | None = None  # {"day", "forecast", "start", "last"}

    def sample(self, now: datetime, forecast_today: float | None, produced_kwh: float | None) -> None:
        """One evaluation: keep the morning forecast and follow the energy counter."""
        local = dt_util.as_local(now)
        day = local.date().isoformat()
        if self._today is not None and self._today["day"] != day:
            self._close()
        if self._today is None:
            self._today = {"day": day, "forecast": None, "start": produced_kwh, "last": produced_kwh}
        if self._today["forecast"] is None and local.hour >= MORNING_HOUR and forecast_today is not None:
            self._today["forecast"] = round(forecast_today, 3)
        if produced_kwh is not None:
            if self._today["start"] is None or produced_kwh < (self._today["last"] or 0.0):
                # First reading, or the counter was reset: count from here.
                self._today["start"] = produced_kwh
            self._today["last"] = produced_kwh

    def _close(self) -> None:
        t = self._today
        self._today = None
        if not t or t["forecast"] is None or t["start"] is None or t["last"] is None:
            return
        self.days.append({"day": t["day"], "forecast": t["forecast"], "produced": round(t["last"] - t["start"], 3)})
        self.days = self.days[-ACCURACY_DAYS:]

    def summary(self) -> dict[str, Any]:
        days = [d for d in self.days if d["forecast"] is not None]
        forecast = sum(d["forecast"] for d in days)
        produced = sum(d["produced"] for d in days)
        return {
            "accuracy_days": len(days),
            "produced_to_forecast": round(produced / forecast, 2) if forecast > 0 else None,
            "mean_error_kwh": round(sum(abs(d["produced"] - d["forecast"]) for d in days) / len(days), 2)
            if days else None,
        }

    def to_dict(self) -> dict[str, Any]:
        return {"days": self.days, "today": self._today}

    def load(self, data: dict[str, Any] | None) -> None:
        data = data or {}
        self.days = [d for d in data.get("days") or [] if isinstance(d, dict)][-ACCURACY_DAYS:]
        today = data.get("today")
        self._today = today if isinstance(today, dict) else None


class SolarForecast:
    """The forecast of one Price Control: what it read last, and how good it has been."""

    def __init__(self) -> None:
        self.slots: dict[datetime, float] = {}
        self.source: str | None = None
        self.status = STATUS_OFF
        self.produced_entity: str | None = None
        self.accuracy = Accuracy()

    async def async_update(self, hass: HomeAssistant, source: str) -> None:
        self.source = source
        self.slots, self.produced_entity = await async_read(hass, source)
        self.status = STATUS_OK if self.slots else STATUS_NO_FORECAST
        now = dt_util.now()
        produced = None
        if self.produced_entity:
            state = hass.states.get(self.produced_entity)
            try:
                produced = float(state.state) if state is not None else None
            except (TypeError, ValueError):
                produced = None
        self.accuracy.sample(now, self.today_kwh(now) if self.slots else None, produced)

    def off(self) -> None:
        self.slots = {}
        self.status = STATUS_OFF

    def for_periods(self, starts_ends: list[tuple[datetime, datetime]]) -> list[float] | None:
        """kWh per period, or None without a forecast."""
        if not self.slots:
            return None
        return per_period(self.slots, starts_ends)

    def today_kwh(self, now: datetime) -> float:
        return day_total(self.slots, dt_util.as_local(now).date())

    def remaining_kwh(self, now: datetime) -> float:
        today = dt_util.as_local(now).date()
        keys = sorted(self.slots)
        length = min(((b - a).total_seconds() for a, b in zip(keys, keys[1:]) if b > a), default=3600.0)
        total = 0.0
        for key in keys:
            if dt_util.as_local(key).date() != today:
                continue
            end = key + timedelta(seconds=length)
            if end <= now:
                continue
            share = (end - max(now, key)).total_seconds() / length
            total += self.slots[key] * share
        return total

    def attributes(self, now: datetime) -> dict[str, Any]:
        today = dt_util.as_local(now).date()
        return {
            "source": self.source,
            "forecast_status": self.status,
            "today_kwh": round(self.today_kwh(now), 2) if self.slots else None,
            "tomorrow_kwh": round(day_total(self.slots, today + timedelta(days=1)), 2) if self.slots else None,
            "forecast": [
                {"start": moment.isoformat(), "kwh": round(kwh, 3)}
                for moment, kwh in sorted(self.slots.items())
                if dt_util.as_local(moment).date() >= today
            ],
            "produced_entity": self.produced_entity,
            **self.accuracy.summary(),
        }
