"""The cluster status shows the primary as it works (v1.10.3).

The cluster gives the primary no limit: it steers with its own loop. Until
v1.10.2 the status showed it as direction `none` and limit 0, which read as a
battery at rest while it delivered. Now its direction reads `own loop` and
its power is the attribute `primary_power`. The switch of *Concentrate below*
is `concentrate_below`; `concentrated` is the status, no secondary running.
"""

from dataclasses import replace
from types import SimpleNamespace

from custom_components.zendure_restapi.cluster.contract import (
    ROLE_PRIMARY, SMART_MATCHING, GroupSettings, Reading,
)
from custom_components.zendure_restapi.cluster.group import OWN_LOOP, Distributor
from custom_components.zendure_restapi.cluster_entities import ClusterStatus

SETTINGS = GroupSettings(
    mode=SMART_MATCHING, charge_buffer=0, discharge_buffer=0, start_charge_at=5,
    start_discharge_at=5, concentrate_below=300, redistribute_s=30, start_after=0,
)


def reading(key, *, priority=5, limit=0, **kw) -> Reading:
    base = Reading(
        key=key, name=key, phase=1, priority=priority, available=True, power=float(limit),
        charge_limit=0, discharge_limit=limit, charge_cap=3000, discharge_cap=3000,
        full=False, empty=False, soc=50.0, capacity_kwh=8.0, response_s=2.0,
    )
    return replace(base, **kw)


def decide():
    group = [reading("p", priority=6, limit=2500), reading("a", limit=800), reading("b", limit=800)]
    return Distributor().decide(group, SETTINGS, grid=0.0, now=0.0)


def test_the_primary_shows_its_own_loop_and_its_power():
    decision = decide()
    assert decision.roles["p"].role == ROLE_PRIMARY
    attributes = decision.attributes
    assert attributes["batteries"]["p"] == {"role": "primary", "direction": OWN_LOOP, "limit": 0}
    assert attributes["primary_power"] == 2500


def test_a_secondary_still_shows_what_the_cluster_orders():
    attributes = decide().attributes
    assert attributes["batteries"]["a"]["role"] == "secondary"
    assert attributes["batteries"]["a"]["direction"] != OWN_LOOP


def test_concentrate_below_replaces_concentrated():
    attributes = decide().attributes
    assert "concentrate_below" in attributes and "concentrated" not in attributes


def test_the_power_of_the_primary_alone_writes_no_new_state():
    status = object.__new__(ClusterStatus)
    attributes = {"primary": "p", "primary_power": 2500, "batteries": {"p": {"limit": 0}}}
    status._cluster = SimpleNamespace(status="concentrated", attributes=attributes)
    status._signature, status._written_at = None, 0.0
    assert status._due()
    attributes["primary_power"] = 1800
    assert not status._due()
