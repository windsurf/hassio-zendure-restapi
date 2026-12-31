"""Negative prices in the day plan and in the price bands.

A negative import price is income for every kWh taken from the grid, so the
plan charges there; with a full battery it first makes room when that pays.
A negative export value is a cost for every kWh sent out, so the plan does not
discharge to the grid then. The bands put a negative price in the cheap band.
"""

from __future__ import annotations

from datetime import datetime, timedelta, timezone

from custom_components.zendure_restapi.const import (
    PRICE_STATUS_CHEAP,
    PRICE_STATUS_EXPENSIVE,
)
from custom_components.zendure_restapi.dayplan import (
    ACTION_CHARGE,
    ACTION_DISCHARGE,
    CONTAINS_SPOT,
    Battery,
    Period,
    Tariff,
    make_plan,
)
from custom_components.zendure_restapi.pricecontrol import decide

UTC = timezone.utc
DAY = datetime(2027, 4, 1, 0, 0, tzinfo=UTC)

# No net metering: import = spot * 1.21 + 0.13, export = spot + 0.02.
TARIFF = Tariff(import_factor=1.21, import_surcharge=0.13, export_factor=1.0,
                export_surcharge=0.02, net_metering=False, contains=CONTAINS_SPOT)


def quarters(spots: list[float]) -> list[Period]:
    return [
        Period(DAY + timedelta(minutes=15 * q), DAY + timedelta(minutes=15 * (q + 1)), s)
        for q, s in enumerate(spots)
    ]


def battery(stored: float, sell: bool = False) -> Battery:
    return Battery(usable_kwh=7.9, stored_kwh=stored, charge_kw=3.0, discharge_kw=3.0,
                   eta_charge=0.93, eta_discharge=0.93, house_kw=0.25, sell=sell)


def test_a_negative_import_price_charges_an_empty_battery_at_full_power():
    # Spot -0.30 is an import price of -0.233 per kWh.
    plan = make_plan(quarters([0.10] * 3 + [-0.30] * 2 + [0.10] * 3), TARIFF, battery(0.0), 0.02, 0.02)
    assert plan.import_price[3] < 0
    assert plan.actions[3:5] == [ACTION_CHARGE, ACTION_CHARGE]
    assert plan.charge_kwh[3] == plan.charge_kwh[4] == 3.0 * 0.25
    assert ACTION_CHARGE not in plan.actions[:3]


def test_a_full_battery_makes_room_before_a_negative_import_price():
    plan = make_plan(quarters([0.30] * 4 + [-0.30] * 2 + [0.10] * 2), TARIFF, battery(7.9), 0.02, 0.02)
    assert ACTION_DISCHARGE in plan.actions[:4]
    # The room made is filled at the negative price; without selling the
    # battery covers only the house: 250 W for an hour, about 0.27 kWh of room.
    assert plan.actions[4] == ACTION_CHARGE
    assert ACTION_CHARGE not in plan.actions[:4]
    assert sum(plan.charge_kwh) > 0.2


def test_a_negative_export_value_sends_nothing_to_the_grid():
    # Selling at full power would export at -0.28 per kWh.
    plan = make_plan(quarters([-0.30] * 4), TARIFF, battery(7.9, sell=True), 0.02, 0.02)
    assert all(v < 0 for v in plan.export_value)
    assert ACTION_DISCHARGE not in plan.actions
    assert sum(plan.discharge_kwh) == 0


def test_a_negative_price_falls_in_the_cheap_band():
    assert decide(-0.05, 0.10, 0.30) == PRICE_STATUS_CHEAP
    assert decide(-0.05, -0.10, 0.30) != PRICE_STATUS_CHEAP
    assert decide(0.35, -0.10, 0.30) == PRICE_STATUS_EXPENSIVE


def test_the_example_in_the_docs_is_what_the_plan_does():
    spots = [0.06, 0.02, -0.08, -0.15, -0.12, 0.01, 0.22, 0.30]
    plan = make_plan(quarters(spots), TARIFF, battery(2.0, sell=True), 0.02, 0.02)
    assert plan.actions == ["idle", "idle", "charge", "charge", "charge", "idle", "discharge", "discharge"]
    stored, soc = 2.0, []
    for k in range(len(spots)):
        stored += plan.charge_kwh[k] * 0.93 - plan.discharge_kwh[k] / 0.93
        soc.append(round(100 * stored / 7.9))
    assert soc == [25, 25, 34, 43, 52, 52, 42, 31]
