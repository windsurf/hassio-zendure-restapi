"""Payback of the battery (v1.10.4): shown, never steered on.

With an *Investment* set (what the battery and its installation cost), the
books since their start give what the battery earns per year, and from that
how long it takes to earn the investment back. It shows as soon as there is
something to go on: after a full day of books or the first whole round trip,
whichever comes first. The first weeks it moves a lot; `settled` turns true
after 30 days.

Next to it, as advice only, a wear cost per kWh: the investment spread over
the energy the battery can move in its life. The maker rates a battery for a
number of full cycles until 70 % of its capacity is left (10,000 for the Mix
series, 6,000 for most others); over that life it holds on average 85 % of its
capacity. So: investment / (usable capacity x rated cycles x 0.85). Price
Control keeps the *Wear cost* that is set.
"""

from __future__ import annotations

from datetime import date
from typing import Any

# From the first full day of books (the day the books started is a part of one).
PAYBACK_MIN_DAYS = 2
SETTLED_DAYS = 30
# The capacity on average over the rated life: from 100 % down to the end of
# life (70 %), halfway.
EOL_SOH = 0.70
AVERAGE_CAPACITY = (1 + EOL_SOH) / 2


def _days(since: str | None, today: date) -> int | None:
    try:
        return (today - date.fromisoformat(since)).days + 1 if since else None
    except ValueError:
        return None


def figures(investment: float, benefit: float | None, since: str | None, today: date,
            capacity_kwh: float | None, cycles: int = 6000,
            cycles_from: str = "default", cycled: bool = False) -> tuple[float | None, dict[str, Any]]:
    """Payback in years (None until it can be told) and the attributes. cycled:
    a whole round trip has been measured, which is enough to go on too."""
    days = _days(since, today)
    per_year = benefit / days * 365 if benefit is not None and days else None
    ready = investment > 0 and days is not None and (days >= PAYBACK_MIN_DAYS or cycled)
    years = investment / per_year if ready and per_year and per_year > 0 else None
    attributes: dict[str, Any] = {
        "investment": round(investment, 2),
        "earned": None if benefit is None else round(benefit, 2),
        "earned_share": round(benefit / investment * 100, 1) if investment > 0 and benefit is not None else None,
        "benefit_per_year": round(per_year, 2) if ready and per_year is not None else None,
        "days": days,
        "since": since,
        "settled": days is not None and days >= SETTLED_DAYS,
        "wear_cost_advice": None,
    }
    if investment > 0 and capacity_kwh and cycles > 0:
        attributes["wear_cost_advice"] = {
            "per_kwh": round(investment / (capacity_kwh * cycles * AVERAGE_CAPACITY), 4),
            "capacity_kwh": round(capacity_kwh, 2),
            "rated_cycles": cycles,
            "cycles_from": cycles_from,
            "average_capacity": AVERAGE_CAPACITY,
        }
    return (None if years is None else round(years, 1)), attributes
