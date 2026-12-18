"""Raise after per regime (v1.9.8).

With net metering an exported kWh earns the import price, so following a peak
costs nothing and Raise after stays 15 s. Without it, battery energy that
reaches the grid after a peak is sold cheap: a discharge waits 60 s before it
follows a rise. Price Control writes the value into Raise after of what it
steers when Net metering is switched, and once on the first start; the value
is visible there and can be overridden by hand until the next switch.
"""

from types import SimpleNamespace

from custom_components.zendure_restapi.const import (
    OPT_NET_METERING,
    OPT_RAISE_AFTER,
    RAISE_AFTER_EXPORT_S,
    RAISE_AFTER_NET_METERING_S,
    RAISE_AFTER_SET,
)
from custom_components.zendure_restapi.pricecontrol import PriceControl

from .test_fixed_tariff import Settings

Own = Settings


def make(net_metering=False, options=None, group=False, present=True):
    pc = PriceControl.__new__(PriceControl)
    pc.group = group
    pc._battery_entry_id = "battery1"
    pc._settings = Settings(**{OPT_NET_METERING: net_metering})
    target = Own(**{OPT_RAISE_AFTER: 15})
    updates = []
    pc._entry = SimpleNamespace(options=dict(options or {}))
    store = {}
    if present:
        if group:
            store["battery1"] = SimpleNamespace(settings=target)
        else:
            store["battery1_runtime"] = {"controller": SimpleNamespace(settings=target)}
    pc.hass = SimpleNamespace(
        data={"zendure_restapi": store},
        config_entries=SimpleNamespace(async_update_entry=lambda e, options: updates.append(options)),
    )
    return pc, target, updates


def test_the_values():
    assert RAISE_AFTER_NET_METERING_S == 15 and RAISE_AFTER_EXPORT_S == 60


def test_without_net_metering_60_s():
    pc, target, _ = make()
    assert pc._apply_raise_after(False)
    assert target.values[OPT_RAISE_AFTER] == 60


def test_with_net_metering_15_s():
    pc, target, _ = make()
    target.values[OPT_RAISE_AFTER] = 60
    assert pc._apply_raise_after(True)
    assert target.values[OPT_RAISE_AFTER] == 15


def test_the_first_start_sets_it_once_and_marks_it():
    pc, target, updates = make(net_metering=False)
    pc._raise_after_first_start()
    assert target.values[OPT_RAISE_AFTER] == 60
    assert updates and updates[-1][RAISE_AFTER_SET] is True
    pc._entry.options = updates[-1]
    target.values[OPT_RAISE_AFTER] = 25                  # set by hand afterwards
    pc._raise_after_first_start()
    assert target.values[OPT_RAISE_AFTER] == 25, "a hand setting stays until the next switch"


def test_the_first_start_waits_for_the_battery():
    pc, _, updates = make(present=False)
    pc._raise_after_first_start()
    assert updates == [], "not marked: tried again on the next decision"


def test_a_cluster_sets_the_clusters_own_raise_after():
    pc, target, _ = make(group=True)
    assert pc._apply_raise_after(False)
    assert target.values[OPT_RAISE_AFTER] == 60


def test_without_an_entry_nothing_happens():
    pc, target, _ = make()
    del pc._entry
    pc._raise_after_first_start()
    assert target.written == []
