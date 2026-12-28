"""Day plan with solar: the forecast read and spread, and the plan with the sun.

Without a forecast the plan is the day plan without the sun; with one, the
plan counts what the grid does (house load minus sun, plus the battery) and
chooses in between from rest and following the meter.
"""

from __future__ import annotations

import asyncio
import re
from datetime import datetime, timedelta, timezone
from pathlib import Path
from types import SimpleNamespace

from custom_components.zendure_restapi import price_entities as PE
from custom_components.zendure_restapi import solarforecast as SF
from custom_components.zendure_restapi.const import (
    DECISION_PLAN,
    DECISION_PLAN_SOLAR,
    PLAN_DECISIONS,
    SOLAR_FORECAST_ENERGY,
    SOLAR_FORECAST_NONE,
    SOLAR_FORECAST_SOLCAST,
    is_plan,
    price_presets,
)
from custom_components.zendure_restapi.dayplan import (
    ACTION_DISCHARGE,
    ACTION_FOLLOW,
    ACTION_IDLE,
    CONTAINS_SPOT,
    Battery,
    Period,
    Tariff,
    make_plan,
)

UTC = timezone.utc
DAY = datetime(2027, 4, 1, 0, 0, tzinfo=UTC)
ROOT = Path(__file__).resolve().parents[1] / "custom_components" / "zendure_restapi"

# 2027: no net metering, export = spot + 0.02.
NO_NET_METERING = Tariff(import_factor=1.21, import_surcharge=0.13, export_factor=1.0,
                         export_surcharge=0.02, net_metering=False, contains=CONTAINS_SPOT)
NET_METERING = Tariff(import_factor=1.21, import_surcharge=0.13, export_factor=1.0,
                      export_surcharge=0.02, net_metering=True, contains=CONTAINS_SPOT)


def hours(spots: list[float]) -> list[Period]:
    return [Period(DAY + timedelta(hours=h), DAY + timedelta(hours=h + 1), s) for h, s in enumerate(spots)]


def battery(stored: float = 0.0, sell: bool = False) -> Battery:
    return Battery(usable_kwh=7.9, stored_kwh=stored, charge_kw=3.0, discharge_kw=3.0,
                   eta_charge=0.93, eta_discharge=0.93, house_kw=0.25, sell=sell)


# Cheap night, sun around noon, an expensive evening.
SPOTS = [0.06] * 7 + [0.14] * 4 + [0.10] * 5 + [0.16] + [0.26] * 6 + [0.14]
SUN = [0.0] * 11 + [2.5] * 5 + [0.0] * 8


# ── The plan ───────────────────────────────────────────────────────

def test_without_a_forecast_the_day_plan_is_the_one_without_the_sun():
    periods = hours(SPOTS)
    old = make_plan(periods, NO_NET_METERING, battery(), 0.02, 0.02)
    same = make_plan(periods, NO_NET_METERING, battery(), 0.02, 0.02, sun_kwh=None)
    assert same.actions == old.actions and same.charge_kwh == old.charge_kwh
    assert ACTION_FOLLOW not in old.actions


def test_with_sun_ahead_the_night_buys_less():
    periods = hours(SPOTS)
    without = make_plan(periods, NO_NET_METERING, battery(), 0.02, 0.02, sun_kwh=[0.0] * len(SPOTS))
    with_sun = make_plan(periods, NO_NET_METERING, battery(), 0.02, 0.02, sun_kwh=SUN)
    night = range(0, 7)
    assert sum(with_sun.charge_kwh[h] for h in night) < sum(without.charge_kwh[h] for h in night)


def test_a_sunny_hour_follows_the_meter_and_an_empty_battery_rests():
    plan = make_plan(hours(SPOTS), NO_NET_METERING, battery(), 0.02, 0.02, sun_kwh=SUN)
    # The sun fills the battery while it follows the meter; one sunny hour is
    # enough to spare, so the first may rest (a tie goes to rest).
    assert all(a == ACTION_FOLLOW for a in plan.actions[12:16])
    # Nothing in the cells and nothing to gain: rest at night, no grid charging.
    assert set(plan.actions[:11]) == {ACTION_IDLE}
    assert sum(plan.charge_kwh) == 0
    # Following the meter has no power of its own in the plan's periods.
    assert all(r["power"] == 0 for r in plan.ranges(ACTION_FOLLOW))


def test_with_net_metering_and_a_flat_price_the_sun_gives_no_reason_to_store():
    periods = hours([0.10] * 24)
    plan = make_plan(periods, NET_METERING, battery(stored=3.0), 0.02, 0.02, sun_kwh=SUN)
    assert set(plan.actions) == {ACTION_IDLE}
    assert sum(plan.charge_kwh) == 0 and sum(plan.discharge_kwh) == 0


def test_a_negative_export_price_with_surplus_first_makes_room():
    # Full battery, a good morning price, then sun at a negative price.
    spots = [0.26] * 10 + [-0.10] * 5 + [0.10] * 9
    sun = [0.0] * 10 + [2.5] * 5 + [0.0] * 9
    plan = make_plan(hours(spots), NO_NET_METERING, battery(stored=7.9, sell=True), 0.02, 0.02, sun_kwh=sun)
    assert ACTION_DISCHARGE in plan.actions[:10]
    assert any(a == ACTION_FOLLOW for a in plan.actions[10:15])


def test_the_margin_counts_against_the_grid_without_the_battery():
    plan = make_plan(hours(SPOTS), NO_NET_METERING, battery(), 0.02, 0.02, sun_kwh=SUN)
    assert plan.margin > 0


# ── The forecast ───────────────────────────────────────────────────

def test_an_hourly_forecast_is_spread_over_the_quarters():
    slots = {DAY: 1.0, DAY + timedelta(hours=1): 2.0}
    quarters = [(DAY + timedelta(minutes=15 * q), DAY + timedelta(minutes=15 * (q + 1))) for q in range(8)]
    assert SF.per_period(slots, quarters) == [0.25] * 4 + [0.5] * 4


def test_a_half_hour_forecast_keeps_its_half_hours():
    slots = {DAY: 0.5, DAY + timedelta(minutes=30): 1.0}
    quarters = [(DAY + timedelta(minutes=15 * q), DAY + timedelta(minutes=15 * (q + 1))) for q in range(4)]
    assert SF.per_period(slots, quarters) == [0.25, 0.25, 0.5, 0.5]


def test_no_forecast_is_no_sun():
    assert SF.per_period({}, [(DAY, DAY + timedelta(hours=1))]) == [0.0]
    assert SF.SolarForecast().for_periods([(DAY, DAY + timedelta(hours=1))]) is None


def test_two_sources_are_added_and_bad_values_skipped():
    a = {"wh_hours": {"2027-04-01T12:00:00+00:00": 1000, "2027-04-01T13:00:00+00:00": "x"}}
    b = {"wh_hours": {"2027-04-01T12:00:00+00:00": 500, "nonsense": 1}}
    merged = SF.merge([a, b, None, {}])
    assert merged == {DAY + timedelta(hours=12): 1.5}


def test_any_error_reading_gives_no_forecast(monkeypatch):
    async def broken(hass):
        raise RuntimeError("no energy manager")

    monkeypatch.setattr(SF, "async_energy_entries", broken)
    slots, produced = asyncio.run(SF.async_read(SimpleNamespace(), SOLAR_FORECAST_ENERGY))
    assert slots == {} and produced is None


def test_source_none_reads_nothing(monkeypatch):
    async def entries(hass):
        return ["entry"], "sensor.solar_energy"

    monkeypatch.setattr(SF, "async_energy_entries", entries)
    slots, produced = asyncio.run(SF.async_read(SimpleNamespace(), SOLAR_FORECAST_NONE))
    assert slots == {} and produced == "sensor.solar_energy"


def test_accuracy_keeps_the_morning_forecast_next_to_what_was_produced():
    acc = SF.Accuracy()
    for day in range(3):
        start = DAY + timedelta(days=day)
        acc.sample(start + timedelta(hours=7), 4.0, 100.0 + 10 * day)
        acc.sample(start + timedelta(hours=12), 9.0, 102.0 + 10 * day)   # later forecast does not count
        acc.sample(start + timedelta(hours=22), 9.0, 103.0 + 10 * day)
    acc.sample(DAY + timedelta(days=3, hours=1), None, 140.0)
    assert [d["forecast"] for d in acc.days] == [4.0, 4.0, 4.0]
    assert [d["produced"] for d in acc.days] == [3.0, 3.0, 3.0]
    summary = acc.summary()
    assert summary["accuracy_days"] == 3
    assert summary["produced_to_forecast"] == 0.75
    assert summary["mean_error_kwh"] == 1.0


def test_accuracy_keeps_fourteen_days_and_survives_a_restart():
    acc = SF.Accuracy()
    acc.load({"days": [{"day": f"d{i}", "forecast": 1.0, "produced": 1.0} for i in range(20)], "today": None})
    assert len(acc.days) == SF.ACCURACY_DAYS
    again = SF.Accuracy()
    again.load(acc.to_dict())
    assert again.days == acc.days
    again.load(None)
    assert again.days == [] and again.summary()["produced_to_forecast"] is None


def test_a_counter_reset_counts_from_the_new_value():
    acc = SF.Accuracy()
    acc.sample(DAY + timedelta(hours=7), 2.0, 50.0)
    acc.sample(DAY + timedelta(hours=12), 2.0, 0.5)
    acc.sample(DAY + timedelta(hours=18), 2.0, 2.0)
    acc.sample(DAY + timedelta(days=1, hours=1), None, 2.0)
    assert acc.days[-1]["produced"] == 1.5


# ── Settings and entities ──────────────────────────────────────────

def test_both_plans_are_plans_with_the_same_presets():
    assert PLAN_DECISIONS == (DECISION_PLAN, DECISION_PLAN_SOLAR)
    assert is_plan(DECISION_PLAN) and is_plan(DECISION_PLAN_SOLAR) and not is_plan("price_bands")
    for net_metering in (False, True):
        assert price_presets(DECISION_PLAN_SOLAR, net_metering) == price_presets(DECISION_PLAN, net_metering)


def test_solcast_is_offered_only_when_installed(monkeypatch):
    select = PE.SolarSourceSelect.__new__(PE.SolarSourceSelect)
    select.hass = SimpleNamespace()
    select._key = "solar_forecast"
    select._settings = SimpleNamespace(get=lambda key: SOLAR_FORECAST_SOLCAST)
    monkeypatch.setattr(PE, "solcast_installed", lambda hass: False)
    assert select.options == [SOLAR_FORECAST_ENERGY, SOLAR_FORECAST_NONE]
    assert select.current_option == SOLAR_FORECAST_ENERGY
    monkeypatch.setattr(PE, "solcast_installed", lambda hass: True)
    assert SOLAR_FORECAST_SOLCAST in select.options
    assert select.current_option == SOLAR_FORECAST_SOLCAST


def test_no_comparison_with_the_day_plan_alone_is_left():
    """Day plan with solar is a day plan: every check goes through is_plan."""
    pattern = re.compile(r"[!=]=\s*DECISION_PLAN\b|DECISION_PLAN\s*[!=]=")
    found = [
        f"{path.name}:{n}"
        for path in ROOT.rglob("*.py")
        for n, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1)
        if pattern.search(line)
    ]
    assert found == []


# ── Dashboards ─────────────────────────────────────────────────────

def test_the_forecast_series_is_the_same_on_the_battery_and_the_cluster():
    import json

    from custom_components.zendure_restapi import cluster_dashboard as CD

    template = json.loads((ROOT / "templates" / "dashboard_zendure_restapi.json").read_text(encoding="utf-8"))
    price = next(v for v in template["views"] if v.get("path") == "price-control")
    series = [s for sec in price["sections"] for c in sec["cards"] for s in c.get("series", [])]
    battery_serie = next(s for s in series if s["name"] == "PV forecast")
    assert battery_serie["entity"] == "sensor.price_control_solar_forecast"
    assert battery_serie["data_generator"] == CD.SOLAR_FORECAST_GENERATOR
    chart = CD.day_chart({"solar_forecast": "sensor.price_control_cluster_solar_forecast"}, None, None, None, 1)
    cluster_serie = next(s for s in chart["series"] if s["name"] == "PV forecast")
    assert {k: v for k, v in cluster_serie.items() if k != "entity"} == {
        k: v for k, v in battery_serie.items() if k != "entity"}
    assert not any(s["name"] == "PV forecast" for s in CD.day_chart({}, None, None, None, 1)["series"])
