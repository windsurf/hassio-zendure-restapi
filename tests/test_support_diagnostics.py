"""The diagnostics download as a support package (v1.10.3).

The trace keeps its last 15 minutes in memory, recording or not, and the
download carries them as `recent_trace`, with the controller status and the
Price Control that steers the entry. Price Control's own entry has a download
of its own.
"""

from __future__ import annotations

import asyncio
from types import SimpleNamespace
from unittest.mock import MagicMock

from custom_components.zendure_restapi import diagnostics as DG
from custom_components.zendure_restapi import trace as TR
from custom_components.zendure_restapi.const import DOMAIN, TRACE_RING_S
from custom_components.zendure_restapi.pricecontrol import PriceControl


def trace(columns=None) -> TR.ZendureTrace:
    return TR.ZendureTrace(None, columns=columns)


def test_the_last_fifteen_minutes_are_kept_with_the_switch_off():
    t = trace()
    assert not t.wanted
    for second in range(0, 1200):
        t.remember({"ts": f"s{second}", "mode": "smart_matching"}, now=float(second))
    recent = t.recent(now=1199.0)
    assert recent["seconds"] == TRACE_RING_S == 900
    assert recent["rows"][0].startswith(f"s{1199 - 900},")
    assert recent["rows"][-1].startswith("s1199,smart_matching")
    assert len(recent["rows"]) == 901


def test_the_rows_have_the_columns_of_the_file():
    t = trace()
    t.remember({"ts": "x", "status": "tracking", "reason": "grid 5 W, battery -300 W"}, now=0.0)
    recent = t.recent(now=0.0)
    assert recent["columns"] == list(TR.COLUMNS)
    row = recent["rows"][0]
    assert row.count(",") >= len(TR.COLUMNS) - 1
    assert '"grid 5 W, battery -300 W"' in row, "a comma in a reason is quoted as in the CSV file"


def test_a_cluster_that_changes_its_batteries_starts_again():
    size = {"n": 2}
    t = trace(columns=lambda: TR.cluster_columns(size["n"], False))
    t.remember({"ts": "a"}, now=0.0)
    size["n"] = 3
    t.remember({"ts": "b"}, now=1.0)
    recent = t.recent(now=1.0)
    assert recent["columns"] == list(TR.cluster_columns(3, False))
    assert [r.split(",")[0] for r in recent["rows"]] == ["b"]


def test_a_sample_is_kept_in_memory_also_without_a_recording():
    t = trace()
    asyncio.run(t.async_sample({"ts": "one"}))
    assert not t.active
    assert len(t.recent()["rows"]) == 1


def test_the_controller_status_leaves_out_the_trace_file():
    state = SimpleNamespace(status="tracking", reason="grid 3 W",
                            attributes={"trace_file": "/config/x/trace_ab12_1.csv", "mode": "smart_matching"})
    hass = SimpleNamespace(data={DOMAIN: {"e1_runtime": {"controller": SimpleNamespace(state=state)}}})
    status = DG._controller_status(hass, SimpleNamespace(entry_id="e1"))
    assert status == {"status": "tracking", "reason": "grid 3 W", "mode": "smart_matching"}


def _price(target: str) -> MagicMock:
    price = MagicMock(spec=PriceControl)
    price._battery_entry_id = target
    price.status = "between"
    price.attributes = {"decision": "day_plan"}
    price.plan_attributes = {"charge_kwh": 6.0}
    return price


def test_the_price_control_that_steers_the_entry_comes_along():
    hass = SimpleNamespace(data={DOMAIN: {"p1": _price("e1"), "p2": _price("other")}})
    assert DG._price(hass, SimpleNamespace(entry_id="e1")) == {
        "status": "between", "attributes": {"decision": "day_plan"}, "plan": {"charge_kwh": 6.0},
    }
    assert DG._price(hass, SimpleNamespace(entry_id="none")) is None


def test_price_control_has_a_download_of_its_own():
    hass = SimpleNamespace(data={DOMAIN: {"p1": _price("e1")}})
    entry = SimpleNamespace(entry_id="p1", data={"battery_entry": "e1"}, options={})
    result = asyncio.run(DG.async_get_config_entry_diagnostics(hass, entry))
    assert result["status"] == "between" and result["plan"] == {"charge_kwh": 6.0}


def test_without_a_trace_there_is_no_recent_trace():
    assert DG._recent(None) is None
    assert DG._recent(SimpleNamespace(trace=trace()))["rows"] == []


def test_a_model_that_is_not_measured_links_to_the_report_form():
    from custom_components.zendure_restapi import battery_profiles as BP

    for status in (BP.MODEL_UNMEASURED, BP.MODEL_EXPERIMENTAL):
        assert BP.MODEL_NOTES[status].endswith(BP.MODEL_REPORT_URL)
    assert BP.MODEL_REPORT_URL not in BP.MODEL_NOTES[BP.MODEL_MEASURED]


def test_the_model_report_asks_what_was_tested():
    from pathlib import Path

    import yaml

    form = Path(__file__).resolve().parents[1] / ".github" / "ISSUE_TEMPLATE" / "new_model.yml"
    body = yaml.safe_load(form.read_text(encoding="utf-8"))["body"]
    ids = [item.get("id") for item in body]
    assert "tested" in ids and "diagnostics" in ids
    assert "15 minutes" in body[0]["attributes"]["value"]
