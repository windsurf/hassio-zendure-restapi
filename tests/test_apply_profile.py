"""Apply profile (v1.10.2): a few settings that follow from the contract."""

import asyncio
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock

import pytest

from custom_components.zendure_restapi import battery_profiles as BP
from custom_components.zendure_restapi import config_flow as CF
from custom_components.zendure_restapi.const import (
    BATTERY_RESET_KEYS,
    CONF_BATTERY_ENTRY,
    CONF_DEVICE_TYPE,
    CONF_MODEL,
    DEVICE_TYPE_CLUSTER,
    DEVICE_TYPE_PRICE,
    DEVICE_TYPE_VIRTUAL,
    OPT_APPLY_PROFILE,
    OPT_COST_PRICE,
    OPT_MAX_CHARGE_POWER,
    OPT_OPERATION_MODE,
    OPT_PRICE_ENTITY,
    OPT_PROFILE,
    OPT_RESET_SETTINGS,
    OPT_SOC_PROTECTION,
    OPT_STOP_CHARGE_BELOW,
    SOC_PROTECT_DIRECT,
    SOC_PROTECT_PRICE,
)


# ── The profile itself ─────────────────────────────────────────────────────

def test_every_country_fills_in_a_valid_contract():
    for key, country in BP.COUNTRIES.items():
        assert country.imports in BP.IMPORTS, key
        assert country.exports in BP.EXPORTS, key
        if country.import_price is not None:
            assert 0.1 < country.import_price < 0.6, key
        if country.share is not None:
            assert 0 <= country.share <= 1, key
    assert BP.COUNTRY_OTHER in BP.COUNTRIES and BP.PROFILE_DATA_AS_OF


@pytest.mark.parametrize("r, watts", [(0.0, 50), (0.1, 60), (0.21, 70), (0.29, 80), (0.33, 80),
                                      (0.4, 100), (0.5, 100), (1.0, 50), (None, 50)])
def test_the_stop_limit_follows_r_rounded_up_and_capped(r, watts):
    assert BP.stop_charge_limit(r) == watts


def test_r_from_the_export_kind_the_prices_or_the_share():
    assert BP.share(BP.EXPORT_NET_METERING, 0.3, 0.05, None) == 1.0
    assert BP.share(BP.EXPORT_NONE, 0.3, 0.05, None) == 0.0
    assert BP.share(BP.EXPORT_SPOT, 0.30, 0.09, 0.5) == pytest.approx(0.3)
    assert BP.share(BP.EXPORT_SPOT, None, None, 0.2) == 0.2


def test_what_a_profile_sets_and_nothing_else():
    dynamic = BP.Profile("nl_2027", BP.IMPORT_DYNAMIC, BP.EXPORT_SPOT, 0.244, 0.07)
    assert dynamic.settings() == {OPT_STOP_CHARGE_BELOW: 80, OPT_SOC_PROTECTION: SOC_PROTECT_PRICE}
    fixed = BP.Profile("de", BP.IMPORT_FIXED, BP.EXPORT_FIXED_FEED_IN, 0.362, 0.077)
    assert fixed.settings() == {OPT_STOP_CHARGE_BELOW: 70, OPT_SOC_PROTECTION: SOC_PROTECT_DIRECT,
                                OPT_COST_PRICE: 0.362}
    assert OPT_COST_PRICE not in fixed.settings(cost_price=False)
    metering = BP.Profile("nl_2026", BP.IMPORT_DYNAMIC, BP.EXPORT_NET_METERING, 0.244)
    assert metering.settings()[OPT_STOP_CHARGE_BELOW] == 50


def test_time_of_use_with_and_without_a_price_sensor():
    plain = BP.Profile("it", BP.IMPORT_TIME_OF_USE, BP.EXPORT_SPOT, 0.314, 0.10)
    sensed = BP.Profile("it", BP.IMPORT_TIME_OF_USE, BP.EXPORT_SPOT, 0.314, 0.10, price_sensor="sensor.p")
    assert plain.settings()[OPT_SOC_PROTECTION] == SOC_PROTECT_DIRECT
    assert sensed.settings()[OPT_SOC_PROTECTION] == SOC_PROTECT_PRICE
    assert "Price bands" in BP.advice(BP.IMPORT_TIME_OF_USE, BP.EXPORT_SPOT, "sensor.p")
    assert "smart_matching" in BP.advice(BP.IMPORT_TIME_OF_USE, BP.EXPORT_SPOT)


def test_the_overview_lists_only_what_changes():
    text = BP.overview({OPT_STOP_CHARGE_BELOW: 50, OPT_SOC_PROTECTION: "direct"},
                       {OPT_STOP_CHARGE_BELOW: 80, OPT_SOC_PROTECTION: "direct"})
    assert text == "- Stop charging below (W): 50 -> 80"
    assert BP.overview({OPT_STOP_CHARGE_BELOW: 50}, {OPT_STOP_CHARGE_BELOW: 50}) == "- nothing changes"


def test_model_status():
    assert BP.model_status("SolarFlow 3000 Mix AC+") == BP.MODEL_MEASURED
    assert BP.model_status("SolarFlow 1600 AC+") == BP.MODEL_UNMEASURED
    assert BP.model_status("SolarFlow 800 Pro") == BP.MODEL_EXPERIMENTAL
    assert BP.model_status(None) == BP.MODEL_UNMEASURED


# ── The steps under Configure ──────────────────────────────────────────────

def _flow(entry, currency="EUR", entries=()):
    class Flow(CF.ZendureOptionsFlow):
        config_entry = property(lambda self: entry)

    flow = Flow()
    flow.hass = MagicMock()
    flow.hass.config = SimpleNamespace(currency=currency, country="NL")
    flow.hass.config_entries.async_entries.return_value = list(entries)
    flow.hass.config_entries.async_get_entry.side_effect = lambda e: next(
        (x for x in entries if x.entry_id == e), None)
    seen: dict = {"forms": []}
    flow.async_create_entry = lambda **kw: seen.setdefault("entry", kw)
    flow.async_show_form = lambda **kw: seen["forms"].append(kw) or kw
    return flow, seen


def _battery(options=None):
    return SimpleNamespace(data={CONF_MODEL: "SolarFlow 3000 Mix AC+"}, options=dict(options or {}),
                           entry_id="B", title="Battery", subentries={})


def _run(flow, contract):
    asyncio.run(flow.async_step_profile_country({"country": contract.pop("country")}))
    asyncio.run(flow.async_step_profile_contract(contract))
    asyncio.run(flow.async_step_profile_confirm({}))


def test_a_battery_gets_the_profile_and_keeps_the_rest():
    entry = _battery({OPT_OPERATION_MODE: "smart_matching", OPT_MAX_CHARGE_POWER: 3600, "scan_interval": 10})
    flow, seen = _flow(entry)
    asyncio.run(flow.async_step_init({"scan_interval": 10, OPT_APPLY_PROFILE: True}))
    assert seen["forms"][-1]["step_id"] == "profile_country"
    _run(flow, {"country": "nl_2027", "import_kind": "dynamic", "export_kind": "spot",
                "import_price": 0.244, "export_price": 0.07})
    data = seen["entry"]["data"]
    assert data[OPT_STOP_CHARGE_BELOW] == 80 and data[OPT_SOC_PROTECTION] == SOC_PROTECT_PRICE
    assert data[OPT_OPERATION_MODE] == "smart_matching" and data[OPT_MAX_CHARGE_POWER] == 3600
    assert OPT_APPLY_PROFILE not in data and OPT_COST_PRICE not in data
    assert data[OPT_PROFILE]["country"] == "nl_2027" and data[OPT_PROFILE]["r"] == 0.29
    assert data[OPT_PROFILE]["applied"] is True


def test_the_overview_is_shown_before_anything_is_stored():
    flow, seen = _flow(_battery())
    asyncio.run(flow.async_step_init({"scan_interval": 10, OPT_APPLY_PROFILE: True}))
    asyncio.run(flow.async_step_profile_country({"country": "de"}))
    asyncio.run(flow.async_step_profile_contract({"import_kind": "fixed", "export_kind": "fixed_feed_in",
                                                  "import_price": 0.362, "export_price": 0.077}))
    form = seen["forms"][-1]
    assert form["step_id"] == "profile_confirm" and "entry" not in seen
    placeholders = form["description_placeholders"]
    assert "Stop charging below (W): 50 -> 70" in placeholders["overview"]
    assert "Cost price (per kWh): 0.25 -> 0.362" in placeholders["overview"]
    assert "Fixed tariff" in placeholders["advice"] and placeholders["model"] == BP.MODEL_NOTES[BP.MODEL_MEASURED]


def test_the_country_fills_in_the_contract_and_the_euro_prices():
    flow, seen = _flow(_battery())
    asyncio.run(flow.async_step_init({"scan_interval": 10, OPT_APPLY_PROFILE: True}))
    assert seen["forms"][-1]["data_schema"].schema  # country form
    asyncio.run(flow.async_step_profile_country({"country": "de"}))
    schema = seen["forms"][-1]["data_schema"].schema
    fields = {str(k): k for k in schema}
    assert fields["import_kind"].default() == "fixed" and fields["export_kind"].default() == "fixed_feed_in"
    assert fields["import_price"].description == {"suggested_value": 0.362}
    assert "export_price" in fields and "export_share" not in fields


def test_another_currency_fills_in_only_the_share():
    flow, seen = _flow(_battery(), currency="CHF")
    asyncio.run(flow.async_step_init({"scan_interval": 10, OPT_APPLY_PROFILE: True}))
    asyncio.run(flow.async_step_profile_country({"country": "ch"}))
    fields = {str(k): k for k in seen["forms"][-1]["data_schema"].schema}
    assert fields["import_price"].description is None
    assert "export_price" not in fields and fields["export_share"].description == {"suggested_value": 22}
    asyncio.run(flow.async_step_profile_contract({"import_kind": "fixed", "export_kind": "spot",
                                                  "export_share": 22}))
    asyncio.run(flow.async_step_profile_confirm({}))
    data = seen["entry"]["data"]
    assert data[OPT_STOP_CHARGE_BELOW] == 70 and OPT_COST_PRICE not in data


def test_the_price_sensor_comes_from_an_existing_price_control():
    price = SimpleNamespace(entry_id="P", data={CONF_DEVICE_TYPE: DEVICE_TYPE_PRICE, CONF_BATTERY_ENTRY: "B"},
                            options={OPT_PRICE_ENTITY: "sensor.price"})
    flow, seen = _flow(_battery(), entries=[price])
    asyncio.run(flow.async_step_init({"scan_interval": 10, OPT_APPLY_PROFILE: True}))
    asyncio.run(flow.async_step_profile_country({"country": "it"}))
    fields = {str(k): k for k in seen["forms"][-1]["data_schema"].schema}
    assert fields["price_sensor"].description == {"suggested_value": "sensor.price"}


def test_reset_settings_keeps_the_profile_as_history():
    entry = _battery({OPT_STOP_CHARGE_BELOW: 80, OPT_PROFILE: {"country": "de", "applied": True}})
    flow, seen = _flow(entry)
    asyncio.run(flow.async_step_init({"scan_interval": 10, OPT_RESET_SETTINGS: True}))
    data = seen["entry"]["data"]
    assert OPT_STOP_CHARGE_BELOW not in data and OPT_STOP_CHARGE_BELOW in BATTERY_RESET_KEYS
    assert data[OPT_PROFILE] == {"country": "de", "applied": False}


def test_a_battery_cluster_sets_its_own_cost_price_and_leaves_the_batteries_alone():
    """Since v1.10.3 a cluster has a Cost price of its own, used by its batteries while they take part."""
    member = SimpleNamespace(entry_id="bat1", data={}, options={"x": 1}, title="bat1")
    cluster = SimpleNamespace(data={CONF_DEVICE_TYPE: DEVICE_TYPE_CLUSTER}, options={}, entry_id="C",
                              title="Cluster", subentries={"s": SimpleNamespace(data={CONF_BATTERY_ENTRY: "bat1"})})
    flow, seen = _flow(cluster, entries=[member])
    asyncio.run(flow.async_step_init({"external_meter": "none", OPT_APPLY_PROFILE: True}))
    _run(flow, {"country": "de", "import_kind": "fixed", "export_kind": "fixed_feed_in",
                "import_price": 0.362, "export_price": 0.077})
    data = seen["entry"]["data"]
    assert data[OPT_STOP_CHARGE_BELOW] == 70 and data[OPT_COST_PRICE] == 0.362
    flow.hass.config_entries.async_update_entry.assert_not_called()


def test_a_virtual_cluster_sets_the_group_and_leaves_your_battery_alone():
    vc = SimpleNamespace(data={CONF_DEVICE_TYPE: DEVICE_TYPE_VIRTUAL}, options={"clones": 3}, entry_id="V",
                         title="Virtual cluster", subentries={})
    flow, seen = _flow(vc)
    flow.hass.data = {}
    asyncio.run(flow.async_step_init({OPT_APPLY_PROFILE: True}))
    _run(flow, {"country": "nl_2027", "import_kind": "dynamic", "export_kind": "spot",
                "import_price": 0.244, "export_price": 0.07})
    data = seen["entry"]["data"]
    assert data["clones"] == 3 and data[OPT_STOP_CHARGE_BELOW] == 80 and data[OPT_SOC_PROTECTION] == SOC_PROTECT_PRICE
    assert OPT_COST_PRICE not in data
    flow.hass.config_entries.async_update_entry.assert_not_called()


def test_without_the_tick_nothing_changes():
    entry = _battery({OPT_STOP_CHARGE_BELOW: 50})
    flow, seen = _flow(entry)
    asyncio.run(flow.async_step_init({"scan_interval": 10}))
    assert seen["entry"]["data"] == {OPT_STOP_CHARGE_BELOW: 50, "scan_interval": 10}


def test_the_profile_is_read_from_the_options_for_the_status():
    from custom_components.zendure_restapi.settings import SettingsView, ZendureSettings

    own = ZendureSettings(MagicMock(), SimpleNamespace(data={}, options={OPT_PROFILE: {"country": "de"}}))
    assert own.stored(OPT_PROFILE) == {"country": "de"}
    assert SettingsView(own).stored(OPT_PROFILE) == {"country": "de"}
    assert ZendureSettings(MagicMock(), SimpleNamespace(data={}, options={})).stored(OPT_PROFILE) is None


# ── The resets under Configure, lightest first (v1.10.3) ───────────────────

def _ticks(form):
    return [str(k) for k in form["data_schema"].schema if str(k) in (
        "apply_profile", "reset_copies", "rebuild_dashboard", "reset_settings", "reset_economics")]


def test_the_steps_are_under_configure_lightest_first():
    flow, seen = _flow(_battery())
    asyncio.run(flow.async_step_init())
    assert _ticks(seen["forms"][-1]) == ["apply_profile", "rebuild_dashboard", "reset_settings", "reset_economics"]
    vc = SimpleNamespace(data={CONF_DEVICE_TYPE: DEVICE_TYPE_VIRTUAL}, options={}, entry_id="V",
                         title="Virtual cluster", subentries={})
    flow, seen = _flow(vc)
    asyncio.run(flow.async_step_init())
    assert _ticks(seen["forms"][-1]) == ["apply_profile", "reset_copies", "rebuild_dashboard", "reset_settings",
                                         "reset_economics"]


def test_reset_economics_from_configure(monkeypatch):
    from custom_components.zendure_restapi import books_reset

    done = []

    async def reset(hass, entry):
        done.append(entry.entry_id)
        return True

    monkeypatch.setattr(books_reset, "async_reset_battery_economics", reset)
    entry = _battery({"scan_interval": 10})
    flow, seen = _flow(entry)
    asyncio.run(flow.async_step_init({"scan_interval": 10, "reset_economics": True}))
    assert done == ["B"] and "reset_economics" not in seen["entry"]["data"], "the tick is not stored"
    vc = SimpleNamespace(data={CONF_DEVICE_TYPE: DEVICE_TYPE_VIRTUAL}, options={}, entry_id="V",
                         title="Virtual cluster", subentries={})
    cluster = SimpleNamespace(async_reset_books=AsyncMock())
    flow, seen = _flow(vc)
    flow.hass.data = {"zendure_restapi": {"V": cluster}}
    asyncio.run(flow.async_step_init({"reset_economics": True}))
    cluster.async_reset_books.assert_awaited_once()


def test_no_buttons_on_the_devices():
    from pathlib import Path

    import custom_components.zendure_restapi as I

    for platforms in (I.PLATFORMS, I.CLUSTER_PLATFORMS, I.VIRTUAL_PLATFORMS):
        assert "button" not in [str(p) for p in platforms]
    root = Path(I.__file__).parent
    assert not (root / "button.py").exists()
