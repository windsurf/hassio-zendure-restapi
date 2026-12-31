"""A Zendure battery as a member of the battery cluster (v1.7.0).

The one place where cluster/ meets this integration: it reads the battery's
controller and coordinator into a `Reading`, and turns a role into the
controller's settings view. Nothing in cluster/ knows it is talking to Zendure.
"""

from __future__ import annotations

from typing import Any

from homeassistant.util import dt as dt_util

from .const import (
    CONF_MAX_SHARE,
    CONF_PHASE,
    CONF_PRIORITY,
    DEFAULT_PRIORITY,
    METER_QUIET_EXTRA_S,
    MEMBER_QUIET_MARGIN_S,
    MEMBER_QUIET_POLLS,
    OPT_TAKE_PART,
    PACK_PREFIX,
)
from .controller import ZendureController, _as_int, _below_floor, _soc_bounds, _soc_percent
from .cluster.contract import NONE, ROLE_PRIMARY, Reading
from .registry import pack_model
from .settings import SettingsView, ZendureSettings


def phase_number(value: Any) -> int:
    """'L2' or 2 to 2; anything else to 1. A label: no decision uses it."""
    text = str(value or "").upper().lstrip("L")
    return int(text) if text in ("1", "2", "3") else 1


class ZendureMember:
    """One battery entry under the cluster."""

    def __init__(
        self,
        key: str,
        name: str,
        data: dict[str, Any],
        controller: ZendureController,
        view: SettingsView,
        own: ZendureSettings,
    ) -> None:
        self.key = key
        self.name = name
        self.data = dict(data)
        self.phase = phase_number(data.get(CONF_PHASE))
        self.priority = int(data.get(CONF_PRIORITY) or DEFAULT_PRIORITY)
        self.max_share = int(data.get(CONF_MAX_SHARE) or 0)
        self.controller = controller
        self.view = view
        self.own = own
        # In a quiet spell now (v1.9.13): counted once per spell.
        self._quiet = False

    # ── Joining and leaving ──────────────────────────────────────────────

    def join(self, group: ZendureSettings, group_name: str, start_check: Any,
             group_entry_id: str | None = None) -> None:
        self.view.group = group
        self.view.group_name = group_name
        self.view.group_entry_id = group_entry_id
        self.view.max_share = self.max_share
        # Standby until the first decision: never steer on a role not yet given.
        self.view.role = "standby"
        self.controller.start_check = lambda direction: start_check(self.key, direction)

    def leave(self) -> None:
        self.controller.house_group = None
        self.view.group = None
        self.view.group_name = None
        self.view.group_entry_id = None
        self.view.role = None
        self.view.max_share = 0
        self.controller.start_check = None
        self.controller.follow_direction = NONE
        self.controller.follow_limit = 0

    def house_from(self, members: list["ZendureMember"]) -> None:
        """Measure the house as the cluster sees it (v1.10.0): while this battery
        takes part, the grid plus every member taking part plus their solar
        sensors; on its own otherwise. Each member then keeps the same profile:
        the house's."""
        def group(_controller: Any) -> tuple[float, list[str]]:
            if not self.taking_part():
                return 0.0, []
            others, solar = 0.0, []
            for other in members:
                if other is self or not other.taking_part():
                    continue
                c = other.controller
                data = c.coordinator.data or {}
                if data and not c._unloaded:
                    others += float(c._battery_power(data))
                solar.extend(c.solar_entities)
            return others, solar

        self.controller.house_group = group

    # ── The contract ─────────────────────────────────────────────────────

    def taking_part(self) -> bool:
        return self.own.get_bool(OPT_TAKE_PART)

    def quiet_s(self) -> float:
        """How long after its last answer a battery that misses polls stays in (v1.9.13)."""
        interval = getattr(self.controller.coordinator, "update_interval", None)
        try:
            seconds = float(interval.total_seconds()) if interval else 0.0
        except (AttributeError, TypeError, ValueError):
            seconds = 0.0
        return MEMBER_QUIET_POLLS * max(seconds, 1.0) + MEMBER_QUIET_MARGIN_S

    def _is_quiet(self) -> bool:
        """The last poll failed, but the last answer is younger than quiet_s (v1.9.13).

        One timeout no longer takes the battery out of the distribution: that
        sent it to standby (a stop, the relay open, a cold start afterwards)
        and, for the primary, handed the lead to another battery and stopped
        the secondaries.
        """
        co = self.controller.coordinator
        if co.last_update_success is not False:
            return False
        at = getattr(co, "updated_at", None)
        if at is None:
            return False
        age = (dt_util.utcnow() - at).total_seconds()
        return 0 <= age < self.quiet_s()

    def reading(self) -> Reading:
        c = self.controller
        data = c.coordinator.data or {}
        quiet = self._is_quiet()
        if quiet and not self._quiet:
            c.measure.control.on_member_quiet(dt_util.now().date().isoformat())
        self._quiet = quiet
        available = bool(data) and (c.coordinator.last_update_success is not False or quiet) \
            and not c._unloaded and self.taking_part()
        full, empty = _soc_bounds(data) if data else (False, False)
        # Held past the device's flag until minSoc/socSet ± 5 points (v1.7.5).
        full = full or c._full_latch
        empty = empty or c._empty_latch
        capacity = c.measure.usable_capacity
        if not capacity:
            total = 0.0
            for index in range(1, (c.coordinator.pack_count or 0) + 1):
                prefix = f"{PACK_PREFIX}{index}."
                _, kwh = pack_model(data.get(f"{prefix}sn"), data.get(f"{prefix}packType"))
                total += kwh or 0.0
            capacity = total or None
        return Reading(
            key=self.key,
            name=self.name,
            phase=self.phase,
            priority=self.priority,
            available=available,
            power=c._battery_power(data) if data else 0.0,
            charge_limit=_as_int(data.get("inputLimit")) or 0,
            discharge_limit=_as_int(data.get("outputLimit")) or 0,
            charge_cap=c._cap(data, True) if data else 0,
            discharge_cap=c._cap(data, False) if data else 0,
            full=full,
            empty=empty,
            soc=_as_int(data.get("electricLevel")),
            capacity_kwh=capacity,
            response_s=c.measure.response_time,
            waiting_for=c.waiting_for,
            below_floor=_below_floor(data) if data else False,
            floor=_soc_percent(data, "minSoc", 0.1) if data else None,
            quiet=quiet and available,
        )

    def grid(self) -> float | None:
        # The reading the battery's own loops act on, from the meter Meter source picks.
        return self.controller._meter_reading()[0]

    def meter_quiet_for(self) -> float | None:
        """Seconds since the last valid meter reading while still in the quiet time (v1.9.13).

        The same quiet time the battery's own loops keep: the meter's age limit
        plus METER_QUIET_EXTRA_S, counted from the reading itself. None once it
        is over, or when no valid reading is known.
        """
        c = self.controller
        since = getattr(c, "_last_reading_at", None)
        if since is None:
            return None
        lost = (dt_util.utcnow() - since).total_seconds()
        if 0 <= lost < c._meter_quiet_s() + METER_QUIET_EXTRA_S:
            return lost
        return None

    def set_role(self, role: str, direction: str = NONE, limit: int = 0) -> None:
        self.view.role = role
        self.controller.follow_direction = direction
        self.controller.follow_limit = int(limit)

    async def apply(self) -> None:
        await self.controller.async_run()

    @property
    def leading(self) -> bool:
        return self.view.role == ROLE_PRIMARY
