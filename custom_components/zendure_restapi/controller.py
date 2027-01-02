"""Operation-mode controller for the Zendure RestAPI integration.

Two loops, because the two decisions have different natural tempos.

**The mode loop** runs once per battery poll, so it always acts on readings
from that same cycle. It owns everything that needs the device to be believed:
which operation mode applies, which direction runs, when a direction may start,
stop or reverse, SOC protection, and the power ceilings. Those questions change
on the scale of minutes, and polling the battery faster to answer them sooner
buys nothing.

**The trim loop** runs once per meter sample, and may do exactly one thing:
adjust the limit *within* the direction that is already running. It never
starts a direction, never reverses one, and never overrules a mode. That
restriction is not a safety compromise, it is the fix — see below.

Before v1.1.0 there was only the mode loop, so a meter reporting every second
was read once every ten. Nine samples out of ten went in the bin, and the one
that survived was whichever moment the poll happened to land on. A 1700 W
coffee machine was measured producing a swing of +1750, -1700, +1550, -1500 W
across 80 seconds, exporting 12.7 kWh-thousandths that should never have left
the house. The reversals were not wrong decisions: by the time the mode loop
looked, the grid genuinely had been sitting at -1700 W for several seconds, and
charging was the correct response to that reading. The fault was the lateness,
not the logic. A loop that trims every second never reaches the state in which
that reversal looks reasonable, which is why forbidding reversals in the fast
loop costs nothing.

The trim loop works incrementally: ``limit + (grid - buffer) x factor``. The
mode loop works absolutely: ``(grid + battery - buffer) x factor``. The two are
the same equation when the device is holding the limit it was given, and they
fail differently when it is not. The absolute form needs a fresh battery
reading, which only the mode loop has. The incremental form needs only the
limit last written, which the controller knows exactly because it wrote it —
but it drifts if the device silently fails to follow. Hence the pairing: the
fast loop trims, and every battery poll resynchronises against measured truth.

Three ideas from the community zenSDK automation are kept deliberately:

* The first step towards a new direction is undershot (factor 0.75). The
  device's actual response is not yet known, so committing the full correction
  invites overshoot. Once the direction holds, the controller balances at 1.00.
* A new direction only starts while the battery is genuinely idle (deadband),
  and only after a hold of two cycles following a direction change.
* If the meter stops reporting, everything stops. A closed loop with no
  feedback is worse than no loop at all.

The controller is one class in four files (v1.8.8): this one holds the mode
loop, the modes, the readings, the writes and the status; ``trim.py`` the trim
loop and what it learns from the meter; ``protection.py`` SOC protection and
the device's bounds; ``lowdemand.py`` stopping, starting and raising at low
demand. The three are mixins of ZendureController, so every method still runs
on the same object and the same state.
"""

from __future__ import annotations

from datetime import datetime, timedelta

import logging
import math
from collections import deque
from dataclasses import dataclass, field
from typing import Any

from homeassistant.const import EVENT_HOMEASSISTANT_STOP
from homeassistant.core import callback
from homeassistant.helpers import issue_registry as ir
from homeassistant.helpers.event import async_call_later
from homeassistant.helpers.storage import Store
from homeassistant.util import dt as dt_util

from .api import ZendureApiError
from .const import (
    CONF_MODEL,
    DOMAIN,
    CLUSTER_KEY,
    OPT_SOLAR_POWER,
    PACK_PREFIX,
    PACK_STATE_CHARGING,
    AC_MODE_CHARGE,
    AC_MODE_DISCHARGE,
    CONTROL_DEADBAND,
    PV_PASS_BAND_MARGIN_W,
    PV_PASS_DRAIN_FOR_S,
    PV_PASS_DRAIN_HOLD_S,
    PV_PASS_DRAIN_W,
    PV_PASS_GAP_S,
    PV_PASS_MIN_W,
    PV_PASS_SEEN_S,
    PV_PASS_SETTLE_S,
    PV_PASS_STOP_W,
    RUN_FLOOR_W,
    SOC_REARM_POINTS,
    REPORT_SETTLE_S,
    RAMP_STEP_W,
    CONFIRM_AFTER_S,
    STALE_LIMIT_S,
    OPT_STALE_IGNORED,
    CONTROL_FACTOR_BALANCE,
    CONTROL_FACTOR_START,
    CONTROL_REST_MIN_SECONDS,
    METER_FALLBACK_AGE,
    METER_HOLD_S,
    METER_QUIET_EXTRA_S,
    METER_QUIET_MARGIN_S,
    METER_QUIET_POLLS,
    METER_MAX_AGE,
    OPT_PROFILE,
    METER_SANE_LIMIT,
    METER_SOURCE_EXTERNAL,
    METER_SOURCE_ZENDURE,
    MODE_FOLLOW,
    MODE_MANUAL,
    MODE_QUICK_CHARGE,
    MODE_QUICK_DISCHARGE,
    MODE_SMART_CHARGE,
    MODE_SMART_DISCHARGE,
    MODE_SMART_MATCHING,
    MODE_STANDBY,
    OPT_CHARGE_BUFFER,
    OPT_DISCHARGE_BUFFER,
    OPT_DIRECTION_DELAY,
    OPT_MANUAL_POWER,
    OPT_MIN_CHARGE_POWER,
    OPT_MIN_DISCHARGE_POWER,
    OPT_MAX_CHARGE_POWER,
    OPT_MAX_DISCHARGE_POWER,
    OPT_METER_SOURCE,
    OPT_OPERATION_MODE,
    OPT_RELAY_COST,
    OPT_COST_PRICE,
    OPT_INVESTMENT,
    OPT_RATED_CYCLES,
    OPT_START_CHARGE_AT,
    OPT_START_DISCHARGE_AT,
    OPT_START_AFTER,
    OPT_STOP_DISCHARGE_BELOW,
    SMART_MODES,
)
from .coordinator import RESTART_KEYS, ZendureCoordinator
from .measure import BatteryMeasure, Sample
from .p1meter import ExternalMeter
from .registry import pack_model
from .settings import ROLE_SECONDARY, SettingsView, ZendureSettings
from .solarforecast import async_energy_solar_power, power_w
from .trace import ZendureTrace
# Names the controller module has always offered, kept for code and tests
# that read them from here after the split (v1.8.8).
from .const import (  # noqa: F401
    OPT_CONCENTRATE_BELOW,
    OPT_MODE_THRESHOLD,
    OPT_SOC_PROTECTION,
    OPT_STOP_AFTER,
    OPT_STOP_CHARGE_BELOW,
    OPT_TRIM_FACTOR,
    OPT_TRIM_THRESHOLD,
)
# The controller in parts (v1.8.8): the trim loop, SOC protection and low
# demand live in their own modules as mixins of ZendureController.
from .control_util import _as_int, _clamp, _today  # noqa: F401 - _as_int for member.py
from .lowdemand import LowDemandMixin
from .protection import (  # noqa: F401 - the SOC reads for member.py
    SOC_LIMIT_LOWER,
    ProtectionMixin,
    _below_floor,
    _refused,
    _soc_bounds,
    _soc_percent,
)
from .trim import TrimMixin

_LOGGER = logging.getLogger(__name__)


@dataclass
class ControllerState:
    """What the controller last did, and why. Surfaced as a sensor."""

    status: str = "idle"
    reason: str = "not started"
    target_power: int = 0
    direction: str = "none"
    meter_power: float | None = None
    battery_power: float | None = None
    last_run: Any = None
    blocked: bool = False
    attributes: dict[str, Any] = field(default_factory=dict)



# Keys through which the device publishes its own power ceiling.
DEVICE_CAP_KEY = {True: "chargeMaxLimit", False: "inverseMaxPower"}

# How many of this controller's own writes to remember per key, for telling its
# own setpoints apart from the device's. Six covers the worst lag seen between
# a write and the report that reflects it; the cost of remembering too many is
# only that a value written long ago and later set by something else is
# credited here, which is the mild direction to be wrong in.
WRITE_HISTORY = 6
# A smartMode 0 that this controller wrote within this many seconds is its own,
# not the trace of a restart (v1.6.8).
SMART_RESET_GRACE_S = 60

# Batteries on which a controller of this run of Home Assistant wrote a limit
# above zero that its standby stop has not cleared yet, by entry (v1.6.10).
# Standby that is already the stored mode at startup writes nothing: a user who
# only watches the battery, or set its limits by hand in standby, keeps them
# across a restart or a reload. The one
# exception is a reload right after this integration wrote a limit itself — a
# battery leaving a cluster returns to its own standby while the cluster's
# limit still runs — and that is what this set remembers. It lives as long as
# the module: across a reload of the entry, not across a restart of Home
# Assistant, after which nothing of ours can still be running in RAM that the
# device did not report as a restart.
_OPEN_LIMITS: set[str] = set()

# A second controller: something else moving the limits while this one steers
# (v1.6.2). The on-device energy manager, left on in the Zendure app, moved
# outputLimit about every 20 s — some 45 times a quarter of an hour; with the
# app on Custom Mode the count stayed at zero for weeks. Five in a quarter of
# an hour separates the two with room to spare. It clears after an hour
# without any.
SECOND_CONTROLLER_WINDOW = timedelta(minutes=15)
SECOND_CONTROLLER_COUNT = 5
SECOND_CONTROLLER_CLEAR = timedelta(hours=1)


# Measured diagnostics are kept in .storage: saved every five minutes while
# the battery polls, on unload and when Home Assistant stops (v1.6.3). Not
# with a delay re-armed on every poll: Store postpones a delayed save each
# time it is asked again, so at a poll of seconds it would never write.
MEASURE_STORE_VERSION = 1
MEASURE_SAVE_EVERY = timedelta(minutes=5)


# Where the controller currently steering on the grid is registered, in
# hass.data[DOMAIN]. See ZendureController._claim_grid.
GRID_OWNER_KEY = "_grid_owner"
# What _claim_grid answers a battery outside the cluster (v1.7.0).
CLUSTER_OWNER = "battery cluster"


class ZendureController(TrimMixin, ProtectionMixin, LowDemandMixin):
    """Turns an operation mode into device writes."""

    # Held past the device's own SOC flags (v1.7.5), and SOC protection
    # charging on to minSoc + SOC_REARM_POINTS. Class defaults, so a controller
    # built without __init__ (tests) has them too.
    _empty_latch = False
    _full_latch = False
    _protecting = False
    # SOC protection with Price Control (v1.7.6): when the battery fell
    # under its floor, why it charges now, and what it waits for.
    _protect_since: datetime | None = None
    _protect_why: str | None = None
    # Raise after (v1.8.3): since when a running discharge has been asked for
    # more than its margin above the limit it held then (`_raise_ref`), the grid
    # energy of that rise so far, and whether the wait is over for this rise.
    _raise_since: datetime | None = None
    _raise_ref = 0
    _raise_wh = 0.0
    _raise_peak = 0
    # The meter's own step per sample (v1.8.4): what the trim threshold rises
    # to on a noisy meter. Per source, emptied on a change of meter; made on
    # the first sample, so a controller built without __init__ has it too.
    _noise: deque | None = None
    _noise_prev: float | None = None
    _noise_source = "none"
    # A limit left behind in standby (v1.8.7): since when, and whether the repair is up.
    _stale_since: datetime | None = None
    _stale_issue = False
    _restart_issue_up = False
    _raise_last: datetime | None = None
    _raise_done = False
    # Followed peaks (v1.8.3): the limit a running direction held before it
    # went up, since when it is up, and the grid energy in and out meanwhile.
    _follow_base: int | None = None
    # Since when the loops have had no valid meter reading (v1.9.10).
    _meter_lost_at: datetime | None = None
    # Whether this time without a reading reached the floor or the stop, and
    # when the loops last had a valid reading (v1.9.12).
    _meter_held: bool = False
    _last_reading_at: datetime | None = None
    _follow_since: datetime | None = None
    _follow_import = 0.0
    _follow_export = 0.0
    _follow_last: datetime | None = None
    protect_note: str | None = None
    # Solar at the lower SOC bound: which bound is being passed, since when,
    # how many reports in a row showed the pack discharging and since when, and
    # until when the pass-through stands down. Class defaults, so a controller
    # built without __init__ (tests) has them too.
    _passing: str | None = None
    _pass_since: datetime | None = None
    _pass_drain = 0
    _pass_drain_since: datetime | None = None
    _pass_hold_until: datetime | None = None
    # Since when the solar of a running pass-through is under the stop value.
    _pass_low_since: datetime | None = None
    # Last ceiling above the bound, kept through a short gap in the solar.
    _pass_band_cap: int | None = None
    # Upper bound: when this device last reported solar of its own.
    _solar_seen_at: datetime | None = None
    # One mode cycle of "nothing to do" seen for a running direction.
    _zero_once = False

    def __init__(
        self,
        coordinator: ZendureCoordinator,
        settings: ZendureSettings | SettingsView,
    ) -> None:
        self.coordinator = coordinator
        self.settings = settings
        # A clone in a virtual cluster (v1.7.1): its device is a model.
        self.virtual = False
        self.state = ControllerState()
        self.meter: ZendureCoordinator | None = None
        self.external: ExternalMeter | None = None

        self._busy = False
        self._hold = 0
        self._idle_flag = True
        self._commanded = 0
        # Whether the limit currently on the device was set by this controller.
        # Only what we set ourselves may be cleared on the way to standby.
        self._owns_limits = False
        # When a reversal may complete. Held as a moment rather than a countdown
        # of polls: what the inverter needs is time, and a number of polls means
        # something different at every interval.
        self._reverse_until: datetime | None = None
        self._last_direction = "none"
        self._idle_since: Any = None
        # Stop below and Start after (v1.7.4): since when a running direction
        # asks for less than its stop limit, which direction this controller
        # stopped itself and in which mode, and since when a direction that is
        # not running has been asked for above its start threshold.
        self._below_since: datetime | None = None
        self._below_dir: str | None = None
        self._stopped: str | None = None
        self._stopped_mode: str | None = None
        self._start_since: datetime | None = None
        self._start_dir: str | None = None
        # Energy the grid gave while a start waited, and when that was last added.
        self._start_wh = 0.0
        self._start_last: datetime | None = None
        # The Start after clock is kept on every meter sample while a smart
        # mode steers (v1.9.0): whether it may, the highest demand of the
        # wait (a skipped peak counts from RISE_MIN_W), and whether the mode
        # loop was already called for the start of this wait.
        self._smart_active = False
        self._start_peak = 0.0
        self._start_kicked = False
        self._start_jump = False
        self._start_quiet = False
        self._start_low = 0.0
        # The smart mode last steered and when it was entered (v1.9.1): a
        # demand that stood at the entry starts at once.
        self._smart_mode: str | None = None
        self._entry_at: datetime | None = None
        # Whether the one-time standby command has been sent for this stay in
        # standby. Cleared on the way out, so re-entering sends it again. None
        # until the first standby cycle decides it (v1.6.10): standby that is
        # already the stored mode at startup sends nothing, unless this
        # integration left a limit of its own running (_OPEN_LIMITS).
        self._standby_sent: bool | None = None

        # ── Trim loop ────────────────────────────────────────────────
        # The single contract point between the two loops. The mode loop sets
        # this to a direction when it has established one it is balancing, and
        # every other path leaves it at None. The trim loop acts if and only if
        # it holds a direction, so a mode, a reversal, a hold or a protection
        # cycle disables trimming by simply not enabling it. Re-deriving the
        # conditions inside the fast loop would be a second answer to the same
        # question, which is exactly the shape of bug this codebase keeps
        # finding.
        self._trim_direction: str | None = None
        self._trim_busy = False
        self._fast_write_at: datetime | None = None
        # Own writes per property and when (v1.9.6), the last start or turn,
        # and the reports in which an own value was kept.
        self._own_writes: dict[str, tuple[Any, datetime]] = {}
        self._direction_write_at: datetime | None = None
        self._confirm_unsub: Any = None
        # Ordered but not yet seen, in grid watts. Signed: negative means the
        # grid is still expected to fall. This is the whole of what makes the
        # loop device-independent — see const.py.
        self._pending: float = 0.0
        self._prev_grid: float | None = None
        self._trim_writes = 0
        self._unsub_meter: Any = None
        self._unsub_external: Any = None

        # ── Meter source ─────────────────────────────────────────────
        # Which meter the last accepted reading came from. A change of source
        # resets `_prev_grid`: the step between two different meters is their
        # offset and their lag, not movement of the grid, and crediting it
        # against `_pending` would book watts that never arrived.
        self._source_used = "none"
        self._trim_source = "none"

        # ── One battery steers on the grid ───────────────────────────
        # Set once the entry unloads, so a claim it still holds lapses.
        self._unloaded = False
        self._aside_logged = False

        # ── Battery cluster (v1.7.0) ─────────────────────────────
        # As a secondary the battery holds the limit the cluster gives it
        # (`follow` mode). As the primary it runs the loop below unchanged; the
        # one thing it asks first is whether secondaries still run the other
        # way, through `start_check`, and it says so in `waiting_for` until
        # they have stopped.
        self.follow_direction = "none"
        self.follow_limit = 0
        self.waiting_for = "none"
        self.start_check: Any = None

        # ── Solar at the lower SOC bound ─────────────────────────────
        self._passing: str | None = None
        self._pass_since: datetime | None = None
        self._pass_drain = 0
        self._pass_drain_since = None
        self._pass_hold_until: datetime | None = None
        self._pass_low_since: datetime | None = None
        self._solar_seen_at: datetime | None = None

        # ── Rest state ───────────────────────────────────────────────
        # When this controller has both of its own limits at zero across two
        # consecutive polls, the flash-write flag is handed back so the
        # inverter can drop to its low-power state. `_rest_since` marks when
        # the pair was first seen at zero; `_resting` records that the flag has
        # already been released, so it is written once and not held down.
        # Repeating it is what made v0.5.0 fight the device into a square wave.
        self._rest_since: datetime | None = None
        self._resting = False

        # ── Trace recording ──────────────────────────────────────────
        # Who last moved each limit, and to what. An on-device energy manager
        # never announces itself; the only trace it leaves is a setpoint this
        # controller did not write. Comparing the two is what makes it
        # measurable on the same yardstick as the loops here.
        self.trace = ZendureTrace(coordinator.hass, prefix=self._trace_prefix)
        self._write_source = "none"
        # The last few values written per key, newest first, not just the
        # newest one. The device's report lags a write by a sample or two, so
        # at a one-second poll an older value of our own comes back after a
        # newer one; remembering only the newest reads that as somebody else's
        # setpoint. Measured at a 1 s battery poll: seventeen of seventeen
        # supposed foreign writes were values this controller had written one
        # to six samples earlier.
        self._last_written: dict[str, deque[tuple[int, str]]] = {}
        self._seen_limits: dict[str, int | None] = {}
        self._foreign_writes = 0
        # Writer of the latest sample, and the foreign writes that count
        # towards the second-controller warning.
        self._writer = "none"
        self._foreign_values: list[int] = []
        self._foreign_times: deque[datetime] = deque()
        self.second_controller = False

        # ── Device restarts (v1.6.8) ─────────────────────────────────
        # Recognised and shown. Since v1.7.4 one exception: in standby, when
        # the device comes back with limits this integration wrote itself, its
        # last own setting is written back once (_restore), after a stable poll
        # and with no update running. Anything else — a battery only watched,
        # limits set by hand — is never answered with a write: the repair.
        self._restart_seen = 0
        self._restart_mismatch = False
        self._restore: dict[str, int] | None = None
        self._restore_seen_at: Any = None
        self._smart_checked_at: datetime | None = None
        self._prev_smart: int | None = None
        self._prev_snapshot: dict[str, Any] = {}
        self._smart_off_at: datetime | None = None
        # The values a report carried before keep_own_writes put the own ones
        # back, with the time of that report (v1.9.12): the restart watch
        # reads what the device reported, not what the controller expects.
        self._reported: tuple[Any, dict[str, Any]] = (None, {})

        # ── Measured diagnostics (v1.6.3) ────────────────────────────
        # Fed from every battery poll, every meter sample and every limit
        # write; never read by the loops. See measure.py.
        self.measure = BatteryMeasure()
        # Several properties in one request (v1.6.4); off for good once the
        # device refuses one.
        self._multi_write = True
        self.measure.price_source = self._prices
        # The books and the control cost (v1.10.3): this battery's Price
        # Control, else that of the cluster it takes part in.
        self.measure.book_price_source = self._book_prices
        # Profiles in local time, judged against this battery's own stop
        # threshold and Start after (v1.8.7).
        self.measure.local = dt_util.as_local
        self.measure.house_settings = lambda: (
            float(self.settings.get_int(OPT_STOP_DISCHARGE_BELOW)),
            float(self.settings.get_int(OPT_START_AFTER)),
        )
        self._measure_store: Store | None = None
        self._measure_saved_at: datetime | None = None
        # The house load counts what the house uses, whoever supplies it
        # (v1.10.0): the solar power from outside the battery, and in a
        # battery cluster, while this battery takes part, the other members
        # and their solar sensors (set by the cluster, see __init__).
        self.solar_entities: list[str] = []
        self.house_group: Any = None
        self.measure.house_extra = self._house_extra
        # The books without a Price Control (v1.10.1): Cost price both ways.
        self.measure.cost_price = lambda: max(0.0, float(self.settings.get_float(OPT_COST_PRICE)))
        self.measure.investment = lambda: max(0.0, float(self.settings.get_float(OPT_INVESTMENT)))
        self.measure.rated_cycles = self._rated_cycles
        self._standby_alert = False

    # ── Wiring ───────────────────────────────────────────────────────────

    def attach_meter(self, meter: ZendureCoordinator | None) -> None:
        """Link the Zendure meter coordinator and subscribe the trim loop to it.

        Linking runs again on every setup and unload, because the order in
        which the battery and the meter are configured is not fixed. Any
        previous subscription is therefore dropped first: subscribing twice
        would run the trim loop twice per sample, which is not merely wasteful
        but doubles every correction.
        """
        if self._unsub_meter is not None:
            self._unsub_meter()
            self._unsub_meter = None
        self._trim_direction = None
        self.meter = meter
        if meter is None:
            _LOGGER.info(
                "No Zendure meter linked. Smart modes need a grid reading and "
                "stay blocked unless an external meter supplies one."
            )
            return

        @callback
        def _on_meter() -> None:
            self._on_sample(METER_SOURCE_ZENDURE)

        self._unsub_meter = meter.async_add_listener(_on_meter)
        _LOGGER.debug(
            "Trim loop subscribed to the meter coordinator (%ss interval)",
            meter.update_interval.total_seconds() if meter.update_interval else "?",
        )

    def attach_external(self, meter: ExternalMeter | None) -> None:
        """Link an external P1 reader, replacing any previous one."""
        if self._unsub_external is not None:
            self._unsub_external()
            self._unsub_external = None
        self._trim_direction = None
        self.external = meter
        if meter is None:
            return

        @callback
        def _on_external() -> None:
            self._on_sample(METER_SOURCE_EXTERNAL)

        self._unsub_external = meter.async_add_listener(_on_external)
        _LOGGER.debug("Trim loop subscribed to the external meter at %s", meter.host)

    @callback
    def _on_sample(self, source: str) -> None:
        """One meter delivered a sample. Act on it only if it is the source.

        Both meters stay subscribed whatever the setting, and the choice is
        made per sample. That keeps a fallback in `auto` instantaneous — the
        next Zendure sample after the external meter goes quiet is acted on,
        with no resubscription — and it means one sample per telegram reaches
        the trim loop and the trace, never two.
        """
        if self._active_source() != source:
            return
        self.coordinator.hass.async_create_task(self.async_sample())

    def detach_meter(self) -> None:
        """Drop both meter subscriptions. Called when the entry unloads."""
        self._unloaded = True
        self._release_grid()
        if self._unsub_meter is not None:
            self._unsub_meter()
            self._unsub_meter = None
        if self._unsub_external is not None:
            self._unsub_external()
            self._unsub_external = None
        self._trim_direction = None
        if getattr(self, "_confirm_unsub", None) is not None:
            self._confirm_unsub()
            self._confirm_unsub = None
        # A repair left behind would outlive the entry; it comes back within a
        # quarter of an hour if the second controller is still there.
        self._issue(create=False)
        self._standby_issue(False)
        if self.trace.active:
            self.coordinator.hass.async_create_task(self.trace.async_close())

    # ── Measured diagnostics ─────────────────────────────────────────────

    def _rated_cycles(self) -> tuple[int, str]:
        """Rated full cycles (v1.10.4): the setting, else the figure of the model."""
        own = self.settings.get_int(OPT_RATED_CYCLES)
        if own > 0:
            return own, "setting"
        from .battery_profiles import rated_cycles

        entry = getattr(self.coordinator, "config_entry", None)
        return rated_cycles((getattr(entry, "data", None) or {}).get(CONF_MODEL))

    async def async_load_measure(self) -> None:
        """Pick up what was measured before the restart."""
        entry = getattr(self.coordinator, "config_entry", None)
        if entry is None:
            return
        self._measure_store = Store(
            self.coordinator.hass, MEASURE_STORE_VERSION, f"{DOMAIN}.measure_{entry.entry_id}"
        )

        async def _on_stop(_event: Any) -> None:
            await self.async_save_measure()

        entry.async_on_unload(
            self.coordinator.hass.bus.async_listen(EVENT_HOMEASSISTANT_STOP, _on_stop)
        )
        try:
            stored = await self._measure_store.async_load()
            self.measure.load(stored)
        except Exception:  # noqa: BLE001 - a broken file must not stop the battery
            _LOGGER.warning("Measured diagnostics could not be read; starting afresh")
        else:
            if isinstance(stored, dict) and self.measure.missing:
                # Once after an update from an older version; otherwise a
                # version in between dropped them, and they start afresh.
                _LOGGER.warning(
                    "%s: measured diagnostics without %s; these start afresh",
                    entry.title, ", ".join(self.measure.missing),
                )
        self._standby_alert = self.measure.standby_alert
        await self.async_find_solar()

    async def async_find_solar(self) -> None:
        """The solar power from outside the battery, for the house load (v1.10.0):
        the sensor chosen under Configure, else the Energy dashboard's solar
        power sensors that are not this integration's own."""
        entry = getattr(self.coordinator, "config_entry", None)
        chosen = entry.options.get(OPT_SOLAR_POWER) if entry is not None else None
        if chosen:
            self.solar_entities = [str(chosen)]
            return
        hass = getattr(self.coordinator, "hass", None)
        self.solar_entities = await async_energy_solar_power(hass) if hass is not None else []

    def _house_extra(self) -> float:
        """What the house uses beyond the grid and this battery, W (v1.10.0)."""
        solar = set(self.solar_entities)
        others = 0.0
        if self.house_group is not None:
            others, more = self.house_group(self)
            solar |= set(more)
        if not solar:
            return others
        return others + power_w(self.coordinator.hass, solar)

    async def async_save_measure(self) -> None:
        if self._measure_store is not None:
            self._measure_saved_at = dt_util.utcnow()
            await self._measure_store.async_save(self.measure.to_dict())
            # A solar sensor added to the Energy dashboard since is picked up here.
            await self.async_find_solar()

    @callback
    def observe(self) -> None:
        """One battery poll for the measured diagnostics. Records, never steers."""
        data = self.coordinator.data or {}
        if not data:
            return
        try:
            self.measure.check_echo(
                self.coordinator.fetch_started_at,
                {key: data.get(key) for key in ("inputLimit", "outputLimit")},
                _as_int(data.get("socLimit")),
            )
            sample = self._measure_sample(data)
            self.measure.battery_sample(sample)
            price, _ = self._cost_price()
            mode = self.settings.get(OPT_OPERATION_MODE)
            balancing = (
                self._smart_active and mode in (MODE_SMART_MATCHING, MODE_SMART_CHARGE, MODE_SMART_DISCHARGE)
            ) or self._group_balancing()
            own = max(_as_int(data.get("inputLimit")) or 0, _as_int(data.get("outputLimit")) or 0)
            status = _as_int(data.get("acStatus"))
            self.measure.control.battery_sample(
                sample.now, sample.today, status, sample.ac_w, sample.dc_w,
                max(0.0, float(self.settings.get_float(OPT_RELAY_COST))), price,
                balancing=balancing, at_floor=0 < own <= RUN_FLOOR_W,
            )
            if status == 0 and 0 < own <= RUN_FLOOR_W:
                _LOGGER.debug(
                    "relay open while the own limit stands at the floor (%s W), SoC %s",
                    own, data.get("electricLevel"),
                )
        except Exception:  # noqa: BLE001 - measuring must never stop the poll
            _LOGGER.exception("Measured diagnostics: sample failed")
            return
        if self.measure.standby_alert != self._standby_alert:
            self._standby_alert = self.measure.standby_alert
            self._standby_issue(self._standby_alert)
        now = dt_util.utcnow()
        if self._measure_store is not None and (
            self._measure_saved_at is None or now - self._measure_saved_at >= MEASURE_SAVE_EVERY
        ):
            self._measure_saved_at = now
            self.coordinator.hass.async_create_task(self.async_save_measure())

    def _group_balancing(self) -> bool:
        """A secondary while its cluster steers in a smart mode (v1.9.9).

        Its relay closes and conversion loss follow from the group's split,
        so they count as control cost, not as out of reach. Its grid share is
        the primary's: only the battery that runs the loop samples the meter.
        """
        settings = self.settings
        if not getattr(settings, "coordinated", False) or getattr(settings, "role", None) != ROLE_SECONDARY:
            return False
        group = getattr(settings, "group", None)
        try:
            return group is not None and group.get(OPT_OPERATION_MODE) in SMART_MODES
        except Exception:  # noqa: BLE001 - measuring must never stop the poll
            return False

    def _prices(self) -> Any:
        """Prices from the price control entry of this battery, if there is one."""
        entry = getattr(self.coordinator, "config_entry", None)
        if entry is None:
            return None
        for item in self.coordinator.hass.data.get(DOMAIN, {}).values():
            if getattr(item, "battery_entry_id", None) == entry.entry_id and hasattr(item, "prices"):
                return item.prices()
        return None

    def _book_prices(self) -> Any:
        """Prices for the books and the control cost (v1.10.3): this battery's
        Price Control, else, while it takes part, its cluster's."""
        own = self._prices()
        if own is not None:
            return own
        group_id = getattr(self.settings, "group_entry_id", None)
        if not group_id or not getattr(self.settings, "coordinated", False):
            return None
        for item in self.coordinator.hass.data.get(DOMAIN, {}).values():
            if (getattr(item, "group", False) and getattr(item, "battery_entry_id", None) == group_id
                    and hasattr(item, "prices")):
                return item.prices()
        return None

    def _export_price_without_net_metering(self) -> float | None:
        """What an export earns once net metering ends, from this battery's Price Control (v1.9.8)."""
        entry = getattr(self.coordinator, "config_entry", None)
        if entry is None:
            return None
        for item in self.coordinator.hass.data.get(DOMAIN, {}).values():
            if getattr(item, "battery_entry_id", None) == entry.entry_id:
                value = getattr(item, "export_without_net_metering", None)
                if isinstance(value, (int, float)):
                    return float(value)
        return None

    def _cost_price(self) -> tuple[float, bool]:
        """The price for the control cost: Price Control's of this moment, else the fixed one (v1.9.4).

        Since v1.10.3 also the cluster's Price Control while the battery takes part.
        """
        prices = self._book_prices()
        if prices is not None:
            try:
                return float(prices.import_price), False
            except (TypeError, ValueError):
                pass
        return max(0.0, float(self.settings.get_float(OPT_COST_PRICE))), True

    def _cost_sample(self, now: datetime, grid: float | None) -> None:
        """One meter sample for the control cost (v1.9.4). Records, never steers."""
        data = self.coordinator.data or {}
        if grid is None or not data:
            return
        mode = self.settings.get(OPT_OPERATION_MODE)
        balancing = self._smart_active and mode in (MODE_SMART_MATCHING, MODE_SMART_CHARGE, MODE_SMART_DISCHARGE)
        battery = float(self._battery_power(data))
        full, empty = self._bounds(data)
        room_discharge = 0.0
        if mode != MODE_SMART_CHARGE and not empty:
            room_discharge = max(0.0, self._cap(data, False) - max(0.0, battery))
        room_charge = 0.0
        if mode != MODE_SMART_DISCHARGE and not full:
            room_charge = max(0.0, self._cap(data, True) - max(0.0, -battery))
        price, fixed = self._cost_price()
        self.measure.control.grid_sample(
            now, dt_util.now().date().isoformat(), float(grid), battery,
            room_discharge, room_charge, balancing, price, fixed,
            export_price=self._export_price_without_net_metering(),
        )

    def _measure_sample(self, data: dict[str, Any]) -> Sample:
        pack, _ = self._pack_power(data)
        capacity = 0.0
        for index in range(1, self.coordinator.pack_count + 1):
            prefix = f"{PACK_PREFIX}{index}."
            _, kwh = pack_model(data.get(f"{prefix}sn"), data.get(f"{prefix}packType"))
            capacity += kwh or 0.0

        def percent(key: str) -> float | None:
            value = _as_int(data.get(key))
            return None if value is None else value / 10

        return Sample(
            now=dt_util.utcnow(),
            today=dt_util.now().date().isoformat(),
            ac_w=self._battery_power(data),
            dc_w=None if pack == "" else float(pack),
            soc=_as_int(data.get("electricLevel")),
            soc_limit=_as_int(data.get("socLimit")),
            input_limit=_as_int(data.get("inputLimit")),
            output_limit=_as_int(data.get("outputLimit")),
            grid_w=self._meter_reading()[0],
            capacity_kwh=capacity or None,
            soc_floor=percent("minSoc"),
            soc_ceiling=percent("socSet"),
        )

    def _tracking(self, grid: float | None) -> None:
        """One meter sample for response time and grid tracking.

        The tracking error counts only while a smart mode balances and the
        battery can still follow: at its ceiling, or with the limit at zero
        and the grid asking for less, the distance is the house outrunning
        the battery, not the loop.
        """
        now = dt_util.utcnow()
        error: float | None = None
        direction = self._trim_direction
        data = self.coordinator.data or {}
        if grid is not None and direction is not None and data:
            charging = direction == "charge"
            buffer = self.settings.get_int(
                OPT_CHARGE_BUFFER if charging else OPT_DISCHARGE_BUFFER
            )
            want = grid - buffer   # positive: the battery should give more
            limit = _as_int(data.get("inputLimit" if charging else "outputLimit")) or 0
            cap = self._cap(data, charging)
            more = want < 0 if charging else want > 0
            if not ((more and limit >= cap) or (not more and limit <= 0)):
                error = want
        self.measure.grid_sample(now, grid, error)
        self._cost_sample(now, grid)

    def _standby_issue(self, create: bool) -> None:
        """A repair while the battery draws far more at rest than it should."""
        entry = getattr(self.coordinator, "config_entry", None)
        hass = self.coordinator.hass
        if entry is None or hass is None:
            return
        issue_id = f"standby_draw_{entry.entry_id}"
        if create:
            ir.async_create_issue(
                hass,
                DOMAIN,
                issue_id,
                is_fixable=False,
                severity=ir.IssueSeverity.WARNING,
                translation_key="standby_draw",
                translation_placeholders={
                    "device": entry.title,
                    "watts": str(self.measure.standby_draw),
                },
            )
        else:
            ir.async_delete_issue(hass, DOMAIN, issue_id)

    # ── Main entry point ─────────────────────────────────────────────────

    async def async_run(self) -> None:
        """Execute one control cycle. Never raises."""
        if self._busy:
            return
        self._busy = True
        try:
            await self._run()
        except ZendureApiError as err:
            self.state.status = "error"
            self.state.reason = str(err)
            _LOGGER.warning("Controller write failed: %s", err)
        except Exception:  # noqa: BLE001 - a control loop must not kill the poll
            _LOGGER.exception("Unexpected controller failure")
        finally:
            self.state.last_run = dt_util.utcnow()
            self._busy = False

    async def _run(self) -> None:
        self._write_source = "mode"

        # Trimming is re-enabled only by the branch that establishes a healthy
        # running direction. Clearing it here means every early return below —
        # no data, protection, standby, manual, quick, holding, blocked — stops
        # the trim loop without having to remember to say so.
        self._trim_direction = None
        # Likewise the Start after clock: only a smart mode that steers keeps
        # it, and _apply_smart says so again on every cycle (v1.9.0).
        self._smart_active = False

        # The outstanding amount is not cleared here: this loop re-derives it
        # from measured battery power further down, and a reset in between
        # would let the trim loop order those watts a second time.

        data = self.coordinator.data or {}
        if not data:
            self._set_state("waiting", "no device data")
            return

        # Remember that this device has solar of its own. Read in every mode,
        # because the reading is only trustworthy while something lets the
        # harvest out, and at the upper bound that is exactly what is in
        # question.
        if _solar_w(data) >= PV_PASS_MIN_W:
            self._solar_seen_at = dt_util.utcnow()

        # Set again below on every cycle in which the primary still waits.
        self.waiting_for = "none"
        mode = self.settings.get(OPT_OPERATION_MODE)
        if mode not in SMART_MODES:
            self._release_grid()
            # The next smart cycle is an entry again (v1.9.1).
            self._smart_mode = None
        if self._restart_mismatch:
            self._restart_check(data)

        # Without a meter there are no meter samples to watch the limits on.
        if self.meter is None:
            self._watch_writers()


        # Refresh the readings on every cycle, in every mode. Updating them only
        # on the smart path left quick, manual and standby showing whatever the
        # loop last saw, which is worse than showing nothing: a stale negative
        # battery power reads as "charging" while the device is discharging.
        self.state.meter_power = self._meter_power()
        self.state.battery_power = self._battery_power(data)

        # SOC protection outranks every mode: a pack below its own floor is
        # charged regardless of what the strategy would prefer.
        if await self._handle_soc_protection(data, mode):
            return

        if mode != MODE_STANDBY:
            # Arm the one-time standby command for the next stay in standby.
            self._standby_sent = False
            # An ignored standby repair holds only while the battery stays in
            # standby (v1.8.10).
            if self._stale_ignored():
                self._set_stale_ignored(False)
            # Every other mode writes its own limits on this cycle (v1.7.4).
            self._restore = None

        if mode == MODE_STANDBY:
            await self._apply_standby(data)
        elif mode == MODE_MANUAL:
            await self._apply_manual(data)
        elif mode == MODE_QUICK_CHARGE:
            await self._apply_quick(data, charging=True)
        elif mode == MODE_QUICK_DISCHARGE:
            await self._apply_quick(data, charging=False)
        elif mode in SMART_MODES:
            await self._apply_smart(data, mode)
        elif mode == MODE_FOLLOW:
            await self._apply_follow(data)
        else:
            self._set_state("idle", f"unknown mode {mode}")

        # After the strategy has had its say, so it sees the limits this cycle
        # actually left behind. Standby is excluded: it hands the flag back
        # itself on entry and writes nothing afterwards, which is the whole
        # point of that mode.
        if mode != MODE_STANDBY:
            await self._rest_step(data)

    async def _fail_safe(self, data: dict[str, Any], reason: str) -> None:
        """Stop the battery. Used when the meter cannot be believed."""
        self._trim_direction = None
        self._pending = 0.0
        self._prev_grid = None
        for key in ("inputLimit", "outputLimit"):
            try:
                if int(data.get(key) or 0) != 0:
                    await self._write(key, 0, data)
            except (TypeError, ValueError):
                await self._write(key, 0, data)
        self._owns_limits = False
        self._last_direction = "none"
        self._set_state("blocked", reason, blocked=True)
        _LOGGER.warning("Battery stopped: %s", reason)

    async def _meter_lost(self, data: dict[str, Any]) -> None:
        """No valid meter reading: hold the floor for a while, then stop (v1.9.10).

        A meter that is gone for a few seconds, a restart or a lost connection,
        stopped the battery at once until v1.9.9: both limits 0, the relay open
        some 10 s later, and a cold start for the next demand while the meter
        had long been back. With Keep converter ready on, a running direction
        now goes to the run floor instead and keeps the relay closed, blind for
        at most RUN_FLOOR_W; after METER_HOLD_S without a reading both limits
        go to 0 as before. With nothing running there is nothing to hold, and
        with the switch off the battery stops at once, as before.
        """
        now = dt_util.utcnow()
        if self._meter_lost_at is None:
            # Counted from the last valid reading, not from the first cycle
            # without one (v1.9.12): a read that hung for 4 s is 4 s old.
            since = self._last_reading_at
            self._meter_lost_at = since if since is not None and since <= now else now
            self._meter_held = False
        lost_s = (now - self._meter_lost_at).total_seconds()
        # First nothing (v1.9.12): a gap of a few seconds passes without a
        # write. The battery keeps its limit, as it does anyway for the 4 to
        # 5 s it takes to follow one; a write now would land after the meter
        # is back.
        if lost_s < self._meter_quiet_s() + METER_QUIET_EXTRA_S:
            self._set_state("holding", f"meter quiet for {int(lost_s)} s: limits kept")
            return
        if not self._meter_held:
            self._meter_held = True
            self.measure.control.on_meter_lost(dt_util.now().date().isoformat())
        direction = self._device_direction(data)
        if self._keep_ready() and lost_s < METER_HOLD_S and direction in ("charge", "discharge"):
            key = "inputLimit" if direction == "charge" else "outputLimit"
            try:
                current = int(data.get(key) or 0)
            except (TypeError, ValueError):
                current = 0
            if current > RUN_FLOOR_W:
                await self._write(key, RUN_FLOOR_W, data)
            self._pending = 0.0
            self._prev_grid = None
            held = min(current, RUN_FLOOR_W) if current > 0 else RUN_FLOOR_W
            self._set_state(
                "holding",
                f"no valid meter reading for {int(lost_s)} of {METER_HOLD_S} s: {direction} holds {held} W",
                target=held,
                direction=direction,
            )
            return
        reason = "no valid meter reading"
        if lost_s >= 1:
            reason = f"{reason} for {int(lost_s)} s"
        await self._fail_safe(data, reason)

    def _meter_back(self) -> bool:
        """A valid meter reading after a time without one; True when it came back now (v1.9.10)."""
        since = self._meter_lost_at
        if since is None:
            return False
        self._meter_lost_at = None
        seconds = (dt_util.utcnow() - since).total_seconds()
        today = dt_util.now().date().isoformat()
        if self._meter_held:
            self.measure.control.on_meter_back(today, seconds)
            _LOGGER.info("Meter reading back after %.0f s", seconds)
        else:
            # Back within the quiet time: nothing was written (v1.9.12).
            self.measure.control.on_meter_quiet(today)
            _LOGGER.debug("Meter reading back after %.0f s, quiet, nothing written", seconds)
        self._meter_held = False
        return True

    # ── Modes ────────────────────────────────────────────────────────────

    async def _apply_standby(self, data: dict[str, Any]) -> None:
        """Stop the battery once, then hands off.

        Selecting standby stops the battery: both limits to zero and the flash
        flag handed back, in one command on entry. After that the controller
        reads and reports and writes nothing at all.

        The second half matters when the device runs its own energy manager. A
        standby that keeps forcing both limits to zero does not stand by: it
        overrules the manager on every poll, the manager restores its setpoint
        a second later, and the pair oscillate at the polling period. Sending
        the command once and then leaving the device alone gets both — a
        battery that actually stops, and a manager that is free to take over.
        """
        # One command on entry, then silence.
        #
        #     {"inputLimit": 0, "outputLimit": 0, "smartMode": 0}
        #
        # The limits go to zero whether or not this controller set them, so a
        # setpoint left behind by the device's own manager is stopped too:
        # selecting standby should stop the battery, not hand it over.
        #
        # smartMode comes last and in the same breath. The smart modes force it
        # to 1 to keep their frequent limit writes out of flash, and the device
        # will not drop to its low-power state while that flag is set. Measured
        # on a SolarFlow 3000 Mix AC+, cell draw with nothing running:
        #
        #     backup economic + smartMode 1 -> 36 W
        #     backup economic + smartMode 0 -> 35 W
        #     backup closed   + smartMode 1 -> 29 W
        #     backup closed   + smartMode 0 ->  5 W
        #
        # Necessary but not sufficient: Backup mode must be closed as well,
        # which is a standing choice about the backup outlet rather than
        # something to toggle on every standby, so this controller leaves it
        # alone.
        #
        # Sent once, and only once. Repeating it on every cycle is what v0.5.0
        # removed: a device running its own energy manager sets its limit back
        # a second later, and the two produce a square wave in grid power at
        # the polling period. After this command the controller is passive
        # again and whatever the manager does next is its own business.
        if self._restore is not None:
            if await self._restore_after_restart(data):
                return
        if self._standby_sent is None:
            # The first standby cycle since setup (v1.6.10): standby was already
            # chosen, so leave the battery as it is — unless a limit this
            # integration wrote before a reload is still open.
            self._standby_sent = self._stop_key() not in _OPEN_LIMITS
            if self._standby_sent:
                _LOGGER.debug("standby at startup: writing nothing, the battery keeps its limits")
        if not self._standby_sent:
            # When this controller set a limit, the stop is sent even if the
            # last poll already reads 0: a limit written moments ago may not be
            # reported yet, and skipping the stop as a no-op leaves it running
            # (a primary leaving the group right after it started, v1.7.0).
            await self._write_many(
                [("inputLimit", 0), ("outputLimit", 0), ("smartMode", 0)], data, force=self._owns_limits
            )
            self._standby_sent = True
            _OPEN_LIMITS.discard(self._stop_key())
            self._owns_limits = False
            self._last_direction = "none"
            self._set_state("standby", "stopped and released, now passive")
            return

        self._reverse_until = None
        self._check_stale_limit(data)
        self._set_state("standby", "passive, writing nothing")


    async def _apply_manual(self, data: dict[str, Any]) -> None:
        """Follow the manual power setpoint; its sign picks the direction."""
        power = self.settings.get_int(OPT_MANUAL_POWER)
        if power == 0:
            await self._write_many([("inputLimit", 0), ("outputLimit", 0)], data)
            # Both limits are zero, so no direction is running. Leaving the
            # record on the old one kept the rest state from ever firing here.
            self._last_direction = "none"
            self._set_state("manual", "setpoint 0 W")
            return

        charging = power > 0
        if await self._reverse_guard(data, "charge" if charging else "discharge"):
            return

        cap = self._cap(data, charging)
        limit = int(_clamp(abs(power), 0, cap))
        await self._write_direction(
            data, AC_MODE_CHARGE if charging else AC_MODE_DISCHARGE, limit
        )
        self._set_state(
            "manual",
            f"setpoint {power} W{_refused(data, charging)}",
            target=limit,
            direction="charge" if charging else "discharge",
        )

    async def _apply_quick(self, data: dict[str, Any], charging: bool) -> None:
        """Charge or discharge at the configured maximum, ignoring the meter."""
        if await self._reverse_guard(data, "charge" if charging else "discharge"):
            return

        cap = self._cap(data, charging)
        await self._write_direction(
            data, AC_MODE_CHARGE if charging else AC_MODE_DISCHARGE, cap
        )
        self._set_state(
            "quick",
            f"{'charging' if charging else 'discharging'} at maximum{_refused(data, charging)}",
            target=cap,
            direction="charge" if charging else "discharge",
        )

    async def _apply_follow(self, data: dict[str, Any]) -> None:
        """Hold the limit the battery cluster gives this battery (v1.7.0).

        A secondary writes nothing of its own: no meter, no trim, no threshold.
        The primary's loop sees each step it makes as a step in the house load.
        The direction change delay still applies, and the device's own SOC
        bounds are respected the way the smart modes respect them.
        """
        # The status says "the cluster", whichever it is; coordinated_by names it (v1.7.2).
        group = "the cluster"
        direction, limit = self.follow_direction, int(self.follow_limit)
        charging = direction == "charge"
        full, empty = self._bounds(data)
        closed = (charging and full) or (direction == "discharge" and empty)
        if direction not in ("charge", "discharge") or limit <= 0 or closed:
            await self._write_many(self._rest_limits(data), data)
            self._owns_limits = False
            self._last_direction = "none"
            reason = f"held at 0 W by {group}"
            if closed:
                reason = f"{self._blocked(direction)}, held at 0 W"
            self._set_state("secondary", reason)
            return
        if await self._reverse_guard(data, direction):
            return
        target = int(_clamp(limit, 0, self._cap(data, charging)))
        await self._write_direction(
            data, AC_MODE_CHARGE if charging else AC_MODE_DISCHARGE, target
        )
        self._last_direction = direction
        self._set_state(
            "secondary",
            f"{direction} at {target} W as given by {group}",
            target=target,
            direction=direction,
        )

    async def _apply_smart(self, data: dict[str, Any], mode: str) -> None:
        """Track the grid meter towards zero exchange."""
        other = self._claim_grid()
        if other is not None:
            await self._stand_aside(data, other)
            return
        self._aside_logged = False

        grid = self._meter_power()
        if grid is None:
            await self._meter_lost(data)
            return
        self._meter_back()

        own = self._battery_power(data)

        # The device is the single source of truth for which direction is
        # running. Adopting it only when the controller has no memory left a
        # gap: a stale record could disagree with the device, and the two are
        # read by different pieces of logic. The wind-down branches below trust
        # the record, while _smart_step derives "is this a direction change"
        # from the device, so a disagreement deadlocked them against each
        # other — observed as waiting for idle before discharge while the
        # battery was charging at 3 kW, indefinitely.
        adopted = self._device_direction(data)
        if adopted != "none" and adopted != self._last_direction:
            _LOGGER.debug(
                "adopting device direction %s over remembered %s",
                adopted, self._last_direction,
            )
            self._last_direction = adopted
            self._owns_limits = True

        # Frequent limit writes are coming; keep them out of flash. The device
        # reverts smartMode to 0 across a reboot, so this cannot be assumed.
        #
        # Not while resting: the flag was handed back on purpose, and the write
        # path sets it again before it touches a limit, so forcing it here
        # would only undo the rest state on the next poll without a limit write
        # ever happening.
        if data.get("smartMode") != 1 and not self._resting:
            await self._write("smartMode", 1, data)

        # The device closes one direction at its SOC bounds and keeps the
        # other open (socLimit 1 at the upper bound, 2 at the lower). A smart
        # mode treats a closed direction exactly like one the mode forbids:
        # never opened, and wound down once if it is running. Without this the
        # loop kept ordering into a battery that accepted nothing — 59 trim
        # writes in a quarter of an hour at 100 %, a discharge limit averaging
        # 1353 W at 5 % while nothing flowed — and reported "within 10 W".
        full, empty = self._bounds(data)
        mode_charge = mode in (MODE_SMART_MATCHING, MODE_SMART_CHARGE)
        mode_discharge = mode in (MODE_SMART_MATCHING, MODE_SMART_DISCHARGE)
        allow_charge = mode_charge and not full
        allow_discharge = mode_discharge and not empty

        # Solar at the lower bound: the output is kept open at what the house
        # asks for, within reach of the solar the device reports. Everything
        # else about discharging stays as it is - the start thresholds, Start
        # after, the stop rule, the absolute formula - so this is one ceiling
        # and one status, not a second way of steering. Without reported solar
        # nothing changes, on any device.
        pass_cap = self._pass_cap(data, empty, mode_discharge)
        top_pass = self._top_pass(data, full, mode_discharge)
        if pass_cap is not None:
            allow_discharge = True
            self._passing = "lower"
        else:
            self._passing = None

        # Both thresholds are a distance from zero, expressed as a positive
        # number of watts. Which side of zero is in the name, not in the sign:
        # one counts import, the other export. Keeping both positive makes the
        # pair read alike and, on a slider, look alike.
        start_discharge = self.settings.get_int(OPT_START_DISCHARGE_AT)
        start_charge = -self.settings.get_int(OPT_START_CHARGE_AT)

        idle = self._is_idle(data, own)

        # The Start after clock, kept on every meter sample whatever runs
        # (v1.9.0); this cycle's own sample too, so the decisions below read
        # a clock that includes it.
        self._smart_active = True
        if self._smart_mode != mode:
            # Entering a smart mode (v1.9.1): after a restart or reload, from
            # standby, quick, manual or follow, or from another smart mode.
            self._smart_mode = mode
            # The first turn after an entry keeps the short wait (v1.9.7).
            self._smart_entry_at = dt_util.utcnow()
            # Only into a battery at rest: a direction still running ends
            # first, and the other one then waits as any change does.
            # A direction the device itself has closed (empty with a discharge
            # limit, full with a charge limit) is rest here too (v1.9.5): after
            # quick_discharge to empty, charging starts as an entry.
            entry_dir = self._device_direction(data)
            if self._keep_ready() and ((entry_dir == "discharge" and empty) or (entry_dir == "charge" and full)):
                entry_dir = "none"
            self._entry_at = dt_util.utcnow() if entry_dir == "none" else None
        self._clock_sample(
            grid, self._device_direction(data), start_discharge, start_charge,
            allow_discharge, allow_charge,
        )

        # The settling period exists so a reading that still contains the old
        # direction is not treated as a fresh deviation. It is not a reason to
        # ignore the grid swinging hard the other way: that is not noise, it is
        # the load disappearing, and every cycle spent holding is a cycle spent
        # pushing power the wrong way across the meter.
        if self._hold > 0 and self._wrong_way(grid):
            self._hold = 0

        if self._hold > 0:
            # The hold protects *this* loop, not the trim loop. What it guards
            # against is the absolute formula re-deriving a target from a
            # measured battery power that has not caught up with the last
            # write, and so counting the same deviation twice. The trim loop
            # never reads that value: it adjusts the limit it wrote itself, and
            # refuses any meter sample that cannot contain its last write.
            #
            # Blocking it here cost real energy. Observed at 17:31:33: the grid
            # sat at 2542 W of unserved import for a full ten-second cycle
            # while the hold ran, with the battery discharging 974 W and
            # nothing raising it. The trim loop closes that gap in seconds and
            # cannot, by construction, reverse the direction while doing so.
            running = self._device_direction(data)
            allowed = allow_charge if running == "charge" else allow_discharge
            if running != "none" and allowed and self._commanded > 0:
                self._trim_direction = running

            # Report first, then count down. The other order announces "0 left"
            # on a cycle it still skips, which reads as a contradiction.
            remaining = self._hold
            self._hold -= 1
            unit = "cycle" if remaining == 1 else "cycles"
            self._set_state(
                "holding", f"settling after direction change, {remaining} {unit} to go"
            )
            return

        # A direction the mode forbids is wound down rather than continued.
        # Adopting whatever the device was doing is what lets a running
        # direction be reduced to zero; it must not also keep that direction
        # alive in a mode that rules it out. Observed as smart_charge_only
        # discharging at 200 W because the device happened to be discharging
        # when the mode was selected.
        forbidden = (
            (self._last_direction == "discharge" and not allow_discharge)
            or (self._last_direction == "charge" and not allow_charge)
        )
        if forbidden:
            await self._write_many(self._rest_limits(data), data)
            self._owns_limits = False
            released = self._last_direction
            self._last_direction = "none"
            mode_allows = mode_charge if released == "charge" else mode_discharge
            reason = (
                f"{self._blocked(released)}, limits cleared" if mode_allows
                else f"{released} is not allowed in {mode}, limits cleared"
            )
            self._set_state("released", reason, direction="none")
            return

        # A direction that is already running keeps being balanced, whatever the
        # grid does. The start thresholds gate *starting* a direction, not
        # continuing one — otherwise a load that disappears would leave the
        # battery discharging into the grid, with the controller waiting for an
        # idle state that can never arrive because nothing winds the limit down.
        #
        # Idle is not the same as stopped: a battery delivering under the
        # deadband (60 W) with its limit still set is idle and still running.
        # That direction is balanced here as well, always (v1.9.0): its stop
        # limit is checked, the trim loop stays on, and it ends the usual way,
        # by the stop rule or two cycles with nothing to do. The other
        # direction starts after that, once the Start after clock is over.
        # Until v1.8.9 a quiet direction gave way as soon as the grid asked
        # 5 W the other way, to the start logic for "nothing runs", which then
        # waited for 70 W and left the small limit standing unbalanced: 12
        # minutes discharging 48 W into an exporting grid, 7 minutes charging
        # 31-48 W from an importing one.
        running = self._device_direction(data)
        quiet_discharge = idle and running == "discharge"
        quiet_charge = idle and running == "charge"
        if self._last_direction == "discharge" and (not idle or quiet_discharge):
            await self._smart_step(
                data, charging=False, grid=grid, own=own, idle=idle,
                pass_cap=pass_cap,
            )
            return
        if self._last_direction == "charge" and (not idle or quiet_charge):
            await self._smart_step(
                data, charging=True, grid=grid, own=own, idle=idle,
            )
            return

        # Idle means a direction change is safe, not that no direction is
        # running: a limit of 30 W sits inside the deadband while the device is
        # still charging. Clearing the record here fought the reconciliation at
        # the top of this method, which restored it from the device on the very
        # next cycle — 98 times in 100 minutes on live hardware. The device
        # decides when a direction has ended, by reporting both limits at zero.
        if self._device_direction(data) == "none":
            self._last_direction = "none"

        # A direction starts only once the demand has stayed past its start
        # threshold for Start after seconds; after a stop of its own the
        # threshold is the larger of the start threshold and the stop limit
        # (v1.7.4). Without that, every short peak starts the battery: a
        # boiling-water tap reheating at 2.2 kW for 9-10 s, every 7 to 30
        # minutes, is over before the battery delivers from stand-still (6-15 s).
        if not top_pass and await self._hold_start(
            grid, mode, start_discharge, start_charge, allow_discharge, allow_charge
        ):
            return

        if grid > start_discharge and allow_discharge:
            await self._smart_step(
                data, charging=False, grid=grid, own=own, idle=idle,
                pass_cap=pass_cap,
            )
        elif grid < start_charge and allow_charge:
            await self._smart_step(
                data, charging=True, grid=grid, own=own, idle=idle,
            )
        else:
            # Three different situations end up here and they are not the same
            # thing to read on a dashboard. The grid can be inside both start
            # thresholds, which is the quiet case the old wording described. Or
            # it is well past a threshold and the direction that would answer it
            # is ruled out by the mode. Reporting the second as "within
            # thresholds" states something the numbers visibly contradict, on
            # the one entity whose job is to explain why the battery is doing
            # what it does. Observed as "grid -137 W within thresholds" with a
            # 5 W start threshold, in smart_discharge_only.
            if grid > start_discharge and not allow_discharge:
                reason = (
                    f"grid {grid:.0f} W, {self._blocked('discharge')}" if mode_discharge
                    else f"grid {grid:.0f} W, discharging not allowed in {mode}"
                )
            elif grid < start_charge and not allow_charge:
                reason = (
                    f"grid {grid:.0f} W, {self._blocked('charge')}" if mode_charge
                    else f"grid {grid:.0f} W, charging not allowed in {mode}"
                )
            else:
                reason = f"grid {grid:.0f} W within thresholds"
            self._set_state(
                "tracking",
                reason,
                direction=self._last_direction,
            )

    # ── One battery steers on the grid ───────────────────────────────────

    def _pass_cap(self, data: dict[str, Any], empty: bool, allowed: bool) -> int | None:
        """Ceiling for the output while solar is passed at the lower bound, or None.

        A battery with its own PV inputs can send that solar to the house only
        through its output. Closing the output at the lower bound therefore
        closes the only path the solar has: it charges the pack instead, while
        the house takes the same watts from the grid, and the pack gives them
        back later minus the conversion losses. Keeping the output open at what
        the house asks for sends the solar straight to the house, and whatever
        the house does not use charges the pack - which is how the battery gets
        off its floor again.

        While the device itself reports its lower limit (socLimit 2) its
        firmware keeps the pack out: asked for more than the solar, it delivers
        the solar and refuses the rest. The ceiling returned there is therefore no
        ceiling at all - the house demand decides, as in normal discharging. A
        ceiling taken from the reported solar does not work there: at the bound
        the device reports as solar what it passes, so a limit under that
        reading pushes the next reading down.

        One point above its floor the firmware serves a demand from the pack.
        Between the floor and the point where discharging opens again the
        output is therefore held PV_PASS_BAND_MARGIN_W under the reported
        solar: the house gets the solar, and the margin covers the conversion
        loss the device would otherwise take from the pack.
        There the reading is the real harvest, because the pack takes what the
        output leaves - except while the device passes its PV straight to the
        output (pass 2), when it reports as solar what it passes, as on the
        bound. Such a report leaves the ceiling where it was. The pack is
        watched (below) in both places.

        Once running, the pass-through lets go only under PV_PASS_STOP_W, lower
        than the PV_PASS_MIN_W it starts at, so solar that hovers around the
        start value does not switch the output on every cloud.

        None means no pass-through: no bound, no solar, under the device's own
        floor, or standing down after the pack answered.
        """
        if getattr(self.settings, "coordinated", False):
            # A cluster distributes on _bounds: a battery held empty gets no
            # discharging share. A battery passing solar would have to come off
            # the group's demand as a fixed delivery, which the distribution
            # does not know about, so a battery in a group does not pass solar.
            # A secondary never reaches this method anyway - it holds the limit
            # the group gives it - but the primary runs this loop.
            return None
        if not empty or not allowed:
            # Outside an episode the next one starts clean.
            self._passing = None
            self._pass_since = None
            self._pass_low_since = None
            self._pass_drain = 0
            self._pass_drain_since = None
            self._pass_hold_until = None
            self._pass_band_cap = None
            return None
        now = dt_util.utcnow()
        if self._pass_hold_until is not None and now < self._pass_hold_until:
            return None

        # Above the bound the solar counts minus the margin the output keeps
        # under it, so the same start and stop values apply to what is passed.
        at_floor = _as_int(data.get("socLimit")) == SOC_LIMIT_LOWER
        if at_floor:
            self._pass_band_cap = None
        solar = _solar_w(data) if at_floor else _solar_w(data) - PV_PASS_BAND_MARGIN_W
        passing_through = _as_int(data.get("pass")) == PASS_THROUGH
        if not at_floor and passing_through and self._pass_band_cap:
            # The device passes its PV straight to the output and reports as
            # solar what it passes: no new reading of the harvest. Taken as
            # one, the ceiling followed the output down and up again every
            # report.
            solar = max(solar, self._pass_band_cap)
        # Starts at PV_PASS_MIN_W, lets go only under PV_PASS_STOP_W. A single
        # value switched the output off and on again each time the reported
        # solar dipped under it, which in a morning with the solar around that
        # value meant the output - and the device's relay - every few minutes.
        # A running pass-through also rides out a short gap: the device reports
        # no solar and closes its output by itself for a few seconds at a time,
        # and resumes on its own. The limit stays where it is meanwhile.
        threshold = PV_PASS_STOP_W if self._passing == "lower" else PV_PASS_MIN_W
        gap = False
        if solar < threshold:
            if self._passing == "lower":
                if self._pass_low_since is None:
                    self._pass_low_since = now
                gap = (now - self._pass_low_since).total_seconds() < PV_PASS_GAP_S
            if not gap:
                self._passing = None
                self._pass_since = None
                self._pass_low_since = None
                self._pass_drain = 0
                self._pass_drain_since = None
                return None
        else:
            self._pass_low_since = None

        soc = _soc_percent(data, "electricLevel", 1.0)
        floor = _soc_percent(data, "minSoc", 0.1)
        if soc is None or floor is None:
            return None
        if not at_floor and soc < floor:
            # Under its floor without reporting it: nothing to pass from.
            return None
        # On the bound the two are normally equal, which is precisely the
        # situation this exists for, so the test is strictly below. Stopping
        # one point lower than it starts keeps a state of charge that sits on
        # the edge from switching the pass-through every poll.
        if at_floor and self._passing is None and soc < floor:
            return None
        if at_floor and self._passing is not None and soc < floor - 1:
            self._passing = None
            self._pass_since = None
            self._pass_low_since = None
            self._pass_drain = 0
            self._pass_drain_since = None
            return None

        # The settle window runs from the moment the output is actually open,
        # which _smart_step records: between the gate opening and the first
        # watt passed sit the start gate and a direction change, the transient
        # the window exists to skip.
        if self._pass_since is not None and (now - self._pass_since).total_seconds() >= PV_PASS_SETTLE_S:
            pack, _state = self._pack_power(data)
            draining = isinstance(pack, (int, float)) and pack > PV_PASS_DRAIN_W
            if draining:
                if self._pass_drain_since is None:
                    self._pass_drain_since = now
                self._pass_drain += 1
            else:
                self._pass_drain = 0
                self._pass_drain_since = None
            # Judged on time, not on a number of reports: on a fast poll the
            # pack shows a short draw after each change of the limit.
            if self._pass_drain >= 2 and (now - self._pass_drain_since).total_seconds() >= PV_PASS_DRAIN_FOR_S:
                # The pack kept answering: this device serves the limit from
                # the pack after all. The output goes to zero and the
                # pass-through stands down for a while before it tries again.
                self._passing = None
                self._pass_since = None
                self._pass_low_since = None
                self._pass_drain = 0
                self._pass_drain_since = None
                self._pass_hold_until = now + timedelta(seconds=PV_PASS_DRAIN_HOLD_S)
                return None

        # No ceiling from the solar: at its own floor the device delivers no
        # more than the solar, whatever the output asks, so the house demand
        # decides, as in normal discharging. A ceiling taken from the reported
        # solar dragged itself down: the device reports as solar what it
        # passes, and a limit under that reading lowered the next one.
        if at_floor:
            return self._cap(data, charging=False)
        # Above it the margin under the solar is the ceiling; through a gap
        # the last one stays, as the limit does on the bound.
        if not gap and not passing_through:
            self._pass_band_cap = max(0, int(solar))
        if not self._pass_band_cap:
            # Leaving the floor in a gap: no ceiling under the solar yet.
            return None
        return min(self._cap(data, charging=False), self._pass_band_cap)

    def _top_pass(self, data: dict[str, Any], full: bool, allowed: bool) -> bool:
        """Whether solar may be passed at the upper bound.

        At the upper bound the device closes charging and leaves discharging
        open, so the house is served as usual - but the moment the bound arrives
        while charging, both limits go to zero, and a device whose PV can only
        leave through that output then harvests nothing at all. So the output
        opens without waiting for Start after.

        What it opens at is the house demand, as in normal discharging, and no
        more: what the device does with the surplus of a full battery - pass it
        to the grid where PV export is allowed, clip it where it is not - is
        decided by the device itself.
        """
        if getattr(self.settings, "coordinated", False):
            return False
        if not full or not allowed:
            return False
        if _solar_w(data) >= PV_PASS_MIN_W:
            return True
        # Nothing reported, which at a closed output says nothing at all: the
        # device clips its harvest to the output, so the reading this gate would
        # wait for is the one the closed output removed. What counts here is
        # whether this device had solar a moment ago; if the sun really is gone,
        # the memory runs out.
        seen = self._solar_seen_at
        return seen is not None and (dt_util.utcnow() - seen).total_seconds() < PV_PASS_SEEN_S

    def _claim_grid(self) -> "ZendureController | None":
        """Take the grid for this controller, or name the one that has it.

        Two controllers that both track the grid towards zero each see the
        whole deviation and neither knows what the other ordered. With 1000 W
        of import both discharge 1000 W, the grid swings to -1000 W, both back
        off, and the pair oscillates. The bookkeeping that makes one loop
        immune to double-ordering (`_pending`) only covers its own orders.

        So one battery steers and any other stands aside: the first controller
        to enter a smart mode holds the grid until it leaves the smart modes or
        its entry unloads. One Home Assistant instance is taken to be one grid
        connection, which is why the claim does not depend on the meter: two
        batteries each on a meter of their own still share one connection.
        Manual, quick and standby are unaffected — they do not steer on the
        grid.

        Sharing the deviation between batteries is the proper answer and is
        deliberately not attempted here: it changes the loop, and no
        installation with two devices has been measured.
        """
        # A clone of a virtual cluster steers on its virtual P1: it neither holds
        # nor contests the real grid, so the real battery is never blocked (v1.7.1).
        if self.virtual:
            return None
        store = self.coordinator.hass.data.setdefault(DOMAIN, {})
        # With a battery cluster set up, its primary holds the grid and a
        # battery outside it stands aside, whoever came first (v1.7.0).
        # Only while the group steers: with no battery taking part, or the
        # group in standby or a quick mode, a battery outside it steers on its
        # own as before.
        if getattr(self.settings, "coordinated", False):
            store[GRID_OWNER_KEY] = self
            return None
        cluster = store.get(store.get(CLUSTER_KEY) or "")
        if cluster is not None and getattr(cluster, "steers", False):
            return CLUSTER_OWNER
        owner = store.get(GRID_OWNER_KEY)
        if owner is not None and owner is not self and owner._holds_grid():
            return owner
        store[GRID_OWNER_KEY] = self
        return None

    def _holds_grid(self) -> bool:
        """Whether a claim by this controller still stands."""
        return (
            not self._unloaded
            and self.settings.get(OPT_OPERATION_MODE) in SMART_MODES
        )

    def _release_grid(self) -> None:
        store = self.coordinator.hass.data.get(DOMAIN, {})
        if store.get(GRID_OWNER_KEY) is self:
            store.pop(GRID_OWNER_KEY, None)

    async def _stand_aside(self, data: dict[str, Any], other: "ZendureController | str") -> None:
        """Stop this battery while another one steers on the grid."""
        await self._write_many([("inputLimit", 0), ("outputLimit", 0)], data)
        self._owns_limits = False
        self._last_direction = "none"
        self._pending = 0.0
        self._prev_grid = None
        if isinstance(other, str):
            reason = (
                "the battery cluster steers on the grid; add this battery to it "
                "or choose a mode that is not smart"
            )
        else:
            name = other.coordinator.device_id or "another battery"
            reason = (
                f"{name} already steers on the grid; smart modes run on one battery "
                "at a time — a battery cluster lets up to four steer together"
            )
        if not self._aside_logged:
            _LOGGER.warning("Smart mode refused: %s", reason)
            self._aside_logged = True
        self._set_state("blocked", reason, blocked=True)

    def _wrong_way(self, grid: float) -> bool:
        """Whether the grid has crossed zero against the running direction."""
        if self._last_direction == "discharge":
            return grid < 0
        if self._last_direction == "charge":
            return grid > 0
        return False

    def _hold_cycles(self) -> int:
        """How many polls make up the settling time, at the current interval.

        Governed by `Direction change delay`, the same setting the quick and
        manual modes obey, so the two paths cannot disagree about whether this
        inverter needs a pause. At zero there is no settling state at all.

        This used to come from a constant of its own and was armed on every
        start, which is why `holding` followed `starting` in 28 of 28
        observations — 17 of them from standstill, where no
        direction had changed and there was nothing to settle from. Measured in
        `manual`, this inverter reverses without a pause: three
        reversals against eight same-direction steps of equal amplitude, dead
        time 1 to 5 s against 1 to 6 s, and not one sample resting near zero on
        the way through. The largest, 2000 W charge to 2000 W discharge in one
        command, was the fastest of the whole run.
        """
        delay = self.settings.get_int(OPT_DIRECTION_DELAY)
        if delay <= 0:
            return 0

        interval = self.coordinator.update_interval
        seconds = interval.total_seconds() if interval else 10.0
        if seconds <= 0:
            return 1
        return max(1, round(delay / seconds))

    async def _reverse_guard(self, data: dict[str, Any], wanted: str) -> bool:
        """Hold a reversal for the configured time. True means: wait.

        Some inverters dislike going straight from full charge to full
        discharge. The smart modes already wind a direction down before
        starting the other one, but the quick and manual modes write their
        target immediately, so a mode switch could reverse several kilowatts
        within a single cycle.

        The pause is timed rather than counted in polls, and it starts when the
        opposite limit is actually cleared rather than when the mode changes —
        otherwise it would elapse while the old direction is still running.
        """
        delay = self.settings.get_int(OPT_DIRECTION_DELAY)
        if delay <= 0:
            self._reverse_until = None
            return False

        now = dt_util.utcnow()

        # A pause already under way outranks the device state. Clearing the
        # limits is the first thing the pause does, which leaves the device
        # reporting no direction at all — reading that as "nothing to reverse
        # from" would end the pause on the very next cycle.
        if self._reverse_until is None:
            current = self._device_direction(data)
            if current in ("none", wanted):
                return False

            await self._write_many([("inputLimit", 0), ("outputLimit", 0)], data)
            self._owns_limits = False
            self._last_direction = "none"
            self._reverse_until = now + timedelta(seconds=delay)
            _LOGGER.debug(
                "reversal %s -> %s: cleared both limits, pausing %ss",
                current, wanted, delay,
            )

        remaining = (self._reverse_until - now).total_seconds()
        if remaining > 0:
            self._set_state(
                "reversing",
                f"pausing {remaining:.0f}s before {wanted}",
                direction="none",
            )
            return True

        self._reverse_until = None
        _LOGGER.debug("reversal pause elapsed, %s may start", wanted)
        return False

    def _device_direction(self, data: dict[str, Any]) -> str:
        """Which direction the device is actually set to, right now.

        Internal memory of the last direction is not the same thing. After a
        Home Assistant restart, an integration reload or a mode switch, that
        memory is empty while the device carries on with the limit it was last
        given. Treating that as "no direction" makes the next cycle look like a
        fresh start, which then waits for an idle state the device cannot reach
        while it is still executing that very limit.
        """
        def as_int(key: str) -> int:
            try:
                return int(data.get(key) or 0)
            except (TypeError, ValueError):
                return 0

        if as_int("outputLimit") > 0:
            return "discharge"
        if as_int("inputLimit") > 0:
            return "charge"
        return "none"

    def _is_idle(self, data: dict[str, Any], own: float) -> bool:
        """Whether a direction change is safe right now.

        Two tests, and the first one carries the weight. If both limits are at
        zero the controller is not commanding anything, so whatever the pack is
        doing is its own standby behaviour and a direction change cannot
        conflict with an outstanding command. Only when a limit is actually set
        does the measured power decide.
        """
        commanded = 0
        for key in ("inputLimit", "outputLimit"):
            try:
                commanded = max(commanded, int(data.get(key) or 0))
            except (TypeError, ValueError):
                pass
        self._commanded = commanded

        # The measured half of this test can be older than it looks. The mode
        # loop runs straight after its own poll, so `own` is normally fresh —
        # but the trim loop can write while that poll is still in flight, and
        # the payload then describes the device from before that write. The
        # window is short, a few hundred milliseconds, and it is entered once
        # per second, so it is not rare.
        #
        # What follows from an undetected stale reading is not cosmetic: `own`
        # near zero reads as idle, idle permits a direction change, and the
        # reversal is then written into an inverter that is running. Treating
        # the reading as "not idle" costs one cycle of patience.
        started = self.coordinator.fetch_started_at
        direction_at = getattr(self, "_direction_write_at", None)
        if isinstance(started, datetime) and direction_at is not None and (
            (started - direction_at).total_seconds() < REPORT_SETTLE_S
        ):
            self._idle_flag = False
            _LOGGER.debug("not idle: report fetched within %s s of the own start or turn", REPORT_SETTLE_S)
            return False
        if self._fast_write_at is not None:
            if started is not None and self._fast_write_at >= started:
                self._idle_flag = False
                _LOGGER.debug(
                    "not idle: payload may predate the trim write at %s",
                    self._fast_write_at,
                )
                return False

        self._idle_flag = commanded == 0 or abs(own) < CONTROL_DEADBAND
        return self._idle_flag

    async def _smart_step(
        self,
        data: dict[str, Any],
        charging: bool,
        grid: float,
        own: float,
        idle: bool,
        pass_cap: int | None = None,
    ) -> None:
        """Compute and apply one correction.

        `pass_cap` is the ceiling while solar is passed at the lower bound: the
        limit stays under it, the trim loop stays out of it, and the status says
        `passing`.
        """
        direction = "charge" if charging else "discharge"
        # Whether this is a genuine direction change is a property of the
        # device, not of what this controller remembers doing.
        starting = self._device_direction(data) != direction

        # Primary of a battery cluster: secondaries that still run the other
        # way stop first, or the primary would start against them (v1.7.0).
        if starting and self.start_check is not None and self.start_check(direction):
            self.waiting_for = direction
            self._set_state("waiting", f"secondaries still run, waiting before {direction}")
            return

        if starting and not idle:
            # A direction change while the battery is still moving power would
            # be acting on a reading that already includes the old direction.
            self._set_state(
                "waiting",
                f"battery at {own:.0f} W, waiting for idle before {direction}",
            )
            return

        factor = CONTROL_FACTOR_START if starting else CONTROL_FACTOR_BALANCE
        buffer = self.settings.get_int(
            OPT_CHARGE_BUFFER if charging else OPT_DISCHARGE_BUFFER
        )
        cap = self._cap(data, charging)
        if pass_cap is not None:
            cap = min(cap, pass_cap)

        # Both buffers mean the same thing: how many watts of grid import to
        # aim for. Earlier versions subtracted the buffer in both branches,
        # which made the charging side aim for that many watts of *export*
        # instead, under the same name. A little import is the cheaper way to
        # be wrong: exported energy earns the feed-in rate, while the same
        # energy kept in the battery is worth the import tariff.
        if charging:
            # grid is negative (export); soak up the surplus, leaving buffer.
            raw = (-grid - own + buffer) * factor
        else:
            # grid is positive (import); cover it down to buffer.
            raw = (grid + own - buffer) * factor

        # Stop below comes before the floor and before the "settled" shortcut: on
        # 20 W of demand and a limit of 20 W the shortcut returns every cycle, and
        # a floor would keep the direction alive at its own value (v1.7.4).
        # Keep converter ready (v1.9.5): a direction at the floor turns to
        # the other one there, and the stop rule does not end it.
        keep_ready = self._keep_ready()
        if not starting and keep_ready and await self._turn_at_floor(data, direction, grid):
            return
        if not starting and not keep_ready and await self._stop_below(data, direction, raw):
            return

        target = int(_clamp(raw, 0, cap))

        # A floor may raise the target above what the meter asks for, in every
        # smart mode. Note what that means for smart_matching: with a discharge
        # floor of 200 W and a 90 W house, the battery supplies 200 W and the
        # remainder goes to the grid. Zero-on-the-meter therefore only holds
        # while both floors are at 0, which is the default.
        floor = self.settings.get_int(
            OPT_MIN_CHARGE_POWER if charging else OPT_MIN_DISCHARGE_POWER
        )
        if floor > 0 and target < floor:
            target = int(min(floor, cap))

        key = "inputLimit" if charging else "outputLimit"
        current = data.get(key)
        try:
            current_val = int(current)
        except (TypeError, ValueError):
            current_val = -1

        # The pass-through's settle window starts here, on the first cycle that
        # actually leaves the output open, not when the gate opened.
        if pass_cap is not None and self._pass_since is None and max(target, current_val) > 0:
            self._pass_since = dt_util.utcnow()
            self._pass_drain = 0
            self._pass_drain_since = None

        # A running direction is not ended by one cycle with nothing to do
        # (v1.7.5): right after a short peak the grid shows the export of
        # a battery still ramping down while its measured power lags a sample,
        # and the target comes out at 0 although the house still takes its base
        # load. The first such cycle keeps RUN_FLOOR_W running; a second one in
        # a row, or the stop rule, ends it. A real change to the other
        # direction is so one mode cycle later.
        # Keep converter ready (v1.9.5): nothing to do holds the floor, so
        # the relay stays closed and the next demand is served in 2 to 3 s.
        if not starting and current_val > 0 and target <= 0 and keep_ready:
            target = RUN_FLOOR_W
        if not starting and current_val > 0 and target <= 0:
            if not self._zero_once:
                self._zero_once = True
                target = min(RUN_FLOOR_W, current_val)
        else:
            self._zero_once = False

        if pass_cap is not None:
            # Passing solar the output follows the house at once. At the
            # device's floor a limit above the solar is room the device does
            # not use, so waiting out Raise after only held back solar that
            # the house could have taken; a wait already running ends here.
            self._reset_raise()
        elif not starting and not charging and current_val > 0:
            target = self._hold_raise(current_val, target, grid)
        elif current_val <= 0 and self._raise_since is not None:
            # Nothing runs: a wait left from a discharge the device closed
            # itself, with no limit of 0 written, ends here (v1.9.12).
            self._reset_raise()

        # Ending a direction is always written (v1.9.0): with a mode threshold
        # above the run floor, the step from the floor to 0 would count as
        # settled and the small limit would stay.
        ending = target <= 0 < current_val
        if abs(target - current_val) < self._mode_threshold() and not starting and not ending:
            if self._raise_since is not None and not self._raise_done and not charging:
                waited = (dt_util.utcnow() - self._raise_since).total_seconds()
                self._trim_direction = direction if current_val > 0 else None
                self._set_state(
                    "tracking",
                    f"discharge holds at {current_val} W: demand higher for {waited:.0f} of "
                    f"{self._raise_after()} s",
                    target=current_val,
                    direction=direction,
                )
                return
            # Settled, which is precisely the state in which the trim loop is
            # useful: the direction is established and healthy, and all that is
            # left is following the house between polls.
            passing = pass_cap is not None
            self._trim_direction = (
                None if passing else (direction if current_val > 0 else None)
            )
            self._set_state(
                "passing" if passing else "tracking",
                self._passing_reason(data, current_val, grid) if passing
                else f"{direction} at {current_val} W, within {self._mode_threshold()} W",
                target=current_val,
                direction=direction,
            )
            return

        await self._write_direction(
            data, AC_MODE_CHARGE if charging else AC_MODE_DISCHARGE, target, key=key
        )
        if ending and not starting:
            # An end by the zero rule is an own stop too (v1.9.5): its return counts.
            self.measure.control.on_own_stop(dt_util.utcnow(), direction)

        if starting and await self._reverse_guard(
            data, "charge" if charging else "discharge"
        ):
            return

        # This loop knows the outstanding amount exactly, because it has the
        # measured battery power: whatever the new limit asks for beyond what
        # the device is actually delivering is still on its way. Setting it
        # here rather than adding to it is what keeps the two loops from
        # ordering the same watts — the trim loop would otherwise re-order
        # them from a reading that is a sample or two behind.
        #
        # The difference is taken signed. Clamping it at zero booked increases
        # and silently dropped reductions, which made the loop asymmetric in
        # exactly the direction that costs money: on a falling load or a mode
        # change the trim loop saw the whole deviation as fresh, ordered a
        # second reduction on top of the one already in flight, and drove the
        # limit to zero. The battery then stopped, and the mode loop needed a
        # start plus a settling hold — some thirty seconds of doing nothing,
        # observed three times with an identical signature:
        # 3000 W running, target 167 W, outstanding booked as nought.
        actual = own if not charging else -own
        outstanding = target - actual
        self._pending = outstanding if charging else -outstanding
        if pass_cap is not None:
            # Only what the solar can carry is on its way; the rest of the
            # limit is headroom the device will not use.
            outstanding = min(target, _solar_w(data)) - actual
            self._pending = -outstanding
        self._prev_grid = grid

        if starting:
            # A demand from standstill that the battery now starts for (v1.9.4).
            if self._start_since is not None and self._start_dir == direction and self._start_quiet:
                try:
                    self.measure.control.on_demand_episode(
                        (dt_util.utcnow() - self._start_since).total_seconds(), self._start_peak, True,
                    )
                except Exception:  # noqa: BLE001 - measuring must never steer
                    _LOGGER.exception("Measured diagnostics: episode failed")
            # Zero cycles means no settling state; the next poll evaluates
            # normally instead of reporting a hold it is not observing.
            self._hold = self._hold_cycles()
            # A start ends a stop of its own, whichever direction starts.
            self._stopped = None
            self._start_since = None
            self._start_dir = None
            self._below_since = None
        self._last_direction = direction if target > 0 else "none"
        self._idle_since = None

        # Trimming is handed the direction immediately, including on the
        # starting cycle. The first step is deliberately undershot by a
        # quarter, and waiting two mode cycles to close that gap is what left
        # short load events entirely unserved: a coffee machine at 17:27 ran
        # its whole cycle inside one starting step and one balancing step,
        # with the trim loop never enabled. What made this unsafe before was
        # acting on a reading that predates the write; that is now refused in
        # _trim rather than avoided by standing still.
        self._trim_direction = (
            None if pass_cap is not None
            else (direction if target > 0 else None)
        )

        if pass_cap is not None:
            self._set_state(
                "passing",
                self._passing_reason(data, target, grid),
                target=target,
                direction=direction,
            )
        else:
            self._set_state(
                "starting" if starting else "balancing",
                f"grid {grid:.0f} W, battery {own:.0f} W, factor {factor}",
                target=target,
                direction=direction,
            )

    def _passing_reason(self, data: dict[str, Any], limit: int, grid: float) -> str:
        """What the status says while solar is passed at a bound."""
        solar = _solar_w(data)
        # What the device delivers, not what it was asked: a device may keep
        # its output shut for a while with the limit open, and a status that
        # reports the limit then tells the user solar reaches the house when
        # none does.
        delivered = self._battery_power(data)
        passed = max(0, round(delivered)) if isinstance(delivered, (int, float)) else min(limit, solar)
        passed = min(passed, solar)
        text = f"lower limit: passing {passed} W of {solar} W solar to the house"
        if grid > 0:
            text += f", {grid:.0f} W from the grid"
        floor = _soc_percent(data, "minSoc", 0.1)
        if floor is not None:
            text += f", discharges again from {floor + SOC_REARM_POINTS:g} %"
        return text

    def _cap(self, data: dict[str, Any], charging: bool) -> int:
        """Effective power ceiling: the lower of the setting and the device.

        Writing a limit the hardware cannot honour is not harmful — the device
        clamps it — but it makes the reported target a number that can never be
        reached, which is misleading when reading the dashboard.
        """
        setting = self.settings.get_int(
            OPT_MAX_CHARGE_POWER if charging else OPT_MAX_DISCHARGE_POWER
        )
        try:
            device = int(data.get(DEVICE_CAP_KEY[charging]) or 0)
        except (TypeError, ValueError):
            device = 0
        if device > 0:
            return min(setting, device)
        return setting

    # ── Rest state ───────────────────────────────────────────────────────

    async def _rest_step(self, data: dict[str, Any]) -> None:
        """Hand the flash-write flag back once both own limits have sat at zero.

        Entering needs two consecutive polls that both see zero, which is where
        the hysteresis comes from: a limit passing through zero during a
        direction change lasts a sample, not a poll, so it never triggers this.
        There is deliberately no delay setting — an earlier version had one and
        it was measured to be meaningless, because nothing shorter than a poll
        interval could ever fire and every value below it behaved identically.

        Leaving needs no code at all: every limit write sets the flag first, in
        every mode, so the first order out of rest carries the wake-up with it.
        Written once, never held down.

        The idle test is `_last_direction`, not `_owns_limits`. The latter
        means "we currently hold a nonzero limit" — it goes False on every
        path that winds a direction down, including the ones this controller
        performs itself, so it can never be True at the same moment both
        limits read zero. `_last_direction == "none"` is the flag that
        already answers the right question: it is set on exactly the paths
        where this controller itself considers no direction to be running
        (start-up, fail-safe, standby entry, a reversal pause, a forbidden
        direction wound down, or the mode loop's own write settling at a
        target of zero) and nowhere else, and three other branches in this
        same loop already rely on it to decide whether a direction is still
        theirs to continue. Confirmed on the device: a mode switch away from
        an active discharge wound it down through the forbidden-direction
        path, `smartMode` stayed at 1 for the following 745 seconds with
        both limits at zero, and no rest was ever entered.
        """
        idle = (
            self._last_direction == "none"
            and int(data.get("inputLimit") or 0) == 0
            and int(data.get("outputLimit") or 0) == 0
        )

        if not idle:
            # Any limit off zero ends the rest state. The flag is not written
            # back here: the write path does that, and two writers ordering the
            # same thing is how the older faults in this loop started.
            self._rest_since = None
            self._resting = False
            return

        now = dt_util.utcnow()
        if self._rest_since is None:
            self._rest_since = now
            return

        if self._resting:
            return

        # The floor keeps the hysteresis intact when the poll interval is set
        # short for a comparison run, where two polls could be two seconds.
        if (now - self._rest_since).total_seconds() < CONTROL_REST_MIN_SECONDS:
            return

        if data.get("smartMode") != 0:
            await self._write("smartMode", 0, data)
        self._resting = True
        _LOGGER.debug("resting: limits idle across two polls, flash-write flag released")

    # ── Readings ─────────────────────────────────────────────────────────

    def _meter_power(self) -> float | None:
        """Signed grid power from the selected meter: positive is import.

        Both loops read through here, so they always steer on the same meter.
        The source actually used is kept in `_source_used` for the status and
        the trace.
        """
        power, source = self._meter_reading()
        self._source_used = source
        if power is not None:
            self._last_reading_at = self._reading_time(source)
        return power

    def _reading_time(self, source: str) -> datetime:
        """When the reading the loops just took was made, not when they took it.

        A reading stays valid until it is older than the quiet limit, so a loop
        can accept the same value seconds after it arrived. The quiet time, the
        floor and the stop count from the reading itself: the last poll of that
        meter that brought it in.
        """
        now = dt_util.utcnow()
        meter = self.external if source == METER_SOURCE_EXTERNAL else self.meter
        at = getattr(meter, "updated_at", None) if meter is not None else None
        if not isinstance(at, datetime) or at > now:
            return now
        return at

    def grid_source(self) -> str:
        """The meter the loops would act on, by the setting: zendure or external.

        For the dashboard, which names that meter's own sensor (v1.6.6). auto
        prefers the external meter, as _meter_reading does while it reports.
        """
        wanted = self.settings.get(OPT_METER_SOURCE)
        if wanted == METER_SOURCE_ZENDURE:
            return METER_SOURCE_ZENDURE
        if wanted == METER_SOURCE_EXTERNAL or self.external is not None:
            return METER_SOURCE_EXTERNAL
        return METER_SOURCE_ZENDURE

    def _active_source(self) -> str:
        """Which meter feeds the loops right now: zendure, external or none."""
        return self._meter_reading()[1]

    def _meter_reading(self) -> tuple[float | None, str]:
        """The reading the setting asks for, with the meter it came from.

        `auto` takes the external reading while it has a telegram younger than
        METER_FALLBACK_AGE and the Zendure one otherwise. A forced source never
        falls back; when its meter goes quiet the result is None, which stops
        the battery exactly as a silent Zendure meter always has.
        """
        wanted = self.settings.get(OPT_METER_SOURCE)
        if wanted == METER_SOURCE_ZENDURE:
            return self._zendure_power(), METER_SOURCE_ZENDURE
        if wanted == METER_SOURCE_EXTERNAL:
            return self._external_power(METER_MAX_AGE), METER_SOURCE_EXTERNAL

        external = self._external_power(METER_FALLBACK_AGE)
        if external is not None:
            return external, METER_SOURCE_EXTERNAL
        zendure = self._zendure_power()
        if zendure is not None:
            return zendure, METER_SOURCE_ZENDURE
        return None, "none"

    def _zendure_power(self) -> float | None:
        """Grid power from the Zendure P1 meter.

        The sign is taken as reported. Verified against a second meter on the
        same connection: 2088 W on the Zendure against 2059 W on the YouLess,
        both positive while importing.
        """
        if self.meter is None:
            return None
        if self.meter.last_update_success is False:
            return None
        return self._checked(
            self.meter.updated_at,
            (self.meter.data or {}).get("total_power"),
            self._meter_quiet_s(),
        )

    def _meter_quiet_s(self) -> float:
        """How old a Zendure meter reading may be before it counts as none (v1.9.12).

        Two of the meter's own polls plus a second: a read still running, or
        one that hangs until the request timeout, leaves the last value in
        place with the poll not yet failed. That value is seconds old by then.
        """
        interval = getattr(self.meter, "update_interval", None) if self.meter is not None else None
        try:
            seconds = float(interval.total_seconds()) if interval else 1.0
        except (AttributeError, TypeError, ValueError):
            seconds = 1.0
        return min(float(METER_MAX_AGE), METER_QUIET_POLLS * max(seconds, 1.0) + METER_QUIET_MARGIN_S)

    def _external_power(self, max_age: float) -> float | None:
        """Grid power from the external P1 reader.

        A single failed poll does not count against it: at four polls a second
        one lost request is noise, and the age of the last new telegram already
        says everything about whether the reading is current.
        """
        if self.external is None:
            return None
        return self._checked(
            self.external.updated_at,
            self.external.data.get("power"),
            max_age,
        )

    @staticmethod
    def _checked(updated: Any, value: Any, max_age: float) -> float | None:
        """Apply the age, type and plausibility checks every meter must pass."""
        # A source that has stopped updating can still report its last value
        # as good for a while, so "did the last poll work" is not the same
        # question as "is this reading current". Closed-loop control needs the
        # second one.
        if updated is None:
            return None
        age = (dt_util.utcnow() - updated).total_seconds()
        if age > max_age:
            _LOGGER.debug("meter reading %.0fs old, beyond %ss", age, max_age)
            return None

        if value is None:
            return None
        try:
            power = float(value)
        except (TypeError, ValueError):
            return None

        # Beyond this it is not a measurement but a fault, and a fault must
        # stop the battery rather than steer it. A 3x25 A connection cannot
        # carry anything near this.
        # NaN and infinity are no measurement (v1.9.13): NaN passed float() and
        # every comparison with it is false, so it counted as a reading.
        if not math.isfinite(power):
            _LOGGER.debug("Meter reading %s is not a number, ignored", value)
            return None
        if abs(power) > METER_SANE_LIMIT:
            _LOGGER.warning("Implausible meter reading %.0fW, ignored", power)
            return None

        return power

    def _battery_power(self, data: dict[str, Any]) -> float:
        """Signed battery power as the grid sees it: positive while discharging.

        Read on the AC side, because that is the side the meter shares a
        connection point with. The DC pack reading is larger by the converter's
        own consumption, and folding that into the loop leaves a permanent
        offset: the controller subtracts watts that never reached the house, so
        it settles with the grid exporting by roughly the conversion loss
        instead of importing by the buffer.

        Observed on hardware: pack power 163 W while the house received 122 W
        and the grid sat at -4 W. The 41 W difference is the converter running
        itself, and it does not belong in a grid-referenced calculation.

        The DC pack reading remains the fallback for a device that does not
        report the AC fields.
        """
        home = data.get("outputHomePower")
        grid_in = data.get("gridInputPower")
        if home is not None or grid_in is not None:
            try:
                return float(home or 0) - float(grid_in or 0)
            except (TypeError, ValueError):
                pass

        power = data.get("pack1.power")
        current = data.get("pack1.batcur")
        try:
            magnitude = abs(_signed16(float(power)))
        except (TypeError, ValueError):
            return 0.0

        try:
            raw = int(current)
            if raw > 0x7FFF:
                raw -= 0x10000
            charging = raw > 0
        except (TypeError, ValueError):
            charging = data.get("packState") == 1

        return -magnitude if charging else magnitude


    # ── Trace recording ──────────────────────────────────────────────────

    def _trace_prefix(self) -> str:
        """trace_<last four of the serial number>, so two batteries' files differ (v1.7.5)."""
        serial = str(getattr(self.coordinator, "device_id", "") or "")
        tail = "".join(ch for ch in serial[-4:] if ch.isalnum())
        return f"trace_{tail}" if tail else "trace"

    async def _record(self) -> None:
        """Write one trace row. Records, never steers.

        Nothing here may influence the loops: the row is assembled from values
        they have already settled on, and a failure to write it is logged and
        dropped. A recorder that can change an outcome is no longer measuring
        the thing it was pointed at.
        """
        # The row is built on every sample, recording or not: the trace keeps
        # the last minutes in memory for the diagnostics (v1.10.3).
        try:
            data = self.coordinator.data or {}
            meter_data = (self.meter.data or {}) if self.meter is not None else {}

            limits = {
                "inputLimit": _as_int(data.get("inputLimit")),
                "outputLimit": _as_int(data.get("outputLimit")),
            }
            writer = self._writer

            age = ""
            if self.coordinator.updated_at is not None:
                age = round(
                    (dt_util.utcnow() - self.coordinator.updated_at).total_seconds(), 1
                )

            # The accepted reading and the raw one are both recorded: when the
            # fail-safe fires, the difference between them is the evidence for why.
            grid = self._meter_power()
            pack, pack_state = self._pack_power(data)
            coordinated = bool(getattr(self.settings, "coordinated", False))

            await self.trace.async_sample({
                "ts": dt_util.now().isoformat(timespec="milliseconds"),
                "mode": self.settings.get(OPT_OPERATION_MODE),
                "status": self.state.status,
                "reason": self.state.reason,
                "grid_w": "" if grid is None else round(grid),
                "grid_raw_w": _as_int(meter_data.get("total_power")),
                "battery_ac_w": round(self._battery_power(data)) if data else "",
                "pack_dc_w": pack,
                "pack_state": pack_state,
                "soc": _as_int(data.get("electricLevel")),
                "soc_limit": _as_int(data.get("socLimit")),
                "input_limit": limits["inputLimit"],
                "output_limit": limits["outputLimit"],
                "ac_mode": _as_int(data.get("acMode")),
                "smart_mode": _as_int(data.get("smartMode")),
                "ac_status": _as_int(data.get("acStatus")),
                "battery_age_s": age,
                "writer": writer,
                "trim_direction": self._trim_direction or "none",
                "pending_w": round(self._pending),
                "trim_writes": self._trim_writes,
                "foreign_writes": self._foreign_writes,
                "meter_source": self._source_used,
                # Empty while the external meter has no current telegram, by the
                # same 5 s rule `auto` uses to stop trusting it. A raw value kept
                # regardless showed -7 W from a reader that had been silent for
                # 52 days.
                "external_w": _as_int(
                    self.external.recent_power(METER_FALLBACK_AGE)
                    if self.external is not None else None
                ),
                # In a cluster only (v1.7.5): the role and the limit it gave.
                "role": (getattr(self.settings, "role", None) or "") if coordinated else "",
                "cluster_limit_w": int(self.follow_limit) if coordinated else "",
            })
        except Exception:  # noqa: BLE001 - a recorder must not stop the loop
            _LOGGER.debug("Trace row failed", exc_info=True)

    def _pack_power(self, data: dict[str, Any]) -> tuple[int | str, int | str]:
        """DC power at the cells, summed over the packs, and their state.

        The cell readings live under packN.power; packInputPower and
        outputPackPower, despite their names, are AC-side fields like the rest
        and differ from the battery power by nothing at all. Recording those as
        the DC side made the column a duplicate of battery_ac_w in every row of
        every trace, which is exactly as useful as leaving it out.

        Positive is discharging, matching battery_ac_w, so the difference
        between the two columns is the converter's own consumption at that
        moment's power. That is the whole reason for having both.
        """
        total = 0.0
        seen = False
        states: set[int] = set()
        for index in range(1, self.coordinator.pack_count + 1):
            state = _as_int(data.get(f"{PACK_PREFIX}{index}.state"))
            power = data.get(f"{PACK_PREFIX}{index}.power")
            if power is None:
                continue
            try:
                value = _signed16(float(power))
            except (TypeError, ValueError):
                continue
            seen = True
            if state is not None:
                states.add(state)
            # State decides the sign: a pack reports magnitude, not direction.
            total += -abs(value) if state == PACK_STATE_CHARGING else abs(value)

        if not seen:
            return "", ""
        state_out = states.pop() if len(states) == 1 else (max(states) if states else "")
        return round(total), state_out

    def _classify_writer(self, limits: dict[str, int | None]) -> str:
        """Name whoever moved a limit since the previous sample.

        A limit that moved to a value this controller wrote is its own; one
        that moved to anything else was written on the device side — the
        on-board energy manager, or the app. That is the whole trick to
        measuring a manager that never announces itself: it leaves a setpoint
        behind, and a setpoint nobody here ordered has exactly one other
        possible author.

        Foreign wins over own when both limits moved in the same sample: a
        reversal that this controller only half caused is the interesting case,
        not the boring one.
        """
        sources: set[str] = set()
        for key, value in limits.items():
            previous = self._seen_limits.get(key, "unset")
            self._seen_limits[key] = value
            if previous == "unset" or value is None or value == previous:
                continue
            own = next(
                (w for w in self._last_written.get(key, ()) if w[0] == value), None
            )
            if own is not None:
                sources.add(own[1])
            else:
                sources.add("foreign")
                self._foreign_writes += 1
                self._foreign_values.append(value)

        if "foreign" in sources:
            return "foreign"
        if sources:
            return sorted(sources)[0]
        return "none"

    def _watch_writers(self) -> None:
        """Classify who moved the limits, and warn when a second controller does.

        Runs on every sample whether or not the trace records, so the warning
        does not depend on tracing. Foreign writes count only while this
        controller steers: in standby it writes nothing and something else
        steering is the user's choice. A direction the device closes itself at
        its SOC bound (a limit going to 0 while it reports upper or lower
        limit) is the device, not a second controller.
        """
        data = self.coordinator.data or {}
        limits = {
            "inputLimit": _as_int(data.get("inputLimit")),
            "outputLimit": _as_int(data.get("outputLimit")),
        }
        self._foreign_values = []
        self._watch_smart_reset(data)
        if self.coordinator.restart_seq != self._restart_seen:
            # Limits that moved across a restart are what the device kept in
            # flash. Nobody wrote them: not this controller, not a second one.
            self._restart_seen = self.coordinator.restart_seq
            self._seen_limits = dict(limits)
            self._writer = "restart"
            self._restart_check(data, after_restart=True)
            return
        self._writer = self._classify_writer(limits)
        now = dt_util.utcnow()
        if self._writer == "foreign" and self.settings.get(OPT_OPERATION_MODE) != MODE_STANDBY:
            at_bound = _as_int(data.get("socLimit")) in (1, 2)
            if not (at_bound and all(v == 0 for v in self._foreign_values)):
                self._foreign_times.append(now)
        self._update_second_controller(now)

    def _watch_smart_reset(self, data: dict[str, Any]) -> None:
        """A smartMode that drops from 1 to 0 by itself is a restart too.

        The device starts with smartMode 0. Without a gap in the reports and
        without a new messageId sequence, this is the remaining trace of a
        restart. A 0 that this controller wrote itself (standby) is not one.

        Only a 1 of this controller's own can fall back so: while it steers,
        and unless its own last smartMode was 0. In standby it writes no 1, so
        a 1 that drops there belongs to whatever else steers the battery (an
        energy manager on the device, the app) and is not a restart.
        """
        updated = self.coordinator.updated_at
        if updated is None or updated == self._smart_checked_at:
            return
        self._smart_checked_at = updated
        # As the device reported it (v1.9.12): a report fetched within
        # REPORT_SETTLE_S of an own start carries the own smartMode 1 again
        # (keep_own_writes), and a device that takes a write later than that
        # then shows its real 0 in the next report. Read so, a 1 that the
        # device never reported fell back to 0 and counted as a restart.
        data = self._as_reported(data, updated)
        smart = _as_int(data.get("smartMode"))
        own = (
            self._smart_off_at is not None
            and (updated - self._smart_off_at).total_seconds() < SMART_RESET_GRACE_S
        )
        history = self._last_written.get("smartMode")
        ours = (
            self.settings.get(OPT_OPERATION_MODE) != MODE_STANDBY
            and not (history and history[0][0] == 0)
        )
        if (
            self._prev_smart == 1
            and smart == 0
            and ours
            and not own
            and self.coordinator.restart_seq == self._restart_seen
        ):
            self.coordinator.note_restart("smartMode", self._prev_snapshot, data)
        self._prev_smart = smart
        self._prev_snapshot = {key: data.get(key) for key in RESTART_KEYS}

    def _as_reported(self, data: dict[str, Any], updated: Any) -> dict[str, Any]:
        """The report as the device sent it, before keep_own_writes (v1.9.12)."""
        at, values = getattr(self, "_reported", (None, {}))
        if at is None or at != updated or not values:
            return data
        return {**data, **values}

    def _restart_check(self, data: dict[str, Any], after_restart: bool = False) -> None:
        """One repair while standby holds a limit the device brought back.

        Unless the limits are this integration's own (v1.7.4): then its last own
        setting goes back once instead (_own_setting, _restore_after_restart).
        Only standby: every other mode writes its own limit on its next cycle.
        The repair goes away once the limits are 0 again or another mode is
        chosen. Choosing standby again sends the standby command again.
        """
        mode = self.settings.get(OPT_OPERATION_MODE)
        limit_in = _as_int(data.get("inputLimit")) or 0
        limit_out = _as_int(data.get("outputLimit")) or 0
        holding = mode == MODE_STANDBY and (limit_in > 0 or limit_out > 0)
        if after_restart and holding and not self._restart_mismatch:
            restore = self._own_setting({"inputLimit": limit_in, "outputLimit": limit_out})
            if restore is not None:
                # Written back on the next standby cycle, not now: one stable
                # poll after the restart first (v1.7.4).
                self._restore = restore
                self._restore_seen_at = self.coordinator.updated_at
                _LOGGER.info(
                    "Restart in standby with limits of our own (charge %s W, discharge %s W): "
                    "writing back the last own setting %s", limit_in, limit_out, restore,
                )
                return
            self._restart_mismatch = True
            self._restart_issue(True, limit_in, limit_out)
        elif self._restart_mismatch and not holding:
            self._restart_mismatch = False
            self._restart_issue(False)

    def _own_setting(self, came_back: dict[str, int]) -> dict[str, int] | None:
        """The last setting this integration wrote, when the limits a restart
        brought back are its own; None otherwise (v1.7.4).

        Own means: every limit above 0 that came back is among the last
        WRITE_HISTORY values this integration wrote for that limit in this run
        of Home Assistant. A battery only watched has no own setting; a limit
        set by hand is not among them; after a restart of Home Assistant the
        history is empty and the repair comes, as before.
        """
        last: dict[str, int] = {}
        for key in ("inputLimit", "outputLimit", "smartMode"):
            history = self._last_written.get(key)
            if history:
                last[key] = history[0][0]
        if "inputLimit" not in last or "outputLimit" not in last:
            return None
        for key, value in came_back.items():
            if value <= 0:
                continue
            ours = any(w[0] == value for w in self._last_written.get(key, ()))
            if not ours:
                return None
        if all(last.get(key) == value for key, value in came_back.items()):
            return None
        return last

    async def _restore_after_restart(self, data: dict[str, Any]) -> bool:
        """Write the last own setting back once, in standby after a restart; True when written.

        Waits for one poll after the one that showed the restart, and while
        the device reports an update running (OTAState not 0); the repair stays
        away meanwhile. A mode other than standby drops it (_run).
        """
        restore = self._restore
        if restore is None:
            return False
        if self.coordinator.updated_at == self._restore_seen_at:
            self._set_state("standby", "restart: one stable poll before the last own setting goes back")
            return True
        ota = _as_int(data.get("OTAState"))
        if ota not in (None, 0):
            self._set_state("standby", f"restart: waiting for the update to finish (OTA state {ota})")
            return True
        await self._write_many(list(restore.items()), data, force=True)
        self._restore = None
        self._standby_sent = True
        self._owns_limits = False
        self._last_direction = "none"
        if restore.get("inputLimit", 0) <= 0 and restore.get("outputLimit", 0) <= 0:
            _OPEN_LIMITS.discard(self._stop_key())
        self._set_state(
            "standby",
            f"restored after a restart: charge {restore['inputLimit']} W, discharge {restore['outputLimit']} W",
        )
        return True

    def _restart_issue(self, create: bool, limit_in: int = 0, limit_out: int = 0) -> None:
        entry = getattr(self.coordinator, "config_entry", None)
        hass = self.coordinator.hass
        if entry is None or hass is None:
            return
        issue_id = f"restart_limits_{entry.entry_id}"
        self._restart_issue_up = create
        if create:
            ir.async_create_issue(
                hass,
                DOMAIN,
                issue_id,
                is_fixable=False,
                severity=ir.IssueSeverity.WARNING,
                translation_key="restart_limits",
                translation_placeholders={
                    "device": entry.title,
                    "input": str(limit_in),
                    "output": str(limit_out),
                },
            )
        else:
            ir.async_delete_issue(hass, DOMAIN, issue_id)

    def _stop_key(self) -> str:
        """Which battery `_OPEN_LIMITS` means: its entry, else its device."""
        coordinator = self.coordinator
        return str(getattr(coordinator, "entry_id", None) or getattr(coordinator, "device_id", None) or id(coordinator))

    def _check_stale_limit(self, data: dict[str, Any]) -> None:
        """A limit left behind in standby (v1.8.7): a repair, never a write.

        Standby writes nothing after its one stop, so a limit another
        automation or a manager left behind keeps the battery running. After
        STALE_LIMIT_S the repair says so. Its button sends nothing and only
        hides the notification; the user stops the battery by choosing an
        Operation mode. A restart holding a limit has its own repair.
        """
        if self._stale_ignored():
            # Ignored on this Home Assistant (v1.8.10): no repair while in standby.
            if self._stale_since is not None or self._stale_issue:
                self._stale_since = None
                self._stale_limit_issue(False)
            return
        limits = (_as_int(data.get("inputLimit")) or 0, _as_int(data.get("outputLimit")) or 0)
        stale = (
            max(limits) > 0 and not self._owns_limits and self._restore is None and not self._restart_issue_up
        )
        now = dt_util.utcnow()
        if not stale:
            if self._stale_since is not None or self._stale_issue:
                self._stale_since = None
                self._stale_limit_issue(False)
            return
        if self._stale_since is None:
            self._stale_since = now
        if not self._stale_issue and (now - self._stale_since).total_seconds() >= STALE_LIMIT_S:
            self._stale_limit_issue(True, *limits)

    def _stale_limit_issue(self, create: bool, limit_in: int = 0, limit_out: int = 0) -> None:
        entry = getattr(self.coordinator, "config_entry", None)
        hass = self.coordinator.hass
        self._stale_issue = create
        if entry is None or hass is None:
            return
        issue_id = f"stale_limit_{entry.entry_id}"
        if create:
            ir.async_create_issue(
                hass,
                DOMAIN,
                issue_id,
                is_fixable=True,
                severity=ir.IssueSeverity.WARNING,
                translation_key="stale_limit",
                translation_placeholders={
                    "device": entry.title,
                    "input": str(limit_in),
                    "output": str(limit_out),
                },
                data={"entry_id": entry.entry_id},
            )
        else:
            ir.async_delete_issue(hass, DOMAIN, issue_id)

    def _stale_ignored(self) -> bool:
        """Whether the standby repair is ignored on this battery (v1.8.10)."""
        return self.settings.get(OPT_STALE_IGNORED) is True

    def _set_stale_ignored(self, value: bool) -> None:
        # The view reads; the battery's own settings are written.
        getattr(self.settings, "own", self.settings).set(OPT_STALE_IGNORED, value)

    def ignore_stale(self) -> None:
        """The repair's Ignore (v1.8.10): no repair while the battery stays in
        standby, and nothing written to the battery."""
        self._set_stale_ignored(True)
        self._stale_since = None
        self._stale_limit_issue(False)

    def stop_once(self) -> None:
        """Stop the battery once from standby (v1.8.7).

        Not called by the repair: its button only hides the notification.
        """
        self._standby_sent = False
        self._owns_limits = True
        self._stale_since = None
        self._stale_limit_issue(False)

    def reapply_mode(self) -> None:
        """Choosing the current mode again: send its command again (v1.6.8).

        Standby sends its one-time command once per stay. After a restart the
        device can hold a limit from flash while standby is still selected;
        selecting standby again is how the user stops it. The command skips
        what the device already holds, so it writes nothing when nothing is
        wrong. Every other mode writes on its next cycle anyway.
        """
        self._standby_sent = False

    def _update_second_controller(self, now: datetime) -> None:
        times = self._foreign_times
        while times and now - times[0] > SECOND_CONTROLLER_CLEAR:
            times.popleft()
        recent = sum(1 for t in times if now - t <= SECOND_CONTROLLER_WINDOW)
        if not self.second_controller and recent >= SECOND_CONTROLLER_COUNT:
            self.second_controller = True
            _LOGGER.warning(
                "Something else is writing the battery limits (%d times in 15 minutes); "
                "set the Zendure app to Custom Mode under Energy plan, or stop the other automation",
                recent,
            )
            self._issue(create=True)
        elif self.second_controller and not times:
            self.second_controller = False
            self._issue(create=False)

    def _issue(self, create: bool) -> None:
        """A repair in Home Assistant while a second controller is active."""
        entry = getattr(self.coordinator, "config_entry", None)
        hass = self.coordinator.hass
        if entry is None or hass is None:
            return
        issue_id = f"second_controller_{entry.entry_id}"
        if create:
            ir.async_create_issue(
                hass,
                DOMAIN,
                issue_id,
                is_fixable=False,
                severity=ir.IssueSeverity.WARNING,
                translation_key="second_controller",
                translation_placeholders={"device": entry.title, "count": str(SECOND_CONTROLLER_COUNT)},
            )
        else:
            ir.async_delete_issue(hass, DOMAIN, issue_id)

    # ── Writes ───────────────────────────────────────────────────────────

    async def _write_direction(
        self,
        data: dict[str, Any],
        ac_mode: int,
        limit: int,
        key: str | None = None,
    ) -> None:
        """Ensure RAM storage, the right direction, and the limit, in one request.

        Frequent limit writes must not hit flash, so the flag goes first. The
        opposite limit is cleared in the same request, so the device never
        holds a limit that belongs to the direction it just left. Until v1.6.3
        these were up to four requests in a row (v1.6.4).
        """
        target_key = key or ("inputLimit" if ac_mode == AC_MODE_CHARGE else "outputLimit")
        other_key = "outputLimit" if target_key == "inputLimit" else "inputLimit"
        was_running = (_as_int(data.get("inputLimit")) or 0) > 0 or (_as_int(data.get("outputLimit")) or 0) > 0
        was_mode = _as_int(data.get("acMode"))
        await self._write_many(
            [("smartMode", 1), (other_key, 0), ("acMode", ac_mode), (target_key, limit)], data
        )
        self._owns_limits = limit > 0
        # Relay switches (v1.7.4): a start from standstill, or a change of direction.
        if limit > 0 and (_as_int(data.get(target_key)) or 0) > 0:
            now = dt_util.utcnow()
            if not was_running:
                self.measure.on_relay(now, _today(now), "start")
                self._direction_write_at = now
                self._request_confirm()
            elif was_mode is not None and was_mode != ac_mode:
                self.measure.on_relay(now, _today(now), "reversal")
                self._direction_write_at = now
                self._request_confirm()

    @staticmethod
    def _holds(data: dict[str, Any], key: str, value: Any) -> bool:
        current = data.get(key)
        try:
            return current is not None and int(current) == int(value)
        except (TypeError, ValueError):
            return False

    async def _write(self, key: str, value: Any, data: dict[str, Any], force: bool = False) -> None:
        """Write one property, skipping no-ops unless forced."""
        if not force and self._holds(data, key, value):
            _LOGGER.debug("skip %s=%s, device already holds it", key, value)
            return
        _LOGGER.debug("write %s: %s -> %s", key, data.get(key), value)
        await self.coordinator.api.async_write_property(key, value)
        self.measure.on_command(dt_util.utcnow(), key, _as_int(value))
        self._written(key, value, data)

    async def _write_many(
        self, items: list[tuple[str, Any]], data: dict[str, Any], force: bool = False
    ) -> None:
        """Write properties that belong together in one request, skipping no-ops.

        One left over goes the single way. Should the device refuse a request
        with several properties, they go one at a time from then on, as they
        did until v1.6.3.
        """
        changes = {key: value for key, value in items if force or not self._holds(data, key, value)}
        if not changes:
            return
        if len(changes) == 1 or not self._multi_write:
            for key, value in changes.items():
                await self._write(key, value, data, force=force)
            return
        _LOGGER.debug("write %s", changes)
        try:
            await self.coordinator.api.async_write_properties(changes)
        except ZendureApiError as err:
            if "connection failed" in str(err) or "timeout" in str(err):
                raise
            _LOGGER.warning(
                "The device refused several properties in one write (%s); writing them one at a time from now on",
                err,
            )
            self._multi_write = False
            for key, value in changes.items():
                await self._write(key, value, data, force=force)
            return
        self.measure.on_request(dt_util.utcnow(), {k: _as_int(v) for k, v in changes.items()})
        for key, value in changes.items():
            self._written(key, value, data)

    def _request_confirm(self) -> None:
        """One extra report CONFIRM_AFTER_S after a start or a turn (v1.9.6).

        The device takes a new limit but reports it only after 2 to 3 s, and
        the next regular poll can be up to a scan interval away. The extra
        report confirms the start or the turn as soon as it can show, so a
        write the device did not keep is seen and written again after
        CONFIRM_AFTER_S instead of after a whole interval. Not for a trim step:
        those follow one another every second or two.
        """
        hass = getattr(self.coordinator, "hass", None)
        if hass is None or getattr(self, "_confirm_unsub", None) is not None or getattr(self, "_unloaded", False):
            return

        @callback
        def _go(_now: Any) -> None:
            self._confirm_unsub = None
            if getattr(self, "_unloaded", False):
                return
            hass.async_create_task(self.coordinator.async_refresh())

        try:
            self._confirm_unsub = async_call_later(hass, CONFIRM_AFTER_S, _go)
        except Exception:  # noqa: BLE001 - a confirmation must never stop a write
            _LOGGER.debug("extra report after a start or turn could not be scheduled")
            self._confirm_unsub = None

    @callback
    def keep_own_writes(self) -> None:
        """A report fetched too soon after an own write keeps the own value (v1.9.6).

        A report replaces the controller's memory of the device as a whole. One
        that was fetched before an own write, or less than REPORT_SETTLE_S
        after it, can still show the value from before that write: it was
        already on its way, or the device had not updated its report yet. Taken
        as is, a start then reads as nothing running and the trim loop stops
        for a whole poll interval. The own written value stays instead, until
        a report fetched REPORT_SETTLE_S or later after the write; every other
        field of the report (state of charge, power, AC state, SOC limit) is
        taken as reported. Runs after the measured diagnostics, which compare
        the device's own report with what was written.
        """
        data = self.coordinator.data
        started = self.coordinator.fetch_started_at
        if not data or not isinstance(started, datetime):
            return
        kept = []
        reported: dict[str, Any] = {}
        for key, (value, at) in getattr(self, "_own_writes", {}).items():
            if (started - at).total_seconds() < REPORT_SETTLE_S and not self._holds(data, key, value):
                kept.append(f"{key} {data.get(key)} -> {value}")
                reported[key] = data.get(key)
                data[key] = value
        # What this report said before the own values went back in (v1.9.12),
        # for the restart watch only; the loops keep the own values.
        self._reported = (self.coordinator.updated_at, reported)
        if kept:
            self.measure.on_stale_report()
            _LOGGER.debug("report fetched within %s s of an own write; keeping %s", REPORT_SETTLE_S, ", ".join(kept))

    def _written(self, key: str, value: Any, data: dict[str, Any]) -> None:
        """Bookkeeping after a write the device accepted."""
        before = _as_int(data.get(key)) or 0
        data[key] = value
        if key == "outputLimit" and before - (_as_int(value) or 0) >= RAMP_STEP_W:
            # A step down the battery needs a few seconds for (v1.9.7).
            self._ramp_down_at = dt_util.utcnow()
        if key in ("inputLimit", "outputLimit", "acMode", "smartMode"):
            self.__dict__.setdefault("_own_writes", {})[key] = (value, dt_util.utcnow())
        if key == "smartMode" and _as_int(value) == 0:
            self._smart_off_at = dt_util.utcnow()
        if key == "outputLimit" and (_as_int(value) or 0) <= 0 and self._raise_since is not None:
            # The discharge ended, by any path (v1.9.12): the stop rule, a
            # forbidden direction at the SOC limit, standby, the fail-safe, a
            # turn to charging. Its Raise after wait belongs to that run;
            # kept, it showed a wait of an hour while charging and let the
            # first rise of the next run go at once.
            self._reset_raise()
        if (
            key in ("inputLimit", "outputLimit")
            and (_as_int(data.get("inputLimit")) or 0) <= 0
            and (_as_int(data.get("outputLimit")) or 0) <= 0
        ):
            # Both limits at 0: the run that the last relay switch began ends.
            now = dt_util.utcnow()
            self.measure.on_run_end(now, _today(now))
        try:
            written = int(value)
        except (TypeError, ValueError):
            self._last_written.pop(key, None)
        else:
            history = self._last_written.setdefault(key, deque(maxlen=WRITE_HISTORY))
            history.appendleft((written, self._write_source))
            if key in ("inputLimit", "outputLimit"):
                self.measure.on_write(
                    dt_util.utcnow(), key, written, self._meter_reading()[0]
                )
                # A limit above zero arms the standby stop again. The mode loop
                # does that too, but the trim loop can write between two polls:
                # a primary that starts on a meter sample and leaves the group
                # before the next poll would otherwise keep its limit (v1.7.0).
                if written > 0:
                    self._standby_sent = False
                    _OPEN_LIMITS.add(self._stop_key())

    # ── State ────────────────────────────────────────────────────────────

    def _set_state(
        self,
        status: str,
        reason: str,
        target: int = 0,
        direction: str = "none",
        blocked: bool = False,
    ) -> None:
        # SOC protection that waits, for a cheaper quarter or for the sun, says
        # so in the status itself (v1.8.4), not only in an attribute: the mode
        # that runs meanwhile would otherwise hide why nothing charges.
        if self.protect_note and status != "protecting" and self.protect_note not in reason:
            reason = f"{reason}; {self.protect_note}"
        self.state.status = status
        self.state.reason = reason
        self.state.target_power = target
        self.state.direction = direction
        self.state.blocked = blocked
        self.state.attributes = {
            "reason": reason,
            "direction": direction,
            "target_power": target,
            "meter_power": self.state.meter_power,
            "battery_power": self.state.battery_power,
            "hold_cycles": self._hold,
            "mode": self.settings.get(OPT_OPERATION_MODE),
            "idle": self._idle_flag,
            "commanded_limit": self._commanded,
            "last_direction": self._last_direction,
            "writes_enabled": self.settings.get(OPT_OPERATION_MODE) != MODE_STANDBY,
            "trim_direction": self._trim_direction or "none",
            "trim_writes": self._trim_writes,
            "trim_gain": self._trim_factor(),
            "trim_pending": round(self._pending),
            # Adaptive trim threshold (v1.8.4): the meter's median step per
            # sample and the threshold the trim loop uses now.
            "meter_noise_w": None if self.meter_noise() is None else round(self.meter_noise()),
            "trim_threshold_w": self._trim_threshold(),
            # Mode threshold advice from the same samples (v1.8.7); never set.
            "mode_threshold_advice_w": self.mode_threshold_advice(),
            # Limits moved by something other than this controller. Zero in
            # normal operation; the count is what makes an on-device manager
            # visible while the operation mode sits in standby.
            "foreign_writes": self._foreign_writes,
            "second_controller": self.second_controller,
            "meter_source": self.settings.get(OPT_METER_SOURCE),
            "meter_active": self._source_used,
            "trace_file": self.trace.path,
            # SOC protection with Price Control waits for a cheaper quarter (v1.7.6).
            "soc_protection_waits": self.protect_note,
            # Polls of this battery that failed (v1.9.13): today and since start.
            "missed_polls": getattr(self.coordinator, "missed_polls_today", 0),
            "missed_polls_total": getattr(self.coordinator, "missed_polls_total", 0),
            # The profile applied under Configure (v1.10.2), or None.
            "profile": self.settings.stored(OPT_PROFILE) if hasattr(self.settings, "stored") else None,
        }
        # A copy of a Virtual cluster has no entities for Skipped peaks and
        # Relay switches; its status carries them instead (v1.7.5).
        if self.virtual:
            self.state.attributes.update(self.measure.switching_summary(_today(dt_util.utcnow())))
        # Battery cluster (v1.7.0): only while the battery takes part.
        role = getattr(self.settings, "role", None)
        if role is not None and getattr(self.settings, "group", None) is not None:
            self.state.attributes["coordinated_by"] = self.settings.group_name
            self.state.attributes["role"] = role
            if role == "secondary":
                self.state.attributes["follow_limit"] = self.follow_limit

        # One line per decision. The status sensor shows the outcome; this shows
        # the reasoning that led there, which is what you need when a mode does
        # something unexpected three steps into a sequence.
        _LOGGER.debug(
            "%s | %s | dir=%s target=%sW grid=%sW battery=%sW idle=%s commanded=%sW",
            status,
            reason,
            direction,
            target,
            self.state.meter_power,
            self.state.battery_power,
            self._idle_flag,
            self._commanded,
        )


# The device's own pass-through flag: PV straight to the output, the reported
# solar clipped to what leaves it.
PASS_THROUGH = 2


def _signed16(value: float) -> float:
    """A 16-bit reading that came through unsigned, back to its sign.

    A small negative pack power can arrive as a number just under 65536: the
    same bits read without a sign. Nothing a single pack does comes near
    32768 W, so anything above it is read as the negative number it was.
    """
    return value - 65536 if 32767 < value < 65536 else value


def _solar_w(data: dict[str, Any]) -> int:
    """Solar the device reports at its own PV inputs, in watts, never negative.

    Zero for a device that does not report it at all, which is what keeps every
    battery without PV inputs - and every one whose inputs are not connected -
    behaving exactly as before.
    """
    try:
        return max(0, int(float(data.get("solarInputPower"))))
    except (TypeError, ValueError):
        return 0
