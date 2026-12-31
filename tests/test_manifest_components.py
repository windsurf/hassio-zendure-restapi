"""Every Home Assistant component the integration imports is in the manifest.

Home Assistant's own check of an integration (hassfest) refuses an import of a
component that is not under `dependencies` or `after_dependencies`, except for
the ones every integration may use. This test finds it before a release does.
"""

from __future__ import annotations

import json
import re
from pathlib import Path

PACKAGE = Path(__file__).resolve().parent.parent / "custom_components" / "zendure_restapi"

# Entity platforms and helpers that need no entry in the manifest.
ALWAYS_ALLOWED = {
    "binary_sensor", "button", "diagnostics", "number", "persistent_notification",
    "repairs", "select", "sensor", "switch",
}

_MODULE = re.compile(r"\bhomeassistant\.components\.([a-z_0-9]+)")
_FROM = re.compile(r"\bfrom homeassistant\.components import \(?([^)\n#]+)")


def imported() -> dict[str, set[str]]:
    """The components imported, each with the files that do."""
    found: dict[str, set[str]] = {}
    for path in PACKAGE.rglob("*.py"):
        text = path.read_text(encoding="utf-8")
        names = set(_MODULE.findall(text))
        for group in _FROM.findall(text):
            names.update(part.split(" as ")[0].strip() for part in group.split(",") if part.strip())
        for name in names:
            found.setdefault(name, set()).add(path.name)
    return found


def test_every_imported_component_is_in_the_manifest():
    manifest = json.loads((PACKAGE / "manifest.json").read_text(encoding="utf-8"))
    declared = set(manifest.get("dependencies", [])) | set(manifest.get("after_dependencies", []))
    missing = {name: files for name, files in imported().items() if name not in declared | ALWAYS_ALLOWED}
    assert not missing


def test_the_recorder_is_found():
    assert "recorder" in imported()
