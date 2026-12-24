"""Fields newer firmware reports are known and raise no notification.

Firmware 2.0.4 and later reports offGridSurplus, acReverse, chargeAvailPower,
dischargeAvailPower, derateFlag and reset. Their meaning is not documented and
this version has no entity for them, but they are no longer unknown: no
"new properties" notification and no entry under unknown_keys.
"""

from unittest.mock import MagicMock

from custom_components.zendure_restapi import coordinator as CO
from custom_components.zendure_restapi.const import REPORTED_NO_ENTITY_KEYS

from .helpers import make_coordinator

SIX = {
    "offGridSurplus": 0, "acReverse": 0, "chargeAvailPower": 2400,
    "dischargeAvailPower": 2400, "derateFlag": 0, "reset": 0,
}
BASE = {"electricLevel": 50, "outputLimit": 0}


def _coordinator(monkeypatch, loaded=True):
    co = make_coordinator()
    co._known_keys = set(BASE)
    co._seen_store = MagicMock()
    co._seen_loaded = loaded
    created = []
    monkeypatch.setattr(CO.ir, "async_create_issue", lambda *a, **k: created.append(a[2]))
    return co, created


def test_the_six_fields_are_the_known_ones():
    assert REPORTED_NO_ENTITY_KEYS == frozenset(SIX)


def test_a_report_with_the_six_fields_raises_nothing(monkeypatch):
    co, created = _coordinator(monkeypatch)
    co._track_unknown({**BASE, **SIX})
    assert co.unknown_keys == set() and co.first_seen == {}
    assert created == []


def test_a_seventh_unknown_field_still_raises_the_notification(monkeypatch):
    co, created = _coordinator(monkeypatch)
    co._track_unknown({**BASE, **SIX, "brandNewField": 1})
    assert co.unknown_keys == {"brandNewField"}
    assert created == ["new_property_entry1"]
    assert co._new_keys == ["brandNewField"]


def test_a_field_seen_before_the_update_stays_on_record_without_a_new_notification(monkeypatch):
    co, created = _coordinator(monkeypatch)
    co.first_seen = {"acReverse": "2026-12-01T10:00:00+00:00"}
    co._track_unknown({**BASE, **SIX})
    assert co.first_seen == {"acReverse": "2026-12-01T10:00:00+00:00"}
    assert created == [] and co.unknown_keys == set()


def test_the_six_fields_in_a_pack_are_known_too(monkeypatch):
    co, created = _coordinator(monkeypatch)
    co._track_unknown({**BASE, "pack1.chargeAvailPower": 1200, "pack1.derateFlag": 0})
    assert co.unknown_keys == set() and created == []
