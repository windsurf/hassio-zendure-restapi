"""Solar at the lower SOC bound together with the rest of the smart-mode
control: Keep converter ready on (the default), Raise after, and the end of a
pass-through when the solar is gone.

The core behaviour is in test_pv_pass_kern.py; these tests run the same
situations with the settings a battery has out of the box.
"""

from custom_components.zendure_restapi import const as K

from .test_pv_pass_kern import FLOOR, battery, bound, cycle

READY = {K.OPT_KEEP_READY: True, K.OPT_RAISE_AFTER: 15}


def test_with_keep_converter_ready_the_output_follows_the_house(monkeypatch):
    c, _clock, feed = battery(monkeypatch, **READY)
    assert c._keep_ready()
    data = bound(limit=150, solar=111)
    feed.grid, feed.own = 139.0, 111.0      # the house asks 250 W
    cycle(c, data)
    assert data["outputLimit"] == 250
    assert c.state.status == "passing" and c._passing == "lower"
    assert c._trim_direction is None


def test_a_rise_is_followed_at_once_while_passing(monkeypatch):
    """Raise after holds a running discharge back from a rise. Passing solar
    there is nothing to hold back: the device delivers no more than the solar,
    and a limit above it is room it does not use."""
    for after in (15, 60):
        c, clock, feed = battery(monkeypatch, **{**READY, K.OPT_RAISE_AFTER: after})
        data = bound(limit=150, solar=111)
        feed.grid, feed.own = 139.0, 111.0
        cycle(c, data)
        assert data["outputLimit"] == 250
        clock.advance(5)
        feed.grid, feed.own = 489.0, 111.0   # the house asks 600 W
        cycle(c, data)
        assert data["outputLimit"] == 600, f"Raise after {after} s: no wait while passing"
        assert c.state.status == "passing"
        assert c._trim_direction is None and c._raise_since is None


def test_a_raise_wait_already_running_ends_when_the_pass_through_starts(monkeypatch):
    c, clock, feed = battery(monkeypatch, **READY)
    c._raise_since = clock.now
    c._raise_ref = 100
    data = bound(limit=100, solar=300)
    feed.grid, feed.own = 400.0, 100.0      # the house asks 500 W
    cycle(c, data)
    assert data["outputLimit"] == 500
    assert c._raise_since is None
    assert "holds" not in (c.state.reason or "")


def test_a_falling_house_is_followed_down_without_closing(monkeypatch):
    """With less demand than solar the output follows the house down; it does
    not close, so the device's relay stays shut and the surplus charges the
    pack."""
    c, clock, feed = battery(monkeypatch, **READY)
    data = bound(limit=150, solar=111)
    feed.grid, feed.own = 139.0, 111.0
    cycle(c, data)
    for _ in range(3):
        clock.advance(5)
        feed.grid, feed.own = 0.0, 50.0     # the house asks 50 W
        cycle(c, data)
        assert data["outputLimit"] == 50
        assert c.state.status == "passing"


def test_with_keep_converter_ready_it_still_lets_go_when_the_solar_is_gone(monkeypatch):
    c, clock, feed = battery(monkeypatch, **READY)
    data = bound(limit=150, solar=111)
    feed.grid, feed.own = 139.0, 111.0
    cycle(c, data)
    data["solarInputPower"] = 0
    feed.grid, feed.own = 200.0, 0.0
    released = False
    for _ in range(10):                      # 50 s, longer than the gap it rides out
        clock.advance(5)
        cycle(c, data)
        if c.state.status == "released":
            released = True
            break
    assert released and data["outputLimit"] == 0 and c._passing is None


def test_with_keep_converter_ready_a_device_without_solar_is_untouched(monkeypatch):
    c, _clock, feed = battery(monkeypatch, **READY)
    data = bound(limit=150, solar=None)
    feed.grid, feed.own = 139.0, 111.0
    cycle(c, data)
    assert data["outputLimit"] == 0 and c.state.status == "released"
    assert c._passing is None


def test_raise_after_still_holds_a_discharge_that_passes_no_solar(monkeypatch):
    """Away from the bound, and without solar, a rise waits Raise after as it
    did before."""
    c, clock, feed = battery(monkeypatch, **READY)
    data = bound(limit=250, solar=None, soc=FLOOR + 40, socLimit=0)
    feed.grid, feed.own = 0.0, 250.0        # running at what the house asks
    cycle(c, data)
    assert data["outputLimit"] == 250
    clock.advance(5)
    feed.grid, feed.own = 350.0, 250.0      # the house asks 600 W
    cycle(c, data)
    assert data["outputLimit"] == 250, "the rise waits Raise after"
    assert "holds" in c.state.reason and c._passing is None


def _meter_ticks(monkeypatch, solar):
    """Solar comes back while the smart mode already runs: the mode loop every
    5 s, the meter clock on every sample in between (once a second)."""
    c, clock, feed = battery(monkeypatch, **{**READY, K.OPT_START_AFTER: 30})
    c._smart_active = True
    data = bound(limit=0, solar=None)
    c.coordinator.data = data
    feed.grid, feed.own = 600.0, 0.0        # the house asks 600 W, nothing runs
    for _ in range(8):
        cycle(c, data)
        clock.advance(5)
    data["solarInputPower"] = solar
    first = None
    for second in range(60):
        if second % 5 == 0:
            cycle(c, data)
        else:
            c._tick_start_clock()
        if first is None and data["outputLimit"] > 0:
            first = second
        clock.advance(1)
    return c, data, first


def test_the_meter_clock_lets_a_pass_through_start_after_start_after(monkeypatch):
    """The meter clock runs on every sample. Before it knew about the
    pass-through, each sample at the lower bound ended the wait the mode loop
    had begun, so the pass-through never started from standstill."""
    c, data, first = _meter_ticks(monkeypatch, 300)
    assert first is not None, "the pass-through starts from standstill"
    assert 30 <= first <= 35, f"after Start after, not at once: {first} s"
    assert c.state.status == "passing" and data["outputLimit"] > 0


def test_without_solar_the_meter_clock_starts_nothing_at_the_bound(monkeypatch):
    c, data, first = _meter_ticks(monkeypatch, None)
    assert first is None and data["outputLimit"] == 0
    assert c._passing is None
