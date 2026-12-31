"""The Economics tab as tables (v1.10.3): one source for the battery and the clusters.

Until v1.10.2 the tab showed the books as tiles and the result as bar charts.
Tiles left out which period a figure belonged to (today next to since the
start), cut the names short, and did not show what a benefit was made of;
the bar charts were mostly empty space until weeks of statistics existed.
Now three tables: the result with its four parts per period, the energy per
period, and the prices per kWh. Every figure is a sensor or an attribute the
books already keep; nothing new is counted.

Pure Python: the template of the battery dashboard holds the same text for
the reference battery, and a test checks that it is what these functions give.
"""

from __future__ import annotations

from typing import Any

DASH = "–"

# Name, attribute key, sign: costs are shown negative, as they count.
RESULT_ROWS = (
    ("Avoided grid cost", "avoided_grid_cost", 1),
    ("Feed-in revenue", "feed_in_revenue", 1),
    ("Grid charging cost", "grid_charging_cost", -1),
    ("PV opportunity cost", "pv_opportunity_cost", -1),
)
PERIODS = ("today", "yesterday", "since_start")
FLOW_NAMES = (
    ("grid_to_battery", "Grid to battery"),
    ("pv_to_battery", "PV to battery"),
    ("battery_to_home", "Battery to home"),
    ("battery_to_grid", "Battery to grid"),
)
# The unit in every cell, as on a tile (v1.10.3): amounts with the currency
# sign, energy in kWh, prices per kWh; the headings carry none.
RESULT_HEADING = "Result"
FLOWS_HEADING = "Energy flows"
# The sign of a currency as Home Assistant shows it on a tile; another
# currency shows its code.
SYMBOLS = "{'EUR': '€', 'USD': '$', 'GBP': '£', 'JPY': '¥', 'INR': '₹', 'CNY': '¥'}"


def currency_of(entity: str) -> str:
    """Set `cur` to the sign of the currency of `entity` (its unit up to a slash), or its code and a space."""
    return (
        f"{{% set u = (state_attr('{entity}', 'unit_of_measurement') or '').split('/')[0] %}}"
        f"{{% set cur = {SYMBOLS}.get(u, (u ~ ' ') if u else '') %}}"
    )


def since_label(entity: str, start: str = "Since") -> str:
    """'Since start': Reset economics clears the history with the books, so
    the start is the start of everything shown (the day is the `since`
    attribute of `entity`)."""
    return f"{start} start"


def header(since_from: str) -> str:
    """The column heads of a table per period; the last column is since the start."""
    return f"| | Today | Yesterday | {since_label(since_from)} |\n|:--|--:|--:|--:|\n"


def result_table(benefit: str) -> str:
    """The battery benefit and its four parts, today, yesterday and since the start; each amount with its sign."""
    rows = "".join(
        f"| {name} | " + " | ".join(f"{{{{ v({p[0]}, '{key}', {sign}) }}}}" for p in PERIODS) + " |\n"
        for name, key, sign in RESULT_ROWS
    )
    total = " | ".join(f"**{{{{ v({p[0]}, 'benefit') }}}}**" for p in PERIODS)
    at_cost = " | ".join(f"{{{{ v({p[0]}, 'including_stored_at_cost') }}}}" for p in PERIODS)
    return (
        f"{{% set b = '{benefit}' %}}"
        "{% set t = state_attr(b, 'today') or {} %}{% set y = state_attr(b, 'yesterday') or {} %}"
        "{% set s = state_attr(b, 'since_start') or {} %}"
        + currency_of(benefit) +
        "{% macro v(p, k, sign=1) %}{% set x = p.get(k) %}"
        f"{{% if x is none %}}{DASH}{{% elif (x * sign) | round(2) == 0 %}}{{{{ cur }}}}0.00"
        "{% else %}{{ ('+' if x * sign > 0 else '-') ~ cur ~ ('%.2f' | format((x * sign) | abs)) }}{% endif %}"
        "{% endmacro %}"
        + header(benefit) + rows
        + f"| **Battery benefit** | {total} |\n"
        + f"| With the stored energy at cost | {at_cost} |\n"
    )


def energy_table(flows: dict[str, str], stock: str | None = None) -> str:
    """The four flows, today, yesterday and since the start; under them the stock in the books (energy stored since the start of the books).

    Each cell carries kWh; the last column names the day the books started,
    from the `since` attribute of the first flow.

    `flows` maps the keys of FLOW_NAMES to their entity ids; a flow without
    one is left out. `stock` is the stored energy cost sensor with the
    attributes `stored_kwh` and `share_from_pv`.
    """
    rows = "".join(
        f"| {name} | {{{{ v('{flows[key]}', 'today') }}}} | {{{{ v('{flows[key]}', 'yesterday') }}}} "
        f"| {{{{ v('{flows[key]}', none) }}}} |\n"
        for key, name in FLOW_NAMES if flows.get(key)
    )
    text = (
        "{% macro v(e, k) %}{% set x = state_attr(e, k) if k else states(e) %}"
        f"{{% if x is none or x in ['unknown', 'unavailable'] %}}{DASH}"
        "{% else %}{{ '%.2f' | format(x | float(0)) }} kWh{% endif %}{% endmacro %}"
        + header(next(flows[key] for key, _ in FLOW_NAMES if flows.get(key))) + rows
    )
    if stock:
        text += (
            f"{{% set k = state_attr('{stock}', 'stored_kwh') %}}{{% set pv = state_attr('{stock}', 'share_from_pv') %}}"
            "{% if k is not none %}\nStock in the books: {{ '%.2f' | format(k) }} kWh"
            "{{ ', ' ~ (pv * 100) | round(0) | int ~ ' % from solar' if pv is not none else '' }}{% endif %}\n"
        )
    return text


def per_kwh_table(stored: str | None, discharge: str | None, efficiency: str | None) -> str:
    """The prices per kWh and the economic efficiency, each with the moment or period it covers.

    The header names the column: a table without one shows an empty first row.
    A row that may be missing carries its own line break inside its condition:
    an empty line would end the table. A price shows its currency sign and
    per kWh, the efficiency %; without a value only the dash.
    """
    priced = stored or discharge
    text = (currency_of(priced) if priced else "{% set cur = '' %}") + (
        "{% macro p(x) %}"
        f"{{% if x is none or x in ['unknown', 'unavailable'] %}}{DASH}"
        "{% else %}{{ cur ~ ('%.3f' | format(x | float(0))) }}/kWh{% endif %}{% endmacro %}"
        "{% macro pct(x) %}"
        f"{{% if x is none or x in ['unknown', 'unavailable'] %}}{DASH}"
        "{% else %}{{ '%.1f' | format(x | float(0)) }} %{% endif %}{% endmacro %}"
        "| | Value |\n|:--|--:|\n"
    )
    if stored:
        text += f"| Stored energy cost, now | {{{{ p(states('{stored}')) }}}} |\n"
        for key, name in (("average_price_today", "Average import price, today"),
                          ("break_even_price", "Break-even price, now")):
            text += (
                f"{{% if state_attr('{stored}', '{key}') is not none %}}"
                f"| {name} | {{{{ p(state_attr('{stored}', '{key}')) }}}} |\n{{% endif %}}"
            )
    if discharge:
        text += f"| Discharge value, {since_label(discharge, 'since')} | {{{{ p(states('{discharge}')) }}}} |\n"
    if efficiency:
        text += (f"| Economic efficiency, {since_label(efficiency, 'since')} "
                 f"| {{{{ pct(states('{efficiency}')) }}}} |\n")
    return text


def markdown(content: str, needs: str | None = None, span: str | int = "full") -> dict[str, Any]:
    """A markdown card over the full width, kept only while `needs` exists."""
    card: dict[str, Any] = {"type": "markdown", "content": content,
                            "grid_options": {"columns": span, "rows": "auto"}}
    if needs:
        card["zendure"] = {"needs": needs}
    return card


# Under the tables, as on Profiling (v1.10.3): groups of tiles over the full
# width with a week's trend. First the margins, then what the books keep.
TREND_GROUPS = (
    ("Margins", "mdi:cash-check", ("expected_margin", "realized_margin", "battery_benefit")),
    ("Since start", "mdi:chart-line", ("economic_efficiency", "discharge_value", "stored_energy_cost")),
    ("Energy since start", "mdi:swap-vertical", tuple(key for key, _ in FLOW_NAMES)),
)
TREND_HOURS = 168


def trend_tile(entity: str) -> dict[str, Any]:
    """A figure over the full width with its trend of the last week."""
    return {"type": "tile", "entity": entity, "features": [{"type": "trend-graph", "hours_to_show": TREND_HOURS}],
            "grid_options": {"columns": 12, "rows": 2}}


def trend_groups(entities: dict[str, str | None]) -> list[tuple[str, str, list[dict[str, Any]]]]:
    """Heading, icon and tiles per group, for the keys of TREND_GROUPS that have an entity."""
    return [(heading, icon, [trend_tile(entities[k]) for k in keys if entities.get(k)])
            for heading, icon, keys in TREND_GROUPS]

