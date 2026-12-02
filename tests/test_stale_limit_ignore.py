"""The standby repair can be ignored (v1.8.10).

On a second Home Assistant next to another one, a limit the other one wrote is
expected. The repair offers two choices: stop the battery once, as before, or
ignore it. Ignoring writes nothing, keeps the repair away while the battery
stays in standby, survives a restart, and ends when the battery leaves standby.
"""

import asyncio
import json
from datetime import timedelta
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock

import pytest

from custom_components.zendure_restapi import controller as C
from custom_components.zendure_restapi import repairs as R
from custom_components.zendure_restapi.const import DEFAULTS, OPT_OPERATION_MODE, OPT_STALE_IGNORED, STALE_LIMIT_S
from custom_components.zendure_restapi.settings import SettingsView, ZendureSettings

from .helpers import T0, make_controller, make_coordinator, sent

HELD = {"inputLimit": 0, "outputLimit": 600, "smartMode": 1, "acMode": 2}
COMPONENT = Path(__file__).resolve().parents[1] / "custom_components" / "zendure_restapi"


class FakeSettings:
    """Settings that keep what is written, as the entry's options do."""

    def __init__(self, **values):
        self.values = {OPT_OPERATION_MODE: C.MODE_STANDBY, **values}

    def get(self, key, default=None):
        return self.values.get(key, default)

    def set(self, key, value):
        self.values[key] = value


@pytest.fixture
def issues(monkeypatch):
    created, deleted = [], []
    monkeypatch.setattr(C.ir, "async_create_issue", lambda hass, domain, issue_id, **kw: created.append((issue_id, kw)))
    monkeypatch.setattr(C.ir, "async_delete_issue", lambda hass, domain, issue_id: deleted.append(issue_id))
    return created, deleted


def _battery(settings=None):
    co = make_coordinator()
    co.config_entry = MagicMock(entry_id="entry1", title="Test battery")
    c = make_controller(C.MODE_STANDBY, co)
    c.settings = settings or FakeSettings()
    c._standby_sent = True
    return c


def _at(monkeypatch, at):
    monkeypatch.setattr(C.dt_util, "utcnow", lambda: at)


def test_the_setting_is_off_by_default():
    assert DEFAULTS[OPT_STALE_IGNORED] is False


def test_ignore_removes_the_repair_and_writes_nothing(monkeypatch, issues):
    created, deleted = issues
    c = _battery()
    _at(monkeypatch, T0)
    asyncio.run(c._apply_standby(dict(HELD)))
    _at(monkeypatch, T0 + timedelta(seconds=STALE_LIMIT_S))
    asyncio.run(c._apply_standby(dict(HELD)))
    assert [i for i, _ in created] == ["stale_limit_entry1"]
    c.ignore_stale()
    assert c.settings.values[OPT_STALE_IGNORED] is True
    assert "stale_limit_entry1" in deleted
    assert sent(c) == [], "ignoring writes nothing to the battery"


def test_ignored_the_repair_stays_away_in_standby(monkeypatch, issues):
    created, _ = issues
    c = _battery(FakeSettings(**{OPT_STALE_IGNORED: True}))
    for seconds in (0, STALE_LIMIT_S, 3 * STALE_LIMIT_S):
        _at(monkeypatch, T0 + timedelta(seconds=seconds))
        asyncio.run(c._apply_standby(dict(HELD)))
    assert created == []
    assert sent(c) == []


def test_without_the_flag_the_repair_still_comes(monkeypatch, issues):
    created, _ = issues
    c = _battery(FakeSettings(**{OPT_STALE_IGNORED: False}))
    for seconds in (0, STALE_LIMIT_S):
        _at(monkeypatch, T0 + timedelta(seconds=seconds))
        asyncio.run(c._apply_standby(dict(HELD)))
    assert [i for i, _ in created] == ["stale_limit_entry1"]


def test_stop_once_still_stops_once(monkeypatch, issues):
    c = _battery()
    _at(monkeypatch, T0)
    asyncio.run(c._apply_standby(dict(HELD)))
    _at(monkeypatch, T0 + timedelta(seconds=STALE_LIMIT_S))
    asyncio.run(c._apply_standby(dict(HELD)))
    c.stop_once()
    _at(monkeypatch, T0 + timedelta(seconds=STALE_LIMIT_S + 10))
    asyncio.run(c._apply_standby(dict(HELD)))
    assert sent(c) == [[("inputLimit", 0), ("outputLimit", 0), ("smartMode", 0)]]
    assert OPT_STALE_IGNORED not in c.settings.values


def test_a_battery_in_a_cluster_writes_its_own_setting():
    """Through the view of a battery that takes part, the battery's own settings are written."""
    own = FakeSettings()
    view = SettingsView(own)
    c = _battery(view)
    c._stale_limit_issue = MagicMock()
    c.ignore_stale()
    assert own.values[OPT_STALE_IGNORED] is True
    assert c._stale_ignored() is True


# ── The flag survives a restart and ends outside standby ──────────────


def _entry_controller(options: dict, data: dict) -> tuple[C.ZendureController, SimpleNamespace]:
    entry = SimpleNamespace(entry_id="entry1", title="Test battery", options=dict(options), data={"device_type": "battery"})
    hass = MagicMock()
    hass.data = {}

    def update_entry(e, options=None, **kw):
        if options is not None:
            e.options = options

    hass.config_entries.async_update_entry.side_effect = update_entry
    settings = ZendureSettings(hass, entry)
    coordinator = MagicMock()
    coordinator.hass = hass
    coordinator.entry_id = entry.entry_id
    coordinator.config_entry = entry
    coordinator.data = data
    coordinator.pack_count = 1
    coordinator.restart_seq = 0
    coordinator.fetch_started_at = None
    coordinator.update_interval = timedelta(seconds=2)
    coordinator.updated_at = C.dt_util.utcnow()
    coordinator.api.async_write_properties = AsyncMock()
    coordinator.api.async_write_property = AsyncMock()
    controller = C.ZendureController(coordinator, SettingsView(settings))
    controller._set_state = MagicMock()
    return controller, entry


BATTERY = {
    "electricLevel": 40, "minSoc": 100, "socSet": 1000, "socLimit": 0,
    "smartMode": 0, "acMode": 1, "inputLimit": 0, "outputLimit": 0,
    "packInputPower": 0, "outputPackPower": 0, "outputHomePower": 0, "gridInputPower": 0,
}


def test_the_flag_is_read_from_the_stored_options():
    """Stored in the entry's options, so a restart keeps it."""
    c, _ = _entry_controller({OPT_STALE_IGNORED: True}, dict(BATTERY))
    assert c._stale_ignored() is True
    c2, _ = _entry_controller({}, dict(BATTERY))
    assert c2._stale_ignored() is False


def test_leaving_standby_ends_the_ignore(monkeypatch, issues):
    c, entry = _entry_controller({OPT_OPERATION_MODE: C.MODE_MANUAL, OPT_STALE_IGNORED: True}, dict(BATTERY))
    asyncio.run(c._run())
    assert entry.options[OPT_STALE_IGNORED] is False


def test_staying_in_standby_keeps_the_ignore(monkeypatch, issues):
    c, entry = _entry_controller({OPT_OPERATION_MODE: C.MODE_STANDBY, OPT_STALE_IGNORED: True}, {**BATTERY, **HELD})
    asyncio.run(c._run())
    assert entry.options[OPT_STALE_IGNORED] is True


# ── The repair: one screen, submitting ignores ──────────────────────


def _flow(monkeypatch, controller):
    from homeassistant.components.repairs import issue_handler

    flow = R.IgnoreLimitFlow("entry1")
    flow.hass = MagicMock()
    flow.hass.data = {"zendure_restapi": {"entry1_runtime": {"controller": controller}}}
    flow.handler = "zendure_restapi"
    flow.issue_id = "stale_limit_entry1"
    flow.flow_id = "flow1"
    registry = MagicMock()
    registry.async_get_issue.return_value = SimpleNamespace(translation_placeholders={"device": "Test battery"})
    monkeypatch.setattr(issue_handler.ir, "async_get", lambda hass: registry)
    return flow


def test_the_repair_is_one_screen_with_the_explanation(monkeypatch):
    controller = MagicMock()
    flow = _flow(monkeypatch, controller)
    result = asyncio.run(flow.async_step_init())
    assert result["type"] == "form" and result["step_id"] == "confirm"
    assert result["description_placeholders"] == {"device": "Test battery"}
    controller.ignore_stale.assert_not_called()
    controller.stop_once.assert_not_called()


def test_submitting_the_repair_ignores_it_and_writes_nothing(monkeypatch):
    controller = MagicMock()
    flow = _flow(monkeypatch, controller)
    result = asyncio.run(flow.async_step_confirm({}))
    controller.ignore_stale.assert_called_once()
    controller.stop_once.assert_not_called()
    assert result["type"] == "create_entry"


def test_every_language_explains_on_one_screen():
    files = [COMPONENT / "strings.json", *sorted((COMPONENT / "translations").glob("*.json"))]
    assert len(files) == 12
    for path in files:
        issue = json.loads(path.read_text())["issues"]["stale_limit"]
        step = issue["fix_flow"]["step"]
        assert set(step) == {"confirm"}, path.name
        assert step["confirm"]["title"] == issue["title"], path.name
        text = step["confirm"]["description"]
        for key in ("{device}", "{input}", "{output}", "Operation mode"):
            assert key in text, (path.name, key)


def test_the_default_belongs_to_a_battery_not_to_a_virtual_cluster():
    from custom_components.zendure_restapi.const import VIRTUAL_DEFAULTS
    assert DEFAULTS[OPT_STALE_IGNORED] is False
    assert OPT_STALE_IGNORED not in VIRTUAL_DEFAULTS
