"""The floor and the turn rule on a battery cluster and a Virtual cluster (v1.9.9).

The primary runs the same loop as a battery on its own, so it gets the floor,
the turn at the floor and the turn rule from its own loop once Keep converter
ready reaches it: the switch is the cluster's, read as Raise after is. The
secondaries go to 0 W without an order, as before. A secondary the group lowers
by RAMP_STEP_W or more exports while it ramps down; the primary gets the same
mark as after a step of its own and does not turn to charging for it.

Also here: a copy in a Virtual cluster keeps its own write against a report
fetched too soon, and Control cost of the group adds up its batteries, with
the relay closes of a secondary counted as control.
"""

import inspect
from datetime import datetime, timezone
from types import SimpleNamespace

from custom_components.zendure_restapi import cluster_entities as CE
from custom_components.zendure_restapi import controller as C
from custom_components.zendure_restapi.cluster import runtime as R
from custom_components.zendure_restapi.cluster.contract import (
    CHARGE,
    DISCHARGE,
    NONE,
    ROLE_PRIMARY,
    ROLE_SECONDARY,
)
from custom_components.zendure_restapi.cluster.group import Decision, Role
from custom_components.zendure_restapi.const import (
    COORDINATED_KEYS,
    DEFAULTS,
    OPT_KEEP_READY,
    OPT_OPERATION_MODE,
    RAMP_STEP_W,
)
from custom_components.zendure_restapi.controlcost import CostDay
from custom_components.zendure_restapi.settings import SettingsView
from custom_components.zendure_restapi.virtual import cluster as VC

from .test_fixed_tariff import Settings

NOW = datetime(2026, 11, 10, 12, 0, tzinfo=timezone.utc)


def view(role, group_keep=True, own_keep=False, mode=C.MODE_SMART_MATCHING):
    v = SettingsView(Settings(**{OPT_KEEP_READY: own_keep}))
    v.group = Settings(**{OPT_KEEP_READY: group_keep, OPT_OPERATION_MODE: mode})
    v.group_name = "Battery cluster"
    v.role = role
    return v


def keep_ready(settings):
    c = C.ZendureController.__new__(C.ZendureController)
    c.settings = settings
    return c._keep_ready()


# ── The switch reaches the primary ──────────────────────────────────────

def test_keep_ready_comes_from_the_cluster_on_by_default():
    assert "keep_ready" in COORDINATED_KEYS
    assert DEFAULTS[OPT_KEEP_READY] is True
    assert OPT_KEEP_READY in VC.VIRTUAL_RESET_KEYS


def test_the_primary_holds_the_floor_with_the_clusters_switch():
    assert keep_ready(view(ROLE_PRIMARY, group_keep=True, own_keep=False)) is True
    assert keep_ready(view(ROLE_PRIMARY, group_keep=False, own_keep=True)) is False


def test_a_secondary_or_a_battery_charged_to_its_floor_does_not():
    assert keep_ready(view(ROLE_SECONDARY)) is False
    assert keep_ready(view("protect")) is False


def test_a_battery_on_its_own_keeps_its_own_switch():
    v = SettingsView(Settings(**{OPT_KEEP_READY: True}))
    assert keep_ready(v) is True
    v.own.values[OPT_KEEP_READY] = False
    assert keep_ready(v) is False


def test_the_switch_on_the_cluster_writes_the_clusters_setting():
    settings = Settings(**{OPT_KEEP_READY: True})
    switch = CE.ClusterSwitch.__new__(CE.ClusterSwitch)
    switch._settings, switch._key = settings, OPT_KEEP_READY
    switch.async_write_ha_state = lambda: None
    import asyncio
    asyncio.run(switch.async_turn_off())
    assert switch.is_on is False and settings.values[OPT_KEEP_READY] is False
    asyncio.run(switch.async_turn_on())
    assert switch.is_on is True


# ── The ramp-down of a secondary ────────────────────────────────────────

def coordinator(before):
    members = {}
    for key, (direction, limit) in before.items():
        controller = SimpleNamespace(follow_direction=direction, follow_limit=limit, _ramp_down_at=None)
        members[key] = SimpleNamespace(key=key, controller=controller)
    c = R.ClusterCoordinator.__new__(R.ClusterCoordinator)
    c.members = members
    c.distributor = SimpleNamespace(primary="a")
    return c


def decide(roles):
    return Decision(roles=roles, primary="a", status="regulating", reason="test")


def test_a_secondary_lowered_by_the_step_marks_the_primary(monkeypatch):
    monkeypatch.setattr(R.dt_util, "utcnow", lambda: NOW)
    c = coordinator({"a": (DISCHARGE, 30), "b": (DISCHARGE, 1500)})
    c._mark_ramp_down(decide({"a": Role(ROLE_PRIMARY), "b": Role(ROLE_SECONDARY, DISCHARGE, 1500 - RAMP_STEP_W)}))
    assert c.members["a"].controller._ramp_down_at == NOW


def test_a_secondary_stopped_from_discharging_marks_it_too(monkeypatch):
    monkeypatch.setattr(R.dt_util, "utcnow", lambda: NOW)
    c = coordinator({"a": (DISCHARGE, 30), "b": (DISCHARGE, 800)})
    c._mark_ramp_down(decide({"a": Role(ROLE_PRIMARY), "b": Role(ROLE_SECONDARY, NONE, 0)}))
    assert c.members["a"].controller._ramp_down_at == NOW


def test_a_small_step_or_a_charging_secondary_does_not(monkeypatch):
    monkeypatch.setattr(R.dt_util, "utcnow", lambda: NOW)
    c = coordinator({"a": (DISCHARGE, 30), "b": (DISCHARGE, 1500), "c": (CHARGE, 1500)})
    c._mark_ramp_down(decide({
        "a": Role(ROLE_PRIMARY),
        "b": Role(ROLE_SECONDARY, DISCHARGE, 1500 - RAMP_STEP_W + 1),
        "c": Role(ROLE_SECONDARY, NONE, 0),
    }))
    assert c.members["a"].controller._ramp_down_at is None


def test_the_evaluation_marks_before_it_gives_the_roles():
    source = inspect.getsource(R.ClusterCoordinator.async_evaluate)
    assert source.index("_mark_ramp_down") < source.index("set_role")


# ── A copy keeps its own write ──────────────────────────────────────────

def test_a_copy_keeps_its_own_write_after_the_measurement():
    source = inspect.getsource(VC.VirtualCluster.async_start)
    listener = source[source.index("def _on_update"):]
    assert listener.index("observe()") < listener.index("keep_own_writes()") < listener.index("async_run()")


# ── Control cost of the group ───────────────────────────────────────────

def test_a_secondary_in_a_smart_cluster_counts_its_relay_as_control():
    c = C.ZendureController.__new__(C.ZendureController)
    c.settings = view(ROLE_SECONDARY)
    assert c._group_balancing() is True
    c.settings = view(ROLE_SECONDARY, mode=C.MODE_STANDBY)
    assert c._group_balancing() is False
    c.settings = view(ROLE_PRIMARY)
    assert c._group_balancing() is False, "the primary counts by its own loop"
    c.settings = SettingsView(Settings())
    assert c._group_balancing() is False


def battery(name, grid, relay, closes, yesterday=None):
    day = CostDay(day="2026-11-10", grid_eur=grid, relay_eur=relay, closes=closes)
    control = SimpleNamespace(today=day, yesterday=yesterday)
    return SimpleNamespace(name=name, controller=SimpleNamespace(measure=SimpleNamespace(control=control)))


def test_control_cost_of_the_group_adds_up_its_batteries():
    group = SimpleNamespace(members={
        "a": battery("A", 0.040, 0.005, 1, {"day": "2026-11-09", "control_error": 0.1, "relay_closes": 2}),
        "b": battery("B", 0.0, 0.010, 2, {"day": "2026-11-09", "control_error": 0.05, "relay_closes": 1}),
    })
    totals = CE.control_cost_totals(group)
    assert totals["grid"] == 0.04 and totals["relay"] == 0.015 and totals["relay_closes"] == 3
    assert totals["control_error"] == 0.055
    assert [b["name"] for b in totals["batteries"]] == ["A", "B"]
    assert totals["yesterday"]["relay_closes"] == 3 and totals["yesterday"]["control_error"] == 0.15


def test_without_batteries_there_is_nothing_to_add():
    totals = CE.control_cost_totals(SimpleNamespace(members={}))
    assert totals.get("control_error") is None and totals["batteries"] == [] and totals["yesterday"] is None


# ── A new primary ───────────────────────────────────────────────────────

def test_a_new_primary_enters_a_smart_mode():
    """A secondary that becomes primary goes from follow to the group's smart
    mode: an entry (v1.9.1), so a demand the group already had starts it at once
    instead of after Start after; its first turn keeps 3 s (v1.9.7)."""
    source = inspect.getsource(C.ZendureController._apply_smart)
    assert "self._smart_mode != mode" in source and "_smart_entry_at" in source
