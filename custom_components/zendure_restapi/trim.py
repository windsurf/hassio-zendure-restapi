"""Trim loop of the operation-mode controller (split out of controller.py in v1.8.8).

Once per meter sample the trim loop adjusts the limit within the direction that
is already running: ``limit + (grid - buffer) x factor``. It never starts a
direction, never reverses one and never overrules a mode. Here too: the meter's
noise and step, the adaptive trim threshold and the advice for Mode threshold.
These are methods of ZendureController; nothing here holds state of its own.
"""

from __future__ import annotations

import logging
import statistics
from collections import deque

from homeassistant.util import dt as dt_util

from .api import ZendureApiError
from .const import (
    DEFAULTS,
    RUN_FLOOR_W,
    ENTRY_TURN_S,
    RAMP_WAIT_S,
    MODE_ADVICE_SHARE,
    MODE_ADVICE_STEP,
    NOISE_FACTOR,
    NOISE_MIN_SAMPLES,
    NOISE_WINDOW,
    CONTROL_MIN_STEP,
    OPT_CHARGE_BUFFER,
    OPT_DISCHARGE_BUFFER,
    OPT_MIN_CHARGE_POWER,
    OPT_MIN_DISCHARGE_POWER,
    OPT_MODE_THRESHOLD,
    OPT_TRIM_THRESHOLD,
    OPT_TRIM_FACTOR,
    OPT_KEEP_READY,
    OPT_OPERATION_MODE,
    OPT_START_CHARGE_AT,
    OPT_START_DISCHARGE_AT,
    MODE_SMART_CHARGE,
    MODE_SMART_DISCHARGE,
    MODE_SMART_MATCHING,
    AC_MODE_CHARGE,
    AC_MODE_DISCHARGE,
    TURN_AFTER_S,
)
from .control_util import _clamp
from .settings import ROLE_PRIMARY

# The controller's own logger, so log settings for it keep covering these lines.
_LOGGER = logging.getLogger(__package__ + ".controller")


class TrimMixin:
    """The trim loop and what it learns from the meter."""

    # ── Keep converter ready (v1.9.5) ────────────────────────────────────
    _turn_since = None
    _turn_dir = None

    def _keep_ready(self) -> bool:
        """Whether a direction with nothing to do holds the floor instead of ending (v1.9.5).

        In a battery cluster and a Virtual cluster only the primary holds it,
        with the cluster's own switch (v1.9.9): it runs the same loop as a
        battery on its own. A secondary holds what the group gives it and goes
        to 0 W without an order, as before; so does a battery the group
        charges to its floor.
        """
        if getattr(self.settings, "coordinated", False) is True:
            if getattr(self.settings, "role", None) != ROLE_PRIMARY:
                return False
        return self.settings.get(OPT_KEEP_READY) is True

    async def _turn_at_floor(self, data: dict, running: str, grid: float) -> bool:
        """Turn a direction at the floor to the other one at the floor; True when it turned (v1.9.5).

        Measured on a 3000 W battery: with a limit of 0 W the relay opens,
        at 30 W it stays closed, also from charging to discharging in one
        request. The other direction then follows from the floor in 2 to 3 s
        instead of a cold start (5 to 6 s) after Start after. Charging goes up
        at once; discharging goes up after Raise after, as always, so a short
        peak gets no battery energy and leaves no export behind.
        """
        if running == "none" or not self._keep_ready():
            self._turn_since = None
            return False
        key = "inputLimit" if running == "charge" else "outputLimit"
        try:
            current = int(data.get(key) or 0)
        except (TypeError, ValueError):
            return False
        if current <= 0 or current > RUN_FLOOR_W:
            self._turn_since = None
            return False
        mode = self.settings.get(OPT_OPERATION_MODE)
        full, empty = self._bounds(data)
        if running == "charge":
            other = "discharge"
            allowed = mode in (MODE_SMART_MATCHING, MODE_SMART_DISCHARGE) and not empty
            demand = grid
            threshold = self._start_threshold(False, self.settings.get_int(OPT_START_DISCHARGE_AT))
        else:
            other = "charge"
            allowed = mode in (MODE_SMART_MATCHING, MODE_SMART_CHARGE) and not full
            demand = -grid
            threshold = self._start_threshold(True, self.settings.get_int(OPT_START_CHARGE_AT))
        if not allowed or demand <= threshold:
            self._turn_since = None
            return False
        now = dt_util.utcnow()
        ramp_at = getattr(self, "_ramp_down_at", None)
        if other == "charge" and ramp_at is not None and (now - ramp_at).total_seconds() < RAMP_WAIT_S:
            # The battery is still ramping down from a larger discharge: its
            # own export, not a surplus to charge from (v1.9.7).
            self._turn_since = None
            return False
        # Discharging goes up only after Raise after anyway, so a turn to it
        # waits that long too: a shorter demand ends before the battery would
        # deliver, and the charge it interrupted is back at once (v1.9.7).
        # Entering a smart mode is no peak: the first turn after it keeps the
        # short wait.
        entry_at = getattr(self, "_smart_entry_at", None)
        entered = entry_at is not None and (now - entry_at).total_seconds() < ENTRY_TURN_S
        after = TURN_AFTER_S if other == "charge" or entered else max(TURN_AFTER_S, self._raise_after())
        if self._turn_since is None or self._turn_dir != other:
            self._turn_since = now
            self._turn_dir = other
        if (now - self._turn_since).total_seconds() < after:
            return False
        charging = other == "charge"
        await self._write_direction(
            data, AC_MODE_CHARGE if charging else AC_MODE_DISCHARGE, RUN_FLOOR_W,
            key="inputLimit" if charging else "outputLimit",
        )
        self._last_direction = other
        self._trim_direction = other
        self._pending = 0.0
        self._prev_grid = None
        self._turn_since = None
        self._zero_once = False
        self._below_since = None
        self._below_dir = None
        self._stopped = None
        self._start_since = None
        self._start_dir = None
        self._reset_raise()
        self._smart_entry_at = None
        if not charging and after > TURN_AFTER_S:
            # The demand has already lasted Raise after: discharging follows it
            # from the floor at once instead of waiting a second time.
            self._raise_since = now
            self._raise_ref = RUN_FLOOR_W
            self._raise_done = True
        self._set_state(
            "balancing",
            f"{running} turns to {other} at {RUN_FLOOR_W} W: demand {demand:.0f} W for {after} s, relay closed",
            target=RUN_FLOOR_W,
            direction=other,
        )
        return True

    # ── Trim loop ────────────────────────────────────────────────────────

    async def async_sample(self) -> None:
        """Handle one meter sample: record it, then trim on it.

        Recording comes first and runs in every mode, including standby, where
        this controller writes nothing and whatever else steers the device is
        the only thing moving. The row therefore describes the situation the
        trim step is about to act on, and the write it makes appears on the
        next row — cause before effect, which is what a trace is read for.
        """
        self._watch_writers()
        await self._record()
        await self.async_trim()
        try:
            self._tracking(self._meter_reading()[0])
        except Exception:  # noqa: BLE001 - measuring must never stop the loop
            _LOGGER.exception("Measured diagnostics: meter sample failed")

    async def async_trim(self) -> None:
        """Execute one trim step, once per meter sample. Never raises."""
        if self._trim_busy or self._busy:
            # The mode loop is authoritative; a trim that interleaved with it
            # would write against a half-applied decision.
            return
        self._trim_busy = True
        try:
            await self._trim()
        except ZendureApiError as err:
            _LOGGER.warning("Trim write failed: %s", err)
        except Exception:  # noqa: BLE001 - a control loop must not kill the poll
            _LOGGER.exception("Unexpected trim failure")
        finally:
            self._trim_busy = False

    def _sample_noise(self) -> None:
        """Note the step of the meter since its last sample (v1.8.4).

        Every sample, running or not, so the threshold is ready when a direction
        starts. A step between two meters is their offset, not noise: a change
        of source empties the window.
        """
        grid, source = self._meter_reading()
        if grid is None:
            return
        if self._noise is None or source != self._noise_source:
            self._noise = deque(maxlen=NOISE_WINDOW)
            self._noise_prev = None
            self._noise_source = source
        if self._noise_prev is not None:
            self._noise.append(abs(grid - self._noise_prev))
        self._noise_prev = grid

    def meter_noise(self) -> float | None:
        """Median step of the meter per sample, once enough samples are in."""
        if self._noise is None or len(self._noise) < NOISE_MIN_SAMPLES:
            return None
        return float(statistics.median(self._noise))

    def mode_threshold_advice(self) -> int | None:
        """A Mode threshold for this meter (v1.8.7): the upper quartile of its step
        per sample, rounded up to MODE_ADVICE_STEP, never under the default.

        Advice only: the setting is the user's. A quiet meter gets the default.
        """
        if self._noise is None or len(self._noise) < NOISE_MIN_SAMPLES:
            return None
        steps = sorted(self._noise)
        upper = steps[min(len(steps) - 1, int(MODE_ADVICE_SHARE * len(steps)))]
        rounded = -(-int(round(upper)) // MODE_ADVICE_STEP) * MODE_ADVICE_STEP
        return max(int(DEFAULTS[OPT_MODE_THRESHOLD]), rounded)

    async def _trim(self) -> None:
        """Adjust the running limit against the meter, within one direction."""
        self._sample_noise()
        # The meter is back after a time without a reading (v1.9.10): the mode
        # loop takes it at once, on this sample, rather than on the next
        # battery poll up to 10 s later, held at the floor or stopped.
        if getattr(self, "_meter_lost_at", None) is not None and self._meter_reading()[0] is not None:
            self._meter_back()
            await self.async_run()
            return
        # Every sample, running or not, like the noise (v1.9.0). When Start
        # after is over on this sample with nothing running, the mode loop
        # starts the direction now: it owns starting, with SOC protection and
        # every other check first. This sample is then its; no trim on it.
        if self._tick_start_clock():
            await self.async_run()
            return
        self._write_source = "trim"
        direction = self._trim_direction
        if direction is None:
            return

        data = self.coordinator.data or {}
        if not data:
            return

        grid = self._meter_power()
        if grid is None:
            # No trustworthy feedback. A closed loop with no feedback is worse
            # than no loop, so the battery is stopped rather than steered on a
            # guess. Since v1.9.10 a running direction first holds the floor
            # for a while (_meter_lost), then both limits go to zero, which is
            # always safe: the direction the clamp allows, no reversal.
            await self._meter_lost(data)
            return

        charging = direction == "charge"
        full, empty = self._bounds(data)
        if (charging and full) or (not charging and empty):
            # The device has closed this direction. Adjusting a limit it
            # ignores is the write traffic the bound check exists to stop;
            # the mode loop clears the limit on its next cycle.
            return
        key = "inputLimit" if charging else "outputLimit"
        try:
            current = int(data.get(key) or 0)
        except (TypeError, ValueError):
            return
        if current <= 0:
            # Nothing is running any more; the mode loop decides what is next.
            self._trim_direction = None
            return

        if self._source_used != self._trim_source:
            # The first source seen is not a switch: resetting there would make
            # the default `zendure` behave differently from v1.4.3 on the first
            # trim after every start.
            if self._trim_source != "none":
                self._prev_grid = None
            self._trim_source = self._source_used

        # A direction at the floor may turn to the other one here, on every
        # sample, rather than wait for the next mode cycle (v1.9.5).
        if await self._turn_at_floor(data, direction, grid):
            return

        self._track_follow(charging, current, grid)

        # ── What has arrived since the last look ─────────────────────
        # Movement in the direction the outstanding order predicted counts as
        # that order landing. Movement the other way is the house, and must
        # not be credited: over-crediting would let the loop order the same
        # watts twice, which is the whole thing this avoids.
        if self._prev_grid is not None and self._pending != 0.0:
            moved = grid - self._prev_grid
            if (self._pending < 0 < -moved) or (self._pending > 0 < moved):
                if abs(moved) >= abs(self._pending):
                    self._pending = 0.0
                else:
                    self._pending -= moved
        self._prev_grid = grid

        buffer = self.settings.get_int(
            OPT_CHARGE_BUFFER if charging else OPT_DISCHARGE_BUFFER
        )

        # Every sample is a fresh measurement, but not a fresh error: the part
        # already ordered and still on its way is subtracted before correcting.
        effective = (grid - buffer) + self._pending
        step = effective * self._trim_factor()

        # A discharge limit removes watts from the grid, a charge limit adds
        # them, so the same intent moves the two the opposite way.
        target = int(_clamp(
            current - step if charging else current + step,
            0,
            self._cap(data, charging),
        ))

        # The floor keeps the direction alive at at least this much, and blocks
        # the hand-back at zero: letting the trim loop release a limit the
        # setting demands would only have the mode loop restore it next poll.
        floor = self.settings.get_int(
            OPT_MIN_CHARGE_POWER if charging else OPT_MIN_DISCHARGE_POWER
        )
        if floor > 0 and target < floor:
            target = int(min(floor, self._cap(data, charging)))
        # The trim loop does not end a direction either (v1.7.5): ending is
        # the mode loop's, after two cycles in a row with nothing to do, or the
        # stop rule's. Seen after short peaks: a trim step on a lagging reading
        # took the limit to 0 and the next demand needed a new start.
        if current > 0 and target < min(RUN_FLOOR_W, current):
            target = min(RUN_FLOOR_W, current)
        # A higher demand waits Raise after before a running discharge goes up
        # for it (v1.8.3); lower goes at once.
        if not charging:
            target = self._hold_raise(current, target, grid)

        delta = target - current
        # Adjustments only. This loop never opens a direction — it is entered
        # solely while _trim_direction is set, which the mode loop clears the
        # moment the running limit reaches zero. A threshold above the day's
        # surplus therefore cannot leave the battery idle: starting is the mode
        # loop's business, and there the threshold is skipped while starting.
        if abs(delta) < self._trim_threshold():
            return

        await self._write(key, target, data)
        # Record it as ordered, in grid watts: a larger discharge limit means
        # the grid still has that much further to fall.
        self._pending += delta if charging else -delta
        self._fast_write_at = dt_util.utcnow()
        self._trim_writes += 1

        if target <= 0:
            self._owns_limits = False
            self._trim_direction = None

        self.state.meter_power = grid
        _LOGGER.debug(
            "trim | %s %sW -> %sW | grid=%.0fW buffer=%sW pending=%.0fW",
            direction, current, target, grid, buffer, self._pending,
        )

    def _trim_factor(self) -> float:
        """How much of each trim correction to apply, as a fraction.

        This damps the trim loop only; the mode loop keeps its full correction.
        The difference is dead time relative to loop period: one second of
        meter delay is a whole period here and a tenth of one there.

        Stored as whole percent so it travels the same integer path as every
        other setting.
        """
        percent = self.settings.get_int(OPT_TRIM_FACTOR)
        return _clamp(percent, 1, 100) / 100.0

    def _trim_threshold(self) -> int:
        """Smallest adjustment the trim loop bothers to write.

        Higher than the mode loop's by design, and measurably so: the trim loop
        runs once a second and therefore sees every excursion the house makes,
        including the ones that would have passed on their own. Correcting
        those does not settle the grid, it moves the battery to where the house
        no longer is.
        """
        floor = max(CONTROL_MIN_STEP, self.settings.get_int(OPT_TRIM_THRESHOLD))
        # On a noisy meter the threshold follows the noise (v1.8.4): a step the
        # meter makes by itself every second is no error to correct.
        noise = self.meter_noise()
        if noise is None:
            return floor
        return max(floor, int(round(NOISE_FACTOR * noise)))
