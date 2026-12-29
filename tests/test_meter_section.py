"""The meters in one section on the Device tab: the Zendure P1 meter first, then the external one."""

import json
import re

from custom_components.zendure_restapi import dashboard as D

P1 = "sensor.zendure_p1_meter_3_phase_"


def _template() -> dict:
    return json.loads(D.TEMPLATE.read_text(encoding="utf-8"))


def _everything(template: dict) -> set[str]:
    return set(re.findall(r"\b[a-z_]+\.[a-z0-9_]+", json.dumps(template)))


def _device(config: dict) -> list[dict]:
    return next(v for v in config["views"] if v["title"] == "Device")["sections"]


def _build(meter: str | None, external: bool) -> dict:
    template = _template()
    return D.build_config(template, known=_everything(template), battery=D.TEMPLATE_BATTERY, meter=meter,
                          external=external, ceiling=D.TEMPLATE_CEILING)


def _headings(section: dict) -> list[str]:
    return [c["heading"] for c in section["cards"] if c.get("type") == "heading"]


def test_one_section_zendure_first_then_external():
    device = _device(_build(D.TEMPLATE_P1, True))
    meters = [s for s in device if {D.P1_SECTION_HEADING, D.EXTERNAL_HEADING} & set(_headings(s))]
    assert len(meters) == 1
    assert _headings(meters[0]) == [D.P1_SECTION_HEADING, D.EXTERNAL_HEADING]


def test_the_zendure_meter_shows_message_id_and_report_timestamp():
    section = next(s for s in _device(_build(D.TEMPLATE_P1, True)) if D.P1_SECTION_HEADING in _headings(s))
    entities = [c.get("entity") for c in section["cards"]]
    for key in ("message_id", "report_timestamp", "meter_type", "protocol_type"):
        assert P1 + key in entities
    # Zendure part first: every Zendure tile before the external heading.
    split = next(i for i, c in enumerate(section["cards"]) if c.get("heading") == D.EXTERNAL_HEADING)
    assert all(not str(c.get("entity", "")).startswith(P1) for c in section["cards"][split:])


def test_the_external_part_shows_only_with_an_external_meter():
    section = next(s for s in _device(_build(D.TEMPLATE_P1, True)) if D.P1_SECTION_HEADING in _headings(s))
    assert "visibility" not in section
    split = next(i for i, c in enumerate(section["cards"]) if c.get("heading") == D.EXTERNAL_HEADING)
    for card in section["cards"][split:]:
        assert any(v.get("entity") == "sensor.external_p1_meter_status" for v in card.get("visibility", [])), card


def test_without_a_zendure_meter_the_external_part_stays_as_its_own_title():
    sections = _device(_build(None, True))
    with_external = [s for s in sections if D.EXTERNAL_HEADING in _headings(s)]
    assert len(with_external) == 1
    cards = with_external[0]["cards"]
    assert cards[0]["heading"] == D.EXTERNAL_HEADING and cards[0]["heading_style"] == "title"
    assert D.P1_SECTION_HEADING not in _headings(with_external[0])
    assert not any(str(c.get("entity", "")).startswith(P1) for c in cards)


def test_a_meter_section_without_an_external_part_goes_without_a_zendure_meter():
    section = {"type": "grid", "cards": [{"type": "heading", "heading": D.P1_SECTION_HEADING}, {"type": "tile", "entity": P1 + "message_id"}]}
    assert D._without_zendure_meter(section) is None
