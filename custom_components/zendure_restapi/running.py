"""Amounts since a start, built from amounts per day (v1.10.3).

Realized margin and Control cost are counted per day; their sensors show the
total since the start, with today, yesterday and this month as attributes, as
Battery benefit does. A running total suits Home Assistant's statistics: they
make the bars per day, week and month themselves.

`close()` adds a finished day; `observe()` follows a source that only knows
today's amount and closes the day when the date moves on. A source that starts
again from nothing within a day (the copies of a Virtual cluster after a
restart) keeps what it had as `carry`. Reset economics within a day leaves
out what the day had so far as `base`, when the source itself goes on.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date, datetime
from typing import Any

from homeassistant.util import dt as dt_util


def since_reset(since: str | None) -> datetime | None:
    """The last reset of a running total: local midnight of the day it started."""
    if not since:
        return None
    try:
        return dt_util.start_of_local_day(date.fromisoformat(since))
    except ValueError:
        return None


@dataclass
class RunningTotal:
    """A total since `since`: the finished days in `closed`, this month's in `month_closed`."""

    since: str | None = None
    closed: float = 0.0
    month: str | None = None
    month_closed: float = 0.0
    last_closed: str | None = None
    # For observe(): the day followed, what it showed last, and what it had
    # before the source started again within that day.
    day: str | None = None
    last: float = 0.0
    carry: float = 0.0
    # Reset economics within a day: what that day had before the reset.
    base: float = 0.0
    base_day: str | None = None

    def start(self, day: str) -> None:
        if self.since is None:
            self.since = day

    def close(self, day: str, amount: float | None) -> None:
        """Add a finished day, once."""
        self.start(day)
        if day == self.base_day:
            amount = None if amount is None else amount - self.base
            self.base, self.base_day = 0.0, None
        if amount is None or day == self.last_closed:
            return
        self.closed += amount
        if day[:7] != self.month:
            self.month, self.month_closed = day[:7], 0.0
        self.month_closed += amount
        self.last_closed = day

    def observe(self, day: str, amount: float | None) -> None:
        """Follow today's amount of a source; the day closes when the date moves on."""
        self.start(day)
        if self.day is not None and day != self.day:
            self.close(self.day, self.carry + self.last)
            self.carry = 0.0
        self.day = day
        self.last = float(amount or 0.0)

    def today(self, amount: float | None = None) -> float:
        """Today's amount: given by the source, or as observed."""
        raw = float(amount) if amount is not None else self.carry + self.last
        return raw - self.base

    def total(self, today: float | None = None) -> float:
        return round(self.closed + self.today(today), 3) + 0.0

    def this_month(self, day: str | None, today: float | None = None) -> float:
        base = self.month_closed if day is not None and day[:7] == self.month else 0.0
        return round(base + self.today(today), 3) + 0.0

    def reset(self, day: str, base: float | None = None, base_day: str | None = None) -> None:
        """Start afresh from `day`.

        Without `base` the source starts today from nothing too. With `base`
        the source goes on: what its day `base_day` had so far is left out.
        """
        self.since, self.closed, self.month, self.month_closed, self.last_closed = day, 0.0, None, 0.0, None
        self.base, self.base_day = 0.0, None
        if base is None:
            self.last = self.carry = 0.0
            self.day = day
        elif base:
            self.base, self.base_day = float(base), base_day or day

    def to_dict(self) -> dict[str, Any]:
        return dict(self.__dict__)

    def load(self, data: Any, restarted: bool = False) -> None:
        """Pick up the stored total; with `restarted` the source starts today from nothing."""
        if not isinstance(data, dict):
            return
        for key, default in RunningTotal().__dict__.items():
            value = data.get(key, default)
            if isinstance(default, float) and isinstance(value, (int, float)) and not isinstance(value, bool):
                setattr(self, key, float(value))
            elif default is None and (value is None or isinstance(value, str)):
                setattr(self, key, value)
        if restarted:
            self.carry, self.last = self.carry + self.last, 0.0

    @classmethod
    def from_yesterday(cls, yesterday: dict[str, Any] | None, key: str) -> RunningTotal:
        """A first total from the stored yesterday, for a battery that kept only today and yesterday."""
        out = cls()
        if isinstance(yesterday, dict) and isinstance(yesterday.get("day"), str):
            out.close(yesterday["day"], yesterday.get(key) if isinstance(yesterday.get(key), (int, float)) else None)
        return out
