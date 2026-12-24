"""Low demand: stopping, starting and raising (split out of controller.py in v1.8.8).

A direction stops when the demand stays under its stop threshold for Stop
after; it starts again once a demand has lasted Start after, above a start
threshold with a gap; a running limit is raised only after Raise after. The
peaks skipped and followed are counted here. These are methods of
ZendureController; nothing here holds state of its own.
"""

from __future__ import annotations

from datetime import timedelta

import logging
from typing import Any

from homeassistant.util import dt as dt_util

from .const import (
    FOLLOWED_PEAK_S,
    OPT_RAISE_AFTER,
    OPT_SOFT_START_ABOVE,
    OPT_SOFT_START_AFTER,
    RAISE_MARGIN_SHARE,
    RAISE_MARGIN_W,
    RISE_MIN_W,
    START_GAP_MIN_W,
    START_GAP_SHARE,
    CONTROL_MIN_STEP,
    MODE_SMART_CHARGE,
    MODE_SMART_DISCHARGE,
    MODE_SMART_MATCHING,
    OPT_START_CHARGE_AT,
    OPT_START_DISCHARGE_AT,
    OPT_DISCHARGE_BUFFER,
    OPT_MODE_THRESHOLD,
    OPT_OPERATION_MODE,
    OPT_START_AFTER,
    OPT_STOP_AFTER,
    OPT_STOP_CHARGE_BELOW,
    OPT_STOP_DISCHARGE_BELOW,
    OPT_CONCENTRATE_BELOW,
)
from .control_util import _today

# The controller's own logger, so log settings for it keep covering these lines.
_LOGGER = logging.getLogger(__package__ + ".controller")


class LowDemandMixin:
    """Stopping under the threshold, starting after a wait, and raising a running limit."""

    # Defaults for controllers built without __init__ (tests, replays).
    _smart_active = False
    _start_peak = 0.0
    _start_kicked = False
    _start_jump = False
    _start_quiet = False
    _start_low = 0.0
    _smart_mode = None
    _entry_at = None

    # ── Stop below (v1.7.4) ──────────────────────────────────────────────

    def _stop_limit(self, charging: bool) -> int:
        """The demand under which a running direction stops, 0 when off.

        In a battery cluster only the primary runs this loop, and its own demand
        is the cluster's only while it works alone: below Concentrate below. So
        the limit is capped there, and with Concentrate below at 0 it is off.
        """
        limit = max(0, self.settings.get_int(
            OPT_STOP_CHARGE_BELOW if charging else OPT_STOP_DISCHARGE_BELOW
        ))
        group = getattr(self.settings, "group", None)
        if limit > 0 and getattr(self.settings, "coordinated", False) and group is not None:
            limit = min(limit, max(0, group.get_int(OPT_CONCENTRATE_BELOW)))
        return limit

    def _stop_after(self) -> int:
        """Seconds the demand must stay under the limit before a direction stops."""
        return max(0, self.settings.get_int(OPT_STOP_AFTER))

    async def _stop_below(self, data: dict[str, Any], direction: str, raw: float) -> bool:
        """Stop a running direction whose demand stays under its limit; True when stopped.

        The demand is the target before clamp and floor: with the battery
        running the grid sits near zero and says nothing, the target is what the
        battery needs to keep it there. Stopping writes both limits to 0 in one
        request, the state in which the device rests (5 W measured, against
        ~37 W of conversion loss at 145 W). The trim loop is not touched before:
        it follows the low demand until the time is up.
        """
        limit = self._stop_limit(direction == "charge")
        if limit <= 0 or raw >= limit:
            self._below_since = None
            self._below_dir = None
            return False
        now = dt_util.utcnow()
        if self._below_since is None or self._below_dir != direction:
            self._below_since = now
            self._below_dir = direction
        waited = (now - self._below_since).total_seconds()
        after = self._stop_after()
        if waited < after:
            return False
        await self._write_many([("inputLimit", 0), ("outputLimit", 0)], data)
        self._owns_limits = False
        self._last_direction = "none"
        self._trim_direction = None
        self._pending = 0.0
        self._below_since = None
        self._below_dir = None
        self._stopped = direction
        self._stopped_mode = str(self.settings.get(OPT_OPERATION_MODE))
        self._start_since = None
        self._start_dir = None
        self.measure.control.on_own_stop(now, direction)
        self._set_state(
            "tracking",
            f"stopped {direction}: demand {max(0.0, raw):.0f} W under {limit} W for {waited:.0f} s",
        )
        return True

    def _start_after(self) -> int:
        """Seconds the demand must stay past the start threshold before a direction starts."""
        return max(0, self.settings.get_int(OPT_START_AFTER))

    async def _hold_start(
        self,
        grid: float,
        mode: str,
        start_discharge: int,
        start_charge: int,
        allow_discharge: bool,
        allow_charge: bool,
    ) -> bool:
        """Hold back a start until the demand has stayed past its threshold; True while it holds.

        Only called while no direction runs: a running direction is balanced
        until it ends, also under the deadband (v1.9.0, see _apply_smart). The
        wait itself is the Start after clock, kept on every meter sample by
        _tick_start_clock; this hands it the cycle's reading and reads it
        (v1.9.0).
        The threshold of a direction is
        the larger of its start threshold and its stop limit plus a gap
        (v1.7.6, _start_threshold), always (v1.7.4):
        a start below the stop limit would only stop again after Stop after.
        Until then this applied only after a stop of its own, which the
        controller keeps in memory alone, so after a restart of Home Assistant,
        a reload or a mode change the first start came at the start threshold
        and stopped again a minute later. A changed mode or a stop limit set
        back to 0 ends a stop of its own; a start ends it too (_smart_step).
        With the stop limits at 0 and Start after at 0 this holds nothing, and
        the start is exactly as in v1.7.3.
        """
        # Nothing runs here, so nothing is excluded from the wait.
        self._clock_sample(grid, "none", start_discharge, start_charge, allow_discharge, allow_charge)
        stopped = self._stopped
        if stopped is not None:
            if self._stop_limit(stopped == "charge") <= 0 or self._stopped_mode != mode:
                stopped = self._stopped = None
        discharge_at = self._start_threshold(False, start_discharge)
        charge_at = self._start_threshold(True, -start_charge)
        if grid > discharge_at and allow_discharge:
            wanted, demand, threshold = "discharge", grid, discharge_at
        elif -grid > charge_at and allow_charge:
            wanted, demand, threshold = "charge", -grid, charge_at
        else:
            # A demand that fell back before Start after was up is a skipped
            # peak; the clock counts it on the sample that ends it.
            if stopped is None:
                # Past the start threshold but not past the stop limit: a start
                # here would stop again after Stop after.
                if grid > start_discharge and allow_discharge:
                    waiting, demand, limit = "discharge", grid, discharge_at
                elif grid < start_charge and allow_charge:
                    waiting, demand, limit = "charge", -grid, charge_at
                else:
                    return False
                self._set_state(
                    "tracking",
                    f"{waiting} waits: demand {demand:.0f} W under the start threshold {limit} W",
                )
                return True
            limit = discharge_at if stopped == "discharge" else charge_at
            demand = grid if stopped == "discharge" else -grid
            self._set_state(
                "tracking",
                f"stopped {stopped}: demand {max(0.0, demand):.0f} W, "
                f"starts again above {limit} W for {self._start_after()} s"
                + (f", {min(self._soft_after(), self._start_after())} s from {self._soft_above()} W without a jump"
                   if self._soft_after() > 0 else ""),
            )
            return True
        after = self._start_after()
        if after <= 0 or self._entry_start(wanted):
            return False
        needed = self._start_needed(wanted)
        waited = self._start_waited(wanted)
        if waited >= needed:
            return False
        self._set_state(
            "tracking",
            f"{wanted} waits: demand {demand:.0f} W above {threshold} W for {waited:.0f} of {needed:.0f} s",
        )
        return True

    # ── Start after: the clock (v1.9.0) ──────────────────────────────────

    def _start_wanted(
        self, grid: float, running: str, start_discharge: int, start_charge: int,
        allow_discharge: bool, allow_charge: bool,
    ) -> tuple[str | None, float]:
        """The direction the grid asks to start past its start threshold, and how much.

        The start settings as _apply_smart has them: start_charge negative.
        None when the demand stays within both thresholds, when the mode or
        the device's bounds rule that direction out, or when it already runs:
        a running direction does not wait for itself.
        """
        discharge_at = self._start_threshold(False, start_discharge)
        charge_at = self._start_threshold(True, -start_charge)
        if grid > discharge_at and allow_discharge:
            wanted, demand = "discharge", grid
        elif -grid > charge_at and allow_charge:
            wanted, demand = "charge", -grid
        else:
            return None, 0.0
        if wanted == running:
            return None, 0.0
        return wanted, demand

    def _tick_start_clock(self) -> bool:
        """Keep the Start after clock on one meter sample (v1.9.0).

        Called on every meter sample, whatever runs; the mode cycle hands in
        its own reading through _clock_sample. Until v1.8.9 the clock was
        kept only while nothing ran, once per mode cycle: a peak met while a
        direction ran
        left its start time standing, and minutes later a single sample past
        the threshold counted as Start after already over, so the battery
        started or reversed at once. Now every sample that does not ask for
        the same direction ends the wait, and an ended wait is a skipped peak
        with its real length. Only while a smart mode steers (_smart_active);
        anything else, or a meter without a reading, clears it.

        True when the wait is over on this sample while nothing runs, once
        per wait: the caller then runs the mode loop at once, so the start
        comes on this sample rather than at the next mode cycle, up to a poll
        interval later. Until then a Start after of 30 s started after 30 to
        40 s; with Start after at 0 the first sample past the threshold now
        starts the battery.
        """
        if not self._smart_active:
            self._clear_start_clock()
            return False
        data = self.coordinator.data
        grid = self._meter_power()
        if grid is None or not isinstance(data, dict) or not data:
            self._clear_start_clock()
            return False
        mode = self.settings.get(OPT_OPERATION_MODE)
        full, empty = self._bounds(data)
        allow_charge = mode in (MODE_SMART_MATCHING, MODE_SMART_CHARGE) and not full
        # Passing solar at the lower bound the mode loop lets the battery
        # discharge although it is empty (_pass_cap); the clock follows that
        # decision, otherwise every sample ends the wait the mode loop began
        # and Start after is never reached.
        passing = getattr(self, "_passing", None) == "lower"
        allow_discharge = mode in (MODE_SMART_MATCHING, MODE_SMART_DISCHARGE) and (not empty or passing)
        running = self._device_direction(data)
        self._clock_sample(
            grid, running,
            self.settings.get_int(OPT_START_DISCHARGE_AT), -self.settings.get_int(OPT_START_CHARGE_AT),
            allow_discharge, allow_charge,
        )
        wanted = self._start_dir
        if running != "none" or wanted is None or self._start_kicked:
            return False
        if self._start_waited(wanted) < self._start_needed(wanted) and not self._entry_start(wanted):
            return False
        self._start_kicked = True
        return True

    def _clock_sample(
        self, grid: float, running: str, start_discharge: int, start_charge: int,
        allow_discharge: bool, allow_charge: bool,
    ) -> None:
        """One reading for the Start after clock (v1.9.0).

        The mode loop and the meter can hand in the same reading twice; that
        changes nothing, the same demand at the same moment keeps the clock
        as it is. A meter that goes quiet gives no reading at all, and
        _tick_start_clock clears the clock then.
        """
        now = dt_util.utcnow()
        wanted, demand = self._start_wanted(
            grid, running, start_discharge, start_charge, allow_discharge, allow_charge,
        )
        if self._start_dir is not None and wanted != self._start_dir:
            if self._start_quiet and self._start_since is not None:
                # A demand from standstill fell back before a start (v1.9.4).
                self.measure.control.on_demand_episode(
                    (now - self._start_since).total_seconds(), self._start_peak, False,
                )
            self._skipped_peak()
            self._start_since = None
            self._start_dir = None
        if wanted is None:
            return
        if self._start_dir is None:
            # Why a wait begins, and when (v1.9.4): one log line per wait.
            _LOGGER.debug(
                "Start after: %s wait begins at %.0f W, running %s", wanted, demand, running,
            )
            self.measure.control.on_demand_begins(now, wanted, dt_util.as_local(now).hour)
            self._start_since = now
            self._start_dir = wanted
            self._start_wh = 0.0
            self._start_last = now
            self._start_peak = 0.0
            self._start_kicked = False
            self._start_jump = False
            self._start_quiet = running == "none"
            self._start_low = demand
        self._start_peak = max(self._start_peak, demand)
        # Soft start (v1.9.2): a jump only counts in the first seconds, and a
        # wait during which a direction ran is a change, never a soft start.
        if demand >= RISE_MIN_W and (now - self._start_since).total_seconds() < self._soft_after():
            self._start_jump = True
        self._start_low = min(self._start_low, demand)
        if running != "none":
            self._start_quiet = False
        # What the grid gave meanwhile, for the skipped peak should it end so.
        self._start_wh += demand * max(0.0, (now - self._start_last).total_seconds()) / 3600.0
        self._start_last = now

    def _entry_start(self, wanted: str) -> bool:
        """Whether this wait began with the entry into the smart mode (v1.9.1).

        Start after keeps a peak that has just begun off the battery. At the
        entry into a smart mode (a restart, a reload, a switch from standby,
        quick, manual, follow or another smart mode) no peak has just begun:
        the demand was there already and nothing steered it. A start for a
        demand that stood at the entry goes at once; a demand that begins
        later in the mode waits Start after as always.
        """
        if self._entry_at is None or self._start_since is None or self._start_dir != wanted:
            return False
        return (self._start_since - self._entry_at).total_seconds() < 1.0

    def _soft_after(self) -> int:
        """Soft start after, in seconds; 0 turns the soft start off (v1.9.3)."""
        return max(0, int(self.settings.get_int(OPT_SOFT_START_AFTER)))

    def _soft_above(self) -> int:
        """Soft start above: the demand the whole wait has to stay at (v1.9.3)."""
        return max(0, int(self.settings.get_int(OPT_SOFT_START_ABOVE)))

    def _start_needed(self, wanted: str) -> float:
        """Seconds this wait has to last before `wanted` starts (v1.9.2).

        Start after holds a peak that has just begun off the battery. A peak
        begins with a jump: a kettle or a coffee machine asks 1.4 to 2.2 kW
        within a second. A demand without a jump of RISE_MIN_W in its first
        Soft start after seconds is none (sunset, a base load that grows) and
        starts after those seconds, provided it stayed at least Soft start
        above all the while: a small surplus of a cloudy afternoon, 75 to 150 W
        for 20 to 40 s, would only start a run that stops again. Only from
        standstill: a change from a direction that still ran waits Start after
        as always. Never longer than Start after; Soft start after 0 is off.
        """
        after = self._start_after()
        soft = self._soft_after()
        if (
            soft > 0
            and self._start_dir == wanted
            and self._start_quiet
            and not self._start_jump
            and self._start_low >= self._soft_above()
        ):
            return float(min(after, soft))
        return float(after)

    def _start_waited(self, wanted: str) -> float:
        """Seconds the demand has asked for `wanted` without a break, 0 if it does not."""
        if self._start_since is None or self._start_dir != wanted:
            return 0.0
        return max(0.0, (dt_util.utcnow() - self._start_since).total_seconds())

    def _clear_start_clock(self) -> None:
        """Forget a running wait without counting it as a skipped peak."""
        self._start_since = None
        self._start_dir = None

    def _raise_after(self) -> int:
        """Seconds a higher demand lasts before a running discharge goes up for it (v1.8.3)."""
        return max(0, self.settings.get_int(OPT_RAISE_AFTER))

    @staticmethod
    def _raise_margin(limit: int) -> int:
        """How far above a running limit a demand counts as a rise (v1.8.3)."""
        return max(RAISE_MARGIN_W, int(limit * RAISE_MARGIN_SHARE))

    def _hold_raise(self, current: int, target: int, grid: float) -> int:
        """The limit a running discharge may go to now: held while a rise waits (v1.8.3).

        Start after keeps a short peak from starting a battery that stands still;
        a battery that already discharges followed every rise at once until
        v1.8.2: 4-5 s late on a peak of about 10 s, then exported for as long
        again while it came back down. Now a demand more than the margin above
        the running limit waits Raise after; lower and within the margin go at
        once, so the base load stays covered. A rise that falls back before
        the wait is over is a skipped peak, while running. Once the wait is
        over the battery follows that rise freely until the demand is back
        within the margin. Raise after 0 is the behaviour of v1.8.2.
        """
        after = self._raise_after()
        if after <= 0 or current <= 0:
            self._reset_raise()
            return target
        now = dt_util.utcnow()
        ref = self._raise_ref if self._raise_since is not None else current
        if target <= ref + self._raise_margin(ref):
            if self._raise_since is not None and not self._raise_done and self._raise_peak - ref >= RISE_MIN_W:
                # The demand fell back in time: a peak the battery did not follow.
                # Counted from RISE_MIN_W only: a held rise of 120 W on a low
                # base load is not a peak, and a night gave 52 of those.
                self.measure.on_skipped_peak(
                    _today(now), "discharge", (now - self._raise_since).total_seconds(),
                    self._raise_wh, running=True,
                )
            self._reset_raise()
            return target
        if self._raise_done:
            return target
        if self._raise_since is None:
            self._raise_since = now
            self._raise_ref = current
            self._raise_wh = 0.0
            self._raise_last = now
            self._raise_peak = current
        self._raise_peak = max(self._raise_peak, target)
        # The grid's share of the rise, for the skipped peak should it end so.
        excess = max(0.0, grid - self.settings.get_int(OPT_DISCHARGE_BUFFER))
        self._raise_wh += excess * max(0.0, (now - self._raise_last).total_seconds()) / 3600.0
        self._raise_last = now
        if (now - self._raise_since).total_seconds() >= after:
            self._raise_done = True
            return target
        return min(target, max(current, self._raise_ref))

    def _reset_raise(self) -> None:
        self._raise_since = None
        self._raise_ref = 0
        self._raise_wh = 0.0
        self._raise_last = None
        self._raise_done = False
        self._raise_peak = 0

    def _track_follow(self, charging: bool, current: int, grid: float) -> None:
        """Count a raise of the running direction that is back within a minute (v1.8.3).

        Measured on every meter sample while a discharge runs: the limit before
        it went up is the base; going at least RISE_MIN_W (and the margin) above
        it starts a follow, coming back within the margin of the base ends it. Within
        FOLLOWED_PEAK_S that was a short peak followed: the grid gave the start
        of it, and took the battery's late way back down. Longer is a load the
        battery covered, and is not counted.
        """
        now = dt_util.utcnow()
        seconds = max(0.0, (now - self._follow_last).total_seconds()) if self._follow_last else 0.0
        self._follow_last = now
        if charging:
            # Charging follows the sun, not the house: a rise there is a cloud
            # passing, and a noisy meter made 45 "peaks" of it in 22 minutes.
            self._follow_since = None
            self._follow_base = None
            return
        if self._follow_since is None:
            if self._follow_base is not None and current > self._follow_base + max(RISE_MIN_W, self._raise_margin(self._follow_base)):
                # Up since the previous sample: this sample's grid is already part of it.
                self._follow_since = now - timedelta(seconds=seconds)
                self._follow_import = 0.0
                self._follow_export = 0.0
            else:
                self._follow_base = current
                return
        # Import is the part of the peak not covered, export the part overdone
        # while the battery came back down.
        self._follow_import += max(0.0, grid) * seconds / 3600.0
        self._follow_export += max(0.0, -grid) * seconds / 3600.0
        lasted = (now - self._follow_since).total_seconds()
        base = self._follow_base or 0
        if current <= base + self._raise_margin(base):
            if lasted <= FOLLOWED_PEAK_S:
                self.measure.on_followed_peak(_today(now), lasted, self._follow_import, self._follow_export)
            self._follow_since = None
            self._follow_base = current
        elif lasted > FOLLOWED_PEAK_S:
            # A load the battery covers, not a peak: start again from here.
            self._follow_since = None
            self._follow_base = None

    def _start_threshold(self, charging: bool, start: int) -> int:
        """Where a direction starts: its start threshold, or past its stop limit (v1.7.6).

        With a stop limit set the start lies START_GAP_SHARE above it, at least
        START_GAP_MIN_W: 50 W stops, 70 W starts; 80 W stops, 100 W starts.
        Until v1.7.5 the start lay at the stop limit itself, and a load that
        hovered there, 55 W on a 50 W limit, started the battery and stopped it
        again after Stop after, and again. With the stop limit at 0 nothing
        changes.
        """
        stop = self._stop_limit(charging)
        if stop <= 0:
            return start
        return max(start, stop + max(START_GAP_MIN_W, round(stop * START_GAP_SHARE)))

    def _skipped_peak(self) -> None:
        """File a start that Start after held back and that never came (v1.7.4).

        Only a demand that reached RISE_MIN_W counts (v1.9.0), the floor of a
        held rise and of Followed peaks: kept on every meter reading, a wait
        ends at every dip, and a grid hovering around the start threshold made
        about 150 such waits in one morning. They are no peaks.

        A single reading is no peak either: right after a peak the meter can
        lag a sample behind the battery and show its export for one reading.
        The demand has to stand on two readings at least a second apart.
        """
        since, direction = self._start_since, self._start_dir
        if since is None or direction is None or self._start_peak < RISE_MIN_W:
            return
        last = self._start_last
        if last is None or (last - since).total_seconds() < 1.0:
            return
        now = dt_util.utcnow()
        self.measure.on_skipped_peak(
            _today(now), direction, (now - since).total_seconds(), self._start_wh
        )

    def _mode_threshold(self) -> int:
        """Smallest adjustment the mode loop bothers to write."""
        return max(CONTROL_MIN_STEP, self.settings.get_int(OPT_MODE_THRESHOLD))
