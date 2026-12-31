"""A solar forecast with a long history does not hold the event loop (v1.10.3).

An energy platform may return its whole history with the forecast: Solcast
keeps up to two years by default. Spreading every slot over every quarter of a
two-day plan held Home Assistant for seconds each quarter, and the meters were
not read meanwhile. Now only the slots from the start of yesterday are kept,
the merge and the spreading run in the executor, and each quarter looks only at
the slots that can overlap it.
"""

from __future__ import annotations

import inspect
import random
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path

from homeassistant.util import dt as dt_util

from custom_components.zendure_restapi import solarforecast as SF

UTC = timezone.utc
NOW = datetime(2026, 11, 9, 14, 0, tzinfo=UTC)
ROOT = Path(__file__).resolve().parents[1] / "custom_components" / "zendure_restapi"


def solcast_like(days_back: int, days_ahead: int = 7) -> dict:
    """Wh per half hour of daylight, as Solcast's energy platform returns it."""
    start = NOW.replace(hour=0, minute=0) - timedelta(days=days_back)
    wh = {}
    for day in range(days_back + days_ahead):
        for half in range(14, 34):  # 07:00 to 17:00
            wh[(start + timedelta(days=day, minutes=30 * half)).isoformat()] = 400.0
    return {"wh_hours": wh}


def quarters(n: int = 140) -> list[tuple[datetime, datetime]]:
    first = NOW.replace(minute=0)
    return [(first + timedelta(minutes=15 * q), first + timedelta(minutes=15 * (q + 1))) for q in range(n)]


def brute(slots: dict[datetime, float], starts_ends: list[tuple[datetime, datetime]]) -> list[float]:
    """The spreading as it was: every slot for every period."""
    keys = sorted(slots)
    steps = [(b - a).total_seconds() for a, b in zip(keys, keys[1:]) if b > a]
    length = min(steps) if steps else 3600.0
    out = []
    for start, end in starts_ends:
        total = 0.0
        for key in keys:
            slot_end = key + timedelta(seconds=length)
            if slot_end <= start or key >= end:
                continue
            total += slots[key] * (min(end, slot_end) - max(start, key)).total_seconds() / length
        out.append(total)
    return out


def test_the_spreading_gives_what_it_gave_before():
    rng = random.Random(7)
    for step in (30, 60):
        slots = {NOW - timedelta(days=3) + timedelta(minutes=step * i): rng.uniform(0, 1) for i in range(400)}
        periods = [(NOW + timedelta(minutes=15 * q + 7), NOW + timedelta(minutes=15 * q + 22)) for q in range(-50, 150)]
        assert SF.per_period(slots, periods) == brute(slots, periods)


def test_only_the_slots_from_yesterday_on_are_kept():
    slots = SF.merge_recent([solcast_like(730)], NOW)
    cutoff = dt_util.start_of_local_day(dt_util.as_local(NOW)) - timedelta(days=1)
    assert min(slots) >= cutoff
    assert len(slots) == 20 * (1 + 7), "yesterday and the seven days ahead, nothing older"


def test_two_years_of_history_take_milliseconds():
    forecast = solcast_like(730)
    started = time.perf_counter()
    slots = SF.merge_recent([forecast], NOW)
    spread = SF.per_period(slots, quarters(140))
    assert time.perf_counter() - started < 0.5
    assert sum(spread) > 0
    # Even without the trimming, the sorted search keeps a quarter to its own slots.
    full = SF.merge([forecast])
    started = time.perf_counter()
    assert SF.per_period(full, quarters(140)) == spread
    assert time.perf_counter() - started < 0.5


def test_the_work_runs_outside_the_event_loop():
    assert "async_add_executor_job(merge_recent" in inspect.getsource(SF.async_read)
    price = (ROOT / "pricecontrol.py").read_text(encoding="utf-8")
    assert "async_add_executor_job(\n            self.solar.for_periods" in price
