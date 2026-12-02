"""Clearer displays on a cluster (v1.8.10).

The state of charge of a battery cluster and a Virtual cluster shows whole
percent, as a battery does; the value keeps its decimal. The power axis of
every chart on the cluster's History moves in the same steps as the chart of
today and tomorrow: one grid line per 500 W per battery or copy, a label every
second line, instead of a scale ApexCharts picks itself.
"""

from custom_components.zendure_restapi import cluster_dashboard as CD
from custom_components.zendure_restapi import cluster_entities as CE

from .test_cluster_dashboard import MEMBERS, group, history_cards


def test_state_of_charge_shows_whole_percent():
    assert CE.SOC_DESCRIPTION.suggested_display_precision == 0


def test_the_virtual_cluster_uses_the_same_description():
    from custom_components.zendure_restapi.virtual import entities as VE
    assert VE.SOC_DESCRIPTION is CE.SOC_DESCRIPTION


def test_power_axis_steps_and_labels():
    axis = CD.power_axis(1500)
    assert axis["id"] == "power" and axis["min"] == "~0" and axis["decimals"] == 0
    assert axis["align_to"] == 1500 and axis["apex_config"]["stepSize"] == 1500
    assert "% 3000 === 0" in axis["apex_config"]["labels"]["formatter"]


def test_the_chart_of_today_and_tomorrow_is_unchanged():
    chart = CD.day_chart(group(), "sensor.grid", None, None, 3)
    assert chart["yaxis"][0] == CD.power_axis(1500)


def _power_axes(view):
    for cards in history_cards(view).values():
        for card in cards:
            if card.get("type") != CD.APEX:
                continue
            axes = [a for a in card.get("yaxis", []) if a.get("id") == "power"]
            if axes:
                yield card, axes[0]


def test_every_history_chart_with_a_power_axis_has_the_steps():
    view = CD.history_view(group(), MEMBERS, [{"entity": "sensor.grid", "name": "Grid"}], False)
    found = list(_power_axes(view))
    assert len(found) >= 3, "30 minutes, 4 hours and 24 hours"
    for card, axis in found:
        assert axis == CD.power_axis(CD.STEP_W * len(MEMBERS)), card["graph_span"]


def test_one_battery_gets_steps_of_500_w():
    view = CD.history_view(group(), MEMBERS[:1], [], False)
    for _card, axis in _power_axes(view):
        assert axis["align_to"] == 500 and "% 1000 === 0" in axis["apex_config"]["labels"]["formatter"]


def test_a_virtual_cluster_counts_its_copies_not_the_real_battery():
    copies = [{"name": f"Virtual copy {i}", "power": f"sensor.copy_{i}_power", "soc": f"sensor.copy_{i}_soc"}
              for i in (1, 2, 3)]
    real = {"name": CD.REAL, "power": "sensor.real_power", "soc": "sensor.real_soc"}
    view = CD.history_view(group(), [real, *copies], [], True)
    for _card, axis in _power_axes(view):
        assert axis["align_to"] == 1500
