"""A new meter is read every second, a new battery every 10 seconds."""

import pytest

from custom_components.zendure_restapi import config_flow as CF
from custom_components.zendure_restapi.const import CONF_SCAN_INTERVAL

BATTERY = {"sn": "TESTBATTERY01", "product": "solarFlow2400AC", "properties": {"electricLevel": 50}}
P1_METER = {"deviceId": "TESTMETER01", "meterType": 3, "a_aprt_power": 1, "b_aprt_power": 2, "c_aprt_power": 3, "total_power": 6}
SMART_METER_3CT = {k: v for k, v in P1_METER.items() if k != "meterType"}  # reports no meterType


@pytest.mark.parametrize("payload, is_meter, seconds", [(BATTERY, False, 10), (P1_METER, True, 1), (SMART_METER_3CT, True, 1)])
@pytest.mark.parametrize("dashboard", [True, False])
def test_the_poll_interval_of_a_new_entry(payload, is_meter, seconds, dashboard):
    flow = CF.ZendureConfigFlow()
    flow._result = CF.ProbeResult(payload)
    assert flow._result.is_meter is is_meter
    assert flow._entry_options(dashboard)[CONF_SCAN_INTERVAL] == seconds
