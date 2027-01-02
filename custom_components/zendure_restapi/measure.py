"""Measured diagnostics: what the battery actually does, from its own readings.

The settings of price control and of the controller are figures somebody
typed in once: a charge and a discharge efficiency, a usable capacity, a wear
cost. This module measures them while the battery runs, so the settings can
be checked against the battery instead of against a data sheet. Nothing here
steers. The controller feeds it and the sensors read it.

Measured, per battery (v1.6.3):

* **Charge and discharge efficiency**, per block of charging or discharging of
  at least 1 kWh, weighted by energy: AC from the grid against DC into the
  cells, DC out of the cells against AC to the house. A single reading at
  one moment, as the older Charge and Discharge efficiency sensors give,
  swings with the power; a whole block does not.
* **Round trip (AC and DC)**, per cycle between two moments at the same SOC
  bound (full to full, or empty to empty) with at least 2 kWh each way. The
  AC figure is what a cycle really costs, idle draw included: on the
  reference installation 86.2 % against 90.0 % for the two block efficiencies
  multiplied. The DC figure is what the cells and the battery management
  keep; the gap between the two is the converter.
* **Usable capacity**, the DC energy from the upper to the lower bound in one
  discharge, without charging in between.
* **Full cycles**, the DC energy discharged divided by the nominal capacity.
* **Standby draw**, the median DC draw while both limits are zero and the
  battery rests, over the last 24 hours, weighted by time.
* **Response time**, from a limit write of at least 200 W until the grid has
  moved by 90 % of that step, on the meter. The battery's own reading is
  polled every ten seconds and would measure the poll; without a meter it is
  the fallback.
* **Grid tracking error**, the median distance between the grid and the
  buffer while a smart mode balances, over the last 24 hours, weighted by
  time. Moments the battery cannot do more (at its ceiling, or with the limit
  at zero and the grid asking for less) are left out: that is the house
  outrunning the battery, not the loop.
* **Realized margin**, per day: what discharging brought in minus what
  charging cost, at the prices of the moment, with the change in stored
  energy valued at the day's average import price after discharge loss. Wear
  is not deducted; it is an attribute. Only with a price control entry, which
  supplies the prices.

Everything is integrated from power with the trapezoid rule, skipping gaps
longer than a minute. Pure Python, so it can be replayed on a trace.
"""

from __future__ import annotations

from collections import deque
from collections.abc import Callable
from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone
from statistics import median
from typing import Any

from .const import DEVICE_SELF_CHARGE_W, REPORT_SETTLE_S
from .controlcost import ControlCost
from .economics import SOURCE_COST_PRICE, SOURCE_PRICE_CONTROL, Economics
from .profiles import EfficiencyCurve, HouseProfile, UsageProfile
from .running import RunningTotal

# ── Thresholds ───────────────────────────────────────────────────────────

GAP_SECONDS = 60            # a longer gap between readings is not bridged
BLOCK_POWER_W = 50          # charging or discharging, as opposed to resting
BLOCK_IDLE_END = 120        # seconds without either before a block closes
BLOCK_MIN_KWH = 1.0         # AC, for a block to count
CYCLE_MIN_KWH = 2.0         # AC each way, for a cycle to count
CYCLE_MAX_HOURS = 72
CAPACITY_MIN_KWH = 1.0      # DC out, for a capacity measurement to count
CAPACITY_MAX_CHARGE = 0.1   # DC in during that discharge, as a share of DC out
EFFICIENCY_RANGE = (0.5, 1.0)
KEEP = 5                    # blocks, cycles and capacities kept per kind

REST_AC_W = 10              # AC below this with both limits zero is resting
REST_SETTLE = 30            # seconds of rest before the draw counts (see README)
STANDBY_ALERT_W = 15        # median above this: closed backup mode is not in effect
STANDBY_CLEAR_W = 12
STANDBY_ALERT_SECONDS = 3600  # of rest in the window before the alert may fire

RESPONSE_MIN_STEP_W = 200
RESPONSE_SHARE = 0.9
RESPONSE_TIMEOUT = 60
RESPONSE_KEEP = 20

TRACKING_MAX_WEIGHT = 10    # seconds one meter sample may stand for

# Lost writes (v1.6.4). Zendure's own integration measured that a SolarFlow takes one command
# per ~1.3 s and drops one that follows sooner: 25 % lost at 1 Hz, none at 2 s.
# A limit write is checked against the device's own report once that report
# was requested at least ECHO_SETTLE after the write and no newer write to the
# same limit came in between. A write the controller repeats with the same
# value counts as lost too: it only repeats one when a report showed something
# else, and that repeat usually comes before the check could. Each is filed by
# the time since the command before it, of any property.
# The device shows a new limit in its report only after some 2 to 3 s, so a
# report fetched sooner can show the value from before the write: at 2 s that
# counted writes as lost that were not (v1.9.6). Equal to REPORT_SETTLE_S, the
# time in which the controller keeps its own written value.
ECHO_SETTLE = float(REPORT_SETTLE_S)
# The time from a limit write to the first report that shows it (v1.9.6).
ECHO_DELAY_KEEP = 20
GAP_BINS = ((1.3, "under_1_3_s"), (2.0, "1_3_to_2_s"), (float("inf"), "2_s_or_more"))
LOST_KEEP = 20
# A run that stops or turns again within this many seconds of its start counts
# as short (v1.7.4): the trace of a battery that was late for a peak, hunting.
SHORT_RUN_S = 120.0
HISTOGRAM_HOURS = 24
HISTOGRAM_TOP = 2000        # W; larger values go in the top bin


def _kwh(power_w: float, seconds: float) -> float:
    return power_w * seconds / 3_600_000.0


def _iso(moment: datetime) -> str:
    return moment.isoformat(timespec="seconds")


def _parse(value: Any) -> datetime | None:
    try:
        return datetime.fromisoformat(value) if isinstance(value, str) else None
    except ValueError:
        return None


# ── Time-weighted histogram ──────────────────────────────────────────────


class TimeHistogram:
    """Seconds spent per whole watt, in hourly buckets, over a rolling window.

    Bounded in memory whatever the sample rate, and a median by time rather
    than by sample count, so a one-second meter and a ten-second one give the
    same answer.
    """

    def __init__(self, hours: int = HISTOGRAM_HOURS) -> None:
        self.hours = hours
        self.buckets: dict[int, dict[int, float]] = {}

    @staticmethod
    def _hour(now: datetime) -> int:
        return int(now.timestamp() // 3600)

    def add(self, now: datetime, value: float, seconds: float) -> None:
        if seconds <= 0:
            return
        key = min(HISTOGRAM_TOP, max(0, round(abs(value))))
        bucket = self.buckets.setdefault(self._hour(now), {})
        bucket[key] = bucket.get(key, 0.0) + seconds
        self.prune(now)

    def prune(self, now: datetime) -> None:
        oldest = self._hour(now) - self.hours + 1
        for hour in [h for h in self.buckets if h < oldest]:
            del self.buckets[hour]

    def merged(self) -> dict[int, float]:
        out: dict[int, float] = {}
        for bucket in self.buckets.values():
            for key, seconds in bucket.items():
                out[key] = out.get(key, 0.0) + seconds
        return out

    def seconds(self) -> float:
        return sum(self.merged().values())

    def quantile(self, share: float) -> int | None:
        merged = self.merged()
        total = sum(merged.values())
        if total <= 0:
            return None
        running = 0.0
        for key in sorted(merged):
            running += merged[key]
            if running >= share * total:
                return key
        return max(merged)

    def to_dict(self) -> dict[str, Any]:
        return {str(h): {str(k): round(v, 1) for k, v in b.items()} for h, b in self.buckets.items()}

    def load(self, data: Any) -> None:
        self.buckets = {}
        if not isinstance(data, dict):
            return
        for hour, bucket in data.items():
            try:
                self.buckets[int(hour)] = {int(k): float(v) for k, v in bucket.items()}
            except (TypeError, ValueError, AttributeError):
                continue


# ── Blocks ───────────────────────────────────────────────────────────────


@dataclass
class _Block:
    direction: str          # "charge" or "discharge"
    start: datetime
    last_active: datetime
    ac_kwh: float = 0.0
    dc_kwh: float = 0.0
    seconds: float = 0.0


@dataclass
class Prices:
    """What price control knows at this moment, per kWh in its currency."""

    import_price: float
    export_value: float
    eta_discharge: float = 0.95
    wear: float = 0.0


@dataclass
class MarginDay:
    """One day of the battery's money."""

    day: str
    cost: float = 0.0
    revenue: float = 0.0
    from_grid_kwh: float = 0.0
    from_surplus_kwh: float = 0.0
    to_house_kwh: float = 0.0
    to_grid_kwh: float = 0.0
    dc_in_kwh: float = 0.0
    dc_out_kwh: float = 0.0
    priced_seconds: float = 0.0
    import_seconds: float = 0.0     # import price × seconds, for the average
    eta_discharge: float = 0.95
    wear: float = 0.0
    unpriced_kwh: float = 0.0       # AC moved while no price was known

    @property
    def average_import(self) -> float | None:
        return self.import_seconds / self.priced_seconds if self.priced_seconds else None

    @property
    def stock_kwh(self) -> float:
        return self.dc_in_kwh - self.dc_out_kwh

    @property
    def stock_value(self) -> float | None:
        price = self.average_import
        return None if price is None else self.stock_kwh * self.eta_discharge * price

    @property
    def result(self) -> float | None:
        if self.priced_seconds <= 0:
            return None
        return self.revenue - self.cost + (self.stock_value or 0.0)

    def summary(self) -> dict[str, Any]:
        result = self.result
        return {
            "day": self.day,
            "result": None if result is None else round(result, 2),
            "revenue": round(self.revenue, 2),
            "cost": round(self.cost, 2),
            "stock_change_kwh": round(self.stock_kwh, 2),
            "stock_value": None if self.stock_value is None else round(self.stock_value, 2),
            "charged_from_grid_kwh": round(self.from_grid_kwh, 2),
            "charged_from_surplus_kwh": round(self.from_surplus_kwh, 2),
            "discharged_to_house_kwh": round(self.to_house_kwh, 2),
            "discharged_to_grid_kwh": round(self.to_grid_kwh, 2),
            "average_import_price": None if self.average_import is None else round(self.average_import, 5),
            "wear": round(self.dc_out_kwh * self.wear, 2),
            "unpriced_kwh": round(self.unpriced_kwh, 2),
        }

    def to_dict(self) -> dict[str, Any]:
        return dict(self.__dict__)

    @classmethod
    def from_dict(cls, data: Any) -> MarginDay | None:
        if not isinstance(data, dict) or "day" not in data:
            return None
        known = {k: v for k, v in data.items() if k in cls.__dataclass_fields__}
        try:
            return cls(**known)
        except TypeError:
            return None


# ── The measurement ──────────────────────────────────────────────────────


@dataclass
class Sample:
    """One battery poll, as the controller reads it.

    `ac_w` and `dc_w` are positive while discharging. `grid_w` is positive
    while importing, None without a meter.
    """

    now: datetime
    today: str
    ac_w: float
    dc_w: float | None
    soc: int | None
    soc_limit: int | None
    input_limit: int | None
    output_limit: int | None
    grid_w: float | None = None
    capacity_kwh: float | None = None
    soc_floor: float | None = None      # minSoc, percent
    soc_ceiling: float | None = None    # socSet, percent


# The parts a stored file of this version holds; one that lacks some was
# written by an older version, or by one that dropped them (v1.10.4).
STORED_PARTS = (
    "blocks", "cycles", "capacities", "standby", "tracking", "writes",
    "switching", "margin_running", "curve", "house", "usage", "control", "economics",
)


@dataclass
class BatteryMeasure:
    """All measured diagnostics of one battery. Fed by the controller."""

    # Cumulative, kWh, since this version started measuring.
    ac_in: float = 0.0
    ac_out: float = 0.0
    dc_in: float = 0.0
    dc_out: float = 0.0
    since: str | None = None

    blocks: dict[str, deque] = field(
        default_factory=lambda: {"charge": deque(maxlen=KEEP), "discharge": deque(maxlen=KEEP)}
    )
    cycles: deque = field(default_factory=lambda: deque(maxlen=KEEP))
    capacities: deque = field(default_factory=lambda: deque(maxlen=KEEP))
    anchors: dict[str, dict[str, Any]] = field(default_factory=dict)
    capacity_kwh: float | None = None

    standby: TimeHistogram = field(default_factory=TimeHistogram)
    standby_alert: bool = False
    tracking: TimeHistogram = field(default_factory=TimeHistogram)
    responses: deque = field(default_factory=lambda: deque(maxlen=RESPONSE_KEEP))
    response_timeouts: int = 0
    writes: dict[str, dict[str, int]] = field(
        default_factory=lambda: {name: {"checked": 0, "lost": 0} for _, name in GAP_BINS}
    )
    lost_recent: deque = field(default_factory=lambda: deque(maxlen=LOST_KEEP))
    # Seconds from a limit write to the first report that showed it, and the
    # reports in which the controller kept its own written value (v1.9.6).
    echo_delays: deque = field(default_factory=lambda: deque(maxlen=ECHO_DELAY_KEEP))
    # The same time between two bounds (v1.9.8): the last report that did not
    # show the write yet, and the first that did. Fetched every 10 s, the
    # first report alone measures the poll, not the device.
    echo_windows: deque = field(default_factory=lambda: deque(maxlen=ECHO_DELAY_KEEP))
    stale_reports: int = 0
    # Skipped peaks and relay switches (v1.7.4): what Start after held back,
    # and what the battery did switch, today and in total.
    switching: dict[str, Any] = field(default_factory=lambda: _new_switching(None))

    margin: MarginDay | None = None
    margin_yesterday: dict[str, Any] | None = None
    # The realized margin since the start (v1.10.3), from the days' results.
    margin_running: RunningTotal = field(default_factory=RunningTotal)
    price_source: Callable[[], Prices | None] | None = None
    # The books (v1.10.3): as price_source, or the cluster's Price Control
    # while the battery takes part; None reads price_source.
    book_price_source: Callable[[], Prices | None] | None = None
    # Profiles of the battery's own use (v1.8.7): see profiles.py.
    curve: EfficiencyCurve = field(default_factory=EfficiencyCurve)
    house: HouseProfile = field(default_factory=HouseProfile)
    usage: UsageProfile = field(default_factory=UsageProfile)
    # Local time for the profiles, and the stop threshold and Start after the
    # house load is judged against; set by the controller.
    local: Callable[[datetime], datetime] | None = None
    house_settings: Callable[[], tuple[float, float]] | None = None
    # The house load beyond the grid and this battery (v1.10.0): the other
    # batteries of a cluster while it takes part, and the solar power from
    # outside the batteries. None: nothing beyond, as before.
    house_extra: Callable[[], float] | None = None
    # The books (v1.10.1): energy flows and what they are worth; without a
    # Price Control at Cost price.
    economics: Economics = field(default_factory=Economics)
    cost_price: Callable[[], float] | None = None
    # What the battery cost (v1.10.4), for the payback; set by the controller.
    investment: Callable[[], float] | None = None
    # Full cycles the battery is rated for, and where the figure comes from (v1.10.4).
    rated_cycles: Callable[[], tuple[int, str]] | None = None
    # What the control costs, per day (v1.9.4): see controlcost.py.
    control: ControlCost = field(default_factory=ControlCost)

    # Transient: not stored.
    _last: Sample | None = None
    _block: _Block | None = None
    _bound: int | None = None
    _rest_since: datetime | None = None
    _pending: dict[str, Any] | None = None
    _last_grid_at: datetime | None = None
    _last_command_at: datetime | None = None
    _echo: dict[str, dict[str, Any]] = field(default_factory=dict)
    _run_since: datetime | None = None
    # Parts of the stored file this version does not know (v1.10.4): written
    # back unchanged, so an older version in between does not lose them.
    _unknown: dict[str, Any] = field(default_factory=dict)
    # The parts the stored file lacked at the last load (v1.10.4).
    missing: list[str] = field(default_factory=list)

    # ── Battery polls ────────────────────────────────────────────────

    def battery_sample(self, s: Sample) -> None:
        """Fold one battery poll into every measurement."""
        if self.since is None:
            self.since = s.today
        if s.capacity_kwh:
            self.capacity_kwh = s.capacity_kwh
        last = self._last
        self._last = s
        seconds = (s.now - last.now).total_seconds() if last is not None else 0.0
        if last is not None and 0 < seconds <= GAP_SECONDS:
            self._integrate(last, s, seconds)
        self._standby(s, seconds if 0 < seconds <= GAP_SECONDS else 0.0)
        self._bounds(s)
        self._response(s)
        self.curve.add(s.now, s.ac_w, s.dc_w)

    def _integrate(self, a: Sample, b: Sample, seconds: float) -> None:
        ac = (a.ac_w + b.ac_w) / 2
        ac_in = _kwh(max(0.0, -ac), seconds)
        ac_out = _kwh(max(0.0, ac), seconds)
        dc_in = dc_out = 0.0
        if a.dc_w is not None and b.dc_w is not None:
            dc = (a.dc_w + b.dc_w) / 2
            dc_in = _kwh(max(0.0, -dc), seconds)
            dc_out = _kwh(max(0.0, dc), seconds)
        self.ac_in += ac_in
        self.ac_out += ac_out
        self.dc_in += dc_in
        self.dc_out += dc_out
        self._blocks(b, ac_in, ac_out, dc_in, dc_out, seconds)
        self._margin(a, b, seconds, ac_in, ac_out, dc_in, dc_out)
        self._economics(a, b, seconds, ac_in, ac_out, dc_in, dc_out)
        self.usage.add(self._local(b.now), ac_in, ac_out)

    # ── Block efficiency ─────────────────────────────────────────────

    def _blocks(self, s: Sample, ac_in, ac_out, dc_in, dc_out, seconds) -> None:
        direction = (
            "charge" if s.ac_w < -BLOCK_POWER_W
            else "discharge" if s.ac_w > BLOCK_POWER_W
            else None
        )
        block = self._block
        if block is not None and (
            (direction is not None and direction != block.direction)
            or (direction is None and (s.now - block.last_active).total_seconds() > BLOCK_IDLE_END)
            or s.dc_w is None
        ):
            self._close_block(s.now)
            block = None
        if direction is not None and s.dc_w is not None:
            if block is None:
                block = self._block = _Block(direction, s.now, s.now)
            block.last_active = s.now
        if block is not None:
            if block.direction == "charge":
                block.ac_kwh += ac_in
                block.dc_kwh += dc_in
            else:
                block.ac_kwh += ac_out
                block.dc_kwh += dc_out
            if direction == block.direction:
                block.seconds += seconds

    def _close_block(self, now: datetime) -> None:
        block, self._block = self._block, None
        if block is None or block.ac_kwh < BLOCK_MIN_KWH or block.dc_kwh <= 0:
            return
        if block.direction == "charge":
            eff = block.dc_kwh / block.ac_kwh
        else:
            eff = block.ac_kwh / block.dc_kwh
        if not EFFICIENCY_RANGE[0] <= eff <= EFFICIENCY_RANGE[1]:
            return
        self.blocks[block.direction].append({
            "end": _iso(block.last_active),
            "ac_kwh": round(block.ac_kwh, 3),
            "dc_kwh": round(block.dc_kwh, 3),
            "efficiency": round(eff * 100, 1),
            "average_w": round(block.ac_kwh * 3_600_000 / block.seconds) if block.seconds else None,
        })

    def block_efficiency(self, direction: str) -> float | None:
        blocks = self.blocks[direction]
        ac = sum(b["ac_kwh"] for b in blocks)
        dc = sum(b["dc_kwh"] for b in blocks)
        if not ac or not dc:
            return None
        return round((dc / ac if direction == "charge" else ac / dc) * 100, 1)

    # ── Cycles and capacity, at the SOC bounds ───────────────────────

    def _snapshot(self, s: Sample) -> dict[str, Any]:
        return {
            "at": _iso(s.now), "soc": s.soc,
            "ac_in": self.ac_in, "ac_out": self.ac_out,
            "dc_in": self.dc_in, "dc_out": self.dc_out,
        }

    @staticmethod
    def _bound_of(s: Sample) -> str | None:
        """At a SOC bound and stopped there: 'full', 'empty' or None.

        The device flags its own bounds (socLimit), but a battery steered to
        its lower limit and stopped there by the controller, as the day plan
        does, never raises the flag. Reaching the limit and resting there
        counts as well.
        """
        if s.soc_limit == 1:
            return "full"
        if s.soc_limit == 2:
            return "empty"
        if s.soc is None or abs(s.ac_w) > BLOCK_POWER_W:
            return None
        if s.soc_ceiling is not None and s.soc >= s.soc_ceiling:
            return "full"
        if s.soc_floor is not None and s.soc <= s.soc_floor:
            return "empty"
        return None

    def _bounds(self, s: Sample) -> None:
        kind = self._bound_of(s)
        arrived = kind is not None and kind != self._bound
        self._bound = kind
        if not arrived or s.soc is None:
            return
        snap = self._snapshot(s)
        previous = self.anchors.get(kind)
        if previous is not None:
            self._cycle(kind, previous, snap)
        if kind == "empty":
            full = self.anchors.get("full")
            empty = self.anchors.get("empty")
            if full is not None and (empty is None or full["at"] > empty["at"]):
                self._capacity(full, snap)
        self.anchors[kind] = snap

    def _cycle(self, kind: str, a: dict[str, Any], b: dict[str, Any]) -> None:
        start, end = _parse(a["at"]), _parse(b["at"])
        if start is None or end is None or a["soc"] != b["soc"]:
            return
        if end - start > timedelta(hours=CYCLE_MAX_HOURS):
            return
        d = {k: b[k] - a[k] for k in ("ac_in", "ac_out", "dc_in", "dc_out")}
        if d["ac_in"] < CYCLE_MIN_KWH or d["ac_out"] < CYCLE_MIN_KWH or d["dc_in"] <= 0:
            return
        rt_ac = d["ac_out"] / d["ac_in"]
        rt_dc = d["dc_out"] / d["dc_in"]
        if not EFFICIENCY_RANGE[0] <= rt_ac <= EFFICIENCY_RANGE[1]:
            return
        self.cycles.append({
            "start": a["at"], "end": b["at"], "bound": kind, "soc": b["soc"],
            "ac_in_kwh": round(d["ac_in"], 3), "ac_out_kwh": round(d["ac_out"], 3),
            "dc_in_kwh": round(d["dc_in"], 3), "dc_out_kwh": round(d["dc_out"], 3),
            "round_trip_ac": round(rt_ac * 100, 1), "round_trip_dc": round(rt_dc * 100, 1),
        })

    def round_trip(self, side: str) -> float | None:
        if not self.cycles:
            return None
        out = sum(c[f"{side}_out_kwh"] for c in self.cycles)
        into = sum(c[f"{side}_in_kwh"] for c in self.cycles)
        return round(out / into * 100, 1) if into else None

    def round_trip_attributes(self) -> dict[str, Any]:
        """A whole round trip, AC in to AC out (v1.10.4): what the cycles add
        up to, next to the inverter alone (charge x discharge, AC to DC and
        back) and the power bands in which that was measured."""
        cycles = list(self.cycles)
        charge, discharge = self.block_efficiency("charge"), self.block_efficiency("discharge")
        bands = {d: [row["band_w"] for row in self.curve.spot(d)] for d in ("charge", "discharge")}
        return {
            "cycles": cycles,
            "cycle_count": len(cycles),
            "ac_in_kwh": round(sum(c["ac_in_kwh"] for c in cycles), 3),
            "ac_out_kwh": round(sum(c["ac_out_kwh"] for c in cycles), 3),
            "round_trip_dc": self.round_trip("dc"),
            "inverter_charge": charge,
            "inverter_discharge": discharge,
            "inverter_round_trip": round(charge * discharge / 100, 1) if charge and discharge else None,
            "charge_bands_w": bands["charge"],
            "discharge_bands_w": bands["discharge"],
            "basis": "AC out / AC in between two moments at the same SOC bound, last 5: inverter, cells, battery "
                     "management and standby together. inverter_*: AC/DC per block of at least 1 kWh; *_bands_w: "
                     "the power bands those were measured in. Shown, not used by Price Control, which plans with "
                     "Charge efficiency and Discharge efficiency",
        }

    def _capacity(self, full: dict[str, Any], empty: dict[str, Any]) -> None:
        out = empty["dc_out"] - full["dc_out"]
        into = empty["dc_in"] - full["dc_in"]
        if out < CAPACITY_MIN_KWH or into > CAPACITY_MAX_CHARGE * out:
            return
        self.capacities.append({
            "end": empty["at"], "kwh": round(out - into, 3),
            "from_soc": full["soc"], "to_soc": empty["soc"],
        })

    @property
    def usable_capacity(self) -> float | None:
        return self.capacities[-1]["kwh"] if self.capacities else None

    @property
    def full_cycles(self) -> float | None:
        if not self.capacity_kwh:
            return None
        return round(self.dc_out / self.capacity_kwh, 2)

    # ── Standby draw ─────────────────────────────────────────────────

    def _standby(self, s: Sample, seconds: float) -> None:
        resting = (
            s.input_limit == 0 and s.output_limit == 0
            and abs(s.ac_w) < REST_AC_W and s.dc_w is not None
        )
        if not resting:
            self._rest_since = None
            return
        if self._rest_since is None:
            self._rest_since = s.now
            return
        if (s.now - self._rest_since).total_seconds() >= REST_SETTLE and seconds:
            self.standby.add(s.now, s.dc_w, seconds)
        median_w = self.standby_draw
        if median_w is None or self.standby.seconds() < STANDBY_ALERT_SECONDS:
            self.standby_alert = False
        elif median_w > STANDBY_ALERT_W:
            self.standby_alert = True
        elif median_w < STANDBY_CLEAR_W:
            self.standby_alert = False

    @property
    def standby_draw(self) -> int | None:
        return self.standby.quantile(0.5)

    # ── Response time ────────────────────────────────────────────────

    def on_write(self, now: datetime, key: str, value: int, grid_w: float | None) -> None:
        """A limit write by the controller: start timing when it is a real step."""
        if key not in ("inputLimit", "outputLimit") or self._last is None:
            return
        target = value if key == "outputLimit" else -value
        if value == 0 and self._pending is not None and (
            (key == "inputLimit") == (self._pending["target"] > 0)
        ):
            # Clearing the opposite direction on the way to a new one.
            return
        start = self._last.ac_w
        if abs(target - start) >= RESPONSE_MIN_STEP_W:
            self._pending = {"at": now, "start": start, "target": target, "grid": grid_w}
        elif self._pending is not None:
            self._pending["target"] = target

    def _settle(self, now: datetime, share: float) -> None:
        pending = self._pending
        if pending is None:
            return
        elapsed = (now - pending["at"]).total_seconds()
        if share >= RESPONSE_SHARE:
            kind = "stop" if abs(pending["target"]) < abs(pending["start"]) else "start"
            self.responses.append({"s": round(elapsed, 1), "kind": kind})
            self._pending = None
        elif elapsed > RESPONSE_TIMEOUT:
            self.response_timeouts += 1
            self._pending = None

    def _response(self, s: Sample) -> None:
        """Battery poll: drop a step the device refuses; time it here without a meter."""
        pending = self._pending
        if pending is None:
            return
        step = pending["target"] - pending["start"]
        if (
            abs(step) < RESPONSE_MIN_STEP_W
            or (pending["target"] < 0 and s.soc_limit == 1)
            or (pending["target"] > 0 and s.soc_limit == 2)
        ):
            self._pending = None   # no real step, or the device closed that direction
            return
        if pending["grid"] is None:
            self._settle(s.now, (s.ac_w - pending["start"]) / step)

    def _response_grid(self, now: datetime, grid_w: float) -> None:
        pending = self._pending
        if pending is None or pending["grid"] is None:
            return
        # More discharge lowers the grid, more charge raises it.
        expected = -(pending["target"] - pending["start"])
        if abs(expected) < RESPONSE_MIN_STEP_W:
            self._pending = None
            return
        self._settle(now, (grid_w - pending["grid"]) / expected)

    def response_median(self, kind: str | None = None) -> float | None:
        values = [r["s"] for r in self.responses if kind is None or r["kind"] == kind]
        return round(median(values), 1) if values else None

    @property
    def response_time(self) -> float | None:
        return self.response_median()

    # ── Grid tracking ────────────────────────────────────────────────

    def grid_sample(self, now: datetime, grid_w: float | None, error_w: float | None) -> None:
        """One meter sample: the grid, and its distance from the buffer while
        balancing (None otherwise)."""
        if grid_w is not None:
            self._response_grid(now, grid_w)
            self._house(now, grid_w)
        last, self._last_grid_at = self._last_grid_at, now
        if last is not None:
            self.control.tracking_sample((now - last).total_seconds(), error_w)
        if error_w is None or last is None:
            return
        seconds = min(TRACKING_MAX_WEIGHT, (now - last).total_seconds())
        self.tracking.add(now, error_w, seconds)

    def _house(self, now: datetime, grid_w: float) -> None:
        """The house load is the grid plus what the battery gives (v1.8.7), plus
        what the other batteries of a cluster give and the solar power from
        outside the batteries (v1.10.0): what the house uses, whoever supplies it."""
        battery = self._last
        if battery is None or (now - battery.now).total_seconds() > GAP_SECONDS:
            return
        threshold, min_s = self.house_settings() if self.house_settings else (0.0, 0.0)
        extra = 0.0
        if self.house_extra is not None:
            try:
                extra = float(self.house_extra() or 0.0)
            except Exception:  # noqa: BLE001 - measuring never stops the battery
                extra = 0.0
        self.house.add(self._local(now), grid_w + battery.ac_w + extra, battery.ac_w, threshold, min_s)

    def _local(self, moment: datetime) -> datetime:
        return self.local(moment) if self.local else moment

    def expected_house_load(self) -> float | None:
        """The house load the profile expects for this quarter, W."""
        return self.house.expected(self._local(datetime.now(timezone.utc)))

    def expected_house_from(self) -> str | None:
        """Where the expected house load comes from (see HouseProfile.lookup)."""
        return self.house.lookup(self._local(datetime.now(timezone.utc)))[1]

    def average_power(self, direction: str) -> float | None:
        """The average AC power of the recent blocks of one direction."""
        powers = [b["average_w"] for b in self.blocks[direction] if b.get("average_w")]
        return sum(powers) / len(powers) if powers else None

    def curve_attributes(self, direction: str) -> dict[str, Any]:
        return self.curve.attributes(
            direction, list(self.cycles), self.average_power("charge"), self.average_power("discharge")
        )

    @property
    def tracking_error(self) -> int | None:
        return self.tracking.quantile(0.5)

    # ── Lost writes ──────────────────────────────────────────────────

    def on_command(self, now: datetime, key: str, value: Any) -> None:
        """One property the controller wrote in a request of its own."""
        self.on_request(now, {key: value})

    def on_request(self, now: datetime, written: dict[str, Any]) -> None:
        """One request, with every property in it; a limit is kept to check
        against the report. The gap runs from the request before it."""
        previous, self._last_command_at = self._last_command_at, now
        gap = (now - previous).total_seconds() if previous is not None else None
        for key, value in written.items():
            if key in ("inputLimit", "outputLimit"):
                self._pending_limit(now, key, value, gap)
        if written.get("inputLimit") == 0 and written.get("outputLimit") == 0:
            self.control.on_limits_zero(now)

    def _pending_limit(self, now: datetime, key: str, value: Any, gap: float | None) -> None:
        pending = self._echo.get(key)
        if pending is not None and pending["value"] == value:
            # The same limit again: the controller only repeats a value when a
            # fresh report showed something else, so the device did not keep
            # it. Unless the device closed that direction at its SOC bound.
            soc_limit = self._last.soc_limit if self._last is not None else None
            closed = (key == "inputLimit" and soc_limit == 1) or (key == "outputLimit" and soc_limit == 2)
            # At its lower bound the device sets a small charge limit itself (its
            # own SOC protection); a 0 written again over it is not lost (v1.7.5).
            self_charge = key == "inputLimit" and soc_limit == 2 and value == 0
            if not closed and not self_charge:
                self._file(key, pending, reported=None, lost=True)
        self._echo[key] = {"at": now, "value": value, "gap": gap}

    def _file(self, key: str, pending: dict[str, Any], reported: Any, lost: bool) -> None:
        gap = pending["gap"]
        name = GAP_BINS[-1][1] if gap is None else next(n for limit, n in GAP_BINS if gap < limit)
        counts = self.writes.setdefault(name, {"checked": 0, "lost": 0})
        counts["checked"] += 1
        if lost:
            counts["lost"] += 1
            self.lost_recent.append({
                "at": _iso(pending["at"]), "key": key, "written": pending["value"],
                "reported": reported, "gap_s": None if gap is None else round(gap, 2),
            })

    def check_echo(self, fetched_at: datetime | None, reported: dict[str, Any], soc_limit: int | None) -> None:
        """A fresh report: did the device keep the last limit written before it?"""
        if fetched_at is None:
            return
        for key, pending in list(self._echo.items()):
            elapsed = (fetched_at - pending["at"]).total_seconds()
            try:
                got = int(float(reported.get(key)))
            except (TypeError, ValueError):
                got = None
            if got is not None and got == pending["value"] and "shown" not in pending and elapsed >= 0:
                pending["shown"] = elapsed
                self.echo_delays.append(round(elapsed, 1))
                self.echo_windows.append((round(pending.get("before", 0.0), 1), round(elapsed, 1)))
            elif "shown" not in pending and elapsed >= 0:
                pending["before"] = max(pending.get("before", 0.0), elapsed)
            if elapsed < ECHO_SETTLE:
                continue
            del self._echo[key]
            if got is None:
                continue
            closed = got == 0 and (
                (key == "inputLimit" and soc_limit == 1) or (key == "outputLimit" and soc_limit == 2)
            )
            if closed:
                continue  # the device closed that direction at its SOC bound itself
            if (key == "inputLimit" and soc_limit == 2 and pending["value"] == 0
                    and 0 < got <= DEVICE_SELF_CHARGE_W):
                continue  # its own SOC protection charging at the lower bound (v1.7.5)
            self._file(key, pending, reported=got, lost=got != pending["value"])

    def on_stale_report(self) -> None:
        """A report fetched too soon after an own write; the own value was kept (v1.9.6)."""
        self.stale_reports += 1

    @staticmethod
    def _median(values: list[float]) -> float | None:
        if not values:
            return None
        values = sorted(values)
        middle = len(values) // 2
        if len(values) % 2:
            return values[middle]
        return round((values[middle - 1] + values[middle]) / 2, 1)

    @property
    def echo_delay(self) -> float | None:
        """Median seconds until a report showed a write: the middle of its two bounds (v1.9.8)."""
        if self.echo_windows:
            return self._median([round((low + high) / 2, 1) for low, high in self.echo_windows])
        return self._median(list(self.echo_delays))

    @property
    def echo_delay_bounds(self) -> tuple[float | None, float | None]:
        """Median lower and upper bound: the last report without the write, the first with it (v1.9.8)."""
        if not self.echo_windows:
            return None, None
        return (self._median([low for low, _ in self.echo_windows]),
                self._median([high for _, high in self.echo_windows]))

    @property
    def lost_writes(self) -> int:
        return sum(c["lost"] for c in self.writes.values())

    @property
    def checked_writes(self) -> int:
        return sum(c["checked"] for c in self.writes.values())

    # ── Skipped peaks and relay switches (v1.7.4) ───────────────────

    def _switching_today(self, today: str) -> dict[str, Any]:
        sw = self.switching
        if sw.get("day") != today:
            fresh = _new_switching(today)
            fresh["skipped"]["total"] = sw.get("skipped", {}).get("total", 0)
            fresh["followed"]["total"] = sw.get("followed", {}).get("total", 0)
            fresh["relay"]["total"] = sw.get("relay", {}).get("total", 0)
            fresh["relay"]["short_total"] = sw.get("relay", {}).get("short_total", 0)
            self.switching = sw = fresh
        return sw

    def on_skipped_peak(
        self, today: str, direction: str, seconds: float, wh: float, running: bool = False,
    ) -> None:
        """A start Start after held back, and that never came: the demand fell back in time.

        Since v1.8.3 also a raise Raise after held back while a direction ran
        (`running`): counted the same, and apart as `while_running_today`.
        """
        sk = self._switching_today(today)["skipped"]
        sk["total"] += 1
        sk["today"] += 1
        sk[f"{direction}_today"] = sk.get(f"{direction}_today", 0) + 1
        if running:
            sk["while_running_today"] = sk.get("while_running_today", 0) + 1
        sk["wh_today"] = round(sk["wh_today"] + max(0.0, wh), 1)
        sk["longest_s_today"] = round(max(sk["longest_s_today"], seconds), 1)

    def on_followed_peak(self, today: str, seconds: float, import_wh: float, export_wh: float) -> None:
        """A running direction followed a short peak up and came back down (v1.8.3).

        What a raise costs when the demand is gone again before the battery
        has settled: the grid takes the start of the peak, and the battery's
        late fall back is exported. Counted to show how often it happens.
        """
        fp = self._switching_today(today)["followed"]
        fp["total"] += 1
        fp["today"] += 1
        fp["import_wh_today"] = round(fp["import_wh_today"] + max(0.0, import_wh), 1)
        fp["export_wh_today"] = round(fp["export_wh_today"] + max(0.0, export_wh), 1)
        fp["longest_s_today"] = round(max(fp["longest_s_today"], seconds), 1)

    def on_relay(self, now: datetime, today: str, kind: str) -> None:
        """A start from standstill or a change of direction the controller ordered."""
        if kind == "reversal":
            self._end_run(now, today)
        rl = self._switching_today(today)["relay"]
        rl["total"] += 1
        rl["today"] += 1
        rl[f"{kind}s_today"] = rl.get(f"{kind}s_today", 0) + 1
        self._run_since = now

    def on_run_end(self, now: datetime, today: str) -> None:
        """Both limits back at 0: the run that the last switch began has ended."""
        self._end_run(now, today)

    def _end_run(self, now: datetime, today: str) -> None:
        since, self._run_since = self._run_since, None
        if since is None:
            return
        if (now - since).total_seconds() < SHORT_RUN_S:
            rl = self._switching_today(today)["relay"]
            rl["short_today"] += 1
            rl["short_total"] += 1

    @property
    def skipped_peaks(self) -> int:
        return int(self.switching.get("skipped", {}).get("total", 0))

    @property
    def followed_peaks(self) -> int:
        return int(self.switching.get("followed", {}).get("total", 0))

    @property
    def relay_switches(self) -> int:
        return int(self.switching.get("relay", {}).get("total", 0))

    def switching_summary(self, today: str) -> dict[str, Any]:
        """Both counters in brief, for a copy of a Virtual cluster that has no
        entities for them (v1.7.5): totals, and today's counts while the stored
        day is today. Reads only; the day turns over on the next count."""
        sk = self.switching.get("skipped", {})
        rl = self.switching.get("relay", {})
        fp = self.switching.get("followed", {})
        current = self.switching.get("day") == today
        return {
            "skipped_peaks": int(sk.get("total", 0)),
            "skipped_peaks_today": int(sk.get("today", 0)) if current else 0,
            "followed_peaks": int(fp.get("total", 0)),
            "followed_peaks_today": int(fp.get("today", 0)) if current else 0,
            "relay_switches": int(rl.get("total", 0)),
            "relay_switches_today": int(rl.get("today", 0)) if current else 0,
            "short_runs_today": int(rl.get("short_today", 0)) if current else 0,
        }

    # ── Realized margin ──────────────────────────────────────────────

    def _margin(self, a: Sample, b: Sample, seconds, ac_in, ac_out, dc_in, dc_out) -> None:
        day = self.margin
        if day is None or day.day != b.today:
            if day is not None:
                self.margin_yesterday = day.summary()
                self.margin_running.close(day.day, day.result)
            day = self.margin = MarginDay(b.today)
            self.margin_running.start(b.today)
        day.dc_in_kwh += dc_in
        day.dc_out_kwh += dc_out
        # v1.10.3: as the books, the cluster's Price Control while the battery
        # takes part and has none of its own; so a cluster's margin adds up.
        source = self.book_price_source or self.price_source
        prices = source() if source is not None else None
        if prices is None:
            day.unpriced_kwh += ac_in + ac_out
            return
        day.eta_discharge = prices.eta_discharge
        day.wear = prices.wear
        day.priced_seconds += seconds
        day.import_seconds += prices.import_price * seconds
        grid = None
        if a.grid_w is not None and b.grid_w is not None:
            grid = (a.grid_w + b.grid_w) / 2
        if ac_in:
            # Charging: the part the grid supplied cost the import price; the
            # rest was surplus that would have been sold.
            power = ac_in * 3_600_000 / seconds
            from_grid = power if grid is None else min(power, max(0.0, grid))
            share = from_grid / power if power else 1.0
            day.from_grid_kwh += ac_in * share
            day.from_surplus_kwh += ac_in * (1 - share)
            day.cost += ac_in * (share * prices.import_price + (1 - share) * prices.export_value)
        if ac_out:
            # Discharging: the part the house used avoided import; the part
            # that went to the grid was sold.
            power = ac_out * 3_600_000 / seconds
            to_grid = 0.0 if grid is None else min(power, max(0.0, -grid))
            share = to_grid / power if power else 0.0
            day.to_grid_kwh += ac_out * share
            day.to_house_kwh += ac_out * (1 - share)
            day.revenue += ac_out * (share * prices.export_value + (1 - share) * prices.import_price)

    def _economics(self, a: Sample, b: Sample, seconds, ac_in, ac_out, dc_in, dc_out) -> None:
        """The books (v1.10.1): see economics.py. Records, never steers."""
        source = self.book_price_source or self.price_source
        prices = source() if source is not None else None
        if prices is not None:
            imp, exp, source = prices.import_price, prices.export_value, SOURCE_PRICE_CONTROL
            eta, wear = prices.eta_discharge, prices.wear
        elif self.cost_price is not None:
            imp = exp = float(self.cost_price())
            source, eta, wear = SOURCE_COST_PRICE, 0.95, 0.0
        else:
            return
        grid = None
        if a.grid_w is not None and b.grid_w is not None:
            grid = (a.grid_w + b.grid_w) / 2
        dc_known = a.dc_w is not None and b.dc_w is not None
        self.economics.sample(
            self._local(b.now).date().isoformat(), seconds, ac_in, ac_out,
            dc_in if dc_known else None, dc_out if dc_known else None,
            grid, b.soc_limit == 2, imp, exp, source, eta, wear,
        )

    @property
    def realized_margin(self) -> float | None:
        """Today's realized margin."""
        result = self.margin.result if self.margin is not None else None
        return None if result is None else round(result, 2) + 0.0   # no -0.0

    @property
    def realized_margin_total(self) -> float | None:
        """The realized margin since the start (v1.10.3): the days' results added up."""
        if self.margin_running.since is None and self.realized_margin is None:
            return None
        return round(self.margin_running.total(self.realized_margin or 0.0), 2) + 0.0

    def margin_periods(self) -> dict[str, Any]:
        day = self.margin.day if self.margin is not None else None
        return {"today": self.realized_margin,
                "this_month": round(self.margin_running.this_month(day, self.realized_margin or 0.0), 2) + 0.0,
                "since": self.margin_running.since}

    def reset_margin(self, day: str) -> None:
        """Reset economics (v1.10.3): the realized margin starts afresh with the
        books; what today had before the reset is left out."""
        eta = self.margin.eta_discharge if self.margin is not None else MarginDay(day).eta_discharge
        self.margin = MarginDay(day, eta_discharge=eta)
        self.margin_yesterday = None
        self.margin_running.reset(day)

    # ── Storage ──────────────────────────────────────────────────────

    def to_dict(self) -> dict[str, Any]:
        known = self._known_dict()
        return {**{k: v for k, v in self._unknown.items() if k not in known}, **known}

    def _known_dict(self) -> dict[str, Any]:
        return {
            "version": 1,
            "ac_in": self.ac_in, "ac_out": self.ac_out,
            "dc_in": self.dc_in, "dc_out": self.dc_out,
            "since": self.since,
            "blocks": {k: list(v) for k, v in self.blocks.items()},
            "cycles": list(self.cycles),
            "capacities": list(self.capacities),
            "anchors": self.anchors,
            "capacity_kwh": self.capacity_kwh,
            "standby": self.standby.to_dict(),
            "standby_alert": self.standby_alert,
            "tracking": self.tracking.to_dict(),
            "responses": list(self.responses),
            "response_timeouts": self.response_timeouts,
            "writes": self.writes,
            "lost_recent": list(self.lost_recent),
            "echo_delays": list(self.echo_delays),
            "echo_windows": [list(w) for w in self.echo_windows],
            "stale_reports": self.stale_reports,
            "switching": self.switching,
            "margin": self.margin.to_dict() if self.margin else None,
            "margin_yesterday": self.margin_yesterday,
            "margin_running": self.margin_running.to_dict(),
            "curve": self.curve.to_dict(),
            "house": self.house.to_dict(),
            "usage": self.usage.to_dict(),
            "control": self.control.to_dict(),
            "economics": self.economics.to_dict(),
        }

    def load(self, data: Any) -> None:
        if not isinstance(data, dict):
            return
        known = set(BatteryMeasure()._known_dict())
        self._unknown = {k: v for k, v in data.items() if k not in known}
        self.missing = sorted(k for k in STORED_PARTS if k not in data)
        for key in ("ac_in", "ac_out", "dc_in", "dc_out"):
            try:
                setattr(self, key, float(data.get(key) or 0.0))
            except (TypeError, ValueError):
                pass
        self.since = data.get("since") if isinstance(data.get("since"), str) else None
        blocks = data.get("blocks") or {}
        for kind in ("charge", "discharge"):
            self.blocks[kind] = deque(_dicts(blocks.get(kind)), maxlen=KEEP)
        self.cycles = deque(_dicts(data.get("cycles")), maxlen=KEEP)
        self.capacities = deque(_dicts(data.get("capacities")), maxlen=KEEP)
        anchors = data.get("anchors")
        self.anchors = {k: v for k, v in anchors.items() if isinstance(v, dict)} if isinstance(anchors, dict) else {}
        try:
            self.capacity_kwh = float(data["capacity_kwh"]) if data.get("capacity_kwh") else None
        except (TypeError, ValueError):
            self.capacity_kwh = None
        self.standby.load(data.get("standby"))
        self.standby_alert = bool(data.get("standby_alert"))
        self.tracking.load(data.get("tracking"))
        responses = [
            r for r in data.get("responses") or []
            if isinstance(r, dict) and isinstance(r.get("s"), (int, float))
        ]
        self.responses = deque(responses, maxlen=RESPONSE_KEEP)
        try:
            self.response_timeouts = int(data.get("response_timeouts") or 0)
        except (TypeError, ValueError):
            self.response_timeouts = 0
        writes = data.get("writes")
        if isinstance(writes, dict):
            for _, name in GAP_BINS:
                counts = writes.get(name)
                if isinstance(counts, dict):
                    self.writes[name] = {
                        "checked": int(counts.get("checked") or 0), "lost": int(counts.get("lost") or 0)
                    }
        self.lost_recent = deque(_dicts(data.get("lost_recent")), maxlen=LOST_KEEP)
        delays = data.get("echo_delays")
        self.echo_delays = deque(
            [float(v) for v in delays if isinstance(v, (int, float))] if isinstance(delays, list) else [],
            maxlen=ECHO_DELAY_KEEP,
        )
        windows = data.get("echo_windows")
        self.echo_windows = deque(
            [(float(w[0]), float(w[1])) for w in windows
             if isinstance(w, (list, tuple)) and len(w) == 2
             and all(isinstance(v, (int, float)) for v in w)] if isinstance(windows, list) else [],
            maxlen=ECHO_DELAY_KEEP,
        )
        try:
            self.stale_reports = int(data.get("stale_reports") or 0)
        except (TypeError, ValueError):
            self.stale_reports = 0
        self.switching = _load_switching(data.get("switching"))
        self.margin = MarginDay.from_dict(data.get("margin"))
        yesterday = data.get("margin_yesterday")
        self.margin_yesterday = yesterday if isinstance(yesterday, dict) else None
        # Until v1.10.2 only today and yesterday were kept: the total starts with yesterday.
        self.margin_running = RunningTotal()
        if isinstance(data.get("margin_running"), dict):
            self.margin_running.load(data["margin_running"])
        else:
            self.margin_running = RunningTotal.from_yesterday(self.margin_yesterday, "result")
            if self.margin is not None:
                self.margin_running.start(self.margin.day)
        self.economics.load(data.get("economics"))
        self.curve.load(data.get("curve"))
        self.house.load(data.get("house"))
        self.usage.load(data.get("usage"))
        self.control.load(data.get("control"))

    def diagnostics(self) -> dict[str, Any]:
        """The figures and their basis, for the diagnostics download."""
        return {
            "charge_efficiency": self.block_efficiency("charge"),
            "discharge_efficiency": self.block_efficiency("discharge"),
            "round_trip_ac": self.round_trip("ac"),
            "round_trip_dc": self.round_trip("dc"),
            "usable_capacity_kwh": self.usable_capacity,
            "full_cycles": self.full_cycles,
            "standby_draw_w": self.standby_draw,
            "standby_rest_hours": round(self.standby.seconds() / 3600, 1),
            "response_time_s": self.response_time,
            "response_start_s": self.response_median("start"),
            "response_stop_s": self.response_median("stop"),
            "response_timeouts": self.response_timeouts,
            "grid_tracking_error_w": self.tracking_error,
            "grid_tracking_p90_w": self.tracking.quantile(0.9),
            "grid_tracking_hours": round(self.tracking.seconds() / 3600, 1),
            "lost_writes": self.lost_writes,
            "writes_by_gap": self.writes,
            "lost_recent": list(self.lost_recent),
            "echo_delay_s": self.echo_delay,
            "stale_reports": self.stale_reports,
            "switching": self.switching,
            "realized_margin": self.margin.summary() if self.margin else None,
            "realized_margin_yesterday": self.margin_yesterday,
            "totals_kwh": {
                "ac_in": round(self.ac_in, 3), "ac_out": round(self.ac_out, 3),
                "dc_in": round(self.dc_in, 3), "dc_out": round(self.dc_out, 3),
                "since": self.since,
            },
            "blocks": {k: list(v) for k, v in self.blocks.items()},
            "cycles": list(self.cycles),
            "capacities": list(self.capacities),
            "efficiency_curve": {d: self.curve_attributes(d) for d in ("charge", "discharge")},
            "house_profile": self.house.attributes(),
            "usage_profile": self.usage.attributes(),
            "control_cost": self.control.attributes(),
        }


def _new_switching(day: str | None) -> dict[str, Any]:
    return {
        "day": day,
        "skipped": {"total": 0, "today": 0, "charge_today": 0, "discharge_today": 0,
                    "while_running_today": 0, "wh_today": 0.0, "longest_s_today": 0.0},
        "followed": {"total": 0, "today": 0, "import_wh_today": 0.0, "export_wh_today": 0.0,
                     "longest_s_today": 0.0},
        "relay": {"total": 0, "today": 0, "starts_today": 0, "reversals_today": 0,
                  "short_today": 0, "short_total": 0},
    }


def _load_switching(data: Any) -> dict[str, Any]:
    out = _new_switching(None)
    if not isinstance(data, dict):
        return out
    out["day"] = data.get("day") if isinstance(data.get("day"), str) else None
    for part in ("skipped", "relay", "followed"):
        stored = data.get(part)
        if isinstance(stored, dict):
            for key, default in out[part].items():
                value = stored.get(key, default)
                if isinstance(value, (int, float)) and not isinstance(value, bool):
                    out[part][key] = type(default)(value)
    return out


# The keys of a margin summary that add up over batteries (v1.10.3).
MARGIN_SUMS = ("revenue", "cost", "stock_change_kwh", "stock_value", "charged_from_grid_kwh",
               "charged_from_surplus_kwh", "discharged_to_house_kwh", "discharged_to_grid_kwh",
               "wear", "unpriced_kwh")


def add_margins(days: list[dict[str, Any] | None]) -> dict[str, Any] | None:
    """Margin summaries of several batteries as one (v1.10.3): amounts and
    energy added up, the result of those that have one, the average import
    price as the mean of those that have one."""
    days = [d for d in days if isinstance(d, dict)]
    if not days:
        return None
    out: dict[str, Any] = {"day": next((d.get("day") for d in days if d.get("day")), None)}
    results = [d["result"] for d in days if isinstance(d.get("result"), (int, float))]
    out["result"] = round(sum(results), 2) + 0.0 if results else None
    for key in MARGIN_SUMS:
        values = [d[key] for d in days if isinstance(d.get(key), (int, float))]
        out[key] = round(sum(values), 2) + 0.0 if values else None
    prices = [d["average_import_price"] for d in days if isinstance(d.get("average_import_price"), (int, float))]
    out["average_import_price"] = round(sum(prices) / len(prices), 5) if prices else None
    return out


class GroupMargin:
    """The realized margin of a battery cluster or a Virtual cluster (v1.10.3).

    The batteries taking part, or the copies, added up: each measures its own
    margin at the prices of the cluster's Price Control. Each splits its own
    power over house and grid against the same meter, so while several run at
    once the grid share can come out too high; with net metering, where an
    export is worth the import price, that makes no difference.
    """

    def __init__(self, measures: list[Any], running: RunningTotal | None = None, day: str | None = None) -> None:
        self._measures = [m for m in measures if m is not None]
        # A Virtual cluster keeps the running total itself (v1.10.3): its
        # copies keep nothing across a restart. A battery cluster adds up the
        # running totals its batteries keep.
        self._running = running
        if running is not None and day is not None:
            running.observe(day, self.realized_margin)

    @property
    def realized_margin(self) -> float | None:
        """Today's, the batteries or copies added up."""
        values = [m.realized_margin for m in self._measures if m.realized_margin is not None]
        return round(sum(values), 2) + 0.0 if values else None

    @property
    def realized_margin_total(self) -> float | None:
        """Since the start (v1.10.3)."""
        if self._running is not None:
            return round(self._running.total(), 2) + 0.0 if self._running.since else None
        values = [m.realized_margin_total for m in self._measures if m.realized_margin_total is not None]
        return round(sum(values), 2) + 0.0 if values else None

    def margin_periods(self) -> dict[str, Any]:
        if self._running is not None:
            return {"today": round(self._running.today(), 2) + 0.0,
                    "this_month": round(self._running.this_month(self._running.day), 2) + 0.0,
                    "since": self._running.since}
        parts = [m.margin_periods() for m in self._measures]
        months = [p["this_month"] for p in parts if isinstance(p.get("this_month"), (int, float))]
        days = [p["since"] for p in parts if p.get("since")]
        return {"today": self.realized_margin, "this_month": round(sum(months), 2) + 0.0 if months else None,
                "since": min(days) if days else None}

    def today(self) -> dict[str, Any] | None:
        return add_margins([m.margin.summary() if m.margin is not None else None for m in self._measures])

    @property
    def margin_yesterday(self) -> dict[str, Any] | None:
        return add_margins([m.margin_yesterday for m in self._measures])


def _dicts(value: Any) -> list[dict[str, Any]]:
    return [v for v in value if isinstance(v, dict)] if isinstance(value, list) else []


def start_of_day(now_local: datetime) -> datetime:
    """Local midnight, for the last_reset of the realized margin."""
    return now_local.replace(hour=0, minute=0, second=0, microsecond=0)


UTC = timezone.utc
