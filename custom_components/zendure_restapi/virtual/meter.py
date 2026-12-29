"""The virtual P1 meter of a virtual cluster (v1.7.1).

    house load    = real grid + AC power of the real battery
    virtual grid  = house load x Load factor - what the clones deliver

The real grid is the reading the real battery steers on, through its own
meter source; every sample that battery's trim loop gets is a sample here.
The real battery's power comes from its last poll, so for up to one poll
after the real battery changes its power the house load is off by that
change: it is the real battery's own step, not the house.

How often that happens is counted (v1.8.7): a jump of the house load of at
least PHANTOM_MIN_W while the real battery's reading stayed the same, that a
new reading of the battery takes back within PHANTOM_S, is a phantom peak, not
the house. The count and its energy are attributes of the house load.

The meter offers what the controller reads from an external meter — data,
updated_at, listeners — and is attached to every clone as its external
meter. It reads; it never writes anything.

It also keeps the books of the cluster (v1.10.1): what the copies together
charged and discharged against the virtual grid, at the prices of the
cluster's own Price Control, else at Cost price. One set for the group, not
one per copy: copies that run at the same time share one grid, and each
would count the whole import or export as its own.
"""

from __future__ import annotations

import logging
from collections.abc import Callable
from datetime import datetime
from typing import Any

from homeassistant.core import callback
from homeassistant.util import dt as dt_util

from ..const import EXTERNAL_STATUS_LIVE, EXTERNAL_STATUS_STALE, METER_FALLBACK_AGE
from ..economics import SOURCE_COST_PRICE, SOURCE_PRICE_CONTROL, Economics

_LOGGER = logging.getLogger(__name__)

PHANTOM_MIN_W = 300         # a jump of the house load at least this large ...
PHANTOM_S = 15.0            # ... taken back by the battery's next reading within this
PHANTOM_BACK = 0.3          # back within this share of the jump


class VirtualMeter:
    """House load of the real installation, minus the clones."""

    kind = "virtual"
    host = "virtual P1"

    def __init__(
        self,
        source: Any,
        clones: Callable[[], list[Any]],
        factor: Callable[[], float],
    ) -> None:
        self.hass = source.coordinator.hass
        self._source = source            # the real battery's controller
        self._clones = clones            # the VirtualDevices
        self._factor = factor
        self.data: dict[str, Any] = {}
        self.updated_at: datetime | None = None
        self.entry_id: str | None = None
        self.telegrams = 0
        self.house: float | None = None
        self.real_grid: float | None = None
        self._listeners: list[Callable[[], None]] = []
        self._unsubs: list[Callable[[], None]] = []
        self._subscribed: tuple[Any, Any] = (None, None)
        # Phantom peaks (v1.8.7): a jump the battery's next reading takes back.
        self.phantom = {"day": None, "today": 0, "total": 0, "wh_today": 0.0}
        self._candidate: dict[str, Any] | None = None
        self._last: tuple[datetime, float, float] | None = None   # time, house, battery
        # Energy through the virtual P1 since this start (v1.10.1); the
        # sensors add what they restored from before.
        self.energy = {"imported": 0.0, "exported": 0.0}
        self._energy_at: datetime | None = None
        # The books of the cluster (v1.10.1); prices and Cost price set by the cluster.
        self.economics = Economics()
        self.prices: Callable[[], Any] | None = None
        self.cost_price: Callable[[], float] | None = None
        self._books_at: datetime | None = None

    # ── What the controller reads ───────────────────────────────────────

    @callback
    def async_add_listener(self, listener: Callable[[], None]) -> Callable[[], None]:
        self._listeners.append(listener)

        @callback
        def _remove() -> None:
            if listener in self._listeners:
                self._listeners.remove(listener)

        return _remove

    def recent_power(self, max_age: float) -> Any:
        if self.updated_at is None:
            return None
        if (dt_util.utcnow() - self.updated_at).total_seconds() > max_age:
            return None
        return self.data.get("power")

    @property
    def status(self) -> str:
        return EXTERNAL_STATUS_LIVE if self.recent_power(METER_FALLBACK_AGE) is not None else EXTERNAL_STATUS_STALE

    @property
    def label(self) -> str:
        return "Virtual P1"

    @property
    def update_interval(self) -> float | None:
        return None

    def telegram_age(self) -> float | None:
        if self.updated_at is None:
            return None
        return round((dt_util.utcnow() - self.updated_at).total_seconds(), 1)

    # ── Following the real meter ────────────────────────────────────────

    @callback
    def async_link(self) -> None:
        """Subscribe to the meters the real battery reads; again whenever they change."""
        meters = (self._source.meter, self._source.external)
        if meters == self._subscribed:
            return
        self.async_unlink()
        self._subscribed = meters
        zendure, external = meters
        if zendure is not None:
            self._unsubs.append(zendure.async_add_listener(lambda: self._on_real("zendure")))
        if external is not None:
            self._unsubs.append(external.async_add_listener(lambda: self._on_real("external")))

    @callback
    def async_unlink(self) -> None:
        for unsub in self._unsubs:
            unsub()
        self._unsubs.clear()
        self._subscribed = (None, None)

    @callback
    def async_stop(self) -> None:
        self.async_unlink()
        self._listeners.clear()

    @callback
    def _on_real(self, source: str) -> None:
        # Only the samples the real battery acts on: one per telegram, never two.
        grid, used = self._source._meter_reading()
        if used != source:
            return
        self.sample(grid)

    @callback
    def sample(self, grid: float | None) -> None:
        if grid is None:
            return
        data = self._source.coordinator.data or {}
        battery = self._source._battery_power(data) if data else 0.0
        house = float(grid) + float(battery)
        delivered = 0.0
        for device in self._clones():
            device.step()
            delivered += device.power
        virtual = house * self._factor() - delivered
        now = dt_util.utcnow()
        self._integrate(now, virtual)
        self._book(now, delivered, virtual)
        self._phantom(now, house, float(battery))
        self.real_grid = float(grid)
        self.house = house
        self.data = {"power": round(virtual, 1), "house": round(house, 1), "real_grid": round(float(grid), 1)}
        self.updated_at = dt_util.utcnow()
        self.telegrams += 1
        for listener in list(self._listeners):
            listener()

    def _integrate(self, now: datetime, power: float) -> None:
        """kWh imported and exported at the virtual P1, sample by sample (v1.10.1)."""
        last, self._energy_at = self._energy_at, now
        if last is None:
            return
        seconds = (now - last).total_seconds()
        if not 0 < seconds <= 30:
            return
        kwh = abs(power) * seconds / 3_600_000
        self.energy["imported" if power > 0 else "exported"] += kwh

    def _book(self, now: datetime, delivered: float, grid: float) -> None:
        """One stretch of the cluster's books (v1.10.1): the copies together against the virtual grid."""
        last, self._books_at = self._books_at, now
        if last is None:
            return
        seconds = (now - last).total_seconds()
        if not 0 < seconds <= 30:
            return
        prices = self.prices() if self.prices is not None else None
        if prices is not None:
            imp, exp, source = prices.import_price, prices.export_value, SOURCE_PRICE_CONTROL
            eta, wear = prices.eta_discharge, prices.wear
        elif self.cost_price is not None:
            imp = exp = float(self.cost_price())
            source, eta, wear = SOURCE_COST_PRICE, 0.95, 0.0
        else:
            return
        kwh = abs(delivered) * seconds / 3_600_000
        ac_out = kwh if delivered > 0 else 0.0
        ac_in = kwh if delivered < 0 else 0.0
        day = dt_util.as_local(now).date().isoformat()
        self.economics.sample(day, seconds, ac_in, ac_out, None, None, grid, False, imp, exp, source, eta, wear)

    def _phantom(self, now: datetime, house: float, battery: float) -> None:
        """Count a jump of the house load that the battery's next reading takes back."""
        day = dt_util.as_local(now).date().isoformat()
        if self.phantom["day"] != day:
            self.phantom.update(day=day, today=0, wh_today=0.0)
        last, self._last = self._last, (now, house, battery)
        candidate = self._candidate
        if candidate is not None:
            age = (now - candidate["at"]).total_seconds()
            if age > PHANTOM_S:
                self._candidate = candidate = None
            elif battery != candidate["battery"]:
                if abs(house - candidate["before"]) <= PHANTOM_BACK * abs(candidate["jump"]):
                    self.phantom["today"] += 1
                    self.phantom["total"] += 1
                    self.phantom["wh_today"] += abs(candidate["jump"]) * age / 3600
                self._candidate = candidate = None
        if last is None or candidate is not None:
            return
        jump = house - last[1]
        if abs(jump) >= PHANTOM_MIN_W and battery == last[2]:
            self._candidate = {"at": now, "before": last[1], "jump": jump, "battery": battery}

    def phantom_summary(self) -> dict[str, Any]:
        return {
            "phantom_peaks_today": self.phantom["today"],
            "phantom_peaks": self.phantom["total"],
            "phantom_wh_today": round(self.phantom["wh_today"], 1),
        }

    def diagnostics(self) -> dict[str, Any]:
        return {"type": self.kind, "status": self.status, "telegrams": self.telegrams, **self.data,
                **self.phantom_summary()}
