"""Every status the group can report is an option of the cluster Status sensor.

The Status sensor is an enum: a state outside its options is rejected by
Home Assistant, so a new status needs its option and its translations.
"""
import json
import re
from pathlib import Path

from custom_components.zendure_restapi.const import CLUSTER_STATUSES

PACKAGE = Path(__file__).resolve().parent.parent / "custom_components" / "zendure_restapi"


def _statuses_in_group():
    text = (PACKAGE / "cluster" / "group.py").read_text(encoding="utf-8")
    found = set(re.findall(r'_finish\(\s*\w+,\s*"([a-z_]+)"', text))
    found |= set(re.findall(r'stop_all\(\s*"([a-z_]+)"', text))
    for a, b in re.findall(r'(?:stop_all\(|status = |return )"([a-z_]+)" if [^\n]*? else "([a-z_]+)"', text):
        found |= {a, b}
    return found


def test_group_statuses_are_options():
    found = _statuses_in_group()
    assert "holding" in found and "meter_stale" in found
    assert found <= set(CLUSTER_STATUSES), sorted(found - set(CLUSTER_STATUSES))


def test_every_option_is_translated():
    for path in [PACKAGE / "strings.json", *sorted((PACKAGE / "translations").glob("*.json"))]:
        states = json.loads(path.read_text(encoding="utf-8"))["entity"]["sensor"]["cluster_status"]["state"]
        assert set(states) == set(CLUSTER_STATUSES), path.name
