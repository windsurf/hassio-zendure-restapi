"""One CSV row per meter sample, for offline comparison of control regimes.

The recorder is deliberately dumb. It scores nothing, averages nothing and
decides nothing: it writes down what was measured and what was commanded, once
per meter sample, and leaves every judgement to be made afterwards on the file.

That split is the point. A band, an error in watt-hours, a recovery time after
a load step — those definitions are still being argued about, and a definition
baked into Python is one that costs a release to change. A definition applied
to a recorded trace costs a re-run of a script.

Because it records regardless of who is steering, the same file format covers
both regimes worth comparing: this controller in a smart mode, and the device's
own energy manager while the operation mode sits in ``standby``. Whoever moved
a limit is a column, not a separate feature.

Recording is started and stopped by one switch, and by nothing else. An
earlier draft hung it on the debug log level, which needed no new entity but
turned out to have no off: the level cannot be lowered again without a restart
or a reload, so every recording ran until the next restart and the file was
never closed. A second mechanism would also be a second answer to the same
question, which is the shape of bug this codebase keeps finding.

The switch is off after a restart, whatever it was before. A measurement that
silently resumes is worse than one you have to start yourself.
"""

from __future__ import annotations

import csv
import io
import logging
import random
import time
from collections import deque
from pathlib import Path
from typing import Any, Callable

from homeassistant.core import HomeAssistant, callback
from homeassistant.util import dt as dt_util

from .const import (
    TRACE_DIR,
    TRACE_FLUSH_ROWS,
    TRACE_MAX_ROWS,
    TRACE_RING_MAX_ROWS,
    TRACE_RING_S,
    TRACE_ROWS_JITTER,
)

_LOGGER = logging.getLogger(__name__)

# Every column is either measured or commanded. Nothing here is derived, and
# nothing is rounded beyond what the device itself reports, so a mistake made
# while scoring can always be corrected without re-running the night.
COLUMNS = (
    "ts",                # local time, milliseconds
    "mode",              # operation mode, 'standby' while the device steers
    "status",            # controller status
    "reason",            # why that status
    "grid_w",            # meter reading accepted for control, empty if rejected
    "grid_raw_w",        # Zendure meter total_power, before any check
    "battery_ac_w",      # outputHomePower - gridInputPower, positive discharging
    "pack_dc_w",         # sum of packN.power at the cells, positive discharging
    "pack_state",        # 1 charging, 2 discharging, as the packs report it
    "soc",               # electricLevel
    "soc_limit",         # socLimit: 0 none, 1 upper limit, 2 lower limit
    "input_limit",       # charge limit as the device reports it
    "output_limit",      # discharge limit as the device reports it
    "ac_mode",           # 1 charge, 2 discharge
    "smart_mode",        # RAM storage flag
    "ac_status",         # acStatus: 0 off (relay open), 1 and 2 on (v1.9.4)
    "battery_age_s",     # age of the battery payload at this sample
    "writer",            # none | mode | trim | foreign | restart
    "trim_direction",    # direction the trim loop is allowed to work in
    "pending_w",         # ordered and not yet seen back
    "trim_writes",       # cumulative, this controller
    "foreign_writes",    # cumulative, everything else that moved a limit
    "meter_source",      # meter grid_w came from: zendure | external | none
    "external_w",        # external meter power, raw; empty without one
    # In a battery cluster or a Virtual cluster (v1.7.5); empty outside one.
    "role",              # primary | secondary | quick, as the cluster set it
    "cluster_limit_w",   # the limit the cluster gave this battery
)

# The trace of a battery cluster or a Virtual cluster (v1.7.5): one row per
# decision of the cluster, every 2 s. The batteries follow as b1_…, b2_… in
# the order of the cluster, as many as it has; a Virtual cluster adds the
# house load and both meters at the end.
CLUSTER_COLUMNS = (
    "ts",                # local time, milliseconds, as in the battery trace
    "mode",              # the cluster's Operation mode
    "status",            # the cluster's status
    "reason",            # why that status
    "grid_w",            # the meter the cluster decided on (virtual P1 on a Virtual cluster)
    "primary",           # name of the primary, empty without one
    "group_power_w",     # sum of the batteries' AC power, positive discharging
    "group_soc",         # state of charge of the group, weighted by capacity
)
CLUSTER_BATTERY_COLUMNS = (
    "name",              # the battery's name in the cluster
    "available",         # 1 reporting and taking part, 0 not
    "role",              # primary | secondary | quick | none, from this decision
    "direction",         # charge | discharge | none, from this decision
    "cluster_limit_w",   # the limit this decision gave it
    "input_limit",       # charge limit as the device reports it
    "output_limit",      # discharge limit as the device reports it
    "power_w",           # AC power, positive discharging
    "soc",               # state of charge
    "status",            # the battery's own controller status
    "reason",            # why that status
)
VIRTUAL_COLUMNS = (
    "house_w",           # house load from the real battery's meter
    "real_grid_w",       # the real meter
    "virtual_p1_w",      # what the virtual P1 meter shows the copies
    "load_factor",       # house load multiplier of the Virtual cluster
)
MAX_CLUSTER_BATTERIES = 6


def cluster_columns(batteries: int, virtual: bool) -> tuple[str, ...]:
    """The header of a cluster trace with this many batteries."""
    columns = list(CLUSTER_COLUMNS)
    for n in range(1, max(0, min(batteries, MAX_CLUSTER_BATTERIES)) + 1):
        columns += [f"b{n}_{c}" for c in CLUSTER_BATTERY_COLUMNS]
    if virtual:
        columns += list(VIRTUAL_COLUMNS)
    return tuple(columns)


class ZendureTrace:
    """Buffers trace rows and flushes them to a CSV file.

    The file name starts with ``prefix``, asked for when a file opens: a
    battery's ends in the last four characters of its serial number, a
    cluster's is ``trace_cluster`` (v1.7.5). Until v1.7.4 every file was
    ``trace_<stamp>_<nnn>.csv``, and two batteries were not to tell apart.
    ``columns`` likewise, asked for when a recording starts: a cluster's header
    depends on how many batteries it has.
    """

    def __init__(
        self,
        hass: HomeAssistant,
        prefix: Callable[[], str] | None = None,
        columns: Callable[[], tuple[str, ...]] | None = None,
    ) -> None:
        self.hass = hass
        self._prefix = prefix or (lambda: "trace")
        self._columns_of = columns or (lambda: COLUMNS)
        self._columns: tuple[str, ...] = COLUMNS
        self._path: Path | None = None
        self._buffer: list[list[Any]] = []
        self._rows = 0
        # One recording is one series of files. The stamp is taken once, when
        # the switch goes on, and every file of that recording carries it with
        # a sequence number appended. A fresh stamp per file would make a
        # rollover indistinguishable from a new recording, which is exactly the
        # thing you need to tell apart when reading a night back.
        self._stamp: str | None = None
        self._sequence = 0
        # Drawn again for every file, so a recording is a series of files of
        # similar but not identical length.
        self._limit = TRACE_MAX_ROWS
        self._enabled = False
        # A write failure stops the recorder rather than logging once a second.
        # Switching off and on again is the retry.
        self._failed = False
        self._listeners: list[Any] = []
        # The last minutes in memory, switch or no switch (v1.10.3): one CSV
        # line per row with the time it was taken, for the diagnostics.
        self._ring: deque[tuple[float, str]] = deque(maxlen=TRACE_RING_MAX_ROWS)
        self._ring_columns: tuple[str, ...] | None = None

    @property
    def wanted(self) -> bool:
        """Whether a recording should be running right now."""
        return self._enabled and not self._failed

    @property
    def active(self) -> bool:
        """Whether a file is currently open."""
        return self._path is not None

    # ── Switch ───────────────────────────────────────────────────────────

    async def async_start(self) -> None:
        """Begin a new recording. Always a new file, never an append."""
        self._failed = False
        self._enabled = True
        self._stamp = None
        self._sequence = 0
        if self.active:
            # Switching on while a file is open would silently continue it.
            await self.async_close()
        # Fixed for the whole recording, rollovers included: one header per series.
        self._columns = tuple(self._columns_of())
        await self._async_open()
        self._notify()

    async def async_stop(self) -> None:
        """End the recording: flush what is buffered and release the file."""
        self._enabled = False
        await self.async_close()
        self._notify()

    @callback
    def add_listener(self, listener: Any) -> Any:
        """Let the switch entity follow the recorder's own state."""
        self._listeners.append(listener)

        def _remove() -> None:
            if listener in self._listeners:
                self._listeners.remove(listener)

        return _remove

    def _notify(self) -> None:
        for listener in list(self._listeners):
            listener()

    @property
    def path(self) -> str | None:
        """The file being written, for the status attributes."""
        return str(self._path) if self._path is not None else None

    @property
    def rows(self) -> int:
        """Rows written to the current file, flushed ones only."""
        return self._rows

    # ── Recording ────────────────────────────────────────────────────────

    def remember(self, values: dict[str, Any], now: float | None = None) -> None:
        """Keep one row in memory for the last TRACE_RING_S seconds (v1.10.3).

        Runs on every sample, recording or not. A cluster that gains or loses a
        battery changes its header; the rows of the old header are dropped
        rather than shown under the wrong columns.
        """
        columns = tuple(self._columns_of())
        if columns != self._ring_columns:
            self._ring.clear()
            self._ring_columns = columns
        at = time.monotonic() if now is None else now
        handle = io.StringIO()
        csv.writer(handle).writerow([values.get(column, "") for column in columns])
        self._ring.append((at, handle.getvalue().rstrip("\r\n")))
        cutoff = at - TRACE_RING_S
        while self._ring and self._ring[0][0] < cutoff:
            self._ring.popleft()

    def recent(self, now: float | None = None) -> dict[str, Any]:
        """The rows of the last TRACE_RING_S seconds, as CSV lines with their header."""
        cutoff = (time.monotonic() if now is None else now) - TRACE_RING_S
        columns = self._ring_columns if self._ring_columns is not None else tuple(self._columns_of())
        return {
            "seconds": TRACE_RING_S,
            "columns": list(columns),
            "rows": [row for at, row in self._ring if at >= cutoff],
        }

    async def async_sample(self, values: dict[str, Any]) -> None:
        """Record one row. Never raises: a recorder must not stop a loop.

        The row is kept in memory first (v1.10.3), whether a recording runs or not.
        """
        try:
            self.remember(values)
        except Exception:  # noqa: BLE001 - the memory copy must not stop a loop
            _LOGGER.debug("Trace: row not kept in memory", exc_info=True)
        if not self.wanted:
            if self.active:
                await self.async_close()
            return

        if not self.active:
            # Only reachable after a rollover; a switch-on opens the file
            # itself so that a failure is reported on the action that caused it.
            if not await self._async_open():
                return

        self._buffer.append([values.get(column, "") for column in self._columns])

        # Counted with the buffer included, so a file lands on its limit rather
        # than up to a flush past it. Counting flushed rows only made the size
        # depend on whether the limit happened to be a multiple of the flush
        # size, which is not a property anyone would think to check.
        if self._rows + len(self._buffer) >= self._limit:
            # Roll over rather than grow without bound. The next sample opens
            # the next file in the series, so a recording left on all night is
            # a set of files that each survive a copy off a running system.
            await self.async_close()
            self._notify()
            return

        if len(self._buffer) >= TRACE_FLUSH_ROWS:
            await self._async_flush()

    async def async_close(self) -> None:
        """Flush and close the current file, if there is one."""
        if not self.active:
            return
        await self._async_flush()
        _LOGGER.info("Trace recording closed: %s rows in %s", self._rows, self._path)
        self._path = None
        # The stamp deliberately survives: if this was a rollover rather than a
        # stop, the next file continues the same series.

    # ── File handling ────────────────────────────────────────────────────

    async def _async_open(self) -> bool:
        if self._stamp is None:
            self._stamp = f"{dt_util.now():%Y%m%d_%H%M%S}"
        self._sequence += 1
        self._limit = max(
            TRACE_FLUSH_ROWS,
            TRACE_MAX_ROWS + random.randint(-TRACE_ROWS_JITTER, TRACE_ROWS_JITTER),
        )
        directory = Path(self.hass.config.path(TRACE_DIR))
        path = directory / f"{self._prefix()}_{self._stamp}_{self._sequence:03d}.csv"
        try:
            await self.hass.async_add_executor_job(self._create, directory, path, self._columns)
        except OSError as err:
            _LOGGER.warning("Trace recording disabled, cannot write %s: %s", path, err)
            self._failed = True
            self._enabled = False
            return False
        self._path = path
        self._rows = 0
        _LOGGER.info("Trace recording to %s, rolling over at %s rows", path, self._limit)
        return True

    async def _async_flush(self) -> None:
        if not self._buffer or self._path is None:
            return
        rows = self._buffer
        self._buffer = []
        try:
            await self.hass.async_add_executor_job(self._append, self._path, rows)
        except OSError as err:
            _LOGGER.warning("Trace recording stopped, cannot append: %s", err)
            self._failed = True
            self._enabled = False
            self._path = None
            self._notify()
            return
        self._rows += len(rows)
        # The switch shows the row count; until v1.7.4 it was refreshed only on
        # start, stop and rollover, so a running recording read 0 rows for a
        # whole file (v1.7.5). Once per flush: every 30 rows.
        self._notify()

    @staticmethod
    def _create(directory: Path, path: Path, columns: tuple[str, ...] = COLUMNS) -> None:
        directory.mkdir(parents=True, exist_ok=True)
        with path.open("w", newline="", encoding="utf-8") as handle:
            csv.writer(handle).writerow(columns)

    @staticmethod
    def _append(path: Path, rows: list[list[Any]]) -> None:
        with path.open("a", newline="", encoding="utf-8") as handle:
            csv.writer(handle).writerows(rows)
