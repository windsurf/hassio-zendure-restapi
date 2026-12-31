# Zendure RestAPI – How the controller works

*Part of the [technical reference](../README2.md). The short version is in the [README](../README.md).*

The strategy is a single `select` entity, `Operation mode`:

| Mode | Behaviour |
|---|---|
| `standby` | Hands off. Reads and reports, writes nothing |
| `manual` | Follows the `Manual power` number; its sign picks charge or discharge |
| `smart_matching` | Tracks the grid meter towards zero exchange, both directions |
| `smart_charge_only` | Absorbs surplus only; never discharges |
| `smart_discharge_only` | Covers demand only; never charges |
| `quick_charge` | Charges at the configured maximum, ignoring the meter |
| `quick_discharge` | Discharges at the configured maximum, ignoring the meter |

The default is `standby`, so nothing moves until a mode is chosen deliberately.

## What the controller aims at

Two goals, weighed against each other. **The lowest bill:** hold the grid at zero, so nothing is spilled to the grid that the battery could have stored and nothing drawn from it that the battery could have delivered. **The lowest cost per kWh delivered:** a battery is an investment that wears with every relay switch, every turn and every watt lost in conversion, so the same hardware should deliver as many kWh as it can over its life. Exactly zero is not reachable: a control loop needs a deviation to act on, and a battery steered from outside sees a new limit only seconds after it was written. A short overshoot on a load step is therefore normal; what counts is the exchange that lasts. The controller follows a lasting demand at once and lets a short one pass, takes a lower limit at once and a higher one only after the demand has held, and keeps the converter ready between two demands instead of opening the relay. *Control cost* shows per day in money what was still left over.

---

## Two loops, because the two decisions have different tempos

Which mode applies and which direction runs changes on the scale of minutes. Following the house between those decisions is a per-second job. Run on the battery poll, a meter reporting every second would be read once every ten and nine samples would go in the bin.

**The mode loop** runs at the end of each battery refresh, so it always acts on readings from that same cycle. It owns everything that needs the device to be believed: mode, direction, when a direction may start, stop or reverse, SOC protection, and the ceilings.

**The trim loop** runs once per meter sample and may do exactly one thing — adjust the limit *within* the direction already running. It never starts a direction, never reverses one, and never overrules a mode. Reaching zero is its floor, not a reversal: the limit is released and the mode loop decides what happens next.

That restriction is the fix rather than a compromise. A 1700 W coffee machine was measured producing a swing of +1750, −1700, +1550, −1500 W across 80 seconds. Those reversals were not wrong decisions — by the time the mode loop looked, the grid genuinely had been at −1700 W for several seconds, and charging was the right answer to that reading. The fault was lateness, not logic, and a loop that trims every second never reaches the state where the reversal looks reasonable.

The two loops use the same equation in different forms:

```
mode loop (absolute):     target = (grid + battery − buffer) × factor
trim loop (incremental):  target = limit + (grid − buffer) × trim strength
```

They agree whenever the device is holding the limit it was given, and they fail differently when it is not. The absolute form needs a fresh battery reading, which only the mode loop has. The incremental form needs only the limit last written, which the controller knows exactly because it wrote it — but it would drift if the device silently failed to follow. Hence the pairing: the trim loop follows, and every battery poll resynchronises against measured truth.

A single timer running both would be the worst of the two: it would correct twice for one deviation at the fast rate, and poll the battery ten times more often than anything needs.

---

## Does the trim loop earn its place

Yes, and speeding the mode loop up is not an alternative. Simulated across the devices the measurements admit:

| | Wrong-way energy | Residual at constant load |
|---|---|---|
| Mode loop only, ten seconds | 37.1 Wh | 44 W, settled |
| Mode loop at one second, no trim loop | 35.1 Wh | **2103 W, ringing** |
| **Mode loop ten seconds plus trim loop** | **14.5 Wh** | **44 W, settled** |

The trim loop more than halves the error. Running the mode loop faster instead does not work: its absolute formula reads measured battery power, which lags the limit it was given, so at one second it re-derives a target from a device that has not caught up.

---

<a id="one-rule-never-order-the-same-watts-twice"></a>

## One rule: never order the same watts twice

Every sample is a fresh **measurement**, but not a fresh **error**. Part of what it shows has already been ordered and is still on its way, so the loop keeps that amount and corrects only the remainder. See 1000 W too much with 800 W already on order, and it corrects 200.

That single piece of bookkeeping is what makes the loop device-independent. There is no dead time, response fraction, timeout or noise estimate anywhere in the controller, because it does not matter whether the device answers in one sample or in ten — the loop simply does not ask again for what it has already asked for.

The mode loop takes part in the same bookkeeping. It knows the outstanding amount exactly, because it has the measured battery power: whatever the new limit asks for beyond what the device is actually delivering is still on its way. Without that, the two loops order the same watts, which is measurable as a slow limit cycle of several hundred watts.

Two things remain, and neither describes the device:

**A threshold**, `Trim threshold`, default 40 W, with `Mode threshold` at 10 W for the other loop. Do not write a correction smaller than the house wanders by on its own, or the loop chases the household into a limit cycle — observed at a load of about 200 W as 19 writes a minute with the grid swinging between −106 and +122 W. The wander in a quiet house is roughly −30 to +20 W, which is where 40 comes from.

Both are settings rather than constants because the right value is a property of the house: the wander measured on this one varied between 4 and 146 W median over a single afternoon, a factor of thirty-five. Raising them is worth trying and easy to undo — see the notes under [v1.3.0–v1.3.5](../CHANGELOG.md#v130v135--two-write-thresholds-you-can-set) for what was measured at 125 and 350 W, and why it is not the recommendation it first appeared to be.

**On a noisy meter the threshold follows the noise** (v1.8.4). Some meters jump by a hundred watts or more from one reading to the next while the house does not change. Below that, every reading looks like an error, and the battery chases the noise with a write almost every second. The trim loop therefore keeps the median step of the meter over its last 300 readings and ignores a correction smaller than twice that step; `Trim threshold` stays the floor, and a higher value you set yourself always wins. A quiet meter, a step of a few watts, keeps 40 W; a meter with steps of about 90 W gets about 180 W. The controller status shows both as attributes: `meter_noise_w`, the median step, and `trim_threshold_w`, the threshold in use. A change of meter starts the count again. The mode loop and starting are not affected.

**Advice for `Mode threshold`** (v1.8.7). From the same readings the controller status shows `mode_threshold_advice_w`: the upper quartile of the meter's step per reading, rounded up to 5 W and never under the default 10 W. It is advice only; the setting stays yours. A quiet meter shows 10 W.

**A gain**, `Trim strength`, default 80%. Below 100 for the reason any feedback loop is: the bookkeeping removes double-counting, not the meter's own delay.

That setting kept its name and its entity id through the rewrite, but its meaning changed: it used to be 80% of the *deviation*, applied upward only, with downward corrections always at full strength. It is now 80% of the *remaining* error — remaining after subtracting what is already on order — in both directions. The asymmetry is gone because the bookkeeping makes it unnecessary: a downward correction can no more be ordered twice than an upward one. The id was left alone deliberately; renaming it would break every dashboard and template that references it, and this integration has been bitten by that before.

---

## Why the device is not modelled

Measured in manual mode, where no controller is in the loop, the device gave no consistent rate: 750, 820, 1083 and 1500 W per second across six steps, with a dead time of nought to one sample. Four separate attempts to pin that down to a number were wrong, each derived from a single interval. A real load step — a 2330 W boiling-water tap, with nothing written at all — arrives in a single sample, so the meter passes a sharp edge cleanly and the spread belongs to the device.

Simulated against the real integration code across the range those measurements admit — dead time nought to one sample, 700 W/s to instant, meter one to two samples behind — the loop settles within 44 W on every one. Widened well past what was measured, to three samples of dead time and 400 W/s, one corner degrades to a slow 727 W cycle; that is outside anything the hardware has shown.

---

## Faults stop the battery

A closed loop with no feedback is worse than no loop. When the meter cannot be believed for longer than a short gap, both limits are written to zero and the controller reports itself blocked (the stages are under [When a device does not answer](#when-a-device-does-not-answer)). That covers a missing meter, a coordinator that has stopped updating, a reading older than `METER_MAX_AGE`, a missing or non-numeric value, and a reading beyond the grid connection's capacity.

That last bound is the connection, not the battery. This meter reads the whole house: an inverter ceiling of 3.6 kW would be quite wrong here, since the installation's own measurements record an evening peak of 4384 W from an oven and a dryer together and a boiling-water tap alone draws 2330 W. 3×25 A at 230 V is 17.25 kW, and nothing past that can be real. The check earns its place because scale and sign errors are a live risk on this API — six of them were found in the zenSDK documentation for this device alone.

## When the connection drops

This integration steers the battery over your local network. If the Wi-Fi to the battery or Home Assistant itself goes away, the battery keeps the last limit it was given and runs on without control: in a smart mode usually at a modest power, in `quick_charge` or `quick_discharge` at full power, to or from the grid if the house does not take it. It stops only at its own *Lower SOC limit* or *Upper SOC limit*, kept in the device, or when the connection is back; then the integration takes over again. Keep the Wi-Fi to the battery reliable, and do not leave a quick mode running unattended where an outage would cost you.

---

<a id="when-a-device-does-not-answer"></a>

## When a device does not answer

A battery or a meter on the local network sometimes misses an answer: a request that times out, a device that is busy for a moment, a Wi-Fi hiccup. Most gaps last one poll. Since v1.9.13 every source goes through the same three stages, so a gap of one poll changes nothing you can see, and a device that is really gone is still given up in time.

| Stage | What happens | Battery | Zendure P1 meter | Cluster member |
|---|---|---|---|---|
| **Quiet** | nothing is written, the last values hold | entities keep their last values | the control writes nothing, status *meter quiet for x s: limits kept* | keeps its role, primary or secondary |
| **Hold** | the safe value is kept | entities keep their last values | a running direction holds 30 W with the relay closed | — |
| **Give up** | stop, unavailable, out of the distribution | entities become unavailable | both limits 0, status *no valid meter reading* | gets standby; another battery can become primary |

**The limits**, for a battery or meter polled every *p* seconds:

- **Entities** keep their last values for two polls plus a second, at least 60 s: 60 s at a poll of 1 to 10 s, 61 s at 30 s, 121 s at 60 s. Within that time a failed poll is not shown at all; at the limit the entities become unavailable, once, and a successful poll brings them back. The first poll after a start must succeed: without any value there is nothing to keep.
- **A cluster member** counts as quiet for two polls plus 3 s after its last good report: 23 s at the default poll of 10 s. A quiet member keeps the role it had and is written nothing new; it is not made primary while it is quiet. Past that time it is unavailable to the cluster and gets standby, as before. A group standby still reaches it.
- **The meter** counts its quiet time from its last valid reading: two of its polls plus a second (3 s at one poll a second), then 2 s more without writes, then the floor until 30 s, then the stop. On a cluster the same holds: while the primary's meter is quiet the cluster keeps every battery's limit, instead of stopping the secondaries at once.

**What you see.** The status texts above, and three counters. The controller status carries `missed_polls` (today) and `missed_polls_total`: polls of this device that failed. *Control cost* carries `meter_quiet` (spells without a meter reading that ended within the quiet time) and, on a cluster, `member_quiet` (spells in which a member was quiet and kept its role). A few a day is normal on Wi-Fi; a figure that keeps rising points to the network or the device.

**A reading that is not a number** (`NaN` or infinite) counts as no reading, like a missing value. It takes the quiet way above and is never clamped into a limit.

**The external meter.** With *Meter source* at `auto` the control falls back to the Zendure P1 meter after 5 s without a telegram, so the stages above apply to the Zendure meter. With *Meter source* fixed at `external` a telegram counts for up to 60 s, without a quiet time and without the floor: the reader carries its own telegram time, so a reader that went silent is recognised, but the control keeps the last telegram's limit for that time. A short gap of the reader changes nothing; a reader that stays silent stops the battery after 60 s. Use `auto` for everyday use.

**Left as it is.** A meter that restarts and reports 0 W for a few seconds is a valid reading and is followed. A write the device does not take is counted as *Lost writes*.

---

<a id="standby-stops-the-battery-once"></a>

## Standby stops the battery, once

Selecting `standby` sends one command and then goes quiet:

```json
{"inputLimit": 0, "outputLimit": 0, "smartMode": 0}
```

The limits go to zero whether or not this controller set them — selecting standby should stop the battery, not hand it over. `smartMode` goes back to 0 in the same breath, because the smart modes force it to 1 to keep their frequent limit writes out of flash and the device will not drop to its low-power state while that flag is set. See [Standby draw](../README2.md#known-limitations).

**Once, and only once.** A zero is still a command, and repeating it every poll would do harm: on a device running its own energy manager the manager sets its limit back a second later, the integration overwrites it on the next poll, and the two produce a square wave in grid power at the polling interval. After the command the controller is passive again, and a limit that appears afterwards is left alone.

**Not at startup** (v1.6.10). When standby is already the chosen mode as Home Assistant starts or the entry reloads, nothing is written: a battery that is only watched, or whose limits were set by hand, keeps them. The command goes out when you switch into standby from another mode, or choose standby again (also from an automation, for instance one that sets standby when Home Assistant starts). One exception: if this integration wrote a limit earlier in the same Home Assistant session and has not stopped it yet (a reload right after a smart mode ran), the command is still sent once, so the battery is not left charging or discharging at a limit nothing controls anymore.

That is also what keeps the `writer` column in the trace meaningful: outside that one command, every limit change in `standby` came from somewhere else. A change across a device restart reads `restart` (v1.6.8): those are the limits the battery kept in flash, see [What happens with a Zendure firmware upgrade](../README2.md#what-happens-with-a-zendure-firmware-upgrade).

**Choosing standby again sends the command again** (v1.6.8). It skips what the battery already holds, so it writes nothing when nothing is wrong.

**A limit left behind in standby** (v1.8.7). In standby this integration sets no limits of its own: switching to standby sends one stop, and a start of Home Assistant in standby writes nothing at all. So a limit that another automation, the Zendure app, a manager on the device or another Home Assistant leaves behind keeps the battery running. When a limit above zero that this integration did not write is still there after five minutes, a repair appears under *Settings → Repairs*: *… keeps a limit in standby*. The repair explains where the limit comes from and writes nothing: to stop the battery, choose standby again or another operation mode yourself. Its button sends nothing to the battery and only hides the repair for as long as the battery stays in standby on that Home Assistant, after a restart too; leaving standby ends the ignore, so a limit left behind later is reported again. A restart holding a limit has a repair of its own. If the limit comes back, something else is steering: see *Second controller* above. A second Home Assistant on the same battery, such as a test installation next to your own, counts as something else: there, use the button to hide the repair and leave the battery to the other one.

**A limit this integration wrote is stopped even if the report does not show it yet** (v1.7.0; v1.6.10 on the stable line). The report can lag behind a write. If you switch to standby right after the integration wrote a limit, the last report may still read 0; skipping the command as a no-op would leave the battery running at that limit while the status reads *passive*. When this integration wrote a limit, the command is therefore sent in full (both limits and `smartMode`), whatever the last report shows. A battery this integration wrote nothing to is still left alone when it already rests.

---

## The smart control loop

```
charging:    target = clamp( (-grid - battery + charge_buffer)    * factor , floor , max )
discharging: target = clamp( ( grid + battery - discharge_buffer) * factor , floor , max )
```

Four details do the real work.

**The first step is undershot** (factor 0.75 rather than 1.00). The device's actual response is not yet known, so committing the full correction invites overshoot. Once the direction holds, the mode loop balances at 1.00 and hands the direction to the trim loop.

**Direction is read from the device, not from memory.** The controller's own record is empty after a restart, a reload or a mode switch, while the device carries on with the limit it was last given. Deriving direction from which limit is non-zero avoids waiting for an idle state that cannot arrive.

**Start thresholds gate starting, not continuing.** A direction already running keeps being balanced whatever the grid does, so it winds down to zero when the load disappears. A direction the mode forbids is cleared and released.

**Idle means a direction change is safe, not that no direction is running.** A limit of 30 W sits inside the deadband while the device is still charging, so the running direction is only considered over when the device reports both limits at zero. Such a direction is still balanced, and still stops at its [stop limit](#stopping-at-low-demand): a battery delivering 40 W against a 50 W limit stops after *Stop after* (v1.7.4).

**Idle is decided by what is commanded**, not by measured power. An inverter draws its own standby power continuously — a 3000 Mix AC+ idles at 29 to 36 W depending on Backup mode, and only reaches a few watts with both that setting and the flag clear — so the pack never reads zero. Both limits at zero means a direction change is safe regardless.

---

<a id="buffers-and-thresholds"></a>

## Buffers and thresholds

Both buffers mean the same thing: how many watts of grid **import** to aim for. The default is 5 W on each side, so the loop settles just on the consuming side of zero. That is deliberate — overshooting into import wastes the difference between the import tariff and the value of the stored energy, while undershooting into export gives away energy worth the import tariff for the [export price](price_control.md#net-metering-and-the-export-price), often a third of it or less once net metering ends.

Both start thresholds are a distance from zero, expressed as a positive number of watts. Which side of zero they sit on is in the name: `Start discharging at import` counts import, `Start charging at export` counts export.

Keep each start threshold further from zero than its buffer, or the direction never starts.

**All buffers, thresholds and waiting times together** (v1.8.4), with what each one holds back:

| Setting | Default | What it holds back |
|---|---|---|
| `Discharge buffer`, `Charge buffer` | 5 W | the aim of the loop: this much import, so it settles just on the consuming side of zero |
| `Start discharging at import`, `Start charging at export` | 5 W | a start on a few watts of import or export |
| `Stop discharging below`, `Stop charging below` | 50 W | running at a power where the battery mostly feeds its own converter ([Stopping at low demand](#stopping-at-low-demand)) |
| `Start after` | 30 s | a start on a peak shorter than this (a kettle, a toaster) |
| `Stop after` | 30 s | a stop on a dip shorter than this |
| `Keep converter ready` | on | the relay opening when there is nothing to do: a direction holds 30 W instead, and turns at those 30 W when the turn pays ([Keep converter ready](#keep-converter-ready)); off, the stop rule above applies |
| `Raise after` | 15 s | a running discharge going up for a peak shorter than this ([Raise after](#raise-after)); with Price Control 15 s with net metering, 60 s without, set when *Net metering* is switched (v1.9.8) |
| `Soft start after` | 10 s | a start from standstill without a jump before this; never longer than `Start after`, 0 = every start waits `Start after` |
| `Soft start above` | 100 W | the soft start for a demand that dipped under this during the wait: a small surplus waits `Start after` |
| `Direction change delay` | 10 s | reversing at once: the limit is cleared and this many seconds pass before the other direction is written |
| `Mode threshold` | 10 W | a write of the mode loop smaller than this |
| `Trim threshold` | 40 W, or twice the meter's noise | a write of the trim loop smaller than this ([the threshold](#one-rule-never-order-the-same-watts-twice)) |

---

## Minimum power

`Min charge power` and `Min discharge power` raise the target above what the meter asks for, in every smart mode. Both default to 0, which disables the floor.

With a 150 W charge floor and 100 W of surplus, the device charges 150 W: 100 from the surplus, 50 bought from the grid. That is the point — the energy is cheap now and worth more later. Note that zero-on-the-meter only holds while both floors are at 0.

The two directions are not symmetric in value. Overcharging is compared against the future import tariff, the full retail price; overdischarging exports at the [export price](price_control.md#net-metering-and-the-export-price). Setting the charge floor is usually worthwhile, setting the discharge floor rarely is.

---

<a id="keep-converter-ready"></a>

## Keep converter ready

While a smart mode steers, a battery with nothing to do holds 30 W instead of stopping, and turns between charging and discharging at those 30 W (v1.9.5). With both limits at 0 W the relay of a 3000 W battery opens and the next start takes 5 to 6 s; at 30 W it stays closed, also across a turn, and the battery answers in 2 to 3 s. A turn comes once the grid has asked for the other direction past its start threshold long enough (v1.9.7): to charging for 3 s, to discharging for `Raise after` (15 s by default, at least 3 s), as long as discharging would wait to go up anyway. A short peak while charging is therefore left to the grid and charging goes on; a demand that lasts gets the battery at once after the turn. Within 6 s after the battery lowers its discharge limit by 200 W or more, export is its own ramp-down (it follows a lower limit only after 2 to 3 s) and starts no turn to charging. The first turn within 30 s after a smart mode begins waits 3 s either way: entering a mode is no peak. From the floor charging goes up at once. The floor costs some 20 to 45 W of conversion loss while nothing else is asked; against it stand the relay switches and the waits it saves. The relay still opens when the battery is full or empty, or when a mode sets both limits to 0; a change between a smart mode and a quick mode keeps it closed as long as the battery keeps charging or keeps discharging; to the opposite direction both limits are 0 for *Direction change delay* first. Switch *Keep converter ready* off for the stop rule below, for a battery whose converter does not hold such a small limit. **In a battery cluster and a Virtual cluster** (v1.9.9) the switch is the cluster's: the primary holds the floor and turns at it as described here, the secondaries go to 0 W without an order, so the group pays the floor's loss once; when the cluster lowers a secondary's discharge by 200 W or more, the primary does not turn to charging on the export of the next 6 s. Until v1.9.8 a cluster steered without the floor ([docs/cluster.md](cluster.md)).

---

<a id="looked-at-and-left-out"></a>

## Looked at and left out

Two ideas for the converter at the floor were worked out, replayed on the recorded days and left out, because they gave too little in return (v1.9.8).

**Letting go of the floor after a while.** A direction that holds the floor with nothing to do loses some 40 W discharging and 18 W charging; ending it costs a relay close later, plus the import while the next start waits. At € 0.35 per kWh and the default *Relay cost* of € 0.005, letting go pays only after some 20 minutes discharging and 50 minutes charging, or about twice that counting the start. On every recorded day the longest stretch without work at the floor was under a quarter of an hour, so the rule never acted; a shorter limit gave more cold starts and a slightly higher cost. The floor stays until there is work again, or until the battery is full or empty.

**Holding the floor when the battery is full.** At full the device itself closes the charging side and opens the relay, also in `smart_matching`, and the next demand starts cold. A discharge limit of 30 W would keep the relay closed, but costs some 40 W of loss and sends 30 W to the grid. That pays only for a full spell shorter than about 20 minutes; a sunny afternoon at full costs more than the one cold start it saves. The relay is left to open at full.

Earlier in the series, before the rules above were settled, five more were worked out and replayed on the same recorded days, and left out:

- **Filtering the demand** over 15 or 30 s before following it. It gained nothing: the timers already keep a short peak out, and a filter only made every real change late.
- **Following the lower edge in both directions.** Charging from a surplus pays at once, so holding it back only lost energy to the grid; it also tripled the relay closes. Only the discharging side kept the lower edge, which is `Raise after` ([per regime](#raise-after)).
- **Net zero per quarter of an hour**, settling the energy of each quarter instead of the moment. With net metering it was the cheapest of all, by about 0.3 %; without it about 8 % dearer, because making up for an import earlier in the quarter sends battery energy to the grid, where it is sold cheap. Not worth a second way of steering for a few tenths of a percent today.
- **Waiting on the reported power** after the battery lowers its discharge limit, instead of a fixed 6 s, before a turn to charging. The battery reports every 10 s, too slow and too coarse for a window of a few seconds.
- **A longer wait for every turn**, charging included. Charging from a surplus would then start some 12 s later and export meanwhile; only the turn to discharging waits longer.

Three more were looked at for v1.9.10, next to holding the floor without a meter, and left out:

- **Taking over from the other meter with a fixed *Meter source*.** `auto` already falls back from the external reader to the Zendure meter. A fixed `zendure` or `external` is chosen to steer on one meter only, for a comparison or because the other is not trusted; switching it silently would mix two meters in one run. The floor bridges a short gap on the chosen meter instead.
- **Spotting a meter that hangs.** Since v1.9.12 a read that hangs is caught by the age of the reading: older than two of the meter's polls plus a second, it counts as none. A meter can still keep reporting its last value for a few seconds while the poll succeeds. Comparing two meters would show it, but a steady house load looks the same, and two meters always differ a little; a check would raise false alarms for a gap of a few seconds.
- **No `quick_charge` just under full.** At full the device closes the charging side and opens the relay in any mode, so a smart mode at, say, 95 % saves no relay close; it only leaves the last percent to the sun instead of the grid. Whether the sun will fill the battery today is a question for the day plan with a solar forecast, not for a limit in the control. The same holds at the bottom: `quick_discharge` to empty sends the last kWh to the house at the dear price, which is the point of the band.

---

<a id="stopping-at-low-demand"></a>

## Stopping at low demand

Why it waits on both sides, with pictures of always on, hysteresis and timers, how it avoids hunting after short peaks, and why two loops: [docs/low_demand.md](low_demand.md).

`Stop charging below` and `Stop discharging below` (W, 0 to 500, default 50, 0 = off) and `Stop after` (s, 0 to 600, default 30) stop a running direction whose demand stays under its limit for that many seconds; `Start after` (s, 0 to 600, default 30, 0 = at once) lets a direction start only once the demand has stayed past its start threshold for that many seconds (v1.7.4). Without them a direction that has started keeps running at whatever the house asks, down to a few watts, until the flow changes direction; that is how most battery controls for Home Assistant work.

- **Demand** is the target before the maximum and the floor: what the battery needs to keep the grid at zero. The grid itself reads about zero while the battery runs and says nothing.
- **The stop** writes both limits to 0 in one request. The battery then rests: after two polls the controller hands back `smartMode`, and the inverter drops to its low-power state. Measured on a 3000 Mix AC+: about 5 W at rest, against about 37 W of conversion loss while discharging 145 W.
- **Starting** waits until the demand has stayed past the threshold for `Start after` seconds. The threshold is the larger of the start threshold and the stop limit plus a gap, always: a start below the stop limit would only stop again. The gap (v1.7.6) is a fifth of the stop limit, at least 20 W: 50 W stops, 70 W starts; 80 W stops, 100 W starts; 150 W stops, 180 W starts; 250 W stops, 300 W starts. In a battery cluster the gap is taken from the stop limit after it is capped at `Concentrate below`: 250 W with `Concentrate below` at 200 W stops below 200 W and starts above 240 W. Until v1.7.5 the start lay at the stop limit itself, and a load hovering just above it, 55 W on a 50 W limit, started the battery, fell under the limit and stopped it again after `Stop after`. With the stop limit at 0 there is no gap. That also holds after a restart of Home Assistant, a reload or a mode change, when the controller knows of no stop of its own. A peak shorter than `Start after` starts nothing and is covered by the grid. With `Start after` at 0 a direction starts at once once the demand is past that threshold; with the stop limits at 0 as well, exactly as before v1.7.4.
- **The floor** (`Min … power`) counts after the stop: under the stop limit the battery stops, between the stop limit and the floor the floor holds.
- **A running direction ends before the other starts** (v1.9.0). A battery that still runs a small limit, under the deadband of 60 W, is balanced like any running direction: its stop limit is checked, the trim loop stays on, and it ends the usual way, by the stop rule or after two mode cycles with nothing to do. The other direction starts after that, once the demand has asked for it for `Start after` seconds; the wait runs meanwhile. Until v1.8.9 a quiet direction gave way as soon as the grid asked 5 W the other way, to start logic that waited for the start threshold and left the small limit standing unbalanced: up to 12 minutes discharging 48 W into an exporting grid, or 7 minutes charging 31 to 48 W from an importing one.
- **Entering a smart mode** (v1.9.1). After a restart or a reload of Home Assistant, and when the Operation mode changes from standby, a quick mode, manual or follow, or from one smart mode to another, a demand that stands at that moment starts a battery at rest at once, without `Start after`: no peak has just begun, the demand was there already and nothing steered it. A demand that begins later in the mode waits `Start after` as always, and a direction still running at the switch ends first and the other one then waits, as any change of direction does. A planner or energy manager that switches to a smart mode gets the battery moving at once instead of 30 s later.
- **Only a jump waits** (v1.9.2; the window and the minimum as settings since v1.9.3). From standstill, a demand without a jump starts the battery after `Soft start after` (10 s by default) instead of `Start after`, provided it stayed at least `Soft start above` (100 W by default) on every reading of the wait: sunset, a fridge or a base load that grows is no peak, and waiting `Start after` for it only leaves it to the grid. A jump of 500 W or more within `Soft start after`, the way a kettle, a coffee machine or an oven begins, waits `Start after` as before. A small surplus of a cloudy afternoon, under `Soft start above`, waits `Start after` too: it would only start a run that stops again within a minute or two. A change from a direction that still runs always waits `Start after`. Never longer than `Start after`: with 2 s it is 2 s, with 0 at once. `Soft start after` at 0 turns the soft start off: every start waits `Start after`, as in v1.9.1; `Soft start after` 3 with `Soft start above` 0 is the fixed window of v1.9.2. Both settings take effect at once, without a restart. The status shows the time that applies, *discharge waits: demand … for 1 of 10 s* or *… of 30 s*, and after a stop of its own both times: *starts again above 70 W for 30 s, 10 s from 100 W without a jump*.
- **The timers:** `Start after` counts on every meter reading, whatever runs (v1.9.0): one reading that does not ask for that direction starts its time again, and a peak met while the battery runs the other way is counted under *Skipped peaks* with its real length. The start comes on the reading the time is over, not at the next poll: 30 s starts after 30 s, and with `Start after` at 0 the first reading past the threshold starts the battery. Until v1.8.9 it counted once per poll and only while nothing ran, so a start came 30 to 40 s after the demand began, and the start time of an earlier peak could stand for minutes and a single reading later start or reverse the battery at once. `Stop after` has the resolution of the poll interval (10 s by default): 25 s works as 30 s.
- **Only the smart modes.** Manual, quick, standby and Price Control's day plan ignore it.
- **In a battery cluster** the primary stops, and only while it works alone: the limit is capped at `Concentrate below`, and with `Concentrate below` at 0 there is no stop.
- **On by default, on a battery and on a cluster alike:** 50 W charging and discharging, `Stop after` and `Start after` 30 s (on a cluster each 10 to 120 s, like `Redistribute every`). Under 50 W less than two thirds of what leaves the pack reaches the house (a fixed loss of about 33 W), and 50 W lies under the base load of nearly every house, so a day plan that covers the base load is not in the way. Charging has a larger fixed part, about 44 W: at 50 W AC about 8 % reaches the pack, at 80 W about 41 %, at 100 W about 53 %. On a fixed-price contract with feed-in costs exporting earns next to nothing, so even 8 % is worth storing. On a dynamic contract from 2027 a kWh charged at 80 W is worth about as much later (41 % × ~80 % discharge × the import price) as exporting it now; below that exporting is better, so set *Stop charging below* to 80 W there. The controller itself steers on AC watts at the plug and adds no loss of its own: the limits are where the loss is taken into account. 30 s lets peaks of about 10 s pass to the grid with room to spare. A cluster at low demand is its primary alone, so it stops as a battery does. A new cluster does not take the values from its first battery.

**What it gains, and when.** On a quiet night with 120 to 150 W of base load, stopping below 150 W keeps about 0.2 kWh in the battery that would otherwise go to conversion loss, and the house takes its 145 W from the grid instead. That is only worth it when the energy kept is used later at a higher power, before the battery is full again; when the battery fills up anyway, or the grid is dearer now than later, running on is better. Charging at 100 W stores only about 55 %: with net metering stopping is the better choice, without it exporting earns too little to say so in general. Hence 50 W by default: it stops the moments that cost in every season, and leaves the base load to the battery or to a day plan. To rest through a quiet night, set the limit just above the base load.

**Choosing the values.** Look at the house load on a quiet night. A limit below the base load never acts; one just above it stops for most of the night, and the battery starts again only above the limit plus the gap: with 150 W only above 180 W, so a base load of 120–150 W stays on the grid until the demand has been above 180 W for `Start after`. Keep `Start after` above the length of the peaks the house makes. A boiling-water tap that reheats at 2.2 kW for 9 to 10 s, every 7 to 30 minutes, is the typical case: from stand-still the battery needs 6 to 15 s before it delivers, so the peak is over before it helps, and every start for it is a wasted cycle. With a 10 s timer such peaks gave 19 stops in a night, with 30 s 4, with 60 s 3.

**Hysteresis is the same settings with both timers at 0:** stop below 80 W, start at 120 W. Inside the band the battery keeps whatever state it has. That works in a house without short peaks; with them, every peak starts the battery once the band sits above the base load, and a band below the base load never stops at night. A level and a time are both needed: the level says how little is too little, the time says how short is too short.

**Everything at 0** is how it worked before v1.7.4: the battery never switches, follows short peaks about 1 s late at a good efficiency, but covers the base load all night at its worst efficiency. With net metering, standby is the better choice for those hours; without it, let a day plan decide.

<a id="after-a-short-peak"></a>

### After a short peak

*Since v1.7.5.* When a short peak ends, the battery is still delivering what the peak asked for and takes a few seconds to come down; the grid shows that as export, while the battery power the integration reads lags the device by a sample. Grid + battery − buffer then comes out below zero although the house still takes its base load. Until v1.7.4 that took the limit to 0: the direction ended, and the next base load waited `Start after` before a new start — measured on a Virtual cluster after about one boiling-water peak in four, each time some 30 s of base load from the grid and an extra start. Now a running direction is ended only by two mode cycles in a row with nothing to do, or by the stop rule; the first such cycle keeps 30 W running, and the trim loop never takes a running limit to 0. When the surplus is real (the sun comes out), the change to charging follows one mode cycle later.

<a id="raise-after"></a>

### Raise after

*Since v1.8.3.* `Start after` holds a start from standstill; a battery that already discharges used to follow every peak at once. It arrives a few seconds late, and when a short peak ends it still delivers the peak and exports it while it comes down: measured on a 3000 Mix AC+ with a 2.2 kW boiling-water tap of about 10 s at a base load of 145 W, about 3 Wh from the grid and 2.7 Wh back to the grid per peak, and seven writes. With net metering that export is a wash; without it, every exported watt-hour is battery energy sold at the export price.

`Raise after` (s, 0 to 120, default 15, 0 = at once) holds such a rise. A running discharge goes up for a demand more than a margin above its running limit only once that demand has lasted `Raise after` seconds; the margin is a fifth of the limit, at least 100 W. Lower goes at once, and so does a small rise within the margin, so the base load is still followed closely. A short peak is left to the grid and counted under *Skipped peaks* as *while running*; an oven or a hob that stays is followed after 15 s, at once at that moment. Charging is not held: a sunny spell is taken in at once. Both loops hold, the trim loop as well as the mode cycle; the status reads *discharge holds at … W: demand higher for x of y s*.

![Raise after on a running battery](../images/control_raise_after.png)

**Per regime (v1.9.8).** With net metering an exported kWh earns the import price, so a battery that follows a peak and exports while it comes down loses nothing; without it, that export is sold for far less than the import it replaced. Price Control therefore writes `Raise after` of the battery or cluster it steers when *Net metering* is switched: 15 s with net metering, 60 s without, and once on the first start of v1.9.8. The value shows in `Raise after` and can be changed by hand; it is written again at the next switch only. Without Price Control the setting stays as it is. Replayed on the recorded days, 60 s instead of 15 s gave about half the turns and a lower cost in both regimes, most without net metering. The turn from charging to discharging at the floor waits as long ([Keep converter ready](#keep-converter-ready)).

*Followed peaks* counts what is left: a rise of at least 500 W of a running discharge that comes back within 60 s, with the energy the grid gave and took meanwhile. The 500 W is also the floor for a held rise to count under *Skipped peaks*: a fridge starting on a low base load is held like any rise above the margin, but it is no peak, and a noisy meter that jumps 100 to 200 W between samples is none either. With `Raise after` at 0 it shows how many peaks the battery chases and what they export; with 15 s it should stay near zero.

A replay of three recordings of measured house load on the controller itself, with the response of a 3000 Mix AC+ as the trace shows it (a limit written while the battery runs lands after about 4 s, then in one step): an afternoon and evening with 19 peaks (3.4 h), and two nights with 35 and 50 peaks (13 and 15 h):

| Recording | Import | Export | Writes | Battery out | Cost, export at ⅓ of import |
|---|---|---|---|---|---|
| afternoon and evening, 3.4 h, 19 peaks | 100 → 172 Wh | 78 → 25 Wh | 1,157 → 1,006 | 828 → 703 Wh | −4.0 % |
| night, 13 h, 35 peaks | 186 → 310 Wh | 130 → 38 Wh | 1,655 → 1,358 | 2,437 → 2,221 Wh | −2.4 % |
| night, 15 h, 50 peaks | 250 → 467 Wh | 189 → 64 Wh | 1,456 → 1,069 | 3,416 → 3,074 Wh | −2.3 % |

Each figure reads `Raise after` 0 (as before) → 15 s.

The export of the peaks is two thirds gone and there are 13 to 27 % fewer writes; the peaks themselves now come from the grid, and the battery keeps that energy for later. With net metering the two cost the same; with an export price of a third of the import price the hold is 2 to 4 % cheaper. The replay of `Raise after` 0 matches what the meter recorded per peak (2.7 Wh in, 2.9 Wh out, 7 writes). Set `Raise after` to 0 to follow every peak as before. A battery cluster and a Virtual cluster have a *Raise after* of their own (15 s by default), which every battery taking part follows, the copies of a Virtual cluster included, as with *Start after*; the cluster status adds up the skipped and followed peaks of its batteries.

---

## Reversing direction

`Direction change delay` pauses between opposite directions: the current limit is cleared, the configured number of seconds elapses, then the new direction is written. It defaults to 10 seconds, matching the default polling interval; set it to 0 to reverse immediately.

**Measured on a 3000 Mix AC+: a reversal costs nothing an ordinary step does not.** Eleven commands in `manual` with PV and the largest intermittent load switched off, scored on the P1 meter because the battery reading lags 5 to 10 s. Three reversals against eight same-direction steps of equal amplitude: dead time 1 to 5 s against 1 to 6 s, and not one sample resting near zero on the way through. The largest — 2000 W charge to 2000 W discharge in a single command, 4000 W across zero — had the shortest dead time of the run at 1 second. On this hardware the setting belongs at 0. Other inverters may differ, which is why it is a setting.

The smart modes already wind a direction down before starting the other one, but `quick_charge`, `quick_discharge` and `manual` write their target straight away — so a mode switch could take several kilowatts from full charge to full discharge inside one cycle. A 3000 Mix AC+ handles that; an older or smaller inverter may not.

The pause is timed rather than counted in polls, and the clock starts when the opposite limit is actually cleared rather than when the mode changed, so it cannot elapse while the old direction is still running. A pause already under way outranks the device state — clearing the limits is the first thing it does, and reading the resulting "no direction" as nothing to reverse from would end the pause on the next cycle. Controller status shows `reversing` with the seconds remaining.

At a polling interval coarser than the delay the pause lasts one full cycle: it is never shorter than configured, only longer.

---

<a id="safety"></a>

## Safety

If the meter stops reporting for longer than a short gap, both limits go to zero — a closed loop without feedback is worse than no loop.

At the device's own SOC bounds the smart modes respect the direction the device has closed: at `upper_limit` charging is not opened, at `lower_limit` discharging is not, and a direction already running is cleared once. The other direction stays open, as it does on the device. Before v1.5.4 the loop kept ordering into a battery that accepted nothing — at 100 % 59 trim writes in a quarter of an hour, at 5 % a discharge limit averaging 1,353 W with nothing flowing — and the status read "within 10 W". `quick` and `manual` keep their order, which is the operator's, and the status adds that the device refuses it. A missing or unreadable `socLimit` counts as no bound.

Below the lower SOC bound the battery is charged back regardless of strategy, except in `manual` and `quick_discharge` where the operator's intent is explicit; *SOC protection* `off` switches it off.

<a id="keeping-distance-from-the-soc-bounds"></a>

### Keeping distance from the SOC bounds

*Since v1.7.5.* A battery that reaches a bound stays away from it for 5 percentage points:

- **SOC protection charges to the lower bound + 5.** Below *minSoc* the battery charges at full power until *minSoc* + 5 (15 % with a lower bound of 10 %), not just back to the bound. Stopping at the bound itself left the battery on the edge, where the next discharge took it under again. Only in a smart mode, as before: not in `standby`, `manual` or `quick_discharge`. In a battery cluster only once every battery is under its bound, see [SOC protection: when and at what price](#soc-protection-when-and-at-what-price).
- **Empty stays empty until the lower bound + 5.** Once the device reports *lower limit*, the smart modes discharge again only from *minSoc* + 5. The device itself reopens discharging one point above its bound: at 11 % the battery discharged a few hundred watts, was back at 10 % within a minute, closed, and charged a little from the grid by itself — every few seconds *Discharging / Standby / Charging* in the Zendure app, and the grid swinging between export and import. Charging stays open all the time.
- **Full stays full until the upper bound − 5.** Likewise, after *upper limit* the smart modes charge again only from *socSet* − 5 (95 % with an upper bound of 100 %). Discharging stays open. The cost: up to 5 % of the capacity that a little more sun could have filled goes to the grid instead.
- **In a battery cluster** a battery held empty or full counts as such for the distribution: it gets no discharging or charging share until it is past the margin.
- **The status says where it opens again:** `discharging blocked: battery empty (lower limit), discharges again from 15 %`.
- **The device's own protection is left alone.** At its lower bound the device may set a small charge limit itself (about 27 W measured on a SolarFlow 800 Plus) to charge from the grid. A battery held at 0 no longer writes 0 over that every cycle, and such a 0 does not count as a *lost write*. A limit of that size the integration wrote itself is not the device's: that one goes to 0 (v1.8.7).
- **What does not change:** `quick_*` and `manual` keep the operator's order at a bound, as before; an automation or planner that steers with those modes keeps its own limits. The 5 points are fixed.

<a id="solar-at-the-soc-bounds"></a>

### Solar at the SOC bounds

*Since v1.9.14.*

A battery with its own PV inputs can only send that solar to the house through its output. At the lower SOC bound that output used to be closed, so the solar charged the pack while the house took the same watts from the grid, and the pack gave them back later minus the conversion losses.

While the device reports solar input and reports its own lower limit, the output now stays open, set to what the house is asking for. At its own floor the device delivers no more than the solar and keeps the pack out by itself; the house takes the rest from the grid, and solar above the house demand charges the pack, which is how the battery climbs off its floor again. Nothing is pushed to the grid, because the limit never exceeds the house demand. The status reads `passing`, for example `lower limit: passing 111 W of 111 W solar to the house, 139 W from the grid, discharges again from 27 %`.

The pack itself stays out of it. If it keeps discharging anyway for more than a few seconds, the output is closed for a few minutes and then tried again. Once running, the pass-through lets go only when the solar falls well below the value it started at and stays there for half a minute, so a passing cloud does not switch the output, and the device's relay, off and on. Some devices report no solar and close their output by themselves for a few seconds at a time, regularly; the limit stays where it is meanwhile and the device resumes on its own. Once the solar has lifted the battery off its floor, the pass-through carries on until discharging opens again, with the output now held a little under the reported solar: one point above its floor the device would serve the house from the pack, so the output stays just far enough under the solar to cover the device's own conversion loss, and the pack is drawn on for a few watts at most. Under the device's own SOC floor, and when the device reports no solar at all, the limit stays at zero, exactly as before.

Two things to expect. On a busy afternoon with less solar than the house uses, the battery no longer creeps up: all of the solar goes to the house instead, and there is no surplus left to store. And a battery without PV inputs, or one whose inputs are not connected, behaves exactly as it did before — the pass-through needs reported solar to do anything at all. What changes at the upper bound is described below. A battery that is part of a battery cluster does not pass solar at its SOC bounds: the cluster divides the power over its batteries, and a battery held at a bound gets no share.

At the lower bound, with the house asking for a given amount:

| Solar | House | Output limit | Delivered | From the grid |
|---|---|---|---|---|
| 111 W | 250 W | 250 W | about 111 W | about 139 W |
| 243 W | 193 W | 193 W | 193 W | 0 W |
| 610 W | 170 W | 170 W | 170 W | 0 W |
| 400 W | 600 W | 600 W | about 400 W | about 200 W |
| none | 600 W | 0 W | 0 W | 600 W |

At its floor the device delivers what the solar carries, less its own conversion loss; whatever the house does not take charges the pack.

Between the floor and the point where discharging opens again the house still gets the solar, up to a little under what the device reports; the rest charges the pack. Below the device's own SOC floor the limit stays at zero and the solar charges the pack until the floor is reached again.

At the **upper** bound the same path matters for a different reason. There the device closes charging and leaves discharging open, so the house is served as usual — but while the output sits at zero the panels are clipped with it, and the output sits at zero for as long as a start takes. So while the device reports solar input, a full battery opens its output as soon as the house asks for anything, without waiting out *Start after*.

The output follows the house demand, as it always does, and never goes above it. What happens to the solar beyond that is up to the device and your own *PV export* setting: with feeding the grid forbidden the device clips it at the panels; with feeding the grid allowed the device itself decides whether to pass it to the grid. The integration does not push it there by raising the limit.

<a id="soc-protection-when-and-at-what-price"></a>

### SOC protection: when and at what price

*Since v1.7.6.* Below *minSoc* SOC protection charges from the grid. *SOC protection* is a select since v1.7.6, on a battery and on a cluster; until v1.7.5 it was a switch on a battery only.

> **In short:** a battery that drops 2 points under its *minSoc* is charged from the grid to its *minSoc* + 5 (since v1.8.6; one point under is the device's own drop at rest and is left alone). `direct` does that at once; `price_control` waits for the cheapest quarter within the next 6 hours, or under the *Fixed tariff* for the sun, unless there are no prices or the battery drops 3 points under *minSoc*. In a cluster this happens only once every battery is that far down. `off` leaves it to the device; with a planner of your own that charges the battery itself, `off` is the setting to use.

**A battery on its own.** *SOC protection* (`select.…_soc_protection`) offers:

- **`off`**: never charges from under *minSoc*; the device guards its own bound. The switch when off.
- **Why 2 points under, not 1** (v1.8.6): the device closes discharging at *minSoc* itself, and at rest it then reports one point lower within the hour and stays there — seen on a 3000 Mix AC+ for twelve hours without falling further. Charging from there bought energy from the grid only to discharge it again, often in the expensive evening. Until v1.8.5 protection started at one point under.
- **`direct`** (default): charges as soon as the battery is 2 points under *minSoc*, at full power, to *minSoc* + 5. The switch when on, as in v1.7.5.
- **`price_control`**: waits for the cheapest period within 6 hours of the moment the battery fell 2 points under *minSoc*, from the price list of this battery's [Price control](price_control.md) — whether or not Price control steers the Operation mode. One period is enough: from just under the bound to 5 points above it takes a few minutes at full power. Once it charges, it carries on to *minSoc* + 5 whatever the price. While it waits, the device keeps the battery from discharging and the smart modes still charge it from surplus; the *Controller status* carries `soc_protection_waits` (`SOC 9% under the floor 10%: charges at 03:15, 0.21 per kWh (now 0.34)`).
- **Under the *Fixed tariff*** (since v1.8.2) every quarter costs the same, so `price_control` waits for the sun instead of a price: by day it charges from solar surplus and only from the grid at the end of the day (sunset plus its offset), or after the 6 hours if that comes first; under *minSoc* at night it first waits for the day (sunrise plus its offset) if that comes within the 6 hours. The status reads `SOC 4% under the floor 5%: charges from solar, from the grid at 15:09 at the latest`, or `waits for daylight at 08:32, …`.
- **Falls back to `direct`**, with the reason in the status, when there is no Price control or no price list, when the 6 hours are over, or when the battery sits 3 points or more under *minSoc* (2 until v1.8.5). A battery at its lower bound is a battery in need, not a trade.

**A battery cluster: when every battery is under its bound.** The cluster has a *SOC protection* select of its own, `off`, `direct` (default) or, since v1.8.1, `price_control`. While at least one battery still has charge, nothing changes: a battery under its bound gets no discharging share and is not charged from the grid, because it would take what the other discharges (measured in v1.7.0: 2,400 W from one battery into the other for 55 s). Once every battery taking part is 2 points or more under its *minSoc* (since v1.8.6), none discharges, and the cluster charges them all from the grid at full power, each to its own *minSoc* + 5; one that is there stands still until the last one is. The cluster status reads `protecting`, the batteries' status `protecting` with `cluster: every battery under its SOC floor`. Only in the smart modes: not in `standby` or the quick modes. With `price_control` the cluster waits for the cheapest period within 6 hours of the moment every battery was under its bound, from the price list of the cluster's own [Price control](price_control.md#for-a-battery-cluster-or-a-virtual-cluster), and charges directly without one, after 6 hours, or once a battery sits 3 points or more under its bound — the same rules as for a single battery, including the wait for the sun under the *Fixed tariff*. While it waits, the cluster's *Controller status* carries `soc_protection_waits` (`every battery under its SOC floor: charges at 03:15, 0.21 per kWh (now 0.34)`) and the group runs as usual: no battery discharges, surplus still charges them. Once it charges it carries on to *minSoc* + 5 whatever the price, and the reason says why it charged (`cheapest price within 6 h: 0.21 per kWh`, or `direct: …`). Without SOC protection, all batteries empty means the house runs on the grid until the sun, `quick_charge` or a planner fills them, and the device's own small charge at its bound is all that happens. A Virtual cluster has the same select.

**From the switch to the select.** On updating, a switch that was on reads as `direct`, one that was off as `off`; nothing to set. The entity changes domain: `switch.…_soc_protection` is removed, `select.…_soc_protection` takes its place. An automation that switched it on or off now uses `select.select_option` with `off` or `direct`.

`smartMode` is set to RAM before writing limits, so frequent adjustments never reach flash. At a ten second interval that is tens of thousands of limit writes a year. `standby` hands it back on entry, because the device stays awake while it is set.

---

> **Disclaimer:** Not affiliated with or endorsed by Zendure. Provided as-is, without warranty. Use at your own risk.

Licence: Apache 2.0 since v1.7.0; v1.6.x and earlier under MIT — see [LICENSE](../LICENSE) and [NOTICE](../NOTICE).
