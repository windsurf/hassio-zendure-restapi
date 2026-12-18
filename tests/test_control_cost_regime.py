"""Control cost per regime (v1.9.8).

With net metering an exported kWh earns the import price: only avoidable
import costs money. Without it, the export earns its own price and the
difference to the import price counts too. The old figure, export at the full
import price, stays as it was.
"""

from datetime import datetime, timedelta, timezone

from custom_components.zendure_restapi.controlcost import ControlCost

NOW = datetime(2030, 1, 1, 12, 0, tzinfo=timezone.utc)
S = timedelta(seconds=1)


def feed(cc, grid_w, battery_w, export_price):
    """One hour of samples every 4 s."""
    for i in range(901):
        cc.grid_sample(NOW + 4 * i * S, "2030-01-01", grid_w, battery_w, 0.0, 1000.0, True, 0.30, False,
                       export_price=export_price)
    return cc.today.summary()


def test_avoidable_export_per_regime():
    s = feed(ControlCost(), -200.0, 0.0, export_price=0.10)    # 200 W export the battery could have taken
    assert s["grid"] == 0.06                                    # 0.2 kWh at the import price
    assert s["grid_net_metering"] == 0.0                        # with net metering export earns as much
    assert s["grid_no_net_metering"] == 0.04                    # 0.2 kWh x (0.30 - 0.10)


def test_avoidable_import_counts_in_both():
    s = feed(ControlCost(), 200.0, -100.0, export_price=0.10)  # charging 100 W while importing 200 W
    assert s["grid_net_metering"] == s["grid_no_net_metering"] == round(0.1 * 0.30, 3)


def test_unknown_export_price_earns_nothing():
    s = feed(ControlCost(), -200.0, 0.0, export_price=None)
    assert s["grid_no_net_metering"] == 0.06
