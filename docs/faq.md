# ❓ FAQ & Troubleshooting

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
| The relay clicks | ✅ usually | [The relay](#the-relay-clicks) |
| `Blocked: no valid meter reading` | ⚠️ no | [The meter](#the-battery-stops-no-valid-meter-reading) |
| The battery does not start at all | ⚠️ no | [Three checks](#the-battery-does-not-start-at-all) |
| *Lost writes* keeps rising | ⚠️ no | [Lost writes](#lost-writes-keeps-rising) |
| Most cards are missing from the dashboard | ⚠️ no | [Entity IDs](#the-dashboard-misses-most-cards-after-a-fresh-installation) |
| A notification in Home Assistant | 🔔 | [Notifications](#notifications) |
| Price Control does nothing | 💶 | [Its status](#price-control-does-nothing) |
| Only one battery of the cluster runs | 🔋 yes, at a low demand | [Clusters](#only-one-battery-of-my-cluster-runs) |
| The other batteries of the cluster start on every short peak | 🔋 only with *Concentrate below* at 0 | [Peaks](#the-other-batteries-start-on-every-short-peak) |

**Sections:** ✅ [This is normal](#this-is-normal) · 🛠️ [Something is wrong](#something-is-wrong) · 🔔 [Notifications](#notifications) · 💶 [Price Control](#price-control) · 🔋 [Clusters](#clusters) · 🐞 [Before you open an issue](#before-you-open-an-issue)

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

**This is normal.** A running discharge goes up for a rise only after *Raise after*. With Price Control and *Net metering* off, that is 60 s; with *Net metering* on, 15 s; without Price Control, what you set. The battery takes 2 to 3 seconds to follow a lower limit, so following a peak of a few seconds sends battery energy to the grid as soon as the peak ends. Without net metering that export is sold for far less than the import it replaced. A lower demand is followed at once. See [Raise after](controller.md#raise-after).

### A short peak while charging does not turn the battery to discharging

**This is normal.** At the floor a turn from charging to discharging waits *Raise after*, as long as discharging would wait to go up anyway. A shorter peak is over before the battery would deliver, and charging goes on without a turn. A turn to charging comes after 3 s of surplus, except in the 6 s after the battery lowered its own discharge limit by 200 W or more: that export is its own ramp-down, not a surplus.

<a id="settling-meter-quiet-for-x-s-limits-kept"></a><a id="holding-meter-quiet-for-x-s-limits-kept"></a>

### Settling: meter quiet for x s: limits kept

**This is normal** for a few seconds. The meter gave no new reading for a moment: a read that is still running, or a short gap. The battery keeps its limit and nothing is written; it needs 4 to 5 s to follow a new limit anyway, so a write now would only land after the meter is back. Once the meter answers, the control follows it at once. On a cluster every battery keeps its limit meanwhile (v1.9.13). A gap that lasts longer goes on to the floor below.

<a id="settling-no-valid-meter-reading-for-x-of-30-s"></a>

### Settling: no valid meter reading for x of 30 s

**This is normal** for a short gap. The meter the battery steers on had no valid reading for a moment, for example a Zendure P1 meter that restarts. After the quiet time above, a running battery holds 30 W with the relay closed for up to 30 seconds and follows the meter again on its first reading. After 30 seconds without a reading both limits go to 0, and the status reads *no valid meter reading for … s*.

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

### The battery is full and the surplus goes to the grid

**This is normal.** At full the device stops accepting charge and the relay opens; the surplus goes to the grid until a demand starts the battery again. The status reads `charging blocked: battery full`. Whether to fill the battery from the grid earlier in the day is the day plan's choice, see [Price control](price_control.md).

### The status says secondary on one of my batteries

**This is normal** in a battery cluster. A secondary holds the limit the cluster gives it and writes nothing of its own; without an order it stays at 0 W. See [Battery cluster](cluster.md).

---

<a id="something-is-wrong"></a>

## 🛠️ Something is wrong

<a id="the-battery-stops-no-valid-meter-reading"></a>

### The battery stops: "no valid meter reading"

**The battery cannot see the grid.** It does not steer on a guess.

What you see: status `Blocked`, reason `no valid meter reading`, both limits 0.

What you do:
1. Check the meter on its own device page: is *Grid power total* (Zendure P1) or *Power* (external meter) updating?
2. With an external meter, check its *Status* and the attribute `update_interval`.
3. Look at *Meter source*: `auto` falls back from the external meter to the Zendure meter after 5 seconds without a reading; `zendure` and `external` use their one meter only.
4. After a restart of the meter the battery picks up again on its own at the first valid reading.

Why: a reading older than 60 seconds, missing, not a number, or beyond the 17.25 kW of a 3×25 A connection counts as no reading. A running battery first holds 30 W for up to 30 seconds; after that it stops. See [An external P1 meter](../README2.md#an-external-p1-meter).

<a id="the-battery-does-not-start-at-all"></a>

### The battery does not start at all

**Check three things, in this order.**

1. *Operation mode*: `standby` and `manual` do not follow the meter. Choose `smart_matching`, or let Price Control set the mode.
2. *Controller status*: the reason says what it waits for, such as *Start after* counting, a stop limit, or the SOC limits.
3. The SOC limits: a battery at its lower limit does not discharge its pack (a battery with its own panels still passes their solar to the house, see [Solar at the SOC bounds](controller.md#solar-at-the-soc-bounds)), at its upper limit does not charge.

<a id="lost-writes-keeps-rising"></a>

### *Lost writes* keeps rising

**A few per day are normal; a steady rise is not.** *Lost writes* counts limit writes the device's report does not show 3 seconds or more after the write.

What you do:
1. Check for a second controller: the Zendure app on an energy plan of its own, or another automation that writes to the battery.
2. Look at the attribute `by_gap`: losses in `under_1_3_s` mean writes came too fast after each other.
3. Turn on debug logging and *Trace recording* for an hour, and attach both to an issue.

### The battery charges from the grid after a firmware upgrade

**The battery came back with a limit it had stored itself.** After an upgrade it runs the limits it last stored in flash, not the ones it had a minute before.

What you do:
1. Choose the operation mode again. Choosing `standby` while it is already selected sends the standby command again and stops the stored limit.
2. Check in the Zendure app that *Add to HEMS* is off and the energy plan is on *Custom Mode*; updates have switched these back before.

See [What happens with a Zendure firmware upgrade](../README2.md#what-happens-with-a-zendure-firmware-upgrade).

### Energy charged and discharged do not match the Energy dashboard of the Zendure app

**They measure on different sides.** This integration counts on the AC side, the side the meter is on, so the conversion loss shows as the gap between the grid figures and the battery figures. Totals persist across restarts. See [The Energy dashboard](../README2.md#the-energy-dashboard).

<a id="the-dashboard-misses-most-cards-after-a-fresh-installation"></a>

### The dashboard misses most cards after a fresh installation

Compare the entity ID of *Controller status* with that of *Data ready* on the battery's device page. If one starts with the name of an area and the other does not, see *Missing cards or Entity not found* in README2: give all entities of the battery the same start, then tick *Rebuild dashboard* under **Configure**.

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

### "… reports every … s"

**The meter is too slow to steer on.** The control loops accept a grid reading for 5 seconds.

What you do: read the meter over IP where this integration can (HomeWizard, YouLess, EcoTracker, Shelly Pro 3EM), or steer on the Zendure meter with *Meter source*.

### "… restarted holding a limit" or "… keeps a limit in standby"

**The battery runs a limit in standby.** After a restart it came back with limits it stored itself, or something else set a limit while *Operation mode* is standby.

What you do: to stop the battery, choose `standby` again or another *Operation mode* yourself. The button under the notification only hides it: nothing is written to the battery, and the notification stays away for as long as the battery stays in standby on that Home Assistant, after a restart too. Leaving standby ends the ignore. If the limit comes back, something else is steering. A second Home Assistant on the same battery, such as a test installation next to your own, counts as something else: there, use the button to hide the notification and leave the battery to the other one.

### "… reports new properties"

**Usually after a firmware upgrade.** The device reports keys this version has no entity for yet. Download the diagnostics (device page → *Download diagnostics*) and attach them to an issue. See [Reporting an unsupported property](../README2.md#reporting-an-unsupported-property).

---

<a id="price-control"></a>

## 💶 Price Control

<a id="price-control-does-nothing"></a>

### Price Control does nothing

**Look at its *Status* first.**

> 💡 The *Price Control* tab of the battery dashboard shows the status, the decision and the day plan together.

| Status | What it means | What you do |
|---|---|---|
| `off` | the switch *Price Control* is off | switch it on |
| `paused` | the battery takes part in a cluster; the cluster's own Price Control steers | set up Price Control on the cluster instead |
| `no_price` | the price sensor has no price list | choose a sensor with a list of prices, see [Price control](price_control.md) |
| `no_plan` | the battery reports no state of charge yet | wait for the battery; check that it is online |

See [When the day plan does not plan](price_control.md#when-the-day-plan-does-not-plan).

### The day plan does not charge or discharge today

**It found no margin.** The plan charges and discharges only where the difference between the prices pays for the conversion loss, the wear and *Minimum margin*. On a day with a small spread it keeps the battery in the in-between mode. See [How the day plan decides](price_control.md#how-the-day-plan-decides).

### Should I turn *Net metering* on or off?

**Set it to your contract.** With net metering an exported kWh is worth the import price; without it, the export price. The setting changes the day plan, and it sets *Raise after*: 15 s with net metering, 60 s without. See [Net metering and the export price](price_control.md#net-metering-and-the-export-price).

---

<a id="clusters"></a>

## 🔋 Clusters

<a id="only-one-battery-of-my-cluster-runs"></a>

### Only one battery of my cluster runs

**This is normal at a low demand.** Below *Concentrate below* the primary works alone; the others come in once the demand has lasted the cluster's *Start after*. See [Battery cluster](cluster.md).

<a id="the-other-batteries-start-on-every-short-peak"></a>

### The other batteries start on every short peak

**Only with *Concentrate below* at 0.** The cluster holds the other batteries back on a short peak until the demand has stayed above *Concentrate below* for the cluster's *Start after*. At 0 every demand is above it all the time, so there is nothing to count from: the others come in on a kettle and deliver when it is already off.

What you do: set *Concentrate below* back to 300 W, the default. See [Battery cluster](cluster.md).

### The Virtual cluster shows a large demand while the house uses little

**Read the time of the attribute.** The *Status* of a cluster is written when its status, its primary or a battery's role or limit changes, so its attributes can be minutes old. The live figures are the *Controller status* of each copy and the virtual P1 sensors. A Virtual cluster writes nothing to your battery. See [Virtual cluster](virtual_cluster.md).

---

<a id="before-you-open-an-issue"></a>

## 🐞 Before you open an issue

1. Note the version: *Controller status*, attribute `integration_version`.
2. Download the diagnostics from the device page.
3. Turn on debug logging (see [Debug logging](../README2.md#debug-logging)) and *Trace recording* on the battery, and reproduce the problem. The trace is written to the folder `zendure_restapi` in the Home Assistant configuration directory.
4. Open an [issue](https://github.com/windsurf/hassio-zendure-restapi/issues) with what you saw, what you expected, the diagnostics and the trace.

---

> **Disclaimer:** Not affiliated with or endorsed by Zendure. Provided as-is, without warranty. Use at your own risk.

Licence: Apache 2.0 since v1.7.0; v1.6.x and earlier under MIT — see [LICENSE](../LICENSE) and [NOTICE](../NOTICE).
