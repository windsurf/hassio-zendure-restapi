# Zendure RestAPI – FAQ & Troubleshooting

*Part of the [technical reference](../README2.md). The short version is in the [README](../README.md).*

Start from what you see: a status text, a notification, a number on the dashboard. Each answer says first whether it is normal, then what to do and why. Settings are written in *italics*, as they appear in Home Assistant; a status text is quoted as the integration writes it.

## 🔎 Find your answer

| What you see | Normal? | Answer |
|---|---|---|
| The battery holds 30 W with nothing to do | ✅ yes | [The floor](#the-battery-holds-30-w-while-there-is-nothing-to-do) |
| `discharge waits: demand … W above … W for x of y s` | ✅ yes | [Start after](#discharge-waits-demand--w-above--w-for-x-of-y-s) |
| A kettle comes from the grid while the battery discharges | ✅ yes | [Raise after](#a-kettle-comes-from-the-grid-while-the-battery-is-discharging) |
| `Settling: meter quiet for x s: limits kept` | ✅ yes, for a few seconds | [A quiet meter](#settling-meter-quiet-for-x-s-limits-kept) |
| `Settling: no valid meter reading for x of 30 s` | ✅ yes, for a short gap | [Without a meter](#settling-no-valid-meter-reading-for-x-of-30-s) |
| An entity goes unavailable for a moment | ✅ yes, after a minute without an answer | [No answer](#an-entity-goes-unavailable-for-a-moment) |
| The cluster changes primary after a timeout | ✅ only after two polls without an answer | [No answer](#an-entity-goes-unavailable-for-a-moment) |
| `… restarted (messageId)` in the log | ✅ usually | [Lost connection](#the-log-shows-a-lost-connection-or-a-restart) |
| What the battery does when Home Assistant stops | ✅ it keeps its last limit | [Home Assistant stops](#what-does-the-battery-do-when-home-assistant-stops) |
| An espresso machine makes the battery start and stop | ✅ short bursts come from the grid | [Short bursts](#an-espresso-machine-makes-the-battery-start-and-stop) |
| The relay clicks | ✅ usually | [The relay](#the-relay-clicks) |
| `Blocked: no valid meter reading` | ⚠️ no | [The meter](#the-battery-stops-no-valid-meter-reading) |
| *External meter* shows only `none` | ⚠️ the meter is not added yet | [Adding it](#external-meter-shows-only-none) |
| The battery power swings although the meter is fast | ⚠️ check *Seconds between polls* | [Poll interval](#the-battery-power-swings-with-a-fast-meter) |
| The state of charge dropped to 0 % and the battery charged from the grid | ⚠️ the battery's report | [Dropped to 0 %](#the-state-of-charge-dropped-to-0--and-the-battery-charged-from-the-grid) |
| The battery does not start at all | ⚠️ no | [Three checks](#the-battery-does-not-start-at-all) |
| The battery does not charge while the backup outlet is in use | ⚠️ it comes from the battery itself | [The backup outlet](#the-battery-does-not-charge-while-the-backup-outlet-is-in-use) |
| *Lost writes* keeps rising | ⚠️ no | [Lost writes](#lost-writes-keeps-rising) |
| Most cards are missing from the dashboard | ⚠️ no | [Entity IDs](#the-dashboard-misses-most-cards-after-a-fresh-installation) |
| Every entity of the battery goes unavailable for a moment | ⚠️ a weak connection | [The connection](#everything-goes-unavailable-for-a-moment) |
| The pack says discharging while nothing goes to the house | ✅ yes | [The converter](#the-pack-says-discharging-while-nothing-goes-to-the-house) |
| *Battery benefit* drops on a day that charges | ✅ yes, it comes right over a cycle | [The books](#battery-benefit-drops-on-a-day-that-charges) |
| *Battery benefit* is high right after *Reset economics* | ✅ yes, until the battery charges again | [After a reset](#battery-benefit-is-high-right-after-reset-economics) |
| What the resets under *Configure* do | ✅ | [The resets](#what-do-the-reset-buttons-do) |
| A second home battery behind the same meter | 🔋 one steers at a time | [Two batteries](#a-second-home-battery-behind-the-same-meter) |
| A notification in Home Assistant | 🔔 | [Notifications](#notifications) |
| Which country and contract to choose in *Apply profile* | 💶 | [The profile](#which-country-and-contract-do-i-choose) |
| Price Control does nothing | 💶 | [Its status](#price-control-does-nothing) |
| No day plan with the Nord Pool integration of Home Assistant | 💶 use the one from HACS | [Its status](#price-control-does-nothing) |
| *Day plan with solar* plans as *Day plan* | 💶 yes, without a forecast | [The forecast](#day-plan-with-solar-plans-as-day-plan) |
| Which figure answers my question | 📊 | [The figures](#which-figure-answers-my-question) |
| What *Round trip margin* says, and why the battery waits | 📊 | [The round trip](#what-does-round-trip-margin-say) |
| *best spread grid* is negative | 📊 ✅ yes, without net metering | [Selling to the grid](#why-is-best-spread-grid-negative) |
| How long until the battery has paid for itself | 📊 | [Payback](#how-long-until-the-battery-has-paid-for-itself) |
| The wear cost advice and the rated cycles per model | 📊 | [Wear cost](#what-is-the-wear-cost-advice-based-on) |
| The battery keeps a limit from another controller | 🛠️ | [Leftover limits](#the-battery-keeps-a-limit-from-another-controller) |
| *Round trip efficiency AC* is far below the measured efficiencies | 📊 ✅ yes, the cells lose too | [The efficiencies](#which-efficiency-is-which) |
| *Grid cost* and *Without the battery* | 📊 | [The meter](#what-do-grid-cost-and-without-the-battery-tell-me) |
| A setting is gone from the first tab of the dashboard | ✅ yes, since v1.10.0 | [The tabs](#a-setting-is-gone-from-the-first-tab-of-the-dashboard) |
| Only one battery of the cluster runs | 🔋 yes, at a low demand | [Clusters](#only-one-battery-of-my-cluster-runs) |
| The other batteries of the cluster start on every short peak | 🔋 only with *Concentrate below* at 0 | [Peaks](#the-other-batteries-start-on-every-short-peak) |
| The relays of the cluster switch often | 🔋 two settings help | [Relay switches](#how-do-i-limit-relay-switches-in-a-cluster) |
| Does a cluster need a Price Control of its own? | 🔋 only for a day plan for the group | [Price Control for a cluster](#does-a-cluster-need-a-price-control-of-its-own) |
| What the diagnostics download contains | 🐞 | [The download](#what-does-the-diagnostics-download-contain) |

**Sections:** ✅ [This is normal](#this-is-normal) · 🛠️ [Something is wrong](#something-is-wrong) · 🔔 [Notifications](#notifications) · 💶 [Price Control](#price-control) · 📊 [Reading the figures](#reading-the-figures) · 🔋 [Clusters](#clusters) · 🐞 [Before you open an issue](#before-you-open-an-issue)

---

<a id="this-is-normal"></a>

## ✅ This is normal

<a id="the-battery-holds-30-w-while-there-is-nothing-to-do"></a>

### The battery holds 30 W while there is nothing to do

**This is normal** with *Keep converter ready* on (the default). While a smart mode steers, a battery with nothing to do holds 30 W instead of stopping. At 30 W the relay stays closed, so the next demand is served in 2 to 3 seconds instead of after a wait and a cold start. The price is some 20 to 45 W of conversion loss while nothing else is asked.

Switch *Keep converter ready* off if your battery's converter does not hold such a small limit, or if you prefer the battery to stop: the stop rule then ends a direction with nothing to do. See [Keep converter ready](controller.md#keep-converter-ready).

> 💡 *Control cost* shows the loss of the floor per day as `loss`, next to the relay closes it saves (`relay_closes`).

Applies to: a battery on its own. In a battery cluster or a Virtual cluster only the primary holds the floor, with the cluster's own switch.

<a id="discharge-waits-demand--w-above--w-for-x-of-y-s"></a>

### discharge waits: demand … W above … W for x of y s

**This is normal.** A battery at rest starts only once a demand has lasted *Start after* (30 s by default). A short peak, such as a kettle or a tap that reheats, is over before a battery at rest could deliver, and is left to the grid. A demand without a jump starts it sooner, after *Soft start after* (10 s), if it stays above *Soft start above* (100 W) all that time. The status counts the seconds. A demand that falls back in time is counted under *Skipped peaks*.

> 💡 Lower *Start after* for a house with long, steady loads; raise it if short peaks still start the battery.

Applies to: the smart modes, from rest. See [Stopping at low demand](controller.md#stopping-at-low-demand).

<a id="a-kettle-comes-from-the-grid-while-the-battery-is-discharging"></a>

### A kettle comes from the grid while the battery is discharging

**This is normal.** A running discharge goes up for a rise only after *Raise after*. It is 15 s by default; Price Control sets it to 60 s when *Net metering* goes off and to 15 s when it goes on, and you can change it afterwards. The battery takes 2 to 3 seconds to follow a lower limit, so following a peak of a few seconds sends battery energy to the grid as soon as the peak ends. Without net metering that export is sold for far less than the import it replaced. A lower demand is followed at once. See [Raise after](controller.md#raise-after).

### A short peak while charging does not turn the battery to discharging

**This is normal.** At the floor a turn from charging to discharging waits *Raise after*, as long as discharging would wait to go up anyway. A shorter peak is over before the battery would deliver, and charging goes on without a turn. A turn to charging comes after 3 s of surplus, except in the 6 s after the battery lowered its own discharge limit by 200 W or more: that export is its own ramp-down, not a surplus.

<a id="settling-meter-quiet-for-x-s-limits-kept"></a><a id="holding-meter-quiet-for-x-s-limits-kept"></a>

### Settling: meter quiet for x s: limits kept

**This is normal** for a few seconds. The meter gave no new reading for a moment: a read that is still running, or a short gap. The battery keeps its limit and nothing is written; it needs 4 to 5 s to follow a new limit anyway, so a write now would only land after the meter is back. Once the meter answers, the control follows it at once. On a cluster every battery keeps its limit meanwhile (v1.9.13). A gap that lasts longer goes on to the floor below.

<a id="settling-no-valid-meter-reading-for-x-of-30-s"></a>

### Settling: no valid meter reading for x of 30 s

**This is normal** for a short gap. The meter the battery steers on had no valid reading for a moment, for example a Zendure P1 meter that restarts. After the quiet time above, a running battery holds 30 W with the relay closed until 30 seconds after the last reading, and follows the meter again on its first reading. After 30 seconds without a reading both limits go to 0, and the status reads *no valid meter reading for … s*.

If it happens often, see [The battery stops: `no valid meter reading`](#the-battery-stops-no-valid-meter-reading).

<a id="an-entity-goes-unavailable-for-a-moment"></a><a id="the-cluster-changes-primary-after-a-timeout"></a>

### An entity goes unavailable for a moment, or the cluster changes primary after a timeout

**This is normal** when a device has not answered for a while. A battery or meter that misses one poll changes nothing you can see: its entities keep their last values for two polls plus a second, at least a minute, and a battery in a cluster keeps its role, primary or secondary, for two polls plus 3 s (23 s at a poll of 10 s). Only a device that stays silent longer becomes unavailable, and in a cluster gets standby, so another battery can take over as primary. On its first answer it comes back.

The controller status counts the failed polls of each device as `missed_polls` (today) and `missed_polls_total`. A few a day is normal on Wi-Fi. If the figure keeps rising, look at the Wi-Fi signal of the device and at its place in the network. The stages per device are in [When a device does not answer](controller.md#when-a-device-does-not-answer).

<a id="the-log-shows-a-lost-connection-or-a-restart"></a><a id="-restarted-messageid-or--restarted-smartmode"></a><a id="restarted-messageid-or-restarted-smartmode"></a>

### The log shows "Error fetching zendure_restapi_coordinator data: timeout …" or "connection failed …", followed by "Zendure device … restarted (messageId, unreachable for 18 s)". Is something wrong?

Usually not. The battery, or a Zendure meter, did not answer for a moment. Home Assistant logs the first failed poll of an integration as an error; when the device answers again with its message counter started from the beginning, it has restarted, and the integration logs that as a warning with the limits it came back with. A gap of seconds up to a minute or two, about once a day, is normal for these devices: a Wi-Fi reconnect, a restart of the device itself or a firmware update. A restart does not change how the integration steers: in a controlling mode it sets its own limit again on the next cycle; for standby see [What happens with a Zendure firmware upgrade](../README2.md#what-happens-with-a-zendure-firmware-upgrade). The diagnostics download lists every restart under `restarts`. Look further when it happens several times a day or lasts for minutes: give the battery a fixed address in your router (a DHCP reservation), check the Wi-Fi signal at the battery, and check in the Zendure app whether a firmware update ran at that time.

The same holds for "… restarted (smartMode)", and for a power cut. In standby with limits of its own, the integration sets its last own setting back once after a restart. An energy manager that steers the battery while the integration only watches it in standby is not taken for a restart (since v1.9.14). If it keeps happening, attach the diagnostics to an issue.

### The grid shows a short import or export when a large load switches

**This is normal.** The battery sees a new limit only seconds after it was written, so a load step gives a short overshoot or undershoot before the trim loop has it back near zero. What counts is the exchange that lasts. *Control cost* shows per day in money what was still left over.

<a id="the-relay-clicks"></a>

### The relay clicks

**Usually normal.** The relay opens when both limits go to 0 and closes on the next start: in `standby`, at full or empty (the device closes that direction itself), after a stop with *Keep converter ready* off, and after 30 s without a meter. With *Keep converter ready* on and a smart mode steering, the relay otherwise stays closed, also when the battery turns between charging and discharging. *Control cost* counts the closes as `relay_closes`.

If the relay clicks every few minutes in a smart mode, check for a second controller (see [Notifications](#notifications)) and record a trace.

<a id="what-does-the-battery-do-when-home-assistant-stops"></a>

### What does the battery do when Home Assistant stops?

**It keeps the last limit it was given.** It stops only at its own *Lower SOC limit* or *Upper SOC limit*, or when Home Assistant is back and takes over again. Do not leave a quick mode running unattended where an outage would cost you, and keep *Max charge power* and *Max discharge power* at values you accept. See [When the connection drops](controller.md#when-the-connection-drops).

<a id="an-espresso-machine-makes-the-battery-start-and-stop"></a>

### An espresso machine makes the battery start and stop

**Short bursts of heat are meant to come from the grid.** An idle battery waits *Start after*, a running one *Raise after*. If the battery still answers each burst, raise the one that applies above the length of a burst, and leave *Keep converter ready* on. *Skipped peaks* and *Followed peaks* show the next day what changed. See [Short peaks and hunting](low_demand.md#short-peaks-and-hunting).

### The battery is full and the surplus goes to the grid

**This is normal.** At full the device stops accepting charge and the relay opens; the surplus goes to the grid until a demand starts the battery again. The status reads `charging blocked: battery full`. Whether to fill the battery from the grid earlier in the day is the day plan's choice, see [Price control](price_control.md).

How much sun is lost? With panels outside the battery, the surplus is not lost but sold. With panels on the device and export not allowed, the device limits the panels to what the house takes. What they could have produced is not reported, so the integration cannot show it.

### The status says secondary on one of my batteries

**This is normal** in a battery cluster. A secondary holds the limit the cluster gives it and writes nothing of its own; without an order it stays at 0 W. See [Battery cluster](cluster.md).

<a id="the-pack-says-discharging-while-nothing-goes-to-the-house"></a>

### The pack says discharging while nothing goes to the house

**This is normal** in `smart_charge_only` and the other smart modes. The converter stays awake to start at once, and that costs roughly 15 to 60 W, taken from the cells. The pack reports it as discharging; *Battery power* and *Home output power*, the AC side, stay at 0 W. In `standby` the battery rests and the draw drops to a few watts.

<a id="battery-benefit-drops-on-a-day-that-charges"></a>

### *Battery benefit* drops on a day that charges

**This is normal.** *Battery benefit* runs since the start of the books. Charging is booked when it happens, the discharge that pays for it comes later, so on a day that charges for tomorrow the total drops and today's part in the attributes is negative. Over a full cycle it comes right. `including_stored_at_cost` books each discharge against what the stored energy cost and stays calm per day. See [Economics](economics.md#what-it-is-worth).

<a id="battery-benefit-is-high-right-after-reset-economics"></a>

### *Battery benefit* is high right after *Reset economics*

**This is normal.** The books start empty, but the battery is usually not: everything discharged after the reset counts as revenue without a charging cost. It evens out once the battery charges again; with the same state of charge at the start and the end, the total is right. Meanwhile `including_stored_at_cost` and *Realized margin* give the calm figure: energy from before the books counts as neither gain nor loss. To avoid it, reset with an empty battery.

<a id="what-do-the-reset-buttons-do"></a>

### What do the resets under *Configure* do?

Since v1.10.3 none of them is a button on the device: a step that cannot be undone is not one press away. Open the entry with *Configure* and tick the one you want; ticks are not stored. They are listed with the lightest first.

| Where | Tick under *Configure* | What it does |
|---|---|---|
| Battery | *Apply profile* | A few settings from your country and contract; three short steps show what changes before anything is applied |
| Battery | *Rebuild dashboard* | The dashboard again; your own changes to it are lost |
| Battery | *Reset settings* | The controller settings back to their defaults; *Operation mode*, the maximum powers, SOC protection, the meter and Price Control stay |
| Battery | *Reset economics* | The books, *Realized margin* and *Control cost* start afresh; their history and long-term statistics are deleted, those of *Expected margin* too |
| Battery cluster | *Apply profile*, *Rebuild dashboard* | As on a battery. No reset of its own: its books add up its batteries, so *Reset economics* on each battery starts them afresh |
| Virtual cluster | *Apply profile* | As on a battery, for the group; your own battery is not touched |
| Virtual cluster | *Reset copies* | Every copy still, both limits 0, and started again at your battery's state of charge plus its SoC offset |
| Virtual cluster | *Rebuild dashboard* | As on a battery |
| Virtual cluster | *Reset settings* | Every setting of the cluster and its copies back to its default; the copies keep running, your own battery and Price Control are not touched |
| Virtual cluster | *Reset economics* | As on a battery, for the books of the cluster |

**Reset economics cannot be undone:** the bars per day, week and month from before the reset are gone too. See [Reset and limits](economics.md#reset-and-limits).

<a id="a-setting-is-gone-from-the-first-tab-of-the-dashboard"></a>

### A setting is gone from the first tab of the dashboard

**It moved to another tab.** Since v1.10.0 the dashboard has seven tabs: what the controller does is on *Battery*, its settings on *Settings*, what the device itself has on *Device*, the measurements on *Profiling* and the amounts on *Economics*. Use *Rebuild dashboard* under *Configure* after updating; your own edits to the dashboard are replaced. On a cluster the group's settings are on its *Settings* tab.

---

<a id="something-is-wrong"></a>

## 🛠️ Something is wrong

<a id="everything-goes-unavailable-for-a-moment"></a>

### Every entity of the battery goes unavailable for a moment

**The battery did not answer for a minute or more.** A single missed poll does not show since v1.9.13. The log says `timeout after 8s on /properties/report`; the first answer brings everything back. It happens on a weak Wi-Fi connection, or when the device is busy answering others.

What you do:
1. Look at *Signal strength* on the battery: below about −80 dBm the connection is weak. An access point near the battery, or a cable where the model has one, helps most.
2. Make sure nothing else polls the battery: another integration, a script or a dashboard that reads `/properties/report` itself.
3. Set a calmer *Seconds between polls* under the battery's **Configure**, for example 10 instead of 1 to 5.
4. If it stays, attach the diagnostics and the log lines around a timeout to an issue.

Applies to every model.

<a id="the-battery-stops-no-valid-meter-reading"></a>

### The battery stops: "no valid meter reading"

**The battery cannot see the grid.** It does not steer on a guess.

What you see: status `Blocked`, reason `no valid meter reading`, both limits 0.

What you do:
1. Check the meter on its own device page: is *Grid power total* (Zendure P1) or *Power* (external meter) updating?
2. With an external meter, check its *Status* and the attribute `update_interval`.
3. Look at *Meter source*: `auto` falls back from the external meter to the Zendure meter after 5 seconds without a reading; `zendure` and `external` use their one meter only.
4. After a restart of the meter the battery picks up again on its own at the first valid reading.

Why: a reading that is too old, missing, not a number, or beyond the 17.25 kW of a 3×25 A connection is treated as no reading. With the Zendure meter or `auto`, a running battery then holds 30 W until 30 seconds after the last reading, and stops after that. With `external` a reading counts for up to 60 seconds; after that the battery stops at once. See [An external P1 meter](../README2.md#an-external-p1-meter).

<a id="the-battery-does-not-start-at-all"></a>

### The battery does not start at all

**Check three things, in this order.**

1. *Operation mode*: `standby` and `manual` do not follow the meter. Choose `smart_matching`, or let Price Control set the mode.
2. *Controller status*: the reason says what it waits for, such as *Start after* counting, a stop limit, or the SOC limits.
3. The SOC limits: a battery at its lower limit does not discharge its pack (a battery with its own panels still passes their solar to the house, see [Solar at the SOC bounds](controller.md#solar-at-the-soc-bounds)), at its upper limit does not charge.

<a id="the-battery-keeps-a-limit-from-another-controller"></a>

### The battery keeps a limit from another controller

**After switching from the Zendure app or another integration, a charge or discharge limit set there can stay on the device.** The integration does not reset it at the start: it cannot tell a leftover from a limit you set on purpose.

1. Choose a smart mode such as `smart_matching` for a minute: it writes its own limits.
2. Or set *Charge limit (AC)* and *Discharge limit* to 0 yourself.

From then on `standby` stays clean.

<a id="lost-writes-keeps-rising"></a>

### *Lost writes* keeps rising

**A few per day are normal; a steady rise is not.** *Lost writes* counts limit writes the device's report does not show 3 seconds or more after the write.

What you do:
1. Check for a second controller: the Zendure app on an energy plan of its own, or another automation that writes to the battery. Another integration that only reads the battery every few seconds counts too: its requests keep the device busy, also when it is set to standby. Disable its polling, or the integration itself.
2. Look at the attribute `by_gap`: losses in `under_1_3_s` mean writes came too fast after each other.
3. Download the diagnostics within 15 minutes of a rise: they hold the last 15 minutes of the control. For a longer look, turn on debug logging and *Trace recording* for an hour, and attach both to an issue.

### The battery charges from the grid after a firmware upgrade

**The battery came back with a limit it had stored itself.** After an upgrade it runs the limits it last stored in flash, not the ones it had a minute before.

What you do:
1. Choose the operation mode again. Choosing `standby` while it is already selected sends the standby command again and stops the stored limit.
2. Check in the Zendure app that *Add to HEMS* is off and the energy plan is on *Custom Mode*; updates have switched these back before.

See [What happens with a Zendure firmware upgrade](../README2.md#what-happens-with-a-zendure-firmware-upgrade).

### The battery does not charge while the backup outlet is in use

**This comes from the battery itself.** Users of a SolarFlow 2400 AC+ and a 2400 Pro report that, with *Add to HEMS* off, the battery accepts a charge command but does not charge while a load draws power from the backup outlet. It only passes grid power on to that load. When the load stops, charging starts; when the load returns, charging stops again. A fridge or freezer therefore gives short, irregular charging blocks. According to one of these reports, Zendure support calls this the current design.

How you recognise it: *Backup output power* shows the load, *Grid input power* is about the same, and the state of charge does not rise.

What you do:
1. Move the load to a normal socket, at least during the hours in which the battery should charge.

The Zendure app shows the same with *Add to HEMS* off, so no setting of the integration changes it.

### Energy charged and discharged do not match the Energy dashboard of the Zendure app

**They measure on different sides.** This integration counts on the AC side, the side the meter is on, so the conversion loss shows as the gap between the grid figures and the battery figures. Totals persist across restarts. See [The Energy dashboard](../README2.md#the-energy-dashboard).

<a id="the-dashboard-misses-most-cards-after-a-fresh-installation"></a>

### The dashboard misses most cards after a fresh installation

Compare the entity ID of *Controller status* with that of *Data ready* on the battery's device page. If one starts with the name of an area and the other does not, see *Missing cards or Entity not found* in README2: give all entities of the battery the same start, then tick *Rebuild dashboard* under **Configure**.

<a id="the-state-of-charge-dropped-to-0--and-the-battery-charged-from-the-grid"></a>

### The state of charge dropped to 0 % and the battery charged from the grid

**The 0 % comes from the battery itself.** Some batteries report 0 % now and then while they are not empty: for a moment, or because they recalibrate their state of charge. The Zendure app shows the same value. *SOC protection* then charges from the grid at once; in a battery cluster only when every battery is under its limit.

1. Rather no charging from the grid? Set *SOC protection* to `off`: the battery still keeps its own *Lower SOC limit*.
2. Look at *Min cell voltage* of the pack at that moment. Close to its usual value: the 0 % was probably a wrong reading. Far below it: one battery cell probably was almost empty, and the percentage before the drop was too high. One user saw the lowest cell at 2.77 V while the battery had shown 16 % just before.
3. Let the battery charge to 100 % once. That gives it the chance to correct its count.
4. It keeps happening? Report it to Zendure with the model, the firmware and a screenshot of *State of charge*.

**It charges although *SOC protection* is `off`, or harder than you set?** The operation modes never ask for more than the lower of *Max charge power* and *Charge power limit*. A battery that charges harder almost certainly does so by itself, and these settings do not stop that. Check that *Add to HEMS* is off and the energy plan is on *Custom Mode* in the Zendure app, and report it to Zendure.

The details are under [SOC protection](controller.md#soc-protection-when-and-at-what-price).

<a id="the-battery-power-swings-with-a-fast-meter"></a>

### The battery power swings with a fast meter

**Check *Seconds between polls* on the battery: 10 is the default and works best.** Open **Settings → Devices & services → Zendure RestAPI** and choose **Configure** on the battery.

A shorter interval does not make the battery follow your usage faster. The integration already responds to every reading of the grid meter, whatever this setting is. The battery needs a few seconds to follow a new limit, so with a poll every second the controller works with a battery power that has not caught up yet, and the power can start to swing.

A Zendure P1 meter has a setting with the same name, under the meter's own **Configure**. There 1 is the right value, and the default for a new meter. A meter added before v1.10.0 is still read every 10 s: set it to 1, and the battery follows the house more closely. Use 1 as well when your smart meter brings a new value only every 10 s, as a DSMR 4 meter does: the integration then reads each new value within about a second.

The measurements are under [Does the trim loop earn its place](controller.md#does-the-trim-loop-earn-its-place).

<a id="external-meter-shows-only-none"></a>

### *External meter* shows only `none`

**The meter has not been added yet.** The list holds the external meters of this integration, not every power sensor in Home Assistant.

1. Choose **Add integration → Zendure RestAPI → External grid meter from Home Assistant** and pick the device or the power sensor (import positive).
2. *Meter source* `auto` then uses it. With more than one external meter, choose it under *External meter*.

See [A meter from Home Assistant](../README2.md#a-meter-from-home-assistant).

---

<a id="notifications"></a>

## 🔔 Notifications

### "Something else is also steering …"

**Two controllers undo each other.** Something other than this integration keeps changing the battery limits.

What you do:
1. Open the Zendure app and choose **Custom Mode** under **Energy plan**.
2. Stop any other automation or integration that writes to the battery.
3. Wait: the notification disappears by itself after an hour without such writes.

### "… draws … W at rest"

**Usually Backup mode.** With both limits at zero a battery draws about 5 W; more means the converter stays awake.

What you do:
1. Set *Backup mode* to **closed**.
2. Wait a day: the notification disappears by itself once the draw is back below 12 W.
3. Still there with *Backup mode* on **closed**, after an upgrade to firmware 2.2.0? You can ignore it, see [Known limitations](../README2.md#known-limitations).

### "… reports every … s"

**The meter is too slow to steer on.** The control loops accept a grid reading for 5 seconds.

What you do, one of three:

1. Read the meter over IP where this integration can (HomeWizard, YouLess, EcoTracker, Shelly Pro 3EM).
2. Set *Meter source* to `external`: a reading then counts for 60 seconds, so the battery keeps using this meter. It follows the house less closely than with a meter that reports every second. The notification stays, and needs no action.
3. Use the Zendure meter: *Meter source* `zendure`.

### "… restarted holding a limit" or "… keeps a limit in standby"

**The battery runs a limit in standby.** After a restart it came back with limits it stored itself, or something else set a limit while *Operation mode* is standby.

What you do: to stop the battery, choose `standby` again or another *Operation mode* yourself. The button under the notification only hides it: nothing is written to the battery, and the notification stays away for as long as the battery stays in standby on that Home Assistant, after a restart too. Leaving standby ends the ignore. If the limit comes back, something else is steering. A second Home Assistant on the same battery, such as a test installation next to your own, counts as something else: there, use the button to hide the notification and leave the battery to the other one.

### "… reports new properties"

**Usually after a firmware upgrade.** The device reports keys this version has no entity for yet. After firmware 2.2.0 it can name 43 fields of the battery pack at once: those are known, the controller does not use them, and you can ignore the repair. For other names, download the diagnostics (device page → *Download diagnostics*) and attach them to an issue. See [Reporting an unsupported property](../README2.md#reporting-an-unsupported-property).

---

<a id="price-control"></a>

## 💶 Price Control

<a id="which-country-and-contract-do-i-choose"></a>

### Which country and contract do I choose?

**Your own contract, not the most common one.** The country only fills in what is usual there; every choice stays open. *Import*: *Dynamic* when the price changes per hour or quarter, *Time of use* when it has fixed periods (day/night, peak/off-peak), *Fixed* for one price. *Export*: *Net metering* when exported energy counts against imported energy, *Spot* when it earns a market price or part of it, *Fixed feed-in* for a set price per kWh, *None* when it earns nothing. Enter the prices from your bill when you have them. Not sure? Pick *Other*: the stop limit then stays at 50 W, the default. See [The first hour](first_hour.md#apply-profile).

<a id="why-did-the-profile-set-stop-charging-below-to-70-w"></a>

### Why did the profile set *Stop charging below* to 70 W?

**Because exported solar earns something.** Charging at low power loses a fixed part in the converter, so below a certain power a stored kWh is worth less than the same kWh exported. That power rises with the export value compared with the import price (r): about 50 W at r 0, 70 W at r 0.2, 80 W at r 0.3, at most 100 W. With *Net metering* storing solar earns nothing, so it stays at 50 W. See [What the profile sets](first_hour.md#what-the-profile-sets).

<a id="price-control-does-nothing"></a>

### Price Control does nothing

**Look at its *Status* first.**

> 💡 The *Price Control* tab of the battery dashboard shows the status, the decision and the day plan together.

| Status | What it means | What you do |
|---|---|---|
| `off` | the switch *Price Control* is off | switch it on |
| `paused` | the battery takes part in a cluster; the cluster's own Price Control steers | set up Price Control on the cluster instead |
| `no_price` | the price sensor has no price list | choose a sensor with a list of prices, see [Price control](price_control.md). The Nord Pool integration that is built into Home Assistant has no price list; the one from HACS does, see [Nord Pool instead of EPEX Spot](price_control.md#nord-pool-instead-of-epex-spot) |
| `no_plan` | the battery reports no state of charge yet | wait for the battery; check that it is online |

See [When the day plan does not plan](price_control.md#when-the-day-plan-does-not-plan).

### The day plan does not charge or discharge today

**It found no margin.** The plan charges and discharges only where the difference between the prices pays for the conversion loss, the wear and *Minimum margin*. On a day with a small spread it keeps the battery in the in-between mode. See [How the day plan decides](price_control.md#how-the-day-plan-decides).

<a id="day-plan-with-solar-plans-as-day-plan"></a>

### *Day plan with solar* plans as *Day plan*

**Then it has no forecast.** Look at *Solar forecast* on the *Price Control* tab: without a value the day plan counts no sun.

1. Set up a solar forecast in the Energy dashboard (*Settings → Dashboards → Energy → Solar panels → Forecast production*), for example Forecast.Solar or Solcast.
2. Or choose `solcast` under *Solar forecast source* when the Solcast integration is installed.
3. Check that *Solar forecast source* is not `none`.

Applies to a battery and to a cluster with a Price Control of its own. See [Day plan with solar](price_control.md#day-plan-with-solar).

### Should I turn *Net metering* on or off?

**Set it to your contract.** With net metering an exported kWh is worth the import price; without it, the export price. The setting changes the day plan, and it sets *Raise after*: 15 s with net metering, 60 s without. See [Net metering and the export price](price_control.md#net-metering-and-the-export-price).

**Without net metering, also set the expensive price mode.** A kWh to the grid then earns about the spot price, a kWh to the house saves the import price. Set *Expensive price mode* to `smart_discharge_only`, so the battery covers the house in the dear quarters and keeps the rest for later, and leave *In-between mode* at `smart_matching`; keep `quick_discharge` only when your export price comes close to the import price. Switching *Net metering* off still fills in `quick_discharge`. See [Without net metering](price_control.md#without-net-metering-cover-the-house-rather-than-sell).

---

<a id="reading-the-figures"></a>

## 📊 Reading the figures

Every figure answers one question. Here is which, what to do with it and what it is not; how each is worked out is in [Economics](economics.md) and [Price control](price_control.md#round-trip-margin).

> 💡 **The details are in the attributes.** Click a figure's tile and open *Attributes*: *Round trip margin* shows the prices and times behind it, *Expected margin* and *Realized margin* what they are made of, *Battery benefit* its four parts per period.

<a id="which-figure-answers-my-question"></a>

### Which figure answers my question?

| Your question | The figure |
|---|---|
| What did the battery earn? | *Battery benefit*, since the start; per day, week and month in Home Assistant's statistics |
| What did my electricity cost, and what would it have cost without the battery? | *Grid cost* and its attribute `without_battery` |
| What does the plan expect to earn with the prices known now? | *Expected margin* |
| Did the battery do what the plan expected? | *Realized margin* next to *Expected margin* |
| What is the plan's margin made of? | the attributes of *Expected margin*: `revenue`, `cost`, `wear`, `stock_value` |
| Why does the battery wait, or charge now? | *Price Control Status*, attribute `explanation`; the figures behind it in *Round trip margin* |
| Is a cycle worth it today? | *Round trip margin* |
| How much is lost on the way in and out? | *Round trip efficiency AC* |
| Are my efficiency settings right? | *Round trip margin*: `with_settings` next to `measured` |
| What is a kWh in the battery worth now? | *Stored energy cost* and its attribute `break_even_price` |
| Does the battery pay for itself? | *Economic efficiency*: above 100 % it earns |
| How long until it has paid for itself? | *Payback*, once *Investment* is set |
| How much went into the battery from the grid and how much from the sun? | *Grid to battery* and *PV to battery*, per day and month |
| Why may *Minimum margin* be 0? | [Minimum margin and wear](#why-may-minimum-margin-be-0) |
| What does imperfect control cost? | *Control cost* |

<a id="what-does-round-trip-margin-say"></a>

### What does *Round trip margin* tell me?

**Whether a cycle is worth it, per kWh, with the prices ahead.** Positive: the plan has a cycle that brings more than it loses on the way and wears the battery; the figure is how much more per kWh. Negative: no cycle in the prices ahead pays, and the battery waits; that is right, not a fault, and *Price Control Status* says so in its attribute `explanation`.

- **Use it over weeks.** On how many days is it clearly positive? That is how often your contract gives the battery something to do.
- **It is not money earned.** A margin of €0.04 on 0.75 kWh is three cents, and only when the plan carries the cycle out.
- **It is not a forecast of the day.** The plan is made again every quarter of an hour, and the figure with it.
- The *Price Control* tab shows it with the figures behind it in two tables. See [Round trip margin](price_control.md#round-trip-margin).

<a id="what-are-with-settings-and-measured"></a>

### What are `with_settings` and `measured`?

**The same figures twice: once with your efficiency settings, as the plan uses them, once with what the battery measured.** When `measured` keeps coming out lower than `with_settings`, your settings are too optimistic and the plan cycles on days it should not.

- **Then lower *Charge efficiency* and *Discharge efficiency*** under Price Control towards the square root of the measured round trip: with 84.6 % measured about 92 % each (0.92 × 0.92 = 0.846).
- `measured` uses whole cycles (`basis: cycles`) once there are any. Before that it uses the converter alone (`basis: inverter`), which leaves out the losses in the cells and is too optimistic as well.
- Wait for a few cycles before you change a setting: one cycle with a long rest in between counts the standby draw too.

<a id="why-is-best-spread-grid-negative"></a>

### Why is *best spread grid* negative?

**Because without net metering a kWh sent to the grid earns less than a kWh from the grid costs, at any moment.** Buying carries VAT, energy tax and the supplier's surcharge; selling earns about the spot price. Buying in the afternoon and selling to the grid in the evening peak then loses money before any conversion loss.

- **It is normal, not a fault.** It is the reason to set *Expensive price mode* to `smart_discharge_only` without net metering: the battery is worth most when it covers the house. See [Should I turn Net metering on or off?](#should-i-turn-net-metering-on-or-off)
- With net metering *best spread home* and *best spread grid* are the same.
- `raw_spread` is context only: the highest minus the lowest price ahead, whether or not the cheap quarter comes first. The battery cannot earn it; *best spread home* is what it can.

<a id="which-efficiency-is-which"></a>

### Which efficiency is which?

**Three figures, three questions.**

| Figure | What it covers | Use it for |
|---|---|---|
| *Measured charge efficiency*, *Measured discharge efficiency* | the converter alone, AC to DC and back, in the power bands measured | how the converter does at a given power |
| *Round trip efficiency AC* | everything from the grid back to the grid over whole cycles: converter, cells, battery management and standby | whether a cycle pays; the efficiency settings of Price Control |
| *Round trip efficiency DC* | the cells and the battery management alone | the health of the cells over time |

A round trip of about 85 % next to a converter of 95 % each way is normal for this kind of battery. *Round trip efficiency AC* needs whole cycles, from full to full or from empty to empty with at least 2 kWh each way; until then it shows nothing. With the quick modes the converter is only measured at full power; lower powers come with `smart_matching`.

<a id="expected-realized-margin-and-battery-benefit"></a>

### What is the difference between *Expected margin*, *Realized margin* and *Battery benefit*?

**Plan, measurement and books.**

- ***Expected margin***: what the plan expects to earn over the prices known now, including what the energy left at the end is worth. It moves every quarter of an hour and is not a promise.
- ***Realized margin***: what the battery did at the prices of each moment, today and added up. Each day values the energy left over at that day's average price, so added over days it is close to the profit, not exactly it.
- ***Battery benefit***: the books since the start. The figure that counts.

A day that charges for tomorrow is negative in all three; the next day makes up for it.

**Plan and measurement side by side.** *Expected margin* and *Realized margin* carry the same attributes: `revenue` (what discharging saves on import or earns on export), `cost` (what charging pays, or misses in export when it stores solar), `wear`, `stock_change_kwh` and `stock_value` (the energy left over, at what it is worth to keep), and the kWh from the grid, from surplus, to the house and to the grid. *Expected margin* = revenue − cost − wear + stock value over the prices known, with `full_cycles` and `stock.valued_at` (what a kWh left at the end counts for). Where the two differ, the attribute that differs says why: a cloudy day shows in `charged_from_surplus_kwh`, a house that used less in `discharged_to_house_kwh`.

<a id="what-do-grid-cost-and-without-the-battery-tell-me"></a>

### What do *Grid cost* and *Without the battery* tell me?

**What your electricity cost on the meter, and what it would have cost without the battery at the same prices; the difference is the battery benefit.**

- **It is not your bill.** Fixed charges, the tax refund on the bill and bonuses of your contract are not in it, and with net metering the yearly netting is not either.
- Books started before v1.10.4 begin *Grid cost* on the day of the update; *Without the battery* then stays empty for a period it does not cover in whole.
- The *Result* table on *Economics* shows both under the battery benefit. See [Grid cost](economics.md#grid-cost).

<a id="what-does-economic-efficiency-say"></a>

### What does *Economic efficiency* say?

**Whether the battery earns more than it costs: above 100 % it does.** It weighs what discharging saved and earned against what charging cost, since the start. Wear is not in it, and a fresh start after *Reset economics* reads high until the battery charges again ([After a reset](#battery-benefit-is-high-right-after-reset-economics)).

<a id="how-long-until-the-battery-has-paid-for-itself"></a>

### How long until the battery has paid for itself?

**Set *Investment* on the *Economics* tab, what the battery and its installation cost; *Payback* then shows the years, from the first full day of books or the first whole round trip on, whichever comes first.** It divides the investment by what the battery earns per year: *Battery benefit* since the start, per day, times 365. Its attributes show what has been earned so far (`earned`, `earned_share` in %) and per year.

- **It is an estimate that settles as the books grow.** The first days it moves a lot (one sunny day, one day that charges for tomorrow); the attribute `settled` turns true after 30 days. Thirty days in winter still earn differently from thirty in summer; the figure is firm after a year. After *Reset economics* it starts again with the books.
- **It leaves out what the books leave out:** wear, fixed charges and bonuses of your contract.
- ***Wear cost advice*** (on the *Economics* tab, before *Payback*) is what a kWh through the battery costs in wear: the investment spread over all the energy the battery can move in its life. Set *Wear cost* under Price Control to it yourself if you agree; nothing is set for you. A *Wear cost* below the advice lets the plan cycle a little too easily. See [What is the wear cost advice based on?](#what-is-the-wear-cost-advice-based-on)
- A battery cluster and a Virtual cluster have an *Investment* and a *Payback* of their own.

<a id="what-is-the-wear-cost-advice-based-on"></a>

### What is the wear cost advice based on?

**On the full cycles the battery is rated for, until 70 % of its capacity is left.** Over that life the battery holds on average 85 % of its capacity (from 100 % down to 70 %), so the energy it moves is usable capacity × rated cycles × 0.85, and

    wear cost per kWh = Investment ÷ (usable capacity × rated cycles × 0.85)

| Model | Rated cycles (to 70 %) |
|---|---|
| SolarFlow 3000 Mix AC+, 4000 Mix AC+, 4000 Mix Pro | 10,000 |
| SolarFlow 2400 AC, 2400 AC+, 2400 Pro, 1600 AC+, 800 series, and the add-on batteries | 6,000 |

**Example.** €4,000 for a battery of 8 kWh rated for 10,000 cycles: 4,000 ÷ (8 × 10,000 × 0.85) = €0.059 per kWh. The same with 6,000 cycles: €0.098 per kWh.

- **Your own figure:** *Rated cycles* on the *Economics* tab overrides the model's; 0 keeps the model's. The attribute `cycles_from` says which is used (`setting`, `model`, or `default` for a model without its own figure: 6,000).
- **The usable capacity** is the measured one once a full discharge has been measured, else the nominal.
- **A cluster** weighs the rated cycles of its batteries by their capacity, unless it has *Rated cycles* of its own.
- Rated cycles are a ceiling under test conditions; a battery that sits full in summer heat or cycles at full power wears faster. Calendar life (about 15 years) can come first when the battery cycles less than once a day.

<a id="how-much-went-into-the-battery-from-the-grid-and-how-much-from-the-sun"></a>

### How much went into the battery from the grid, and how much from the sun?

***Grid to battery* and *PV to battery*, per day, yesterday, this month and since the start.** *PV to battery* is every kWh the battery took while the house sent energy to the grid, whatever made it: panels on the device, an inverter of your own or one of another brand. The *Energy flows* table on *Economics* shows both per period; Home Assistant's statistics give them per week and month.

<a id="why-may-minimum-margin-be-0"></a>

### Why may *Minimum margin* be 0?

**Because the wear is already counted.** The day plan only cycles when selling brings more than buying after the loss on the way and *Wear cost*; *Minimum margin* comes on top of that, as a safety for prices that turn out different. At 0 every cycle that covers its loss and wear is made. *Round trip margin* shows both: `break_even` includes the wear, `hurdle` adds *Minimum margin*.

<a id="what-are-stored-energy-cost-and-break-even-price"></a>

### What are *Stored energy cost* and `break_even_price`?

**What a kWh in the battery cost, and from which import price on discharging it brings something.** A battery filled with solar at a low export value has a low stored cost, so discharging it pays from a low import price on; a battery filled from the grid in an expensive quarter needs a higher one. `break_even_price` needs a Price Control: it counts its discharge efficiency and wear.

---

<a id="clusters"></a>

## 🔋 Clusters

<a id="a-second-home-battery-behind-the-same-meter"></a>

### A second home battery behind the same meter

**Let one steer at a time.** This integration steers on the grid meter and does not see what another battery does, for example one of a solar inverter. When both react to the same grid reading they work against each other. An automation that keeps the Zendure battery in `standby` while the other battery has charge, and switches it to `smart_matching` once that one is empty, is a simple way. For a reserve against a power cut, look at *Lower SOC limit*.

A second Zendure battery belongs in a [battery cluster](cluster.md) instead: one controller then shares the grid over both.

<a id="how-do-i-limit-relay-switches-in-a-cluster"></a>

### How do I limit relay switches in a cluster?

Only the primary keeps its relay closed at 30 W; the relay of another battery opens whenever it has no share. Two settings of the cluster make the others start less often: a higher *Concentrate below*, so the primary works alone up to a higher demand, and a longer *Start after*, so they join only for a demand that lasts. Leave *Keep converter ready* on. Change one setting at a time and compare *Relay switches* over a few days.

<a id="only-one-battery-of-my-cluster-runs"></a>

### Only one battery of my cluster runs

**This is normal at a low demand.** Below *Concentrate below* the primary works alone; the others come in once the demand has lasted the cluster's *Start after*, and only when they have room in that direction (a full battery does not charge). The status then reads `concentrated`. Its attribute `batteries` shows what the cluster orders: the primary steers itself and reads `own loop`, its power is `primary_power`. See [Battery cluster](cluster.md#reading-the-status).

<a id="the-other-batteries-start-on-every-short-peak"></a>

### The other batteries start on every short peak

**Only with *Concentrate below* at 0.** The cluster holds the other batteries back on a short peak until the demand has stayed above *Concentrate below* for the cluster's *Start after*. At 0 every demand is above it all the time, so there is nothing to count from: the others come in on a kettle and deliver when it is already off.

What you do: set *Concentrate below* back to 300 W, the default. See [Battery cluster](cluster.md).

<a id="does-a-cluster-need-a-price-control-of-its-own"></a>

### Does a cluster need a Price Control of its own?

**Only if you want a day plan for the group.** Without one a Virtual cluster follows your battery (*Operation mode* `follow_source`): the copies run what your battery runs, also what your battery's Price Control or your own planner chose. A battery cluster without one runs the mode you set on the cluster; a Price Control of a battery in the group pauses (`paused`), since the cluster steers.

For a day plan for the group, choose **Add integration → Zendure RestAPI → Price control** and pick the cluster instead of a battery. It is an entry of its own, listed next to the Price Control of your battery; with a Price Control already there it is named after the cluster, such as *Price Control (Virtual cluster)*. Its device is linked under the cluster: the device page reads *Connected via* the cluster, and the cluster's device page lists it. Its losses, *Expected house load*, wear and tariff are its own entities: set them for the group as a whole, the house load for the whole house. It writes the cluster's *Operation mode*; a Virtual cluster then leaves `follow_source`, and returns to it when you switch that Price Control off. Your battery and its own Price Control are not touched. A notification offers *Rebuild dashboard* for the *Price Control* tab on the cluster dashboard. The cluster's *SOC protection* `price_control` waits for the cheapest period within 6 hours of this Price Control; without one it charges at once. See [For a battery cluster or a Virtual cluster](price_control.md#for-a-battery-cluster-or-a-virtual-cluster).

### The Virtual cluster shows a large demand while the house uses little

**Read the time of the attribute.** The *Status* of a cluster is written when its status, its primary or a battery's role or limit changes, so its attributes can be minutes old. The live figures are the *Controller status* of each copy and the virtual P1 sensors. A Virtual cluster writes nothing to your battery. See [Virtual cluster](virtual_cluster.md).

---

<a id="before-you-open-an-issue"></a>

## 🐞 Before you open an issue

1. Note the version: *Controller status*, attribute `integration_version`.
2. Download the diagnostics from the device page, within 15 minutes of the problem: since v1.10.3 they hold the last 15 minutes of the control (see [What does the diagnostics download contain?](#what-does-the-diagnostics-download-contain)). For a cluster, download them from the cluster too; for Price Control, from Price Control or from the battery it steers.
3. Only for a problem that needs longer: turn on debug logging (see [Debug logging](../README2.md#debug-logging)) and *Trace recording* on the battery, and reproduce the problem. The trace is written to the folder `zendure_restapi` in the Home Assistant configuration directory.
4. Open an [issue](https://github.com/windsurf/hassio-zendure-restapi/issues) with what you saw, what you expected and the diagnostics, and the trace if you made one.

<a id="what-does-the-diagnostics-download-contain"></a>

### What does the diagnostics download contain?

**What the device reports, what was measured, and the last 15 minutes of the control** (v1.10.3). The battery's download holds the version, the settings, firmware and packs, the keys without an entity, restarts, the last report, the meters and the measured diagnostics; the controller status with its reason; `recent_trace`, one row per meter sample over the last 15 minutes with the columns of a trace file, kept in memory also when *Trace recording* is off; and, when a Price Control steers the battery, its status, settings and plan. A battery cluster and a Virtual cluster hold their status, their readings and their own `recent_trace`, one row per decision. Serial numbers, IP addresses and the trace file name are left out. Not in it: the log, and anything older than 15 minutes or from before a restart.

---

> **Disclaimer:** Not affiliated with or endorsed by Zendure. Provided as-is, without warranty. Use at your own risk.

Licence: Apache 2.0 since v1.7.0; v1.6.x and earlier under MIT — see [LICENSE](../LICENSE) and [NOTICE](../NOTICE).
