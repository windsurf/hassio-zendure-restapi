"""*Plan* without a day plan is `none` with a reason (v1.8.10).

With Price bands, Fixed tariff, or a day plan that cannot plan, *Plan* used to
become unavailable, which read as a fault. It now stays available, shows
`none` (*No day plan*) and says why in the attribute `reason`. With a plan it
is unchanged. *Expected margin* stays unavailable without a plan.
"""

import json
from pathlib import Path
from types import SimpleNamespace

import pytest

from custom_components.zendure_restapi import price_entities as P
from custom_components.zendure_restapi.const import (
    DECISION_BANDS,
    DECISION_PLAN,
    DECISION_TARIFF,
    OPT_PRICE_DECISION,
    PLAN_ACTIONS,
    PRICE_STATUS_CHEAP,
    PRICE_STATUS_NO_PLAN,
    PRICE_STATUS_NO_PRICE,
)

COMPONENT = Path(__file__).resolve().parents[1] / "custom_components" / "zendure_restapi"


def _price(plan=None, decision=DECISION_PLAN, status=PRICE_STATUS_CHEAP, attributes=None):
    settings = SimpleNamespace(get=lambda key: decision if key == OPT_PRICE_DECISION else None)
    return SimpleNamespace(plan=plan, status=status, _settings=settings, plan_attributes=attributes or {})


def _sensor(cls, price):
    s = cls.__new__(cls)
    s._price = price
    return s


@pytest.mark.parametrize("decision", [DECISION_BANDS, DECISION_TARIFF])
def test_a_decision_without_a_plan_gives_none_with_its_name(decision):
    s = _sensor(P.PlanSensor, _price(decision=decision))
    assert s.available is True
    assert s.native_value == "none"
    assert s.extra_state_attributes == {"reason": decision}


@pytest.mark.parametrize("status", [PRICE_STATUS_NO_PRICE, PRICE_STATUS_NO_PLAN])
def test_a_day_plan_that_cannot_plan_gives_its_status(status):
    s = _sensor(P.PlanSensor, _price(status=status))
    assert s.native_value == "none"
    assert s.extra_state_attributes == {"reason": status}


def test_a_day_plan_before_its_first_plan_is_planning():
    s = _sensor(P.PlanSensor, _price(status=PRICE_STATUS_CHEAP))
    assert s.extra_state_attributes == {"reason": "planning"}


def test_with_a_plan_nothing_changes():
    attributes = {"charge_periods": [], "discharge_periods": [], "plan_until": "2026-11-16T00:00:00+01:00"}
    s = _sensor(P.PlanSensor, _price(plan=SimpleNamespace(action="charge", margin=1.234), attributes=attributes))
    assert s.available is True
    assert s.native_value == "charge"
    assert s.extra_state_attributes == attributes


def test_expected_margin_stays_unavailable_without_a_plan():
    s = _sensor(P.MarginSensor, _price(decision=DECISION_BANDS))
    assert s.available is False
    assert s.native_value is None


def test_none_is_an_option_of_plan():
    assert PLAN_ACTIONS[-1] == "none"
    (description,) = [d for d in P.PRICE_SENSORS if d.key == "plan"]
    assert "none" in description.options


def test_every_language_names_none():
    files = [COMPONENT / "strings.json", *sorted((COMPONENT / "translations").glob("*.json"))]
    assert len(files) == 12
    for path in files:
        states = json.loads(path.read_text())["entity"]["sensor"]["plan"]["state"]
        assert states.get("none"), path.name


def test_the_dashboard_card_treats_none_as_no_plan():
    template = (COMPONENT / "templates" / "dashboard_zendure_restapi.json").read_text()
    assert "states(p) in ['unavailable', 'unknown', 'none']" in template
