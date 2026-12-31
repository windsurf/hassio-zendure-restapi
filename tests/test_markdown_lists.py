"""Every list in the Markdown files is tight (v1.10.3).

One empty line between two items turns the whole list into a loose list on
GitHub: every item gets a paragraph's spacing. Items stay on consecutive
lines; a list ends with an empty line before the next paragraph.
"""

from __future__ import annotations

import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
ITEM = re.compile(r"^(\s*)([-*+]|\d+\.)\s")


def loose_lists(text: str) -> list[int]:
    lines = text.split("\n")
    found, code = [], False
    for i, line in enumerate(lines):
        if line.strip().startswith("```"):
            code = not code
        if code or line.strip() or i == 0 or i + 1 >= len(lines):
            continue
        before, after = ITEM.match(lines[i - 1]), ITEM.match(lines[i + 1])
        if before and after and before.group(1) == after.group(1):
            found.append(i + 1)
    return found


def test_no_empty_line_between_two_items():
    for path in sorted(ROOT.rglob("*.md")):
        if ".git" in path.parts:
            continue
        lines = loose_lists(path.read_text(encoding="utf-8"))
        assert not lines, f"{path.relative_to(ROOT)}: empty line between items at line(s) {lines}"


def test_the_check_finds_one():
    assert loose_lists("- a\n\n- b\n") == [2]
    assert loose_lists("- a\n- b\n\nText\n") == []
