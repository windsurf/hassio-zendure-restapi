"""The battery's books: energy flows and what they are worth (v1.10.1).

Per battery poll, from the battery's AC power and the grid meter:

* **Charging** splits into *Grid to battery* (the part the grid supplied: at
  most the import) and *PV to battery* (the rest: surplus that would have
  gone to the grid). With panels on the device, cells filling faster than
  the AC side explains count as PV to battery too.
* **Discharging** splits into *Battery to grid* (at most the export) and
  *Battery to home* (the rest).
* *Grid export* is all that goes to the grid; *Grid while empty* the import
  while the battery reports itself empty: what a larger battery could have
  covered.

What it is worth, at the prices of the moment: Price Control's import price
and export value when the battery has a Price Control, otherwise *Cost price*
for both (as with net metering):

* *Grid charging cost* = grid to battery x import price;
* *PV opportunity cost* = PV to battery x export value (export not earned);
* *Avoided grid cost* = battery to home x import price;
* *Feed-in revenue* = battery to grid x export value;
* *Battery benefit* = avoided + feed-in - grid charging - PV opportunity.

What the house paid the grid (v1.10.4), from the same samples: *Grid cost* =
grid import x import price - grid export x export value, and next to it
*without_battery* = Grid cost + Battery benefit: what the grid would have cost
without the battery, at the same prices. Gas, fixed charges and contract
bonuses are not in it: only the part that varies with the meter.

A day that charges for tomorrow is negative; the total since the start is the
figure that counts. Next to it each stored kWh keeps what it cost (weighted
over grid and PV), and `including_stored_at_cost` books a discharge against
that cost instead: quiet per day, without valuing the stock at a guessed
price. *Economic efficiency* = (avoided + feed-in) / (grid charging + PV
opportunity) x 100 since the start; 100 % is break-even. Wear is not in the
books (it is a brake in the day plan, not a cost here).
"""

from __future__ import annotations

from datetime import date, timedelta
from typing import Any

# Assumed conversion without DC readings from the cells.
DEFAULT_ETA = 0.95
# Energy before the efficiency shows, each way, since the start: only enough
# not to divide by nothing (v1.10.4; 1 kWh until then). A figure is shown as
# soon as there is one, and settles as the books grow.
EFFICIENCY_MIN_KWH = 0.01
SOURCE_PRICE_CONTROL = "price_control"
SOURCE_COST_PRICE = "cost_price"

ENERGY_KEYS = (
    "grid_to_battery", "pv_to_battery", "battery_to_home", "battery_to_grid", "grid_export", "grid_while_empty",
    "grid_import",
)
MONEY_KEYS = (
    "grid_charging_cost", "pv_opportunity_cost", "avoided_grid_cost", "feed_in_revenue", "cost_of_discharged",
    "grid_import_cost", "grid_export_revenue",
)
KEYS = ENERGY_KEYS + MONEY_KEYS
# What the meter shows (v1.10.4): the same for every battery behind it.
GRID_KEYS = ("grid_import", "grid_export", "grid_import_cost", "grid_export_revenue", "grid_while_empty")


def _period() -> dict[str, float]:
    return dict.fromkeys(KEYS, 0.0)


def benefit(p: dict[str, float]) -> float:
    return (p["avoided_grid_cost"] + p["feed_in_revenue"]
            - p["grid_charging_cost"] - p["pv_opportunity_cost"])


def at_cost(p: dict[str, float]) -> float:
    return p["avoided_grid_cost"] + p["feed_in_revenue"] - p["cost_of_discharged"]


def grid_cost(p: dict[str, float]) -> float:
    return p["grid_import_cost"] - p["grid_export_revenue"]


def grid_balance(p: dict[str, float], whole: bool = True) -> dict[str, Any]:
    """What the house paid the grid in a period (v1.10.4). whole: the grid was
    booked over the whole period, so without_battery compares like with like."""
    imported, exported = p["grid_import"], p["grid_export"]
    return {
        "grid_cost": round(grid_cost(p), 2) + 0.0,
        "imported_kwh": round(imported, 3),
        "exported_kwh": round(exported, 3),
        "import_cost": round(p["grid_import_cost"], 2),
        "export_revenue": round(p["grid_export_revenue"], 2),
        "average_import_price": round(p["grid_import_cost"] / imported, 4) if imported >= 0.01 else None,
        "average_export_value": round(p["grid_export_revenue"] / exported, 4) if exported >= 0.01 else None,
        "without_battery": round(grid_cost(p) + benefit(p), 2) + 0.0 if whole else None,
    }


def efficiency(p: dict[str, float]) -> float | None:
    charged = p["grid_to_battery"] + p["pv_to_battery"]
    discharged = p["battery_to_home"] + p["battery_to_grid"]
    cost = p["grid_charging_cost"] + p["pv_opportunity_cost"]
    if charged < EFFICIENCY_MIN_KWH or discharged < EFFICIENCY_MIN_KWH or cost <= 0:
        return None
    return round((p["avoided_grid_cost"] + p["feed_in_revenue"]) / cost * 100, 1)


def discharge_value(p: dict[str, float]) -> float | None:
    out = p["battery_to_home"] + p["battery_to_grid"]
    if out < EFFICIENCY_MIN_KWH:
        return None
    return round((p["avoided_grid_cost"] + p["feed_in_revenue"]) / out, 4)


def add(periods: list[dict[str, float]]) -> dict[str, float]:
    """The sum of several batteries' periods (a cluster)."""
    total = _period()
    for p in periods:
        for key in KEYS:
            total[key] += float(p.get(key, 0.0))
    return total


class Economics:
    """The books of one battery: today, yesterday, this month, since the start."""

    def __init__(self) -> None:
        self.day: str | None = None
        self.month: str | None = None
        self.today = _period()
        self.yesterday: dict[str, float] | None = None
        self.this_month = _period()
        self.total = _period()
        self.since: str | None = None
        # The day the grid was first booked (v1.10.4): later than since in
        # books started by an older version.
        self.grid_since: str | None = None
        self.stock_kwh = 0.0         # in the cells, as far as the books know
        self.stock_cost = 0.0        # what that stock cost
        self.stock_pv_kwh = 0.0      # of which from PV
        self.source: str | None = None
        self.price_seconds = 0.0     # Price Control's import price x seconds today
        self.seconds = 0.0
        self.eta_discharge = DEFAULT_ETA
        self.wear = 0.0

    # ── Feeding ─────────────────────────────────────────────────────────

    def _roll(self, day: str) -> None:
        if self.since is None:
            self.since = day
        if self.grid_since is None:
            self.grid_since = day
        if self.day != day:
            if self.day is not None:
                self.yesterday = dict(self.today)
            self.today = _period()
            self.price_seconds = self.seconds = 0.0
            self.day = day
        month = day[:7]
        if self.month != month:
            self.this_month = _period()
            self.month = month

    def _book(self, key: str, value: float) -> None:
        for p in (self.today, self.this_month, self.total):
            p[key] += value

    def sample(
        self,
        day: str,
        seconds: float,
        ac_in: float,
        ac_out: float,
        dc_in: float | None,
        dc_out: float | None,
        grid_w: float | None,
        empty: bool,
        import_price: float,
        export_value: float,
        source: str,
        eta_discharge: float = DEFAULT_ETA,
        wear: float = 0.0,
    ) -> None:
        """One stretch between two battery polls: kWh in and out on both sides, the grid in W."""
        self._roll(day)
        self.source = source
        if source == SOURCE_PRICE_CONTROL:
            self.price_seconds += import_price * seconds
            self.seconds += seconds
            self.eta_discharge, self.wear = eta_discharge, wear
        hours = seconds / 3600
        imported = max(0.0, grid_w) * hours / 1000 if grid_w is not None else 0.0
        exported = max(0.0, -grid_w) * hours / 1000 if grid_w is not None else 0.0
        self._book("grid_export", exported)
        self._book("grid_import", imported)
        self._book("grid_import_cost", imported * import_price)
        self._book("grid_export_revenue", exported * export_value)
        if empty:
            self._book("grid_while_empty", imported)
        if ac_in > 0 or (dc_in or 0) > 0:
            from_grid = min(ac_in, imported) if grid_w is not None else ac_in
            from_pv = ac_in - from_grid
            # Cells filling beyond what came in over AC: the device's own panels.
            own_pv = max(0.0, (dc_in or 0.0) - ac_in) if dc_in is not None else 0.0
            pv = from_pv + own_pv
            cost = from_grid * import_price
            missed = pv * export_value
            self._book("grid_to_battery", from_grid)
            self._book("pv_to_battery", pv)
            self._book("grid_charging_cost", cost)
            self._book("pv_opportunity_cost", missed)
            stored = dc_in if dc_in else ac_in * DEFAULT_ETA
            self.stock_kwh += stored
            self.stock_cost += cost + missed
            if ac_in + own_pv > 0:
                self.stock_pv_kwh += stored * pv / (ac_in + own_pv)
        if ac_out > 0:
            to_grid = min(ac_out, exported) if grid_w is not None else 0.0
            to_home = ac_out - to_grid
            self._book("battery_to_home", to_home)
            self._book("battery_to_grid", to_grid)
            self._book("avoided_grid_cost", to_home * import_price)
            self._book("feed_in_revenue", to_grid * export_value)
            used = dc_out if dc_out else ac_out / DEFAULT_ETA
            unit = self.stored_cost()
            if unit is None:
                # Energy from before the books: worth what it brings, neither gain nor loss.
                unit = (to_home * import_price + to_grid * export_value) / used if used else 0.0
            self._book("cost_of_discharged", used * unit)
            if self.stock_kwh > 0:
                share = min(1.0, used / self.stock_kwh)
                self.stock_cost -= self.stock_cost * share
                self.stock_pv_kwh -= self.stock_pv_kwh * share
                self.stock_kwh = max(0.0, self.stock_kwh - used)

    def reset(self) -> None:
        """Start the books afresh (Reset economics)."""
        self.__init__()

    # ── Reading ─────────────────────────────────────────────────────────

    def stored_cost(self) -> float | None:
        """What a kWh in the cells cost, on average."""
        if self.stock_kwh < 0.05:
            return None
        return self.stock_cost / self.stock_kwh

    def average_price_today(self) -> float | None:
        return self.price_seconds / self.seconds if self.seconds else None

    def break_even_price(self) -> float | None:
        """From this import price on, discharging the stock brings something (Price Control only)."""
        unit = self.stored_cost()
        if unit is None or self.source != SOURCE_PRICE_CONTROL:
            return None
        return unit / max(0.01, self.eta_discharge) + self.wear

    def grid_whole(self, period: str) -> bool:
        """Whether the grid was booked over the whole period, as the rest of the books (v1.10.4)."""
        since = self.grid_since
        if since is None or since == self.since:
            return True
        if period == "total":
            return False
        if period == "this_month":
            return since <= f"{self.month}-01" if self.month else False
        if self.day is None:
            return False
        if period == "yesterday":
            return since < (date.fromisoformat(self.day) - timedelta(days=1)).isoformat()
        return since < self.day

    def balance(self, p: dict[str, float]) -> dict[str, Any]:
        return {
            "benefit": round(benefit(p), 2),
            "including_stored_at_cost": round(at_cost(p), 2),
            "grid_charging_cost": round(p["grid_charging_cost"], 2),
            "pv_opportunity_cost": round(p["pv_opportunity_cost"], 2),
            "avoided_grid_cost": round(p["avoided_grid_cost"], 2),
            "feed_in_revenue": round(p["feed_in_revenue"], 2),
        }

    # ── Storage ─────────────────────────────────────────────────────────

    def to_dict(self) -> dict[str, Any]:
        return {
            "day": self.day, "month": self.month, "since": self.since, "grid_since": self.grid_since,
            "today": self.today, "yesterday": self.yesterday, "this_month": self.this_month, "total": self.total,
            "stock_kwh": self.stock_kwh, "stock_cost": self.stock_cost, "stock_pv_kwh": self.stock_pv_kwh,
            "source": self.source, "price_seconds": self.price_seconds, "seconds": self.seconds,
            "eta_discharge": self.eta_discharge, "wear": self.wear,
        }

    def load(self, data: Any) -> None:
        if not isinstance(data, dict):
            return

        def period(value: Any) -> dict[str, float]:
            p = _period()
            if isinstance(value, dict):
                for key in KEYS:
                    try:
                        p[key] = float(value.get(key, 0.0) or 0.0)
                    except (TypeError, ValueError):
                        pass
            return p

        self.day, self.month, self.since = data.get("day"), data.get("month"), data.get("since")
        # Books of an older version: the grid starts with the first sample.
        self.grid_since = data.get("grid_since") if isinstance(data.get("grid_since"), str) else None
        self.today, self.this_month, self.total = (period(data.get(k)) for k in ("today", "this_month", "total"))
        self.yesterday = period(data["yesterday"]) if isinstance(data.get("yesterday"), dict) else None
        for key in ("stock_kwh", "stock_cost", "stock_pv_kwh", "price_seconds", "seconds", "eta_discharge", "wear"):
            try:
                setattr(self, key, float(data.get(key, getattr(self, key)) or 0.0))
            except (TypeError, ValueError):
                pass
        self.eta_discharge = self.eta_discharge or DEFAULT_ETA
        self.source = data.get("source")
