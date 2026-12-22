"""The Raise after wait belongs to one discharge run (v1.9.12).

A rise during a discharge starts the wait of Raise after. When the discharge
ended another way than by the demand falling back (the battery empty at its
SOC limit, standby, the fail-safe, a turn to charging), the wait stayed. While
charging the status then read "discharge holds at 30 W: demand higher for 3148
of 15 s", and the first rise of the next discharge went at once, its wait long
over. Now a written discharge limit of 0, or a cycle with nothing running,
ends the wait; a turn to discharging at the floor keeps the wait it set.
"""

from datetime import timedelta

from custom_components.zendure_restapi.const import OPT_RAISE_AFTER, RUN_FLOOR_W

from .test_stop_below_deadband import battery, charging, cycle, discharging

S = timedelta(seconds=1)


def stale_wait(c, clock, seconds=3148, ref=155):
    c._raise_since = clock.now - seconds * S
    c._raise_ref = ref
    c._raise_done = False
    c._raise_wh = 0.0
    c._raise_last = c._raise_since
    c._raise_peak = ref


def test_a_discharge_limit_of_0_ends_the_wait(monkeypatch):
    c, clock, _ = battery(monkeypatch, **{OPT_RAISE_AFTER: 15})
    stale_wait(c, clock, seconds=3)
    data = discharging(155)
    c._written("outputLimit", 0, data)
    assert c._raise_since is None and c._raise_done is False


def test_a_turn_to_discharging_keeps_its_wait(monkeypatch):
    c, clock, _ = battery(monkeypatch, **{OPT_RAISE_AFTER: 15})
    c._raise_since, c._raise_ref, c._raise_done = clock.now, RUN_FLOOR_W, True
    c._written("outputLimit", RUN_FLOOR_W, charging(30))
    assert c._raise_since == clock.now and c._raise_done is True


def test_the_next_run_waits_raise_after_again(monkeypatch):
    c, clock, _ = battery(monkeypatch, **{OPT_RAISE_AFTER: 15})
    stale_wait(c, clock)
    c._written("outputLimit", 0, discharging(155))
    held = c._hold_raise(155, 600, 450.0)
    assert held == 155, "a rise of the next run waits"
    clock.advance(15)
    assert c._hold_raise(155, 600, 450.0) == 600


def test_without_the_reset_the_rise_went_at_once(monkeypatch):
    """What the old wait did: the rise of the next run is followed at once."""
    c, clock, _ = battery(monkeypatch, **{OPT_RAISE_AFTER: 15})
    stale_wait(c, clock)
    assert c._hold_raise(155, 600, 450.0) == 600


def test_charging_never_shows_a_discharge_wait(monkeypatch):
    c, clock, feed = battery(monkeypatch, **{OPT_RAISE_AFTER: 15})
    c._last_direction = "charge"
    stale_wait(c, clock)
    data = charging(30)
    feed.grid, feed.own = -20.0, -30.0
    cycle(c, data)
    reason = c._set_state.call_args.args[1]
    assert not reason.startswith("discharge holds"), reason
