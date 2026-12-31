"""What the control costs, per day, in money (v1.9.4).

One figure that can be compared from day to day and from setting to setting:
the part of the grid exchange the battery could have avoided, the relay
switches, and the conversion loss while the converter is on. What no control
could have changed (a demand above the battery's power, an empty or full
battery, a mode that does not balance) is kept apart.

Measured, never steering:

- the grid on every meter sample, against what the battery could still have
  given or taken at that moment;
- the relay from the device's own AC state (`acStatus`: 0 off, 1 and 2 on
  in one or the other direction): a close, an open, and a flip of direction
  with the relay closed;
- the conversion loss from the battery's own AC and DC power, above the
  draw at rest;
- after a stop of its own, how long until the demand in that direction
  comes back, by hour of the day;
- how long a demand from standstill stays past the start threshold, by size;
- a grid reading of one second far off its neighbours just after the battery
  stopped.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime
from typing import Any

from .running import RunningTotal

# The device's AC state: 0 off (relay open), 1 and 2 on, one per direction.
AC_STATUS_OFF = 0
# Draw at rest, measured with the relay open; the loss above it counts.
REST_DRAW_W = 5.0
# The share of the running time within this distance of the buffer.
WITHIN_W = 20.0
# A meter sample stands for at most this long; a longer gap is not bridged.
SAMPLE_MAX_S = 5.0
POLL_MAX_S = 60.0
# How long until the demand comes back after a stop of its own.
RETURN_BINS = ((60, "<1 min"), (300, "1-5 min"), (900, "5-15 min"), (3000, "15-50 min"))
RETURN_LAST = ">50 min"
# A demand from standstill: how long it stayed past the start threshold.
EPISODE_SIZES = ((150, "<150 W"), (300, "150-300 W"))
EPISODE_SIZE_LAST = ">300 W"
EPISODE_TIMES = ((10, "<10 s"), (30, "10-30 s"), (120, "30-120 s"))
EPISODE_TIME_LAST = ">120 s"
EPISODE_STARTED = "started"
# One grid reading at least this far off both neighbours, within this long
# after the limits went to 0.
SPIKE_MIN_W = 1000.0
SPIKE_AFTER_STOP_S = 20.0


def _bin(value: float, bins: tuple[tuple[float, str], ...], last: str) -> str:
    for edge, name in bins:
        if value < edge:
            return name
    return last


def _return_names() -> list[str]:
    return [name for _, name in RETURN_BINS] + [RETURN_LAST]


@dataclass
class CostDay:
    """One day of control cost."""

    day: str
    price_sum: float = 0.0          # price × seconds, for the average
    priced_seconds: float = 0.0
    fixed_seconds: float = 0.0      # seconds priced with the fixed price
    avoidable_import_wh: float = 0.0
    avoidable_export_wh: float = 0.0
    out_of_reach_import_wh: float = 0.0
    out_of_reach_export_wh: float = 0.0
    grid_eur: float = 0.0
    # The same grid share per regime (v1.9.8): with net metering an exported
    # kWh earns the import price, so only import counts; without it the
    # export earns its own price, and the difference to import counts.
    grid_eur_net_metering: float = 0.0
    grid_eur_no_net_metering: float = 0.0
    out_of_reach_eur: float = 0.0
    closes: int = 0
    opens: int = 0
    flips: int = 0
    relay_eur: float = 0.0
    on_seconds: float = 0.0
    loss_wh: float = 0.0
    loss_eur: float = 0.0
    running_seconds: float = 0.0
    within_seconds: float = 0.0
    stop_spikes: int = 0
    floor_drops: int = 0
    # Without a valid meter reading (v1.9.10): how often, and for how long.
    meter_holds: int = 0
    meter_out_s: float = 0.0
    # Back within the quiet time, nothing written (v1.9.12).
    meter_quiet: int = 0
    # In a battery cluster: missed a poll and kept its role (v1.9.13).
    member_quiet: int = 0
    # Battery polls without the device's AC state (v1.9.14): the relay that
    # day is unknown, not 0. Loss and time on come from the power instead.
    relay_unreported: int = 0

    @property
    def control_error(self) -> float:
        return self.grid_eur + self.relay_eur + self.loss_eur

    def summary(self) -> dict[str, Any]:
        unknown = self.relay_unreported > 0
        out = {
            "day": self.day,
            "control_error": round(self.control_error, 3),
            "grid": round(self.grid_eur, 3),
            "grid_net_metering": round(self.grid_eur_net_metering, 3),
            "grid_no_net_metering": round(self.grid_eur_no_net_metering, 3),
            "relay": round(self.relay_eur, 3),
            "loss": round(self.loss_eur, 3),
            "out_of_reach": round(self.out_of_reach_eur, 3),
            "total": round(self.control_error + self.out_of_reach_eur, 3),
            "avoidable_import_wh": round(self.avoidable_import_wh, 1),
            "avoidable_export_wh": round(self.avoidable_export_wh, 1),
            "out_of_reach_import_wh": round(self.out_of_reach_import_wh, 1),
            "out_of_reach_export_wh": round(self.out_of_reach_export_wh, 1),
            "relay_closes": self.closes,
            "relay_opens": self.opens,
            "relay_flips": self.flips,
            "converter_on_h": round(self.on_seconds / 3600, 2),
            "loss_wh": round(self.loss_wh, 1),
            "within_20w": (
                round(self.within_seconds / self.running_seconds, 3) if self.running_seconds else None
            ),
            "average_price": round(self.price_sum / self.priced_seconds, 4) if self.priced_seconds else None,
            "fixed_price_share": (
                round(self.fixed_seconds / self.priced_seconds, 3) if self.priced_seconds else None
            ),
            "stop_spikes": self.stop_spikes,
            "floor_drops": self.floor_drops,
            "meter_holds": self.meter_holds,
            "meter_out_s": round(self.meter_out_s, 1),
            "meter_quiet": self.meter_quiet,
            "member_quiet": self.member_quiet,
        }
        if unknown:
            # Without acStatus no relay is counted: unknown, never 0 (v1.9.14).
            for key in ("relay_closes", "relay_opens", "relay_flips", "relay"):
                out[key] = None
            out["relay_note"] = "the device no longer reports its AC state"
        return out

    def to_dict(self) -> dict[str, Any]:
        return dict(self.__dict__)

    @classmethod
    def from_dict(cls, data: Any) -> CostDay | None:
        if not isinstance(data, dict) or not isinstance(data.get("day"), str):
            return None
        out = cls(data["day"])
        for key, default in cls(data["day"]).__dict__.items():
            if key == "day":
                continue
            value = data.get(key, default)
            if isinstance(value, (int, float)) and not isinstance(value, bool):
                setattr(out, key, type(default)(value))
        return out


@dataclass
class ControlCost:
    """The control cost of one battery, fed by its controller."""

    today: CostDay | None = None
    yesterday: dict[str, Any] | None = None
    closes_total: int = 0
    flips_total: int = 0
    stop_spikes_total: int = 0
    floor_drops_total: int = 0
    returns: dict[str, dict[str, int]] = field(default_factory=dict)        # hour -> bin -> count
    episodes: dict[str, dict[str, int]] = field(default_factory=dict)       # size -> time -> count
    # The control cost since the start (v1.10.3): the sensor shows it running.
    running: RunningTotal = field(default_factory=RunningTotal)

    # Transient: not stored.
    _grid_at: datetime | None = None
    _poll_at: datetime | None = None
    _status: int | None = None
    _stopped: dict[str, datetime] = field(default_factory=dict)
    _zero_at: datetime | None = None
    _grids: list[tuple[datetime, float]] = field(default_factory=list)

    def _day(self, today: str) -> CostDay:
        day = self.today
        if day is None or day.day != today:
            if day is not None:
                self.yesterday = day.summary()
                self.running.close(day.day, day.control_error)
            day = self.today = CostDay(today)
            self.running.start(today)
        return day

    # ── The grid, on every meter sample ──────────────────────────────

    def grid_sample(
        self,
        now: datetime,
        today: str,
        grid_w: float,
        battery_w: float,
        room_discharge_w: float,
        room_charge_w: float,
        balancing: bool,
        price: float,
        fixed_price: bool,
        export_price: float | None = None,
    ) -> None:
        """One meter sample: what went over the grid, and what the battery could have taken.

        `battery_w` is positive discharging. `room_discharge_w` and
        `room_charge_w` are what the battery could still have given or taken
        at this moment (0 when it may not, or when it is empty or full).
        `balancing` is False outside the smart modes: then nothing is the
        control's doing.
        """
        day = self._day(today)
        last, self._grid_at = self._grid_at, now
        self._spike(now, grid_w)
        if last is None:
            return
        seconds = (now - last).total_seconds()
        if not 0 < seconds <= SAMPLE_MAX_S:
            return
        day.price_sum += price * seconds
        day.priced_seconds += seconds
        if fixed_price:
            day.fixed_seconds += seconds
        imp = max(0.0, grid_w)
        exp = max(0.0, -grid_w)
        if balancing:
            # Import: charging from the grid is the control's, and so is what a
            # discharge could still have covered. Export: what the battery gave
            # beyond the house, and what a charge could still have taken.
            avoid_imp = min(imp, max(0.0, -battery_w) + max(0.0, room_discharge_w))
            avoid_exp = min(exp, max(0.0, battery_w) + max(0.0, room_charge_w))
        else:
            avoid_imp = avoid_exp = 0.0
        hours = seconds / 3600.0
        day.avoidable_import_wh += avoid_imp * hours
        day.avoidable_export_wh += avoid_exp * hours
        day.out_of_reach_import_wh += (imp - avoid_imp) * hours
        day.out_of_reach_export_wh += (exp - avoid_exp) * hours
        # Export counts at the import price as well: a mistake of the control,
        # and in money from the end of net metering on.
        day.grid_eur += (avoid_imp + avoid_exp) * hours / 1000.0 * price
        # Per regime (v1.9.8): `export_price` is what an exported kWh earns
        # without net metering; unknown, it earns nothing.
        export_value = export_price if export_price is not None else 0.0
        day.grid_eur_net_metering += avoid_imp * hours / 1000.0 * price
        day.grid_eur_no_net_metering += (
            avoid_imp * price + avoid_exp * max(0.0, price - export_value)
        ) * hours / 1000.0
        day.out_of_reach_eur += (imp - avoid_imp + exp - avoid_exp) * hours / 1000.0 * price

    def tracking_sample(self, seconds: float, error_w: float | None) -> None:
        """The time a direction is balanced, and how much of it within 20 W."""
        if error_w is None or self.today is None or not 0 < seconds <= SAMPLE_MAX_S:
            return
        self.today.running_seconds += seconds
        if abs(error_w) <= WITHIN_W:
            self.today.within_seconds += seconds

    # ── The relay and the loss, on every battery poll ────────────────

    def battery_sample(
        self,
        now: datetime,
        today: str,
        ac_status: int | None,
        ac_w: float,
        dc_w: float | None,
        relay_cost: float,
        price: float,
        balancing: bool = True,
        at_floor: bool = False,
    ) -> None:
        """One battery poll: a relay close, open or flip, and the conversion loss.

        `balancing` is False outside the smart modes (v1.9.5): a relay close
        and the loss there are not the control's, and count as out of reach.
        `at_floor` says the own limit still stands at the run floor: the relay
        opening then is the device switching itself off (floor_drops).
        """
        day = self._day(today)
        last, self._poll_at = self._poll_at, now
        previous, self._status = self._status, ac_status
        if ac_status is None:
            # Firmware without acStatus (v1.9.14): no relay is counted, and the
            # converter counts as on while the battery reports AC power.
            day.relay_unreported += 1
        if ac_status is not None and previous is not None and ac_status != previous:
            if previous == AC_STATUS_OFF:
                day.closes += 1
                self.closes_total += 1
                if balancing:
                    day.relay_eur += relay_cost
                else:
                    day.out_of_reach_eur += relay_cost
            elif ac_status == AC_STATUS_OFF:
                day.opens += 1
                if at_floor:
                    day.floor_drops += 1
                    self.floor_drops_total += 1
            else:
                day.flips += 1
                self.flips_total += 1
        on = ac_w != 0 if ac_status is None else ac_status != AC_STATUS_OFF
        if last is None or not on:
            return
        seconds = (now - last).total_seconds()
        if not 0 < seconds <= POLL_MAX_S:
            return
        day.on_seconds += seconds
        if dc_w is None:
            return
        # Discharging the pack gives more than the AC side shows; charging,
        # the AC side takes more than reaches the pack.
        loss = (dc_w - ac_w) if ac_w >= 0 else (-ac_w - max(0.0, -dc_w))
        extra = max(0.0, loss - REST_DRAW_W)
        wh = extra * seconds / 3600.0
        day.loss_wh += wh
        if balancing:
            day.loss_eur += wh / 1000.0 * price
        else:
            day.out_of_reach_eur += wh / 1000.0 * price

    # ── Without a meter (v1.9.10) ────────────────────────────────────

    def on_meter_lost(self, today: str) -> None:
        """The meter the loops steer on has no valid reading: one episode."""
        self._day(today).meter_holds += 1

    def on_meter_quiet(self, today: str) -> None:
        """A valid reading again within the quiet time: nothing was written (v1.9.12)."""
        self._day(today).meter_quiet += 1

    def on_member_quiet(self, today: str) -> None:
        """In a battery cluster, a missed poll that kept the role: nothing written (v1.9.13)."""
        self._day(today).member_quiet += 1

    def on_meter_back(self, today: str, seconds: float) -> None:
        """A valid reading again after `seconds` without one."""
        if seconds > 0:
            self._day(today).meter_out_s += seconds

    # ── Stops, returns and episodes ──────────────────────────────────

    def on_limits_zero(self, now: datetime) -> None:
        """Both limits written to 0: a stop, after which a meter spike is looked for."""
        self._zero_at = now

    def on_own_stop(self, now: datetime, direction: str) -> None:
        self._stopped[direction] = now

    def on_demand_begins(self, now: datetime, direction: str, hour: int) -> None:
        """The demand asks for `direction` again: how long after a stop of its own."""
        since = self._stopped.pop(direction, None)
        if since is None:
            return
        name = _bin((now - since).total_seconds(), RETURN_BINS, RETURN_LAST)
        bins = self.returns.setdefault(str(hour), {})
        bins[name] = bins.get(name, 0) + 1

    def on_demand_episode(self, seconds: float, peak_w: float, started: bool) -> None:
        """A demand from standstill ended: it fell back, or the battery started."""
        size = _bin(peak_w, EPISODE_SIZES, EPISODE_SIZE_LAST)
        time = EPISODE_STARTED if started else _bin(seconds, EPISODE_TIMES, EPISODE_TIME_LAST)
        bins = self.episodes.setdefault(size, {})
        bins[time] = bins.get(time, 0) + 1

    def _spike(self, now: datetime, grid_w: float) -> None:
        """A single reading far off both neighbours, just after a stop (meter artefact)."""
        self._grids.append((now, grid_w))
        if len(self._grids) > 3:
            del self._grids[0]
        if len(self._grids) < 3 or self._zero_at is None:
            return
        (_, before), (moment, middle), (_, after) = self._grids
        if not 0 <= (moment - self._zero_at).total_seconds() <= SPIKE_AFTER_STOP_S:
            return
        if abs(middle - before) >= SPIKE_MIN_W and abs(middle - after) >= SPIKE_MIN_W:
            self.stop_spikes_total += 1
            if self.today is not None:
                self.today.stop_spikes += 1
            self._zero_at = None

    # ── Reading ──────────────────────────────────────────────────────

    @property
    def today_value(self) -> float | None:
        return None if self.today is None else round(self.today.control_error, 3) + 0.0

    @property
    def value(self) -> float | None:
        """The control cost since the start (v1.10.3; today's until then)."""
        if self.today is None and self.running.since is None:
            return None
        return self.running.total(self.today_value or 0.0)

    def reset(self, day: str) -> None:
        """Reset economics (v1.10.3): the running total starts afresh; today's
        diagnostics stay, its control cost so far is left out."""
        today = self.today_value
        self.running.reset(day, today or 0.0, self.today.day if self.today is not None else day)

    def periods(self) -> dict[str, Any]:
        """Today, this month and the start of the running total (v1.10.3)."""
        day = self.today.day if self.today is not None else None
        today = self.today_value
        # Since a Reset economics today: only what came after it.
        shown = None if today is None else round(self.running.today(today), 3) + 0.0
        return {"today": shown, "this_month": self.running.this_month(day, today or 0.0),
                "since": self.running.since}

    def returns_total(self) -> dict[str, int]:
        out = {name: 0 for name in _return_names()}
        for bins in self.returns.values():
            for name, count in bins.items():
                out[name] = out.get(name, 0) + count
        return out

    def attributes(self) -> dict[str, Any]:
        today = self.today.summary() if self.today is not None else None
        return {
            **(today or {}),
            "relay_closes_total": self.closes_total,
            "relay_flips_total": self.flips_total,
            "stop_spikes_total": self.stop_spikes_total,
            "floor_drops_total": self.floor_drops_total,
            "returns_after_stop": self.returns_total(),
            "returns_by_hour": {hour: dict(bins) for hour, bins in sorted(self.returns.items(), key=lambda kv: int(kv[0]))},
            "demand_episodes": {size: dict(bins) for size, bins in self.episodes.items()},
            "yesterday": self.yesterday,
            **self.periods(),
        }

    # ── Storage ──────────────────────────────────────────────────────

    def to_dict(self) -> dict[str, Any]:
        return {
            "today": self.today.to_dict() if self.today is not None else None,
            "yesterday": self.yesterday,
            "closes_total": self.closes_total,
            "flips_total": self.flips_total,
            "stop_spikes_total": self.stop_spikes_total,
            "floor_drops_total": self.floor_drops_total,
            "returns": self.returns,
            "episodes": self.episodes,
            "running": self.running.to_dict(),
        }

    def load(self, data: Any) -> None:
        if not isinstance(data, dict):
            return
        self.today = CostDay.from_dict(data.get("today"))
        yesterday = data.get("yesterday")
        self.yesterday = yesterday if isinstance(yesterday, dict) else None
        for key in ("closes_total", "flips_total", "stop_spikes_total", "floor_drops_total"):
            try:
                setattr(self, key, int(data.get(key) or 0))
            except (TypeError, ValueError):
                setattr(self, key, 0)
        self.returns = _counts(data.get("returns"))
        self.episodes = _counts(data.get("episodes"))
        # Until v1.10.2 only today and yesterday were kept: the total starts with yesterday.
        if isinstance(data.get("running"), dict):
            self.running = RunningTotal()
            self.running.load(data["running"])
        else:
            self.running = RunningTotal.from_yesterday(self.yesterday, "control_error")
            if self.today is not None:
                self.running.start(self.today.day)


def _counts(value: Any) -> dict[str, dict[str, int]]:
    if not isinstance(value, dict):
        return {}
    out: dict[str, dict[str, int]] = {}
    for outer, inner in value.items():
        if isinstance(inner, dict):
            out[str(outer)] = {
                str(k): int(v) for k, v in inner.items()
                if isinstance(v, (int, float)) and not isinstance(v, bool)
            }
    return out
