"""A cluster figure that is text, such as the SOC limit, is written when it changes.

The write gate compared every new value with the last by its difference, so a
text value raised a TypeError on every decision of a battery cluster.
"""

from types import SimpleNamespace

from custom_components.zendure_restapi import cluster_entities as CE
from custom_components.zendure_restapi.energy import WriteGate


def test_a_text_value_is_due_only_when_it_changes():
    gate = WriteGate(1, 60)
    assert gate.due("none", True, 0.0)
    gate.mark("none", True, 0.0)
    assert not gate.due("none", True, 1.0)
    assert gate.due("upper_limit", True, 2.0)


def test_a_number_still_waits_for_its_step():
    gate = WriteGate(1, 60)
    gate.mark(10.0, True, 0.0)
    assert not gate.due(10.4, True, 1.0)
    assert gate.due(11.0, True, 1.0)


def test_the_cluster_soc_limit_sensor_takes_a_decision():
    reading = SimpleNamespace(available=True, full=False, empty=False)
    cluster = SimpleNamespace(readings=[reading])
    (description, value) = next((d, f) for d, f in CE.GROUP_OPTIONAL if f is CE._soc_limit)
    entity = CE.ClusterOptional.__new__(CE.ClusterOptional)
    entity._cluster, entity._value, entity._extra = cluster, value, {}
    entity._gate, entity._attributes = WriteGate(1, 60), CE.AttributeGate()
    assert entity._due()
    assert not entity._due()
    reading.full = True
    assert entity._due()
