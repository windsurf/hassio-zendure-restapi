"""The measure file keeps what it does not know, and says what it misses.

A version that does not know a part of the file (an older one, installed in
between) used to read it, leave that part out and write the file back: the
part was gone once the newer version returned. Now unknown parts are written
back unchanged, and a part this version expects but does not find is named in
one warning.
"""

from custom_components.zendure_restapi.measure import STORED_PARTS, BatteryMeasure


def test_unknown_parts_are_written_back():
    m = BatteryMeasure()
    data = m.to_dict()
    data["a_part_of_a_newer_version"] = {"kept": [1, 2, 3]}
    restored = BatteryMeasure()
    restored.load(data)
    assert restored.to_dict()["a_part_of_a_newer_version"] == {"kept": [1, 2, 3]}


def test_a_known_part_is_never_overwritten_by_an_unknown_copy():
    m = BatteryMeasure()
    m.ac_in = 5.0
    data = m.to_dict()
    restored = BatteryMeasure()
    restored.load(data)
    restored.ac_in = 7.0
    assert restored.to_dict()["ac_in"] == 7.0


def test_a_full_file_misses_nothing():
    restored = BatteryMeasure()
    restored.load(BatteryMeasure().to_dict())
    assert restored.missing == []


def test_a_file_without_some_parts_names_them():
    data = BatteryMeasure().to_dict()
    for key in ("curve", "economics", "control"):
        data.pop(key)
    restored = BatteryMeasure()
    restored.load(data)
    assert restored.missing == ["control", "curve", "economics"]
    assert set(restored.missing) <= set(STORED_PARTS)


def test_the_round_trip_shows_what_it_is_made_of():
    m = BatteryMeasure()
    m.cycles.append({"ac_in_kwh": 2.0, "ac_out_kwh": 1.76, "dc_in_kwh": 1.9, "dc_out_kwh": 1.85})
    m.blocks["charge"].append({"ac_kwh": 2.0, "dc_kwh": 1.9})
    m.blocks["discharge"].append({"ac_kwh": 1.9, "dc_kwh": 2.0})
    a = m.round_trip_attributes()
    assert a["cycle_count"] == 1 and a["ac_in_kwh"] == 2.0 and a["ac_out_kwh"] == 1.76
    assert a["inverter_charge"] == 95.0 and a["inverter_discharge"] == 95.0
    assert a["inverter_round_trip"] == 90.2
    assert m.round_trip("ac") == 88.0
    empty = BatteryMeasure().round_trip_attributes()
    assert empty["cycle_count"] == 0 and empty["inverter_round_trip"] is None
