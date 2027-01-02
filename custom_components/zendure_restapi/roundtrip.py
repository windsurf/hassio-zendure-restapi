"""The figures of a round trip (v1.10.4): why the day plan does what it does.

Shown, never steered on. Per kWh out of the battery (AC), in the currency of
Home Assistant, with the efficiencies, wear and minimum margin the plan uses:

* **Break-even spread**: what selling must bring above buying before a round
  trip pays: ``buy x (1 / (eta_charge x eta_discharge) - 1) + wear / eta_discharge``,
  with *buy* the average import price of the next charge block.
* **Hurdle**: the break-even spread plus the minimum margin
  (``min_margin / eta_discharge``): below it the plan leaves a round trip out.
* **Next round trip**: the next charge block in the plan and the block after
  it that gives energy back: a discharge, or with the sun following the
  meter while the battery covers the house; their weighted prices and the
  spread (sell - buy). The value of a kWh out is that of the plan: the house
  share at the import price, the rest at the export value; following the
  meter covers the house only.
* **Best executable spread**: the largest sell - buy over the prices ahead
  with the buying quarter before the selling one, to the house (import price)
  and to the grid (export value), with both times.
* **Round trip margin** (the state): the spread of the next round trip minus
  its break-even spread; without a round trip in the plan, that of the best
  executable spread to the house, so a negative figure says why it waits.

``measured`` repeats the break-even spread, the hurdle and the margin with the
measured round trip, AC in to AC out over whole cycles (inverter, cells,
battery management): what the plan would see if it used it; without a whole
cycle yet, the measured inverter efficiencies (``basis``). Price Control keeps
planning with the settings. The sensor shows the figures grouped
(``with_settings``, ``measured``): Home Assistant rounds a bare number among
the attributes to two decimals.
"""

from __future__ import annotations

from datetime import datetime
from typing import Any

from .dayplan import ACTION_CHARGE, ACTION_DISCHARGE, ACTION_FOLLOW, Battery, Plan, stamp

SOURCE_PLANNED = "planned"
SOURCE_BEST = "best_possible"


def break_even(buy: float, eta_charge: float, eta_discharge: float, wear: float) -> float:
    """What selling must bring above buying, per kWh out of the battery."""
    eta_c = max(0.01, min(1.0, eta_charge))
    eta_d = max(0.01, min(1.0, eta_discharge))
    return break_even_round_trip(buy, eta_c * eta_d, wear, eta_d)


def break_even_round_trip(buy: float, round_trip: float, wear: float, eta_discharge: float) -> float:
    """The same with one round trip factor, AC in to AC out."""
    return buy * (1 / max(0.01, min(1.0, round_trip)) - 1) + wear / max(0.01, min(1.0, eta_discharge))


def best_spread(curve: list[tuple[datetime, float, float]], column: int) -> dict[str, Any] | None:
    """The largest sell - buy with buying before selling: one pass with the
    lowest import price so far. column 1 sells at the import price, 2 at the
    export value."""
    best: dict[str, Any] | None = None
    low: tuple[datetime, float] | None = None
    for row in curve:
        start, imp = row[0], row[1]
        if low is not None:
            spread = row[column] - low[1]
            if best is None or spread > best["spread"]:
                best = {"spread": spread, "buy": low[1], "sell": row[column],
                        "buy_at": stamp(low[0]), "sell_at": stamp(start)}
        if low is None or imp < low[1]:
            low = (start, imp)
    return best


def _block(plan: Plan, action: str, after: int = 0) -> tuple[int, int] | None:
    """The first run of one action from index `after` on: (first, last + 1)."""
    first = next((k for k in range(after, len(plan.actions)) if plan.actions[k] == action), None)
    if first is None:
        return None
    last = first
    while last + 1 < len(plan.actions) and plan.actions[last + 1] == action:
        last += 1
    return first, last + 1


def _gives(plan: Plan, k: int) -> bool:
    """Energy out of the battery in period k: a discharge, or following the meter while covering the house."""
    return plan.actions[k] in (ACTION_DISCHARGE, ACTION_FOLLOW) and plan.discharge_kwh[k] > 0


def giving_block(plan: Plan, after: int = 0) -> tuple[int, int] | None:
    """The first run of periods from `after` on in which the battery gives energy."""
    first = next((k for k in range(after, len(plan.actions)) if _gives(plan, k)), None)
    if first is None:
        return None
    last = first
    while last + 1 < len(plan.actions) and _gives(plan, last + 1):
        last += 1
    return first, last + 1


def next_round_trip(plan: Plan, battery: Battery) -> dict[str, Any] | None:
    """The next charge block and the block after it that gives energy back, from the plan."""
    charge = _block(plan, ACTION_CHARGE)
    if charge is None:
        return None
    discharge = giving_block(plan, charge[1])
    if discharge is None:
        return None
    kwh_in = sum(plan.charge_kwh[charge[0]:charge[1]])
    kwh_out = sum(plan.discharge_kwh[discharge[0]:discharge[1]])
    if kwh_in <= 0 or kwh_out <= 0:
        return None
    house = max(0.0, min(battery.discharge_kw, battery.house_kw))
    out_kw = battery.discharge_kw if battery.sell else house
    share = house / out_kw if out_kw > 0 else 1.0
    buy = sum(plan.charge_kwh[k] * plan.import_price[k] for k in range(*charge)) / kwh_in
    # Following the meter covers the house only: the import price.
    sell = sum(
        plan.discharge_kwh[k] * (plan.import_price[k] if plan.actions[k] == ACTION_FOLLOW
                                 else share * plan.import_price[k] + (1 - share) * plan.export_value[k])
        for k in range(*discharge)
    ) / kwh_out
    return {
        "buy": buy, "sell": sell, "spread": sell - buy,
        "buy_from": stamp(plan.periods[charge[0]].start),
        "buy_until": stamp(plan.periods[charge[1] - 1].end),
        "sell_from": stamp(plan.periods[discharge[0]].start),
        "sell_until": stamp(plan.periods[discharge[1] - 1].end),
        "charge_kwh": kwh_in, "discharge_kwh": kwh_out,
    }


def _r(value: float | None, digits: int = 4) -> float | None:
    return None if value is None else round(value, digits) + 0.0


def figures(
    curve: list[tuple[datetime, float, float]],
    plan: Plan | None,
    battery: Battery | None,
    eta_charge: float,
    eta_discharge: float,
    wear: float,
    min_margin: float,
    import_price: float | None = None,
    measured: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """The state and the attributes of Round trip margin."""
    eta_d = max(0.01, min(1.0, eta_discharge))
    home = best_spread(curve, 1)
    grid = best_spread(curve, 2)
    trip = next_round_trip(plan, battery) if plan is not None and battery is not None else None
    if trip is not None:
        buy, spread, source = trip["buy"], trip["spread"], SOURCE_PLANNED
    elif home is not None:
        buy, spread, source = home["buy"], home["spread"], SOURCE_BEST
    else:
        # No price list ahead (price bands, fixed tariff): break-even at the price of now.
        buy, spread, source = import_price, None, None
    even = break_even(buy, eta_charge, eta_discharge, wear) if buy is not None else None
    margin = spread - even if spread is not None and even is not None else None
    imports = [row[1] for row in curve]
    result: dict[str, Any] = {
        "state": _r(margin),
        "source": source,
        "break_even": _r(even),
        "hurdle": _r(None if even is None else even + min_margin / eta_d),
        "next_round_trip": None if trip is None else {
            **{k: trip[k] for k in ("buy_from", "buy_until", "sell_from", "sell_until")},
            "buy": _r(trip["buy"]), "sell": _r(trip["sell"]), "spread": _r(trip["spread"]),
            "charge_kwh": _r(trip["charge_kwh"], 2), "discharge_kwh": _r(trip["discharge_kwh"], 2),
        },
        "best_spread_home": None if home is None else {**home, **{k: _r(home[k]) for k in ("spread", "buy", "sell")}},
        "best_spread_grid": None if grid is None else {**grid, **{k: _r(grid[k]) for k in ("spread", "buy", "sell")}},
        "raw_spread": _r(max(imports) - min(imports)) if imports else None,
        "next_discharge_from": None,
        "eta_charge": round(eta_charge, 3),
        "eta_discharge": round(eta_discharge, 3),
        "wear": wear,
        "min_margin": min_margin,
        "measured": None,
    }
    if plan is not None:
        block = giving_block(plan)
        if block is not None:
            result["next_discharge_from"] = stamp(plan.periods[block[0]].start)
    result["measured"] = _measured(measured, buy, spread, wear, eta_d, min_margin)
    return result


def _measured(measured: dict[str, Any] | None, buy: float | None, spread: float | None, wear: float,
              eta_d: float, min_margin: float) -> dict[str, Any] | None:
    """Break-even, hurdle and margin with the measured round trip; without a
    whole cycle, with the measured inverter efficiencies."""
    if not measured or buy is None:
        return None
    charge, discharge = measured.get("inverter_charge"), measured.get("inverter_discharge")
    round_trip, basis = measured.get("round_trip"), "cycles"
    if not round_trip:
        if not (charge and discharge):
            return None
        round_trip, basis = charge * discharge, "inverter"
    even = break_even_round_trip(buy, round_trip, wear, eta_d)
    return {
        "round_trip": round(round_trip, 3),
        "basis": basis,
        "cycles": measured.get("cycles", 0),
        "inverter_charge": None if not charge else round(charge, 3),
        "inverter_discharge": None if not discharge else round(discharge, 3),
        "break_even": _r(even),
        "hurdle": _r(even + min_margin / eta_d),
        "margin": _r(None if spread is None else spread - even),
    }


def attributes(figures_: dict[str, Any]) -> dict[str, Any]:
    """The attributes of the sensor: the figures grouped, so Home Assistant
    shows every decimal (a bare number among the attributes is rounded)."""
    eta_c, eta_d = figures_["eta_charge"], figures_["eta_discharge"]
    return {
        "source": figures_["source"],
        "with_settings": {
            "round_trip": round(eta_c * eta_d, 3),
            "eta_charge": eta_c, "eta_discharge": eta_d,
            "wear": figures_["wear"], "min_margin": figures_["min_margin"],
            "break_even": figures_["break_even"], "hurdle": figures_["hurdle"], "margin": figures_["state"],
        },
        "measured": figures_["measured"],
        "next_round_trip": figures_["next_round_trip"],
        "best_spread_home": figures_["best_spread_home"],
        "best_spread_grid": figures_["best_spread_grid"],
        "ahead": {"raw_spread": figures_["raw_spread"], "next_discharge_from": figures_["next_discharge_from"]},
    }


def explanation(action: str | None, figures_: dict[str, Any] | None, currency: str = "") -> str | None:
    """One sentence on why (v1.10.4): from the figures and the action of now.
    Fixed sentences with figures; None without a plan."""
    if figures_ is None or action is None:
        return None
    unit = f"{currency} " if currency else ""
    margin = figures_.get("state")
    hurdle_above = None
    if figures_.get("hurdle") is not None and figures_.get("break_even") is not None:
        hurdle_above = figures_["hurdle"] - figures_["break_even"]
    trip = figures_.get("next_round_trip")

    def amount(value: float) -> str:
        return f"{unit}{value:.3f} per kWh"

    def at(iso: str) -> str:
        try:
            return datetime.fromisoformat(iso).strftime("%H:%M")
        except ValueError:
            return iso

    if action == ACTION_CHARGE:
        if trip is not None and margin is not None:
            return (f"Charging: selling from {at(trip['sell_from'])} brings {amount(margin)} "
                    f"above break-even.")
        return "Charging: cheaper now than later in the plan."
    if action == ACTION_DISCHARGE:
        return "Discharging: the stored energy is worth most now."
    if action == ACTION_FOLLOW:
        if trip is not None and margin is not None:
            return (f"Following the meter; charging from {at(trip['buy_from'])} to cover the house from "
                    f"{at(trip['sell_from'])}, {amount(margin)} above break-even.")
        return "Following the meter: the sun and the house decide, no round trip pays more."
    holding = figures_.get("next_discharge_from")
    if holding is not None and (trip is None or holding < trip["buy_from"]):
        return f"Holding: the stored energy is worth more from {at(holding)}."
    if margin is None:
        return "Waiting: no round trip in the prices ahead."
    if figures_.get("source") == SOURCE_PLANNED and trip is not None:
        return (f"Waiting: the next round trip buys from {at(trip['buy_from'])} and sells from "
                f"{at(trip['sell_from'])}, {amount(margin)} above break-even.")
    if margin < 0:
        return f"Waiting: the best round trip ahead stays {amount(-margin)} below break-even."
    if hurdle_above is not None and margin < hurdle_above:
        return (f"Waiting: the best round trip ahead brings {amount(margin)} above break-even, "
                f"below the minimum margin.")
    return (f"Waiting: the best round trip ahead brings {amount(margin)} above break-even, "
            f"but the battery cannot store more for it now.")
