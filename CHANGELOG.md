# Zendure RestAPI – Changelog

*Part of the [technical reference](README2.md). The short version is in the [README](README.md).*

Recent releases are listed in full. Earlier ones are grouped by minor version, keeping the findings and the fixes that changed behaviour and dropping the housekeeping.

## v1.10.4 — Measure and show: why the battery cycles, and what it is worth

**No change to how the battery is controlled.** What is new reads, shows and counts; nothing is controlled differently, and Price Control keeps planning with its own settings.

- **Round trip margin:** a new sensor on Price Control (a battery, a battery cluster and a Virtual cluster) shows, per kWh out of the battery, how far the next round trip in the day plan lies above its break-even: what selling must bring in above the cost of buying to pay for the loss on the way in and out and for the wear. Its attributes give the break-even, the hurdle with *Minimum margin*, the next round trip with its times and prices, the best spread over the prices ahead to the house and to the grid (buying before selling, with both times), the raw spread, and the same figures with the round trip the battery measured over whole cycles (before a whole cycle, its converter alone). With *Day plan with solar*, a charge followed by following the meter while the battery covers the house is treated as a round trip. The figures are grouped in the attributes, because Home Assistant rounds a bare number to two decimals, and the *Price Control* tab shows them as two tables. Without a round trip in the plan, the state is that of the best spread, so a negative figure says why the battery waits. It uses the settings of Price Control, whether or not Price Control controls the battery or cluster. See [Round trip margin](docs/price_control.md#round-trip-margin).
- **The reason in one sentence:** *Price Control Status* has an attribute `explanation`, for example `Waiting: the best round trip ahead stays EUR 0.012 per kWh below break-even.`; the *Price Control* tab shows it under the status.
- **Grid cost:** on a battery, a battery cluster and a Virtual cluster, what the house paid the grid: import at the import price minus export at the export value, from the same samples as the economics figures, since the start, with today, yesterday and this month as attributes, and per period `without_battery`: what the grid would have cost without the battery. The *Result* table on *Economics* has two more rows: *Grid cost* and *Without the battery*. On a battery cluster the grid is counted once. *Reset economics* starts it afresh along with the rest. See [Economics](docs/economics.md#grid-cost).
- **Round trip efficiency AC with what it is made of:** the cycles, kWh in and out, the DC round trip, the converter alone in each direction and both together, and the power bands those were measured in; a battery cluster and a Virtual cluster have it too, over the cycles of their batteries or copies. *Per kWh* on *Economics* shows it.
- **Reading the figures:** a new section of the FAQ says, per figure, which question it answers, what to do with it and what it is not: the margins, the efficiencies, *Grid cost*, *Economic efficiency* and *Stored energy cost*, with a table from question to figure; the README links to it. Among the advice: when `measured` in *Round trip margin* keeps coming out below `with_settings`, lower *Charge efficiency* and *Discharge efficiency* towards the square root of the measured round trip. The `basis` of *Round trip margin* and *Grid cost* says in one sentence what the figure is; the formulas are in the docs ([FAQ](docs/faq.md#reading-the-figures)).
- **What Expected margin is made of:** its attributes show revenue, cost, wear and the value of the energy left over, the kWh per flow and the full cycles, with the names *Realized margin* uses, so plan and measurement can be read side by side.
- **Payback:** set *Investment* (what the battery and its installation cost) on the *Economics* tab, and *Payback* shows the years until the battery has earned it back, from the first full day of economics figures or the first whole round trip (settling over 30 days), with what has been earned so far and a wear cost per kWh as advice (not set for you): the investment divided by usable capacity × rated cycles × 0.85, with *Rated cycles* per model (10,000 for the Mix series, 6,000 for the others) or your own; *Wear cost advice* shows it as a figure of its own, before *Payback*. On a battery, a battery cluster and a Virtual cluster.
- **Temperature and Import/export pricing:** *History* has two charts over 24 hours next to charging and discharging: the enclosure and pack temperature, and the import and export price (with a Price Control). A battery cluster has both, with the temperatures of each battery in a battery's colours, named after the battery when more than one battery reports, and the prices of its own Price Control; a Virtual cluster has the prices.
- **More trends on Economics:** a group *Grid and payback* (*Grid cost*, *Wear cost advice*, *Payback*) and *Round trip efficiency AC* under *Overall*, each with a week's trend.
- **Overall instead of Since start:** the last column of the *Economics* tables and the trend groups say *Overall* and *Energy overall*.
- **Figures without waiting:** *Economic efficiency* and *Discharge value* show as soon as energy has gone both ways (previously after 1 kWh each way), and settle as the economics figures grow.
- **FAQ:** how much went into the battery from the grid and from the sun, why *Minimum margin* may be 0, and what to do with a limit left by another controller.
- **Times to the minute:** the times of the day plan in the attributes (*Price Control Plan* and *Round trip margin*) show the minute; the plan's first period started at the moment the plan was made, with seconds and microseconds.
- **Without net metering:** the docs advise `smart_discharge_only` as *Expensive price mode* and `smart_matching` in between: a kWh to the grid then earns about the spot price, while a kWh to the house saves the import price ([Price control](docs/price_control.md#without-net-metering-cover-the-house-rather-than-sell), [FAQ](docs/faq.md#should-i-turn-net-metering-on-or-off), [The first hour](docs/first_hour.md#advice-per-contract)). The preset when turning *Net metering* off is unchanged.

**Fixed**

- **An older version in between lost parts of the measurements.** A version that did not know a part of the stored measurements (the efficiency per power, the house and usage profiles, the control cost, the economics figures) read the file, left that part out and wrote it back; once the newer version returned, that part started again without a word. Parts a version does not know are now written back unchanged, and a part that is missing at the start is named once in the log.

**After updating**

*Rebuild dashboard* on the battery and on a cluster for *Round trip margin*, the reason under the status, and the two rows in *Result*. Without it the old tabs stay and work as before. Economics figures that started before this version start *Grid cost* on the day of the update; *Without the battery* stays empty for a period it does not cover in full.

## v1.10.3 — Support: one download says what happened

**No change to how the battery is controlled.** What is new reads, shows and counts; nothing is controlled differently.

- **The last 15 minutes in the diagnostics:** every battery, battery cluster and Virtual cluster keeps the last 15 minutes of its trace in memory, whether or not *Trace recording* is on (one row per meter sample, or per decision of a cluster; about 135 kB per battery). *Download diagnostics* adds them as `recent_trace`, with the columns of a trace file and one CSV line per row. A battery's download also holds its controller status and, when a Price Control controls it, that Price Control's status, settings and plan; a cluster's download holds the Price Control of the cluster. The trace file name, which ends in part of the serial number, is left out.
- **Price Control has a download of its own:** previously *Download diagnostics* on a Price Control entry failed.
- **The cluster status shows the primary as it works:** in the attribute `batteries` the primary reads direction `own loop` (it controls itself; its limit stays 0, as the cluster gives it none), and the new attribute `primary_power` shows what it delivers. The power alone does not write a new state, so the database gets no extra rows.
- **Negative prices:** the day plan is tested on a negative import price (it charges, and a full battery first makes room) and a negative export value (nothing to the grid); a worked example in [Price control](docs/price_control.md#peaks-negative-prices-and-the-sun), checked by a test.
- **Model reports:** README2 lists the models a report helps most (*Wanted*); the *New model report* form asks for 15 minutes of `smart_matching` and the download, and what was tested. *Apply profile* links to the form for a model that is not measured.
- **The Economics tab as tables:** on a battery, a battery cluster and a Virtual cluster the economics figures show as three tables instead of tiles and bar charts: *Result* (*Battery benefit* and its four parts: avoided grid cost and feed-in revenue as gains, grid charging and PV opportunity cost as costs; and the same with the stored energy at cost), *Energy flows* (the four flows, and the stock in the economics figures) and *Per kWh* (stored energy cost now, average import price today, break-even price now, discharge value and economic efficiency since the start), each for today, yesterday and since the start. Every cell carries its unit (currency sign, kWh, per kWh) and the last column is since the start. *Control and prices* shows *Relay cost*, *Cost price* and *Control cost* with a week's trend; under the tables, as on *Profiling*, tiles with a week's trend in three groups: *Margins* (*Expected margin*, *Realized margin*, *Battery benefit*, also on a cluster), *Since start* and *Energy since start*. The flows, *Battery benefit* and *Economic efficiency* of a cluster carry `since`, and the flows today, yesterday and this month as attributes, as a battery's do.
- **The result of a cluster's Price Control:** *Realized margin* measured one battery and was always unavailable on a Price Control of a battery cluster or a Virtual cluster. It now adds up the batteries taking part or the copies, each at the prices of the cluster's Price Control, and *Plan and result* on the cluster's *Price Control* tab shows *Expected margin*, *Realized margin* and the cluster's *Battery benefit*, as on a battery.
- **Status and Trace recording next to the mode:** the first tab of the battery shows *Trace recording* next to *Controller status*; the *Cluster* tab of a battery cluster and a Virtual cluster shows the cluster's *Controller status* and *Trace recording* next to *Operation mode*, so the tabs read alike.
- **Documentation:** the FAQ puts the download first, with a new question *What does the diagnostics download contain?*; *Reading the status* on the cluster page explains `batteries`, `primary_power` and `concentrate_below`.

**Fixed**

- **Day plan with solar held up Home Assistant for seconds every 15 minutes.** An energy platform can return its whole history with the forecast; Solcast keeps up to two years by default. Every 15 minutes, and on every change of a Price Control setting, every slot of that history was spread over every 15-minute slot of the plan, in the event loop: 6 to 13 s per Price Control with a two-day plan. Meanwhile no meter reading was handled, the dashboard lagged, and with two such Price Controls the battery and the P1 meter timed out (`timeout after 8s on /properties/report`). Now only the slots from the start of yesterday on are kept, they are read and spread outside the event loop, and each 15-minute slot looks only at the slots that can overlap it: milliseconds. The plan is the same.
- **Wide lists in the changelog and the docs.** An empty line between two items made GitHub space out the whole list (v1.6.10, v1.7.5, v1.8.2 and the Virtual cluster's test plan); every list is tight again, and a test keeps it so.
- **A cluster showed a yesterday of zeros after Reset economics.** A period none of its batteries has yet is now empty (–), as on a battery, instead of €0.00 and 0.00 kWh.
- **The periods of a cluster's figures stood still.** A figure of a battery cluster or a Virtual cluster was written only when its value changed: a flow that did not change after midnight kept yesterday's amount as today, and *Control cost* of a cluster kept its day and relay closes while its value stayed 0. Its attributes are now written once a minute when they changed.

**Changed**

- **Relay cost and Cost price on a cluster:** a battery cluster and a Virtual cluster used values of a battery that they did not show. Both now have *Relay cost* and *Cost price* of their own, on their *Economics* tab. A battery taking part uses the cluster's values, and the prices of the cluster's Price Control when it has none of its own; it gets its own back when it leaves. The copies of a Virtual cluster and its economics figures use the cluster's values and its Price Control's prices; the copies no longer use a snapshot of your battery taken at start. The first start takes the values once: a battery cluster from the battery first in line for primary, a Virtual cluster from your real battery, with a line in the log. *Apply profile* sets *Cost price* on the cluster instead of on each battery.
- **Amounts run since their start, with the currency sign:** *Battery benefit*, *Realized margin*, *Control cost* and the four balances of a battery and a cluster are monetary totals since their start, with today, yesterday and this month as attributes, and *Relay cost* is a monetary number: Home Assistant shows the currency sign, and its statistics make the bars per day, week and month. *Battery benefit since start* is now *Battery benefit* and takes the entity id of today's *Battery benefit*, which is removed with its history and statistics; *Realized margin* and *Control cost* start their total with yesterday. *Reset economics* starts *Battery benefit*, *Realized margin* and *Control cost* afresh, leaving out what today had before the reset, and clears the history and statistics of the economics figures and of *Expected margin* and *Realized margin*, so every trend starts at the reset. Home Assistant may ask once to fix the statistics of *Realized margin* and *Control cost* under *Developer tools → Statistics*. A price per kWh keeps its unit.
- **The cluster's Status is now Controller status**, as on a battery. An existing `sensor.battery_cluster_status` or `sensor.virtual_cluster_status` moves once to `…_controller_status`, history included; an id you renamed yourself stays. An automation or template that reads the old id needs the new one; the log names both.
- The cluster status attribute `concentrated` is now `concentrate_below`: it is the switch of *Concentrate below*, not the status `concentrated`. An automation or template that reads the attribute needs the new name.
- **No buttons on the devices:** *Reset economics* (battery and Virtual cluster), *Reset* and *Rebuild dashboard* (Virtual cluster) and *Rebuild dashboard* (battery cluster) are ticks under *Configure* only, where they already were or are now, with the lightest step first; a step that cannot be undone is not one press away. The buttons are removed from the entity registry at the first start; an automation that pressed one needs another way.
- **Documented:** what each step under *Configure* does, on a battery, a battery cluster and a Virtual cluster, and why *Battery benefit* is high right after *Reset economics* ([FAQ](docs/faq.md#what-do-the-reset-buttons-do)).

**After updating**

*Rebuild dashboard* on the battery and on a cluster for the new *Economics* tab, on a cluster with *Relay cost* and *Cost price*. Without it the old tab stays, and works as before. Check *Relay cost* and *Cost price* on a cluster once: the log says where they were taken from.

---

## v1.10.2 — The first hour: apply the profile for your contract

**No change to how the battery is controlled.** A profile sets values you can also set by hand.

- **Apply profile** under a battery's **Configure**: three short forms. The country fills in the most common contract and typical prices (as of November 2026; Home Assistant's own country is chosen first); you check how you pay for imported energy (*Dynamic*, *Time of use*, *Fixed*), what exported energy earns (*Net metering*, *Spot*, *Fixed feed-in*, *None*), the prices and an optional *Price sensor*; the last form shows each setting now and after, advice for the *Operation mode* and Price Control, and how well the controller is known on your model. Nothing is stored until it is submitted.
- **What it sets:** *Stop charging below* from the export value compared with the import price (50 W up to at most 100 W; 50 W with net metering), *SOC protection* (`price_control` with a dynamic price, or time of use with a price sensor; else `direct`) and, with a fixed price or time of use, *Cost price*. The operation mode, the maximum powers, the meter, the SoC limits and Price Control are not touched.
- **On a cluster:** the same tick on a battery cluster (the group's stop limit and SOC protection; *Cost price* on each battery) and on a Virtual cluster (your own battery is not touched).
- **The profile** is kept with the settings and shows as the attribute `profile` of *Controller status* (on a cluster, of its status), and as a line in the log. *Reset settings* keeps it as history, marked not applied.
- **Currency:** with the euro the prices are filled in; with another currency, the export value as a share of the import price.
- **Documentation:** a new page [The first hour](docs/first_hour.md); a fourth step in the README's quick start; two FAQ questions.

**After updating**

Nothing to do. Tick *Apply profile* under **Configure** when you want it; until then nothing changes.

---

## v1.10.1 — Economics: what the battery moved and what it was worth

**No change to how the battery is controlled.** What is new only reads and shows.

- **The economics figures on every battery**, with or without Price Control: *Grid to battery*, *PV to battery*, *Battery to home*, *Battery to grid* (kWh since the start), *Battery benefit* (today; yesterday, this month and since the start as attributes), *Economic efficiency*, *Stored energy cost*, *Discharge value*; off by default *Grid export*, *Grid while empty* and the four balances. Prices come from Price Control, otherwise from *Cost price*. *Reset economics* starts the economics figures afresh. See [Economics](docs/economics.md).
- **Dashboard:** the *Economics* tab gets the economics figures and the flows per day, and moves back, after *History* and before *Profiling*: *Battery*, *Price Control*, *History*, *Economics*, *Profiling*, *Settings*, *Device*; a battery cluster gets an *Economics* tab of its own after *History*, and *Energy* on its *Cluster* tab; a Virtual cluster shows the energy of its virtual P1 on its *Cluster* tab.
- **Icons:** a card on the dashboards shows the icon of its entity, so the dashboard and the entity's own page look the same; a card that shows an attribute keeps its own. The state of charge shows how full the battery is. *Raise after* has an icon again (it named one that does not exist), the diagnostics on *Device* and *SOC limit status* get one, and *Real grid power* of the virtual P1 has the icon of *Grid power*. The dashboards no longer write the default placement of a card's controls.
- **The cluster as one battery:** energy charged and discharged, relay switches, lost writes, remaining discharge and charge time, SOC limit status, the four flows, battery benefit, efficiency and stored cost, the batteries added up.
- **The virtual P1** counts *Energy imported* and *Energy exported*, kept across a restart.
- **A Virtual cluster keeps economics figures of its own:** what the copies together charged and discharged against the virtual P1, at the prices of the cluster's own Price Control (with or without net metering), else at *Cost price*; the same flows, *Battery benefit*, *Economic efficiency* and *Stored energy cost* as a battery, kept across a restart, with *Reset economics* under *Configure*. So a test without net metering shows in money next to the real battery.
- **The result per day, week and month:** *Battery benefit since start* on every battery and cluster, a running total that Home Assistant's statistics turn into bars per day, week and month on the *Economics* tab.
- **Solar forecast source** on the *Price Control* tab is chosen on the tile itself, as *Decision* above it is.
- **Plan and result:** the *Price Control* tab shows *Expected margin*, *Realized margin* and *Battery benefit* side by side.
- **Both clusters get an *Economics* tab**, as a battery has: *Control cost*, the economics figures and the result. On a Virtual cluster *Control cost* moves there from *Operation mode*.
- **Both meters in one section** on *Device*: the Zendure P1 meter first, now with message id, report timestamp, meter and protocol type, then the external meter under its own heading. Without a Zendure P1 meter, the external one keeps the section to itself.
- **Price Control under what it controls:** the device of a Price Control is linked under its battery or cluster, so its device page reads *Connected via* that battery or cluster. It stays an entry of its own; its entities and entity ids do not change.
- **The external solar sensor** on the first tab is named after its device and keeps the solar icon.
- **Every pack is a device of its own**, under its battery (*Zendure … Pack 1*, *Pack 2* …), so its entities are named after what they measure (*Voltage*, *State of charge*) and the dashboard shows no *Pack 1* before every name; outside the pack's own section, on *Power flow* of the first tab, its power reads *Pack 1 Power*. The entity ids stay the same. The pack device is linked under its battery without the device link that Home Assistant has deprecated, so the log shows no warning about it.

**Known limitations**

- Energy that was in the battery when the economics figures started is treated as neither gain nor loss.
- With panels on the device and charging from the grid at the same time, the split between grid and solar is an estimate.
- A battery cluster adds up the economics figures of its batteries, each against the same meter: while several charge from solar and the grid at the same time, the grid share can come out too high. A Virtual cluster keeps one set for the group and has no such overlap.
- The bars per day, week and month start the day *Battery benefit since start* first records; there is nothing from before.

**After updating**

Restart Home Assistant and use *Rebuild dashboard* under *Configure* on each battery and each cluster. The economics figures start at the update. The pack entities move to their pack's device and lose *Pack N* from their name; their entity ids, history and automations stay as they are.

---

## v1.10.0 — Use: the dashboard in tabs, a day plan with solar, the whole house load

**No change to how the battery is controlled** unless you choose *Day plan with solar*. The battery is controlled as in v1.9.14.

- **The battery dashboard in seven tabs:** *Battery* (the battery, its operation mode, gauges, *Battery and grid*, power flow and energy), *Economics* (*Control cost*, *Realized margin*, *Relay cost*, *Cost price*), *Price Control*, *History* (four charts), *Profiling* (the reference values, the efficiency per power, the measured efficiency, battery health, control quality and the usage profiles), *Settings* (*Controller settings*, then *Battery settings*: *Meter source*, *SOC protection*, *Trim strength*, *Direction change delay*, *Trace recording*) and *Device* (what the device itself has, and the meters). A tab left without a section is not created.
- **History over 30 days** draws the same series as 24 hours, as averages per hour, instead of the energy per day; the energy counters are on the first tab. A battery cluster does the same, with each battery's state of charge, as a Virtual cluster already did; the energy of each battery is in its section at the end of *History*.
- **Relay cost** and **Cost price** carry the currency Home Assistant is set to.
- **A battery cluster and a Virtual cluster** follow the same layout: *Battery and grid* on the first tab instead of the *Price Control* tab, and a *Settings* tab after *History* with *Controller settings* and *Cluster settings* (*Meter source*, *Copies*, *Load factor*, *SOC protection*, *Trace recording*). A battery's tab in a battery cluster holds its *Battery*, *Settings* and *Device* sections, without the settings that come from the cluster while it takes part. *History* of a cluster ends with a section per battery: its energy and its measurements.
- **Day plan with solar:** a fourth *Decision*. The day plan takes the solar forecast into account per quarter of an hour: the net demand, and between the cheap and the expensive mode a choice between standby and following the meter, so a sunny afternoon fills the battery in the plan without buying from the grid. The forecast comes from the solar sources of the Energy dashboard; *Solar forecast source* can choose Solcast directly when it is installed. *Solar forecast* shows the forecast for today and the accuracy over the last 14 days; the day plan chart shows it as *PV forecast*. Without a forecast, the day plan works as before. Replayed on recorded 15-minute slots: about 14 % lower cost without net metering.
- **The house load** is the grid plus the battery plus the solar power from outside it: the sensor under *Configure*, otherwise the solar sources of the Energy dashboard that are not this integration's own. A battery taking part in a battery cluster includes the other batteries taking part too, so every member keeps the profile of the house. The daytime values of an existing profile build up over two to three weeks.
- **Entity contract:** a test compares every entity, its key, unit and unique id, with the release before, so a renamed entity shows up before a release.
- **Documentation:** the setups users run, with what they reported, in *Tested setups*; the FAQ answers a battery that goes unavailable for a moment, a pack that says discharging while nothing goes to the house, and a second home battery behind the same meter.
- **Docs:** FAQ on charging that pauses while the backup outlet is in use, and on a battery power that swings with a fast meter. The field *Seconds between polls* now says which value fits the battery and which fits the meter.
- **A new Zendure P1 meter or Smart Meter 3CT is read every second** instead of every 10 seconds, so the battery follows the house better. A meter you already have keeps its setting: set *Seconds between polls* to 1 under its **Configure**. The battery stays at 10. Reading every second adds rows to the database of Home Assistant, see [The database](README2.md#the-database).

**Known limitations**

- The solar forecast is used as the source gives it: not corrected by the measured accuracy, and a grey day the source sees as sunny is planned as sunny.
- A battery that does not take part in a cluster measures the house without the other batteries.
- The cluster has no *Economics* or *Profiling* tab yet.

**After updating**

Restart Home Assistant and use *Rebuild dashboard* under *Configure* on each battery and each cluster for the new tabs; edits you made to a dashboard are replaced. Nothing else to do: choosing *Day plan with solar* shows the forecast source and its sensor.

---

## v1.9.14 — Solar at the SOC bounds

- **Solar reaches the house at the lower bound.** A battery with its own PV inputs used to close its output at its lower SOC limit, so its solar charged the pack while the house drew the same power from the grid. Now, while the device reports solar and its own lower limit, the output stays open at what the house asks for; the device delivers no more than the solar and keeps the pack out on its own. Status `passing` (*Passing solar*). A rise in demand is followed at once, without waiting for *Raise after*: a limit above the solar is headroom the device does not use. Between the lower limit and the point where discharging opens again, the output stays a little below the reported solar. If the pack keeps discharging anyway, the pass-through stops for a few minutes.
- **A full battery with solar opens without waiting for *Start after*,** at what the house asks for; what happens to the surplus is still up to the device and your *PV export* setting.
- **Fixed: a small negative pack power reported as a number just under 65536** is now read as the negative number it is.
- **Fixed: false restart warnings and repairs while something else controls the battery.** If an energy manager on the device or in the app controlled the battery while the integration watched it in standby, every change from discharging to charging was mistaken for a restart: a warning in the log and, with a limit above 0, the repair *restarted holding a limit*, again and again. A `smartMode` that drops to 0 now counts as a restart only if the 1 was the integration's own and the integration is controlling the battery.
- **Fixed: false restart warnings when the message counter wraps around.** `messageId` increases with every request, so with several writes between two polls it can wrap from 255 to 0 further than the time between the polls accounts for, and a wrap during a start or a direction change was logged as a restart. A lower `messageId` is now a restart only after a failed poll; without one it is recorded under `message_id_resets` and logged at DEBUG.
- **Fixed: Control cost without the device's AC state.** Firmware that no longer reports `acStatus` gave relay closes, opens, flips and relay cost of 0, and no conversion loss, so *Control cost* was about a third too low without saying so. Now the relay is unknown (`relay_note`: "the device no longer reports its AC state"), and the loss and the time the converter is on are calculated from the battery's AC and DC power. A battery cluster shows the group's relay as unknown when one battery's relay is unknown.
- **Fixed: a notification for fields of newer firmware.** `offGridSurplus`, `acReverse`, `chargeAvailPower`, `dischargeAvailPower`, `derateFlag` and `reset` are now known and no longer raise the notification about new properties.
- **Fixed: a warning about the device info of a Virtual cluster** in the log of newer Home Assistant versions.
- **Documented:** [Solar at the SOC bounds](docs/controller.md#solar-at-the-soc-bounds); the FAQ on the SOC limits and on a restart, how a restart is recognised, and the rows for the SolarFlow 2400 Pro in the supported products and tested setups; what to do when the dashboard is missing cards because entity IDs start with an area name; the tested setups and the PV-IN AC port from the documentation update after v1.8.10.

**Unchanged:** a battery without PV inputs, or whose inputs are not connected, is controlled exactly as in v1.9.13; a battery in a cluster does not pass solar through.

---

## v1.9.13 — A device that does not answer: first nothing, then hold, then give up

- **Entities keep their last values through a missed poll.** A battery or meter that did not answer once made all its entities unavailable until the next poll, which showed as gaps in the history and could trigger automations. Now they keep their last values for two polls plus a second, at least 60 s; only a device that stays silent longer becomes unavailable, once. The controller status counts the failed polls as `missed_polls` (today) and `missed_polls_total`; the diagnostics include both.
- **A cluster battery keeps its role through a missed poll.** A battery that missed one poll was put in standby at once, and if it was the primary another battery took over, with a relay switch on both. Now a battery that does not answer keeps its role and its limit for two polls plus 3 s (23 s at the default poll of 10 s) and is not made primary in the meantime. After that it drops out as before. *Control cost* counts these periods as `member_quiet`.
- **A quiet meter no longer stops the cluster's secondaries at once.** Without a meter reading the cluster went to `meter_stale` straight away. Now it keeps every battery's limit for the meter's quiet time, with the new status `holding` (shown as *Settling*, as on a single battery) and the reason *meter quiet for x s: limits kept*, as a single battery has done since v1.9.12. A longer gap leads to a stop, as before.
- **A reading that is not a number is treated as no reading.** A meter value of `NaN` or infinity is now treated as a missing reading and handled like a quiet meter, instead of passing the range check.
- **Documented:** the three stages per source, their limits, the counters and what the external meter does in [When a device does not answer](docs/controller.md#when-a-device-does-not-answer), and a FAQ entry ([An entity goes unavailable for a moment](docs/faq.md#an-entity-goes-unavailable-for-a-moment)).

**Unchanged:** a single battery is controlled as in v1.9.12, apart from a reading that is not a number; the timings of the floor and the stop, the fallback of `auto` to the Zendure meter after 5 s, and a fixed *external* meter that accepts a telegram for up to 60 s.

---

## v1.9.12 — A quiet meter: first nothing, then the floor; no false restart warning

- **A quiet meter writes nothing first.** A Zendure P1 meter read every second can hang for a few seconds: a read that is still running, or one that hangs until the request timeout, leaves its last value in place while the poll has not failed yet. Previously that value was used for up to 60 s, so the controller could act on a reading that was seconds old. Now a reading older than two of the meter's polls plus a second (3 s at one poll a second) is treated as no reading, and without a reading the controller first sends nothing for another 2 s: the battery keeps its limit, as it does anyway for the 4 to 5 s it needs to follow a new one. Then, as before, charging or discharging that is running holds the 30 W floor, and after 30 s both limits go to 0. All of this counts from the last valid reading, so the status *no valid meter reading for x of 30 s* now shows the real time. Status during the quiet time: *meter quiet for x s: limits kept*; *Control cost* counts those periods as `meter_quiet`, and only the floor and the stop as `meter_holds` and `meter_out_s`. Replayed on recorded days with meter outages of 3 to 60 s added: the same number of relay closes, a little less grid exchange, and fewer writes for outages of a few seconds; without outages, the result was identical. With *Keep converter ready* off, the battery now stops after the quiet time instead of at once.
- **Fixed: the *Raise after* wait ends with its discharge.** If discharging ended some other way than by the demand falling back, such as the battery becoming empty at its SOC limit, standby or the fail-safe, the *Raise after* wait remained. While charging, the status then read *discharge holds at 30 W: demand higher for 3148 of 15 s*, and the first rise of the next discharge was followed at once, because its wait had long expired. A discharge limit of 0 that the integration sent, or a cycle with nothing running, now ends the wait; a direction change to discharging at the floor keeps the wait it started.
- **Fixed: a false *restarted (messageId)* warning while the integration controls the battery.** A battery renumbers its reports about once a day without a restart; that was recognised only if every control key stayed the same. While the controller follows the house, the running limit changes every few seconds, so a renumbering between two such reports was recorded as a restart. As long as the direction stays the same, the limits no longer count for this check; a restart is still recognised by a gap in the reports, another mode, smartMode dropping, or both limits at 0.
- **Fixed: a false *restarted (smartMode)* warning.** On a start from standstill, the integration sends smartMode 1. A report fetched within 3 s of that write keeps the value the integration sent, so the loops do not read the start as nothing running. A device that applies the write later than 3 s, such as a battery with an echo of 5 s or a Virtual cluster copy with an *Extra response time* of 3 s, still shows its real smartMode 0 in the next report. The restart check took that as smartMode falling from 1 to 0 and recorded a restart that never happened. It now reads every report as the device sent it; the loops keep the value the integration sent, as before. A real restart is still recognised: the device reports 1 and later 0 without the integration sending 0, messageId starts again, or the reports stop for a while.
- **Clusters, documented:** with *Concentrate below* at 0 there is no threshold for the hold on a short peak to count from, so the secondaries are not held back on a peak ([Battery cluster](docs/cluster.md), [FAQ](docs/faq.md#the-other-batteries-start-on-every-short-peak)).

---

## v1.9.11 — Documentation: a FAQ, two pages of their own, the changelog apart

**No change to how the battery is controlled.** The code is that of v1.9.10.

- **FAQ & Troubleshooting** ([docs/faq.md](docs/faq.md)): starts from what you see, a status text, a notification or a number, and says first whether it is normal, then what to do and why.
- **Pages of their own:** [Price control](docs/price_control.md) and [How the controller works](docs/controller.md). Every heading that moved keeps its link in the technical reference, so links from elsewhere still work.
- **The changelog** is this file; **the tests** are described in [tests/README.md](tests/README.md).
- **New:** [CONTRIBUTING.md](CONTRIBUTING.md), [PRIVACY.md](PRIVACY.md) and [SECURITY.md](SECURITY.md).
- **README** (English, Dutch, German): a table *What you can do* per situation, and a short description of every page of the technical reference. The release badge follows the newest release on GitHub.
- **Links that also work offline:** every heading a link points to has its own anchor in the text, so a link opens at the right place in a local Markdown viewer as well as on GitHub.

---

## v1.9.10 — Without a meter, first the floor

**One change to how the battery is controlled.** It concerns what a battery does when its meter has no valid reading for a moment.

- **The cause:** a meter that was gone for a few seconds, such as a Zendure P1 meter that restarts or a lost connection, stopped the battery at once: both limits 0, the relay open about 10 s later, and a cold start for the next demand while the meter had long been back. Regulation also resumed only on the next battery poll, up to 10 s after the meter returned.
- **Now:** with *Keep converter ready* on, charging or discharging that is running holds 30 W with the relay closed for up to 30 s; the first valid reading is followed at once, starting from the floor. After 30 s without a reading, with nothing running, or with the switch off, both limits go to 0 as before. In a cluster the primary holds the floor; the secondaries still stop at once.
- **Replayed** with meter outages added to the recordings: an outage of 3, 10 or 30 s no longer costs a relay close and a cold start (none, compared with one each before); one of 60 s still does. Without an outage the same as v1.9.9, direction change for direction change.
- **Measurement:** *Control cost* gives `meter_holds` and `meter_out_s`.
- **Unchanged:** *Meter source*: `auto` falls back from the external reader to the Zendure meter as before, and a fixed source keeps its one meter. The safeguards on a reading (age, value, 17.25 kW) are the same.
- **Looked at and left out:** taking over with a fixed source, detecting a meter that hangs, and no `quick_charge` just below full ([Looked at and left out](docs/controller.md#looked-at-and-left-out)).

---

## v1.9.9 — The floor on a battery cluster and a Virtual cluster

**One change to how the cluster is controlled, in two parts.** It brings the floor and the rule for direction changes of v1.9.5 – v1.9.8 to the cluster.

- **The cause:** in a cluster the primary had no 30 W floor: with nothing to do it went to 0 W and its relay opened, so the next demand waited for a cold start, as on a single battery before v1.9.5.
- **First, no change to how a battery cluster is controlled:** a copy of your battery in a Virtual cluster keeps the limit the integration sent to it when a status report was fetched too soon, as a single battery has done since v1.9.6. *Control cost* on the cluster: the sum of its batteries, today and yesterday, with each battery's share. While the cluster runs a smart mode, a relay close and the loss of a secondary now count as control cost, no longer as out of reach.
- **Then the floor:** a new switch on the cluster, *Keep converter ready*, on by default. The primary holds the floor and changes direction at the floor, with the same rule as a single battery. The secondaries go to 0 W without a command, as before, so the group pays the converter loss of the floor only once. When the cluster lowers a secondary's discharge by 200 W or more, the primary does not change to charging because of the export in the next 6 s. A change of primary stops the secondaries, as before.
- **Replayed** on all recordings of a single battery: identical to v1.9.8, direction change for direction change. The cluster is covered by the tests and is followed live on a Virtual cluster.
- **Dashboard:** tick *Rebuild dashboard* on the cluster for the *Keep converter ready* toggle under *Cluster settings* and *Control cost* under *Operation mode*.
- **Unchanged:** a single battery, how the load is split over the batteries, concentration, the cluster's *Start after*, the SoC balance, SOC protection of the group, the quick modes, Price Control.

---

## v1.9.8 — Raise after set by net metering

**One change to how the battery is controlled.** It concerns how long a running discharge waits before it increases for a rise in demand, with and without net metering.

- **The cause:** with net metering, a battery that follows a peak and exports while its output comes down after the peak loses nothing; without net metering, that export earns far less than the import it replaced. 15 s suits the first case, not the second.
- **Now:** when *Net metering* is switched, Price Control sets *Raise after* on the battery or cluster it controls: 15 s with net metering, 60 s without, and once at the first start of v1.9.8. The value shows in *Raise after* and can be changed by hand until the next switch. A direction change from charging to discharging at the floor waits just as long. Without Price Control nothing changes.
- **Replayed** on all recordings: 60 s instead of 15 s gave about half as many direction changes, the same number of relay closes and a lower cost in both regimes, most of all without net metering. A long rise is followed later, and the battery keeps that energy for later.
- **Measurement, no change to how the battery is controlled:** *Lost writes* gives the time until a status report shows a limit the integration sent, between two bounds (`echo_delay_low_s`, `echo_delay_high_s`), so it measures the device rather than the poll; *Control cost* gives the grid share per regime (`grid_net_metering`, `grid_no_net_metering`).
- **Looked at and left out:** releasing the floor after a while, and holding it when the battery is full; both were replayed and left out, with the numbers in [Looked at and left out](docs/controller.md#looked-at-and-left-out).
- **Unchanged:** the floor, *Keep converter ready*, the rule for direction changes, starting and stopping, the cluster.

---

## v1.9.7 — A direction change at the floor only when it pays

**One change to how the battery is controlled.** It concerns when a battery at the 30 W floor changes direction between charging and discharging (a direction change).

- **The cause:** a short peak while charging at the floor, such as a kettle or an appliance pulse of 6 to 10 s, changed the battery to discharging after 3 s. Discharging only increases after *Raise after*, so the peak was over before the battery delivered anything; it then changed back and started charging again from the floor, with export in between. Also, after a larger discharge the battery follows a lower limit only after 2 to 3 s; the export of those seconds changed it to charging, and often back again.
- **To discharging:** a direction change waits *Raise after* (15 s by default, at least 3 s). After that, discharging follows the demand at once, without a second wait.
- **To charging:** still after 3 s, but not within 6 s after the integration itself lowered the discharge limit by 200 W or more.
- **Entering a smart mode** (after a restart, or from a quick, manual or standby mode): the first direction change within 30 s keeps the 3 s wait.
- **Replayed** on all recordings, with and without a report delay: 57 % fewer direction changes on the earlier recordings and 85 % fewer on the newest, the same number of relay closes, no short runs and practically the same cost. A lasting demand that starts while charging at the floor is followed about 12 s later; a short peak no longer leaves export behind.
- **Unchanged:** starting from standstill, stopping, the floor, *Keep converter ready*, the thresholds, the trim loop, the cluster. The new values are fixed; *Raise after* remains the setting.

---

## v1.9.6 — An outdated status report no longer overrides a limit the integration just sent

**One change to how the battery is controlled.** It concerns what the controller assumes the battery is doing in the seconds after it sent a limit.

- **The cause:** the device shows a new limit only after about 2 to 3 s, and a poll that was already under way returns the value from before the limit was sent. Up to v1.9.5 that report replaced the sent limit: after a start the controller saw nothing running, began a new wait and left the trim loop off until the next poll, while the battery was running; after a direction change at the floor it could send the same change twice.
- **Now:** a report fetched before the integration sent a limit, or less than 3 s after it, keeps the sent limit and whether the battery charges or discharges. The rest of the report is used as reported, and from 3 s on the report is used as it is, so a limit the device did not keep is still noticed. A direction change waits for a report from after a start or a direction change.
- **One extra report** 3 s after a start or a direction change confirms it, instead of waiting a whole poll interval; trim steps do not request one. About 25 to 30 extra reports a day.
- **Lost writes** compares a sent limit with the first report fetched 3 s or more after it (2 s up to v1.9.5), so a report that had not caught up no longer counts as lost. New attributes: `echo_delay_s` and `echo_delay_recent` (how long until a report showed the sent limit) and `stale_reports`.
- **Replayed** with a report delay of 3 s on all recordings: no more limits sent twice, fewer direction changes, the same number of relay closes and a slightly lower control cost; without a delay exactly as v1.9.5.
- **Dashboard:** the *Keep converter ready* tile has a toggle, like the other tiles (also delivered in v1.9.5).
- **Unchanged:** starting, stopping, the floor, *Raise after*, the thresholds and timers, the cluster.

---

## v1.9.5 — Keep converter ready

**One change to how the battery is controlled.** While a smart mode controls the battery, the converter stays ready: the relay no longer opens when there is nothing to do.

- **The floor instead of a stop:** a battery that is charging or discharging with nothing to do holds the 30 W floor instead of stopping. Measured on a 3000 W battery: with both limits at 0 W the relay opens, at 30 W it stays closed, for over 40 minutes while charging and while discharging.
- **A direction change at the floor:** if the grid asks for charging while the battery discharges at the floor, or the reverse, beyond its start threshold for 3 s, the battery changes direction at 30 W in one request, with the relay closed. The device follows the new limit in 2 to 3 s, instead of a cold start of 5 to 6 s after *Start after*.
- **Increasing from the floor:** charging increases at once for a surplus; discharging increases after *Raise after* (15 s), as before, so a kettle or an oven pulse gets no battery energy and leaves no export behind.
- **The stop rule** (*Stop discharging below*, *Stop charging below*, *Stop after*) applies with the switch off; with it on, the battery holds the floor instead.
- **Charging or discharging that the battery closed itself** (empty with a discharge limit, full with a charge limit) is treated as standstill when a smart mode starts: after `quick_discharge` to empty, charging starts at once.
- **New switch** per battery: *Keep converter ready*, on by default. Off is exactly v1.9.4. *Reset settings* resets it; tick *Rebuild dashboard* for the new tile after *Stop after*. A battery cluster and a Virtual cluster are controlled as before.
- **Control cost:** a relay close and the loss outside the smart modes count as *out of reach*, no longer as a control error; a stop after two cycles with nothing to do counts as a stop of its own in `returns`, the figures on how long until demand comes back; new `floor_drops`: the relay opening while the limit the integration sent is still at the floor, which means the device switched itself off.
- **The price:** the converter is on more of the time, with a loss of about 20 to 45 W at the floor, and the trim loop writes a little more often (to RAM). In return: far fewer relay switches and less grid exchange.
- **Replayed** on all recordings: 77 % fewer relay closes, no runs shorter than two minutes, and a lower control cost, with and without net metering; quiet nights unchanged.

---

## v1.9.4 — Control cost: what control costs per day

**No change to how the battery is controlled.** This version measures; it controls nothing differently.

- **Control cost** (new diagnostic sensor per battery): what the controller could have avoided today, in money: grid import the battery could still have covered, export it caused or could have absorbed, every relay close, and the conversion loss while the converter is on. The price is Price Control's price at that moment, otherwise the new setting *Cost price*; export is valued at the import price. What no controller could have changed (beyond the battery's power, empty or full, outside the smart modes) is kept apart as *out of reach*. Yesterday stays in the attributes.
- **The relay as the device reports it:** the attributes count closes, opens and flips between charging and discharging from the device's *AC state*, next to *Relay switches*, which counts what the integration ordered. A direction change at a small limit keeps the relay closed.
- **Data for later versions:** how long after a stop of its own the demand comes back, per hour of the day, and how long a demand from standstill lasts, per size.
- **A one-second meter spike just after a stop** is counted, not filtered.
- **Two new settings** per battery: *Relay cost* (0.005 by default) and *Cost price* (0.25 per kWh by default). They only change the figure, never how the battery is controlled. *Reset settings* resets them. Tick *Rebuild dashboard* for the new tiles.
- **Trace:** a new column `ac_status`. At debug level, the log says when a *Start after* wait begins, at which demand and what is running.
- **Unchanged:** how the battery is controlled, all thresholds and timers, and the cluster.

---

## v1.9.3 — Soft start becomes two settings

**One change to how the battery is controlled.** The soft start of v1.9.2 gets a configurable window and minimum, with defaults that avoid the short runs of v1.9.2.

- **A demand without a jump starts after *Soft start after*:** if a demand stays at or above *Soft start above* on every reading and has no jump within the window, a battery at standstill starts after *Soft start after* (10 s by default) instead of after *Start after*. In v1.9.2 the window was a fixed 3 s, with no minimum.
- **A jump still waits:** a demand of 500 W or more within *Soft start after*, the way a kettle, a coffee machine or an oven starts, waits *Start after* as before, and is counted under *Skipped peaks* if it is over in time.
- **A small surplus waits again:** if a demand drops below *Soft start above* (100 W by default) during the wait, like the surplus on a cloudy afternoon, it waits *Start after*. In v1.9.2 it started after 3 s, and on a cloudy afternoon such a run often stopped again within a minute or two.
- **Two new settings,** per battery and on a battery cluster and a Virtual cluster, after *Raise after*: *Soft start after* (s, 0 to 30, default 10, 0 = off, never longer than *Start after*) and *Soft start above* (W, 0 to 500, default 100). They take effect at once, without a restart; *Reset settings* resets them to their defaults. Tick *Rebuild dashboard* for the two new tiles.
- **The status after a stop of its own** names both times: *starts again above 70 W for 30 s, 10 s from 100 W without a jump*.
- **Back to v1.9.2:** *Soft start after* 3 and *Soft start above* 0. **Back to v1.9.1:** *Soft start after* 0.
- **Unchanged:** starting to charge while still discharging, or the reverse, waits *Start after*; the start when a smart mode begins; *Start after* itself, which also remains the upper limit; the stop rule, the thresholds, *Raise after*, the trim loop and the cluster.
- **Replayed** on all recordings: as many starts and short runs as v1.9.1 and fewer than v1.9.2, with slightly less import and export than v1.9.1; the wait from standstill is 10 s instead of 30 s for a demand without a jump.

---

## v1.9.2 — Only a sudden jump waits for Start after

**One change to how the battery is controlled.** It concerns a start from standstill in the smart modes.

- **A demand without a jump starts after 3 seconds:** if a demand stays under 500 W in its first 3 seconds, a battery at standstill starts after those 3 seconds instead of after *Start after*. Sunset, a cloud, a fridge or a growing base load is not a peak, yet up to v1.9.1 it came from the grid for the whole of *Start after*.
- **A jump still waits:** 500 W or more within the first 3 seconds, the way a kettle, a coffee machine or an oven starts, waits *Start after* as before, and is counted under *Skipped peaks* if it is over in time.
- **Unchanged:** starting to charge while still discharging, or the reverse, waits *Start after*; the start when a smart mode begins; *Start after* itself, which also remains the upper limit; the stop rule, the thresholds, *Raise after*, the trim loop and the cluster.
- **Replayed** on all recordings: less import and less export, and a wait from standstill of a few seconds instead of 30 s for a demand without a jump; in return somewhat more starts and short runs, on days when the house load hovers around its threshold.

---

## v1.9.1 — No wait when a smart mode starts

**One change to how the battery is controlled.** It concerns the first start after entering a smart mode.

- **Demand that is already there when a smart mode starts starts the battery at once:** after a restart or reload of Home Assistant, and when the Operation mode changes from standby, a quick mode, manual or follow, or from one smart mode to another. Up to v1.9.0 the battery waited *Start after* here, as for a peak that had just begun, although the demand was already there: a planner that switched to a smart mode got the battery moving 30 s later.
- **Unchanged:** a demand that begins later in the mode waits *Start after*; if the battery is still charging or discharging at the switch, that ends first, and starting the opposite then waits, as any direction change does; *Start after* itself stays as set.
- **Replayed** on six switches into a smart mode in recorded traces: the first start came at once instead of after 30 s, with less import or export in the first minute; over all recordings, starts and short runs stay as in v1.9.0.

---

## v1.9.0 — Start after on every reading, and no small limit left standing

**One change to how the battery is controlled.** It concerns what the battery does at low demand in the smart modes.

- **Charging or discharging ends before the opposite starts:** a battery that still runs a small limit, under the 60 W deadband, is balanced like any running battery, with its stop rule and the trim loop, until it stops in the normal way. Up to v1.8.9 it gave way as soon as the grid asked for 5 W in the opposite direction, and the small limit stayed unbalanced while the start logic waited for the start threshold: up to 12 minutes discharging 48 W into an exporting grid, or 7 minutes charging 31 to 48 W from an importing one.
- ***Start after* counts on every meter reading, whatever is running:** a single reading that does not ask for the same direction resets the timer, and the start comes on the reading at which the time is up: 30 s is 30 s, not 30 to 40 s as at the next poll; with *Start after* at 0, the first reading beyond the threshold starts the battery. Up to v1.8.9 it counted once per poll and only while nothing was running: the start time of a peak that arrived while charging could remain for minutes, and a single reading beyond the threshold then started or reversed the battery at once.
- ***Skipped peaks*:** now also a peak that asks for charging while the battery discharges, or the reverse, and always with its real length; up to v1.8.9 a stale start time could record a peak of several minutes. A wait counts only if the demand reached 500 W, the minimum *Followed peaks* already uses, and was seen on two readings at least a second apart: a grid hovering around the start threshold is not a peak, and neither is the single reading in which the meter lags behind the battery after a peak. The end of charging or discharging is always sent, also with a *Mode threshold* above the minimum running limit of 30 W.
- **What changes when:** a battery running a small limit that is asked for the opposite direction now waits *Start after*, as a start from standstill does; with *Start after* at 0, it gives way at the start threshold, not at 5 W; with *Start after* below about 20 s, such a change can take slightly longer than before, since the old direction ends first.
- **Replayed** on a recorded day of measured house load (about 7 hours of smart matching, with sun, a boiling-water tap, a coffee machine and a sunset) on the controller itself: starts or direction changes without *Start after* of continuous demand 18 → 0, direction changes 25 → 0, a small limit standing longer than *Stop after* 4 → 0, export while discharging after a load drops 228 → 17 s, short runs 10 → 3, a start 30 s after the demand began instead of 30 to 40 s; 32 Wh less exported, kept in the battery instead. The same with *Start after* at 10 s and at 0 s.

---

## v1.8.10 — A notification you can ignore, and clearer displays

**Nothing in the control changes.** A notification that can be ignored on a second Home Assistant, and clearer displays: *Plan* without a day plan, the state of charge of a cluster, and the power axis on the cluster's *History*.

- **The notification *… keeps a limit in standby* can be ignored:** it explains where the limit comes from, and its button now only hides it instead of stopping the battery. To stop the battery, choose standby again or another *Operation mode*. On a second Home Assistant next to your own, the notification stays away while that one stays in standby; nothing is written to the battery. Leaving standby ends the ignore, so a limit left behind later is reported again.
- ***Plan* without a day plan:** with Price bands, Fixed tariff, or a day plan that cannot plan, *Plan* now shows `none` (*No day plan*) with the reason as attribute `reason`, instead of becoming unavailable. *Expected margin* stays unavailable without a plan.
- **State of charge of a cluster in whole percent:** the battery cluster and the Virtual cluster show 5 %, as a battery does, instead of 5.0 %.
- **Charts:** the power axis on *History* of a battery cluster and a Virtual cluster moves in the same steps as the chart of today and tomorrow (500 W per battery or copy), instead of a scale of its own. Press *Rebuild dashboard*.
- **Docs:** tested setups for the SolarFlow 1600 AC+, the 2400 AC+ with a Tasmota reader, the 4000 Mix AC+ and the HomeWizard P1 meter; the 4000 Mix AC+ and the HomeWizard P1 meter are now *tested* from user reports; panels on the device's PV-IN AC port show as *Backup output power 2*.
- **Tests:** the repair explains on one screen and its button only hides it, writes nothing and holds only in standby; *Plan* without a plan and its reasons; the precision of the cluster's state of charge; the power axis of every *History* chart of a cluster.

---

## v1.8.9 — Guides and a fuller introduction

**Nothing in the control changes.** Documentation, and discovery of a battery that announces itself as a web service.

- **Guides** (new, `docs/guides.md`): which operation mode and Price Control choice fits which contract and meter, which settings to leave at their default at first; steering the battery from an own planner or energy manager (Price Control off, the Operation mode only, no limits of your own, a fallback when the planner stops, SOC protection); large loads such as a heat pump or a car in each mode.
- **Introduction:** the opening of this reference names what the integration does besides holding the meter at zero: Price Control, the handling of short peaks, SOC protection, what the battery learns about itself, the cluster and the Virtual cluster, the trace and the dashboards.
- **Wear cost:** the settings table says how the day plan counts it: per kWh taken from the cells when discharging, none when charging, so an own planner does not count it twice.
- **A battery that announces itself as a web service is discovered too:** some batteries announce `_http._tcp` instead of `_zendure._tcp`; both are now picked up, limited to services whose name starts with Zendure.
- **Various small modifications and improvements:**
  - **The cluster dashboard is called *Zendure Cluster*:** in the sidebar and at the top, next to the dashboards of the batteries that start with Zendure. The first tab stays *Cluster*. An existing dashboard named *Cluster* gets the new name with *Rebuild dashboard*; a name you chose yourself stays. The Virtual cluster keeps *Virtual Cluster*.
  - **The notification *… keeps a limit in standby* says what standby does:** switching to standby sends one stop, a start in standby writes nothing; another Home Assistant is named as a possible source.
  - **Docs:** what the battery does when the connection drops; how fresh a meter reading must be (5 s with `auto`, 60 s with `external`); what to do when the dashboard shows unknown sensors; when the round trip efficiency sensors fill; that *Add integration* adds an entry and leaves the others alone; how to install a pre-release from the Marketplace; what the log lines about a lost connection and a restart mean.
- **Tests:** two cases of standby that were checked in v1.6.10 and missing since: a limit written moments before standby is still stopped while the report reads 0, and a switch to standby with nothing of its own written leaves a resting battery alone. A battery found over `_http._tcp`: offered with the model and identity of its report, and an existing one gets its new address. The old name *Cluster* is replaced on a rebuild, an own name kept; the first tab keeps *Cluster*.

---

## v1.8.8 — The controller in parts

**Nothing in the control changes.** The code that steers a single battery is split into parts, so the next changes to it are smaller and easier to check.

- **The controller in four files:** `controller.py` keeps the mode loop, the modes, the readings, the writes and the status; `trim.py` holds the trim loop and what it learns from the meter; `protection.py` SOC protection and the device's bounds; `lowdemand.py` stopping, starting and raising at low demand. The methods are unchanged, line for line, and run on the same object as before.
- **Cluster status while the primary winds down:** after a switch from a quick to a smart mode the primary still holds the limit of the quick mode until its own loop takes it down. The reason now reads *… is primary, charge, winding down* instead of looking as if the cluster wants to charge.
- **Copies keep their point across a restart:** a copy's state of charge is kept to two decimals and shown rounded half up; a copy at 4.52 % that showed 5 % no longer comes back at 4 %, one point under a floor of 5 %.
- **History tab without misleading trends:** the four efficiencies, *Usable capacity* and *Standby draw* show their value without a trend. A tile's trend scales to its own lowest and highest point, so an efficiency between 95.1 and 95.2 % looked like a deep dip and a standby draw between 4 and 5 W like a jump. The counters, *Response time*, *Grid tracking error*, *Realized margin* and the profiles keep their trend. Only after *Rebuild dashboard*.
- **Tests:** the reason while winding down, and while a direction is still asked; a new installation writes nothing to the battery, built as the integration builds it and run over many polls with a limit of the app, a limit from flash, an empty and a full battery; a copy restored at a half point.

---

## v1.8.7 — Measured profiles, a History tab for the cluster, sturdier releases

**One change in the control: at its lower bound a battery stops a small charge the integration wrote itself.** Besides that, the battery measures more of its own use, the cluster gets its history, a limit left behind in standby gets a repair, and the documentation is split up.

- **A small charge of its own does not linger at the lower bound:** a battery held at 0 at its lower bound left a charge limit of up to 50 W standing, as the device's own protection (since v1.7.5). A limit of that size the integration wrote itself — a battery of a cluster that was given 50 W to charge and then 0 — now goes to 0 as well, within one poll; before, it kept charging at that limit until the cluster gave it something else. A limit the device set itself is still left alone. Seen on the copies of a Virtual cluster at 4 % with a floor of 5 %. Replay of that case: before, the battery charged on for all 11 minutes; now it stops at the next poll; the cluster nights of the replay are unchanged.
- **Efficiency per power:** *Measured charge efficiency* and *Measured discharge efficiency* carry the efficiency per band of AC power (`curve`), only from stable stretches; a fit of the loss as a + b·P + c·P² (`loss_fit`); and the curve corrected by the measured round trip (`round_trip_factor`, `stages`). A fit only from bands that differ in power, stages only within the bands measured. See [Measured diagnostics](README2.md#measured-diagnostics).
- **House load profile** (new sensor): the house load per quarter of the day, workdays and weekends apart, with the base load; on a quarter not yet learned the same quarter of the other kind of day or the quarter before (`expected_from`); per day the load the battery could cover and what it did cover.
- **Usage profile** (new sensor): charging and discharging per hour of the day; the cluster status carries the group's hours.
- **Advice for Mode threshold:** `mode_threshold_advice_w` in the controller status, from the meter's own step. Advice only.
- **Reference and profiles** on the battery dashboard's History tab: the reference figures of the model next to this battery's own, and the efficiency per band of power.
- **History on the cluster dashboard:** the grid, the group discharging and charging, its state of charge and each battery's over 30 minutes, 4 hours, 24 hours and 30 days, in the colours of the battery dashboard (each battery's state of charge in a shade of its purple), and drawn as there: 30 minutes and 4 hours with straight lines through the samples averaged per 10 s and per minute, 24 hours from the statistics per 5 minutes, and 30 days as bars of energy charged and discharged per day, the batteries stacked (power per hour for a Virtual cluster, whose copies have no energy counters). The chart of today and tomorrow leaves the *Cluster* tab: it is on the *Price Control* tab, or on top of *History* when the cluster has no Price Control of its own.
- **A limit left behind in standby:** after five minutes a repair, which stops the battery once when submitted. Standby itself still writes nothing.
- **Phantom peaks** of the virtual P1 meter counted on its *House load* sensor.
- **Reset settings** names no numbers any more, in any language: the defaults are in the documentation.
- **Energy tax 2027** in the tariff tables: the import surcharge per supplier for 2026 and 2027. The default stays the 2026 value; set your own from 1 January.
- **Documentation:** *Tested setups* names a level per device (Validated, Family-supported, User-reported); a note on models with panels on the device.
- **Tests on every release:** what goes to GitHub, adding an entry, one source for the defaults, the profiles; a charge limit of the integration's own at the lower bound goes to 0, for a single battery and for a battery of a cluster, while the device's own stays.

---

## v1.8.6 — SOC protection leaves the device's own drop alone

**An empty battery no longer charges from the grid just because the device reports one point under its lower bound at rest.**

- **SOC protection starts 2 points under *minSoc*** (was: under *minSoc*), for `direct` and `price_control`, on a battery and on a cluster. The device closes discharging at *minSoc* and then reports one point lower within the hour, and stays there; protection charged from there at full power, often in the expensive evening, only to discharge it again.
- **`price_control` charges at once 3 points under *minSoc*** (was 2); between 2 and 3 points under it waits for the cheapest quarter or the sun, as before.
- The target stays *minSoc* + 5; `off` and standby are unchanged. With a planner of your own that charges the battery itself, `off` is the setting to use.

See [SOC protection: when and at what price](docs/controller.md#soc-protection-when-and-at-what-price).

---

## v1.8.5 — SoC balance: the battery with the most energy works

**In a battery cluster or a Virtual cluster the SoC now decides which battery works; how many work at once stays as it was.** Nothing changes for a single battery.

- **SoC balance** (new, on the battery cluster and the Virtual cluster, after *Concentrate below*, 0–50 points, default 15): when a direction starts, the battery with the most energy for it becomes primary — discharging the fullest, charging the emptiest — if its SoC leads the current primary by more than this. A primary that runs is not replaced for its SoC. 0 gives the choice of v1.8.4.
- **Secondaries by energy:** above *Concentrate below* the secondaries share the same total as before, by the energy each has for the direction.
- **Efficiency first:** a low load is not spread over more inverters to even out faster; the batteries even out over days. Replay of a night of house load on the cluster's own distribution: the same energy lost, the same number of starts, the spread falling instead of rising; on a sunny day the surplus goes to the emptiest first.
- **Status:** `soc_spread` and `primary_changes_today` on the cluster status; a change of primary names both SoCs.
- *Reset settings* of a Virtual cluster takes *SoC balance* back to 15. Tick *Rebuild dashboard* on the cluster for its tile.

See [SoC balance](docs/cluster.md#how-it-regulates).

---

## v1.8.4 — A noisy meter, a dashboard per battery

**A meter that jumps by a hundred watts from one reading to the next no longer makes the battery chase its noise.** Nothing changes on a quiet meter.

- **Trim threshold follows the noise:** the trim loop keeps the median step of the meter over its last 300 readings and ignores a correction smaller than twice that; `Trim threshold` stays the floor. On a noisy meter far fewer writes, with as much or slightly less import and export; on a quiet meter the same as v1.8.3. The controller status shows `meter_noise_w` and `trim_threshold_w`. See [the threshold](docs/controller.md#one-rule-never-order-the-same-watts-twice).
- **A dashboard per battery:** with more than one battery, every battery gets a dashboard of its own at `/zendure-restapi-<last four of the serial>`, titled with its name and the last four, for example *Zendure SolarFlow 3000 Mix AC+ (…a1b2)*, as a cluster names its members. One battery keeps the dashboard Zendure RestAPI at `/zendure-restapi`. Adding a battery moves nothing: a dashboard keeps its address, and its title follows the number of batteries at the next start; a title you chose yourself is left alone. See [Dashboard](README2.md#dashboard).
- **SOC protection that waits says so in the status:** with *SOC protection* `price_control`, the wait for the cheapest quarter or, under the fixed tariff, for the sun is now part of the status text, not only of the attribute `soc_protection_waits`.
- **Buffers, thresholds and waiting times in one table:** under [Buffers and thresholds](docs/controller.md#buffers-and-thresholds), with what each holds back; `docs/low_demand.md` adds *Raise after*, *Direction change delay* and the buffers to its table.
- **Spot price excl. VAT by default:** a new Price Control expects a price sensor with the spot price excl. VAT, as the recommended EPEX Spot *Market price* gives it. An existing Price Control keeps its choice.
- **Tests on GitHub:** the workflow *Validate* runs the repository tests as well.

---

## v1.8.3 — Raise after: no more chasing short peaks on a running battery

**A battery that already discharges no longer follows a short peak, and exports it again, a few seconds later.** On by default, at 15 s; 0 gives the behaviour of v1.8.2.

- **Raise after** (new, per battery and on a battery cluster and a Virtual cluster, after *Start after*): a running discharge goes up for a demand more than a margin above its running limit (a fifth of the limit, at least 100 W) only once that demand has lasted this many seconds. Lower and small rises go at once; charging is not held. A held rise that falls back in time counts under *Skipped peaks* as *while running*. See [Raise after](docs/controller.md#raise-after).
- **Followed peaks** (new measured diagnostic, on *History* after *Skipped peaks*): rises of at least 500 W of a running discharge that came back within 60 s, with the energy the grid gave and took meanwhile and the longest of the day. Both counters take a rise as a peak from 500 W; the hold itself keeps its margin.
- **Cluster totals:** the status of a battery cluster and of a Virtual cluster carries `skipped_peaks`, `skipped_peaks_today`, `followed_peaks` and `followed_peaks_today`, added up over its batteries. A battery cluster and a Virtual cluster have a *Raise after* of their own (0 to 120 s, 15 by default, on the *Cluster* tab after *Start after*), which every battery taking part follows, the copies included, as with *Start after*; outside a cluster a battery uses its own. *Reset settings* of a Virtual cluster takes it back to 15 s.
- **Reset settings** on a battery takes *Raise after* back to 15 s as well. Tick *Rebuild dashboard* on the battery for the two new tiles, and on a cluster for its *Raise after*.

---

## v1.8.2 — A fixed tariff by the sun, Price bands, and a shorter README

**Price Control gets a third way to decide, for a fixed-price contract; *Fixed prices* is now called *Price bands*.**

- **Fixed tariff:** a new *Decision* `fixed_tariff`, without a price sensor: *Fixed import price* and *Fixed export price*, *Sunrise mode* and *Sunset mode*, *Sunrise offset* and *Sunset offset*. By day (sunrise + 60 min to sunset − 30 min by default) `smart_charge_only`, by night `smart_matching`; both `standby` with *Net metering* on. Status `sun_up` or `sun_down`, with the window of the day and an advice for *Stop charging below*. See [Fixed tariff](docs/price_control.md#fixed-tariff).
- **Price bands:** the decision called *Fixed prices* (`fixed_prices`) is now *Price bands* (`price_bands`); it works as before, and a stored `fixed_prices` is taken over by itself. An automation that selects `fixed_prices` must select `price_bands` now.
- **Price sensor optional:** adding Price Control no longer needs a price sensor; the fixed tariff works without one.
- **Dashboard:** the *Price Control* tab shows what the chosen decision uses; what a decision does not use is hidden. The *Day plan* section is gone: the *Price Control* section is the full width, with on one row the switch, *Status*, *Decision*, *Net metering*, *Plan* and *Expected margin*; no badges of the plan in a heading any more. *Net metering* is always shown, as it applies to all three. *Day plan*: the plan, the expected margin and the plan text, the modes per band, *Minimum margin* and *Expected house load*. *Price bands*: the two prices and the modes per band. *Fixed tariff*: its own section with the two prices and both offsets as sliders, the modes by day and by night, in its heading the times of the day, and *Fixed export price* only with *Net metering* off; the factors and surcharges of the formulas and the *Electricity price* are hidden. Tick *Rebuild dashboard* on the battery and on the cluster.
- **A shorter README:** the price setup in steps moved to [Setting up spot prices for the day plan](docs/price_control.md#setting-up-spot-prices-for-the-day-plan); the README keeps what you need and the Dutch tariff in one paragraph. The app screenshots (*Add to HEMS*, *Safe power setting*) are now also under *Get started*. The flash memory point in *Why this integration* is one plain sentence.
- **SOC protection in short:** a summary above [SOC protection: when and at what price](docs/controller.md#soc-protection-when-and-at-what-price).
- **[Peaks, negative prices and the sun](docs/price_control.md#peaks-negative-prices-and-the-sun):** what the day plan and the smart modes do with a capacity tariff, a negative price and solar surplus.
- **Guides:** an index of the guides in `docs/` ([docs/README.md](docs/README.md)).
- **Virtual cluster: the copies keep their state across a restart.** In every Operation mode but *Follow source*, a restart of Home Assistant or a reload picks up the copies' state of charge and stop memory where they were, instead of centring them on your battery again. Kept in the options of the Virtual cluster, like its settings; no file of its own, no entity, no history. *Follow source* and *Reset* centre as before. See [docs/virtual_cluster.md](docs/virtual_cluster.md).
- **SOC protection under the fixed tariff waits for the sun:** with *SOC protection* `price_control` and Price Control on the *Fixed tariff*, a battery or cluster under *minSoc* charges from solar surplus by day and from the grid only at the end of the day or after 6 hours; at night it waits for the day if that comes within 6 hours. Before, it charged from the grid at once, as there was no price list. The option is now called just *Price Control*: it follows the chosen decision. See [SOC protection: when and at what price](docs/controller.md#soc-protection-when-and-at-what-price).
- **Charts start at zero:** the power axis of every chart (*History*, *Price Control*, the cluster) no longer reaches a full charge below zero when nothing is charged or exported; the zero line stays in view and the axis goes below it only as far as the data does. Tick *Rebuild dashboard*.
- **Dashboard template in its own folder:** the dashboard template moved to `custom_components/zendure_restapi/templates/`; `scripts/build_dashboard_yaml.py` reads it there to generate the sample dashboards.

---

## v1.8.1 — SOC protection of a cluster at the cheapest price, and faults on the Cluster tab

**A cluster whose batteries are all empty can wait for the cheapest period, and the Cluster tab flags a battery with a fault.** Nothing to set: `direct` stays the default.

- **SOC protection `price_control` on a cluster:** the *SOC protection* select of a battery cluster and a Virtual cluster offers `price_control` too. With every battery under its *minSoc* the cluster waits for the cheapest period within 6 hours from the price list of its own Price control, and charges directly without one, after 6 hours, or with a battery 2 points or more under its *minSoc*. Once it charges, each battery carries on to its *minSoc* + 5. See [SOC protection: when and at what price](docs/controller.md#soc-protection-when-and-at-what-price).
- **Faults on the Cluster tab:** a red badge in the heading of the *Cluster* tab when a battery of the group reports *Error* or *Second controller*, named after the battery, and only while it is on. Tick *Rebuild dashboard*.

---

## v1.8.0 — Price control for a cluster

**Price control can steer a battery cluster or a Virtual cluster: one day plan for all its batteries together.** Nothing changes for a battery that has its own Price control.

- **Price control for a cluster:** when you add Price control you can choose a battery cluster or a Virtual cluster as well as a battery. The day plan adds up the usable and stored energy of the batteries taking part and the power the cluster may ask of each, and Price control writes the cluster's Operation mode; the cluster divides it over its batteries. On a Virtual cluster this gives a day plan for batteries you do not own; it leaves *Follow source* the moment Price control writes a mode. See [For a battery cluster or a Virtual cluster](docs/price_control.md#for-a-battery-cluster-or-a-virtual-cluster).
- **PV on the cluster dashboard:** the chart of today and tomorrow and every span of the *History* tab show the solar power as the amber *PV* series of the battery dashboard, from the source each battery uses there: the solar sensor chosen under its **Configure**, otherwise its own PV once that has produced something. A Virtual cluster shows the PV of your battery; the copies have none. Display only. Tick *Rebuild dashboard* on the cluster.
- **Docs: in the HACS default list.** Install by searching for *Zendure RestAPI* in the Marketplace (Home Assistant 2026.11 or later) or in HACS; no custom repository needed.
- **Disclaimer:** spelled out: what the integration writes to the battery, that a written limit keeps running when Home Assistant stops, and who is responsible for the installation and its settings.
- **Docs: supported products and tested setups.** The DC solar inputs per model, the 800 Plus and the 2400 Pro on a line of their own, and the setups users reported since.
- **Cluster dashboard:** a *Price Control* tab after the *Cluster* tab, when the cluster has a Price control of its own, and the cluster's plan in the chart of the *Cluster* tab (*Plan*, or *Plan (cluster)* on a Virtual cluster). Tick *Rebuild dashboard* on the cluster.
- **Price Control status:** a new attribute `steers`, `battery` or `cluster`.
- **Back to *Follow source*:** switching the Price control of a Virtual cluster off sets the Virtual cluster back to `follow_source`, so the copies follow your battery again. A battery or a battery cluster keeps the mode it has, as before.
- **Who sets the mode:** the *Cluster* tab shows the status of the cluster's own Price control in its top row, as *Price Control*.
- **Rebuild offered:** when a cluster gets a Price control of its own, or loses it, a notification offers *Rebuild dashboard* for its tab and its plan, once.
- **Relay switches:** the description says that whether a switch is a click differs per model, and that what the device switches by itself is not counted.
- **Sample dashboards, generated:** `dashboard/` holds three samples, each generated by `scripts/build_dashboard_yaml.py` with the integration's own code, so they follow every version: `zendure_restapi.yaml` (one battery), `battery_cluster.yaml` (new: a battery cluster of one SolarFlow 3000 Mix AC+) and `virtual_cluster.yaml` (three copies), both clusters with their *Price Control* tab. A test keeps each file equal to what the code builds. You do not need them: the integration makes its dashboards itself.
- **Seven decimals:** a price or surcharge entered as 0.1308481 is kept as such; it was rounded to five decimals (0.13085) on entry.

---

## v1.7.6 — SOC protection at the cheapest price, a cluster that protects, and a gap at the start

**SOC protection can wait for the cheapest price, a battery cluster charges its batteries when all of them are empty, and a battery starts a little above where it stops.** Nothing to set: the defaults keep the behaviour of v1.7.5, apart from the gap at the start and the cluster that protects.

- **SOC protection is a select:** on a battery `off`, `direct` (default) or `price_control`, in place of the switch: a switch that was on reads as `direct`, one that was off as `off`. `price_control` charges from under *minSoc* in the cheapest period within 6 hours, from the price list of the battery's Price control, and directly without one, after 6 hours, or 2 points or more under *minSoc*. The entity is now `select.…_soc_protection`; `switch.…_soc_protection` is removed, so an automation that switched it needs `select.select_option`. See [SOC protection: when and at what price](docs/controller.md#soc-protection-when-and-at-what-price).
- **SOC protection on a battery cluster:** a *SOC protection* select on the cluster and on a Virtual cluster, `off` or `direct` (default). With every battery under its *minSoc* the cluster charges them all from the grid, each to its *minSoc* + 5, and its status reads `protecting`. With one battery still holding charge nothing changes. Until now all batteries empty stayed empty until the sun or `quick_charge`. Direct only; at the cheapest price with Price control for a cluster.
- **Dashboard:** *Skip flash write* moves to the top row, shown without a toggle: the integration sets it itself. In *Device control* *Meter source* moves up next to *Converter mode*, and *SOC protection* follows as a selector as wide as *Converter mode*, next to the SOC limits. Tick *Rebuild dashboard*.
- **The Charge power limit is not raised from Home Assistant:** like the Inverter power limit since v1.6.10, its slider goes up to the value the battery reports, a higher value is refused with a pointer to the Zendure app (*Safe power setting*), and nothing is written before the battery has reported it. The app allows per battery type how high it may go; a new battery has both limits at 800 W. Until now its slider ran to 5000 W. See [The Safe power setting is the ceiling](README2.md#before-you-start).
- **A meter restart is logged as a meter:** a Zendure P1 meter that restarts is logged as *restarted (messageId, unreachable for 4 s)*, without the control state of a battery; until now the warning listed acMode, inputLimit, outputLimit and smartMode as None, as if they had been lost.
- **A gap at the start:** with a stop limit set, a direction starts only a fifth above it, at least 20 W: 50 W stops, 70 W starts; 80 W stops, 100 W starts. A load hovering just above the stop limit no longer starts and stops the battery again and again. With the stop limits at 0 nothing changes. See [Stopping at low demand](docs/controller.md#stopping-at-low-demand).
- **Defaults and docs, republished:** the tariff defaults follow a Dutch dynamic contract exactly: *Import surcharge* 0.1308481 (0.02 supplier fee + 0.1108481 energy tax 2026, both incl. VAT) and *Export factor* 1.00 (from 2027 export = spot + 0.02, no VAT; contract bonuses stay out of the plan); both surcharges take seven decimals; *Discharge efficiency* 95 % by default, like charging; *Stop charging below* 50 W by default, like discharging (was 80 W). A value you set yourself stays. Docs: EPEX Spot *Market price* as the recommended price sensor, Nord Pool set up bare (no VAT, 7 decimals), the purchase cost per Dutch supplier, other countries, and fixed-price contracts; `dashboard/zendure_restapi.yaml` matches what *Rebuild dashboard* builds.

---

## v1.7.5 — A trace of the cluster, distance from the SOC bounds, and any dynamic contract

**A battery cluster and a Virtual cluster can now be recorded decision by decision, a battery keeps away from its SOC bounds, and a running battery no longer drops out after a short peak.** Nothing to set: the defaults apply.

- **A running battery no longer drops to 0 after a short peak:** right after a short peak the grid shows the export of a battery still ramping down while its measured power lags a sample, and grid + battery − buffer came out below zero: the limit went to 0, the direction ended, and the base load needed a new start after *Start after* — in about one peak out of four on a Virtual cluster. A running direction is now ended only by two mode cycles in a row with nothing to do, or by the stop rule; the first such cycle keeps 30 W running. The trim loop no longer takes a running limit to 0 either. A real change to the other direction comes one mode cycle (10 s) later. See [After a short peak](docs/controller.md#after-a-short-peak).
- **Distance from the SOC bounds (issue #8):** SOC protection charges to the lower bound + 5 points instead of just back to the bound; once the device reports empty, the smart modes discharge again only from the lower bound + 5, and once full charge again only from the upper bound − 5. On two SolarFlow 800 Plus at a lower bound of 10 % the battery swung between 10 and 11 % every few seconds. In a cluster a battery held empty or full counts as such. See [Keeping distance from the SOC bounds](docs/controller.md#keeping-distance-from-the-soc-bounds).
- **The device's own charge at its lower bound is left alone:** a battery held at 0 no longer writes 0 over the small charge limit the device sets itself at its lower bound, and such a 0 no longer counts as a lost write. Seen on a SolarFlow 800 Plus, where writes were counted as lost against the device's own protection.
- **Counters of the copies:** a copy of a Virtual cluster carries *Skipped peaks* and *Relay switches* on its *Controller status* (`skipped_peaks`, `skipped_peaks_today`, `relay_switches`, `relay_switches_today`, `short_runs_today`); it still has no entities of its own for them.
- **Trace recording shows its row count while it runs:** the switch's `rows` follows every 30 rows; until now it read 0 until the file was closed. The row count is left out of the history.
- **Trace recording for a cluster.** A battery cluster and a Virtual cluster have a *Trace recording* switch: one CSV row per decision, every 2 s, with each battery's role, direction, limits, power, state of charge and status, and on a Virtual cluster the house load and both meters. See [The cluster trace](README2.md#the-cluster-trace). A battery's trace file now carries the last four characters of its serial number (`trace_1234_…`), and its rows `role` and `cluster_limit_w` in a cluster. The switch sits under *Operation mode* on the Cluster tab; *Rebuild dashboard* adds it.
- **Price sources: EPEX Spot recommended, fewer named lists.** The day-ahead price is one price per country, from EPEX Spot and Nord Pool alike, so any dynamic contract works with either of them plus your supplier's surcharge. [Other price sources](docs/price_control.md#other-price-sources-epex-spot-zonneplan-and-more) now says so, puts EPEX Spot first and lists suppliers in the Netherlands and Germany as examples. Named in `price_format` are EPEX Spot, Nord Pool, Zonneplan, Frank Energie and ENTSO-e; Tibber and Energi Data Service are no longer named. Their lists are still read, so a plan does not change; the status shows `price_format: other` instead. For Tibber, choose EPEX Spot or Nord Pool and set Tibber's surcharge in [Your tariff](docs/price_control.md#your-tariff).
- **A cherry picker, not a whole-house battery:** a new section under [Price control](docs/price_control.md#a-cherry-picker-not-a-whole-house-battery) on what the day plan uses the battery for, what comes from the grid on purpose and why, what that costs, and what *Expected house load* stands for. No change in behaviour.

---

## v1.7.4 — Stopping at low demand

**A single battery now stops at low demand by default.** It stops discharging and charging when the demand stays under 50 W for 30 s and starts only after 30 s past the start threshold; a value you set yourself stays. Set both limits and `Start after` to 0 to decide exactly as in v1.7.3.

- **Stop charging below, Stop discharging below and Stop after** (new, per battery, on a battery cluster and on a Virtual cluster): a running direction whose demand stays under its limit for that many seconds stops and rests; it starts again only once the demand has stayed above the larger of the start threshold and the limit for as long. See [Stopping at low demand](docs/controller.md#stopping-at-low-demand). 50 W charging and discharging, 30 s by default, on a battery and on a cluster.
- **On a cluster on by default:** a battery cluster and a Virtual cluster stop discharging and charging below 50 W after 30 s and start after 30 s unless set otherwise; their `Stop after` runs from 10 to 120 s, like `Redistribute every`. An existing cluster takes these defaults at once, unless a value was set.
- **Virtual cluster: conversion as measured**: a copy's conversion is a fixed ~33 W plus a proportional part, as measured on a 3000 Mix AC+, instead of one 95 % both ways. At 150 W a copy now loses ~37 W instead of ~8 W, so a night at the base load drains it as it drains your battery, and what stopping or concentrating saves shows in its state of charge. Charging: a fixed ~44 W (a second, independent series on the same model: at 50 W AC next to nothing reaches the pack) and the proportional part from our own 3 kW point (2856 W into the cells). The grid figures of the Virtual cluster do not change. See [docs/virtual_cluster.md](docs/virtual_cluster.md#how-a-copy-works).
- **New guide [docs/low_demand.md](docs/low_demand.md):** stopping and starting at low demand (always on, hysteresis, a timer on both sides, with pictures), the defaults and where the conversion loss is taken into account, short peaks and hunting (with a picture), and why two control loops instead of one.
- **Skipped peaks and Relay switches** (new measured diagnostics, on *History* next to *Lost writes*): how many starts *Start after* held back that never came, and how many starts and changes of direction the battery did make, with the *short* runs that stopped or turned again within 2 minutes — hunting. Up to v1.7.3 every skipped peak would have been a relay switch, and most of them short.
- **Short peaks no longer bring the secondaries** (battery cluster and Virtual cluster): a secondary is added only once the demand has stayed above `Concentrate below` for the cluster's `Start after` (30 s); the primary covers a shorter peak alone, up to its own maximum. When the primary is at its maximum the secondaries come at once, as before. With `Start after` at 0 they come at the first split, as before. The status shows the wait. Before, a 10-second tap peak took two secondaries for 10 to 30 s, five times in one night. Why spreading a low load costs: see [docs/cluster.md](docs/cluster.md#how-it-regulates).
- **Secondaries no longer feed the grid at low load** (battery cluster and Virtual cluster): while the primary is at nothing, the secondaries' limits together stay within the demand rounded down to 50 W (181 W over two was 100 + 100, now 100 + 50), and a step down of less than 100 W is written when they deliver more than the house takes. With a running primary nothing changes: it takes up the difference itself. A single battery is not affected.
- **Every battery entity on the dashboard:** a section *Advanced settings* with the entities that are off by default (Fan speed mode, Fan forced on, Calibration interval, Grid standard, PV-AC coupling, SOC compensation, HV battery control): each card shows only once its entity is enabled. *Pack n* gains its pack type, and a section *Device data*, after the packs and before *System status*, shows the raw device values (timestamps, message id, connection and state codes) as tiles. The pack serial number stays off the dashboard. *Rebuild dashboard* applies it.
- **A restart of the battery in standby puts back the integration's own setting:** when the battery comes back from a firmware upgrade or a power cut holding limits this integration wrote itself, the last own setting (in standby: both limits 0) goes back once, one poll later and not while an update runs. Limits set by hand, a battery only watched and every case after a restart of Home Assistant keep the repair and no write, as before. *Standby at startup writes nothing* (v1.6.10) is unchanged: that is a restart of Home Assistant, not of the battery.
- **Realized margin under Control:** on *History* the tile *Realized margin* sits in the section *Control*, after *Lost writes*; the section *Margin* with that one tile is gone. Without Price Control the tile drops out as before. *Rebuild dashboard* applies it.
- **Lighter 4-hour chart:** the *Last 4 hours* chart on *History* averages per minute instead of per 10 s: 240 points per series instead of 1,440, five series, refreshed every minute. Short peaks stay visible on the 30-minute chart. *Rebuild dashboard* applies it.
- **Code folder `virtual/`** instead of `sim/` for the Virtual cluster, with `VirtualDevice`, `VirtualApi` and `VirtualCoordinator`. Nothing stored changes; debug logging set on `custom_components.zendure_restapi.sim` becomes `custom_components.zendure_restapi.virtual`. A manual install can delete the old `sim/` folder.
- **Start after** (new, per battery and on a cluster): a direction starts only once the demand has stayed past its start threshold for that many seconds; always past the larger of the start threshold and the stop limit. 30 s by default; 0 s starts at once, as before. Until now the restart after a stop used `Stop after`.
- **One tick to rebuild a dashboard:** under a battery's *Configure*, *Rebuild dashboard* makes the dashboard when it is gone and replaces it when it is there; *Create the Zendure RestAPI dashboard* is no longer a second tick there (it stays when adding a battery). The tick reads *Rebuild dashboard* on a battery (was *Replace the existing dashboard with a fresh one*) as on a battery cluster and a Virtual cluster (was *Rebuild the cluster dashboard*), in every language.
- **Sample Virtual Cluster dashboard:** `dashboard/virtual_cluster.yaml`, the dashboard the integration builds for a Virtual cluster with three copies, with the default entity ids. Not needed to use it: the integration makes the dashboard itself; a test keeps the file equal to what the code builds.
- **Reset settings on a battery:** under the battery's *Configure*, above *Rebuild dashboard*, a tick takes the controller settings back to their defaults: buffers and start thresholds 5 W, Stop charging below and Stop discharging below 50 W, Stop after 30 s, Start after 30 s, Min charge and Min discharge power 0 W, Mode threshold 10 W, Trim threshold 40 W, Trim strength 80 %, Direction change delay 10 s. The Operation mode, Max charge and Max discharge power, SOC protection, the meter and Price Control stay. The tick is not stored.
- **Reset copies:** the tick *Reset* of a Virtual cluster reads *Reset copies*; the text under *Reset settings* lists every default.
- The battery dashboard and the cluster dashboards show the three settings; *Reset settings* of a Virtual cluster takes them back to their defaults; a new cluster does not take them from its first battery.

---

## v1.7.3 — A dashboard per kind of cluster, clearer names, and a guarded Inverter power limit

A single battery decides exactly as in v1.7.2. **With a Virtual cluster, recommended:** note its settings, delete it *before* updating (that also removes its old dashboard at `/zendure-cluster`), update, restart Home Assistant and add it again: it comes up with the names, entity ids and dashboard of v1.7.3 in one go. Only the history of the test is lost. Keeping it works too — its ids are moved once at the first start, and *Rebuild dashboard* makes the new dashboard — but the old dashboard then stays until you remove it. A battery cluster is kept: its two renamed ids move by themselves.

- **Changes to settings the battery keeps are confirmed.** After a write of the Inverter power limit, the Charge power limit, the Upper or the Lower SOC limit, the reports are watched until the battery holds the new value. The logbook then says what changed, from what to what, confirmed or not, and who or which automation asked; the log has a WARNING for the Inverter power limit, an INFO for the others and an ERROR when the battery does not confirm. It runs in the background: a service call or automation does not wait. A write that timed out is not written again.
- **A dashboard per kind of cluster.** A battery cluster gets *Cluster* at `/zendure-cluster/zendure-cluster`, a Virtual cluster *Virtual Cluster* at `/virtual-cluster/virtual-cluster`: dashboard and first tab share the name, like the battery dashboard. Each creates, rebuilds and removes only its own. Until v1.7.2 both used `/zendure-cluster`: one a Virtual cluster made there is left as it is, edits included, and a notification says it can go.
- **Numbered tabs.** The Cluster tab carries the house with a battery of its heading, the batteries and copies `mdi:numeric-1-box-outline` to `…-4-…`, so tabs that show only their icon can still be told apart.
- **Cluster: Battery power and State of charge.** *Group power* and *Group state of charge* of a battery cluster and a Virtual cluster are named as on a battery; the chart reads *SoC cluster*, the reason in standby *cluster in standby*. The ids move once, history included (`sensor.virtual_cluster_group_power` → `sensor.virtual_cluster_battery_power`, `…_group_state_of_charge` → `…_state_of_charge`).
- **External P1 meter: its power in the heading** of the battery dashboard, next to its status.
- **Simulated says simulated.** The Virtual cluster's models read *Virtual cluster (simulated)*, *… (simulated)* for each copy and the Virtual P1 meter (were *(test)* and *(SIMULATED)*), as in the setup menu; its dashboard opens with *Virtual Cluster (simulated)*, and the sliders of a copy are half a row wide.
- **Cluster dashboard waits for its batteries.** Joining a cluster reloads a battery; a dashboard built at that moment failed (*Could not create the Cluster dashboard*) and was not made. It is now tried again for up to a minute, and *Rebuild dashboard* says when a battery is still starting.
- **Reset and Rebuild dashboard of a Virtual cluster under *Configure*,** no longer as tiles on its dashboard: a deliberate step rather than a tap away. The buttons stay as entities.
- **Reset settings of a Virtual cluster under *Configure*.** A tick next to *Reset* takes every setting of the Virtual cluster and its copies back to its default: Copies 3, Load factor 1, SoC offsets 0 / −20 / +15 %, Extra response time 0 / 1 / 3 s, Max share 0, Operation mode *Follow source*, and the buffers, start thresholds, *Concentrate below* and *Redistribute every* as in a new cluster. The copies keep running; tick *Reset* as well to start them with the new offsets (when the number of copies changes the entry sets up again and they start afresh anyway). Your own battery and Price Control are not touched. The tick is not stored.
- **Rebuild the cluster dashboard from *Configure*.** *Rebuild dashboard* is now also a tick in the options of a battery cluster and of a Virtual cluster (the cog on the entry), so a cluster without a dashboard gets one without looking for the button among its configuration entities.
- **Cluster tab: version and meter source.** An *Integration* tile with the version that runs, as on the battery dashboard, and for a battery cluster its *Meter source* under *Cluster settings*.
- **Up to six batteries in a cluster** (was four). The distribution works for any number; six at 3 kW are 18 kW, more than a 3 × 25 A connection carries, and the cluster does not watch the load per phase or group.
- **Meter: no false restart warning either.** The Zendure P1 meter starts its `messageId` again every 15 to 19 hours while it keeps reporting every second. Without a failed poll that is now an INFO line and an entry under `message_id_resets`, as for a battery since v1.7.2.
- **Dutch and German: *batterij* and *Batterie* for the device.** The Dutch texts called the whole SolarFlow *accu*, the German ones partly *Akku*; that is now *batterij*/*Batterie* (*Batterijvermogen*, *Batterijcluster*, *Batterij toevoegen*), with *accu*/*Akku* kept for the cell side and *Pack N* for packs. Names only: entity ids do not change. The Terms in README2 now also give Zendure's words.
- **A battery cluster or a Virtual cluster, not both.** Setting up the one is refused while the other exists (*… exclude each other. Delete the other one first.*). The Virtual cluster is a test before buying; with both, a battery could be a member of the one and the source of the other, and the copies would follow a mode it does not run. An installation that has both keeps them.
- **A battery in a cluster and your automations:** documented that an automation setting the battery's own Operation mode fails while it takes part; set the cluster's mode, or switch *Take part* off.
- **Virtual cluster: clearer names.** A copy is *Virtual copy n*, whatever the model you copy (was *Virtual Mix n*, or *Virtual battery n* for a model without "Mix"), so the ids stay the same with another battery. The settings of a copy are on the copy's own device — *Virtual copy 2 Max share*, *SoC offset*, *Extra response time*, without "clone 2" — *Clones* is *Copies*, and the Virtual P1 meter reads *Grid power* and *Real grid power*. Its *Load factor* sensor is gone: the setting is the number, and *Grid power* has it as an attribute. An existing installation has its entity ids moved once, history included (for example `sensor.virtual_mix_2_state_of_charge` → `sensor.virtual_copy_2_state_of_charge`, `number.virtual_cluster_soc_offset_clone_2` → `number.virtual_copy_2_soc_offset`, `sensor.virtual_p1_meter_power` → `sensor.virtual_p1_meter_grid_power`); an id you renamed yourself stays. The settings of a copy that is removed go with it.

---

## v1.7.2 — Several batteries on one phase, and copies in step with your battery

A single battery decides exactly as in v1.7.1. After updating, restart Home Assistant.

- **No false restart warning.** About once a day the battery starts its `messageId` again while it keeps running: reachable, with the same mode, limits and state. That was logged as *restarted (messageId)*; it is now an INFO line and an entry under `message_id_resets` in the diagnostics. A real restart still shows: a gap in the reports, a changed state, or a `smartMode` that drops by itself. A P1 meter keeps the old rule.
- **Battery cluster: several batteries on one phase, up to four.** The phase was a label already — the cluster regulates the total of the connection — but setting up refused two batteries on one phase, which left out houses with a single-phase connection. Any phase may now be chosen for any battery; a cluster takes at most four, and *Add battery* says so when it has four. The load per phase or group is not watched: that is up to the installation (#8).
- **Virtual cluster: copies centred on your battery.** At the start and at *Reset* the copies average your battery's state of charge: each gets your SoC plus its own offset minus the mean offset. When that leaves a copy outside 5–100 %, the whole set shifts, so the differences between the copies stay the offsets you set; before, an offset could vanish against the 5 % floor. The cluster status shows `start_soc_real`, `start_centre` and `start_shift`; each copy's state of charge `start_offset_vs_real`.
- **Virtual cluster: copies in step with your battery.** The model takes the energy per percent your battery was measured to need: the usable capacity over the range it was measured on when discharging, divided by the cells' round trip efficiency when charging. Before, a copy ran 8 % fast charging and 4 % fast discharging. From standstill a copy now reaches full power about 2 s after the first power, as measured, instead of 15 s; a running copy still changes at 200 W/s.
- **Virtual cluster: Max share per copy.** *Max share clone 1, 2, 3*, as on a battery under a real cluster: the most a copy gives or takes in the group, 0 = its own maximum; it applies at once. With a low Max share on the primary and *Concentrate below* at 0 all three copies run at a low load too. Copy 1 gets a *SoC offset* and a *Response offset* too, at 0 by default, so it stays the twin of your battery until you change them.
- **Cluster dashboard in the layout of the battery dashboard.** Tiles under the title, one status text, gauges, the group's settings as sliders, and a chart of today and tomorrow like the day plan chart, with one grid line per 500 W per battery; a Virtual cluster shows the real battery and its day plan in it. The Distribution table gets a *Power* column, and the primary's row reads *own loop* with the direction it runs. Each copy of a Virtual cluster has its settings on its own tab as sliders. Price Control and the device stay on the battery dashboard. Press *Rebuild dashboard* to get it.
- **Status of a secondary:** *held at 0 W by the cluster* and *… as given by the cluster*, for a battery cluster and a Virtual cluster alike; the attribute `coordinated_by` still names the cluster.

---

## v1.7.1 — A Virtual cluster, and a cluster dashboard

A single battery decides exactly as in v1.7.0. After updating, restart Home Assistant.

- **Virtual cluster (test).** A new entry under *Add integration → Zendure RestAPI*: up to three copies of one battery under a cluster of their own, to see how a cluster regulates in your house before buying one. The copies run this integration's controller on a model of the device — write in the device after 1.8 s, first power ~8 s after a write from standstill, 200 W/s up, a stop in ~3 s, 95 % conversion, 29 or 5 W at rest — with the real battery's maxima, SOC limits and tuning. They steer on a **virtual P1**: house load (real grid plus the real battery's power) times *Load factor* (1–3), minus what the copies deliver. Nothing is written to the real battery, the grid is not claimed, and the copies have no energy counters.
- **Virtual P1 meter.** A device of its own under the Virtual cluster, with Power (the virtual P1), House load, Real grid and Load factor, so the meter can be read and charted like a real one.
- **Settings on the Virtual cluster:** Clones (1–3), Load factor, SoC offset of clones 2 and 3 against the first, which starts on the real battery's state of charge, Response offset of clones 2 and 3 (0–10 s on top of the measured 1.8 s), Operation mode with `follow_source` (the real battery's mode, and so its planner), the group settings of the cluster, and **Reset**: every copy back to the start. Guide: [docs/virtual_cluster.md](docs/virtual_cluster.md).
- **Cluster dashboard.** *Cluster* (`/zendure-cluster`) for a cluster, *Virtual Cluster* for the Virtual cluster: a *Cluster* tab with mode, status, primary, *Grid at last distribution*, the role, direction and limit of every battery, power and state of charge per battery, a 24-hour chart of the grid against the group and each battery, and the settings; then a tab per battery by name, like the first page of the battery dashboard. The Virtual cluster gets a tab per copy, headed *Virtual Mix n (simulated)* with its offsets, the offsets in the settings named after their copy, and no tab for the real battery. Tabs show their names, not icons. Made once; after a change in the group a notification offers **Rebuild dashboard**, a new button on the cluster and on the Virtual cluster. Deleting the last cluster or Virtual cluster removes the dashboard and its notification, so Home Assistant is as it was before.
- **Ready for Home Assistant 2027.8.** The Virtual cluster looks up and links its devices with the calls Home Assistant 2026.8 introduced, and with the old ones before that version.
- **Next to a battery steered elsewhere.** When this integration only monitors the battery (`standby`, limits set by an automation of your own or a HEMS), give the Virtual cluster a mode of its own: the copies regulate on the virtual P1, the integration writes nothing to the battery, and deleting the Virtual cluster leaves Home Assistant as it was before (tested in a simulation).

---

## v1.7.0 — A battery cluster: up to three batteries, one per phase

A single battery decides exactly as in v1.6.10. Home Assistant 2025.3 or newer is now required (the cluster's batteries are sub-entries). After updating, restart Home Assistant. Existing entities and automations of a single battery keep working. Tested on a simulator, not yet with real batteries: testers with two or more Zendure batteries are welcome in the [Discussions](https://github.com/windsurf/hassio-zendure-restapi/discussions).

- **Licence: Apache 2.0** instead of MIT, with a NOTICE file. The v1.6 line and earlier stay under MIT.
- **Battery cluster.** A new entry under *Add integration → Zendure RestAPI*: up to three batteries, one per phase, hold the total of the connection at zero together. One battery is primary and runs the single-battery loop, unchanged, on the cluster's meter, buffers and start thresholds; the others are secondary and hold a fixed limit, set at most every 30 s (*Redistribute every*) or sooner when the primary sits at its maximum or at nothing. Below *Concentrate below* (300 W) the primary works alone, which saves the fixed loss of a second inverter. When the load drops away the secondaries are lowered at once rather than the whole group stopping; a real direction change waits until the secondaries have stopped. In the group the cluster, not the single battery's SOC protection, decides about a battery below its floor: it does not discharge and is not charged from the grid against the others. Guide: [docs/cluster.md](docs/cluster.md).
- **Batteries as sub-entries.** *Add battery*, *Reconfigure* (phase, Priority, Max share) and *Delete* under the cluster. Priority decides who is primary; among equals the battery with the fastest measured response.
- **On a battery in the group** the Operation mode shows `coordinated`, the controller status `secondary` on a secondary, and a new switch **Take part** takes it out for a while. Its own meter, buffers and thresholds are kept but not used. A Price Control entry of such a battery writes nothing and shows `paused`.
- **A cluster that steers nothing blocks nothing.** With no battery taking part, or the group in standby or a quick mode, a battery outside it steers on its own as before.
- **Fixed: standby stops a battery that had just started.** The stop on entering standby was skipped when the last poll did not yet report a limit written moments before, and the battery kept running. When the controller set the limit itself, the stop is now always sent.
- **Not yet:** control per phase, several batteries on one phase, other brands, and a dashboard tab for the cluster (a card to paste is in the guide). The cluster has no grid sensor of its own, as the battery since v1.6.6; its figures are written only when they move, as the energy counters since v1.6.7.
- **Roles:** the batteries of a cluster are *primary* and *secondary*, in every language; the *Controller status* of a secondary reads `secondary`, and the cluster status names its `primary`.

---

## v1.6.10 — The Inverter power limit is not raised from Home Assistant; standby leaves the battery alone at startup

After updating, restart Home Assistant.

- **Standby writes nothing at startup.** In standby, the integration used to stop the battery after every start of Home Assistant and every reload of the entry (both limits to 0, `smartMode` 0), because standby is the default mode. Now, when standby is already the chosen mode at startup, nothing is written: a battery that is only watched, or whose limits were set by hand, keeps them. Switching into standby from another mode, or choosing it again, stops the battery as before. If this integration wrote a limit earlier in the same Home Assistant session and has not stopped it yet, the stop is still sent once. See [Standby stops the battery, once](docs/controller.md#standby-stops-the-battery-once). Thanks to the Home Assistant review.
- **The stop is not skipped when the report lags.** When you switch to standby right after the integration wrote a limit, the last report can still read 0, and the stop was skipped as a no-op: the battery kept running at the limit while the status read *passive*. Now, when this integration wrote a limit, the stop is always sent in full. At startup nothing is owned yet, so standby that is already chosen still writes nothing.
- **The Inverter power limit is lowered here, never raised.** `inverseMaxPower` is the battery's ceiling for feeding into the grid, set by the grid code and the registration with your grid operator. Its slider used to reach 5000 W, and any value was written. Now the slider reaches as far as the value the battery reports; a higher value, by hand or from an automation, is refused with a message and nothing is written. Without a reported value nothing is written either. Raise it in the Zendure app (*Safe power setting*). An automation that raises it gets an error from now on. See [The Safe power setting is the ceiling](README2.md#before-you-start).
- **The day plan across the change of clocks.** With Nord Pool as the price sensor, the night the clocks go back lost an hour of prices (02:00 summer time and 02:00 winter time read as the same quarter), and the night they go forward made one quarter 75 minutes long. Every price time is now read as a moment with its own UTC offset, so both nights give each quarter once, a quarter of an hour long. Prices given as text with an offset (EPEX Spot, Zonneplan and others) were already right. The control loop was not affected.
- **Docs: the time axis on the day the clocks change** is added to [Known limitations](README2.md#known-limitations): the labels of a chart that starts at midnight can be one hour off after the change; the data and the *now* line are right.
- **A Smart Meter 3CT that was added as a battery.** Before v1.6.7 the 3CT was added as a battery. Since v1.6.7 its entry turns into a meter entry by itself, but the battery entities it had (controller status, operation mode, the power and buffer settings) stayed behind as *unavailable*. They are now removed when the entry loads. The meter's own entities stay, and so do the ones that are disabled by default. A meter you add now is called *Zendure Meter*; it was *Zendure Zendure Meter*. Entries made earlier keep their names and entity ids.
- **Tests.** `tests/test_dst.py`: both nights, with Nord Pool and with prices as text. `tests/test_inverter_limit.py`: the slider, a raise refused, a lower value written, no reported value (with the message that says the battery has not reported it yet), and *Charge power limit* unchanged. `tests/test_leftovers.py`: the battery part of a former battery entry is removed, the meter stays. `tests/test_meter_probe.py`: the generic meter name has no brand in it. `tests/test_write_contract.py`: standby at startup writes nothing, a reload after an own limit stops it once, switching to standby still stops, a limit written moments ago is stopped even if the report reads 0, and a battery that rests is still left alone.

---

## v1.6.9 — Price Control holds the last prices

The control loop decides as before. After updating, restart Home Assistant; to get the version tile and the shorter status card, tick *Rebuild dashboard* under the battery's **Configure**.

- **Prices held through an outage.** When the price sensor becomes unavailable, loses its list or gives a shorter one, Price Control carries on with the last list it read until that list has run out, instead of falling back to the in-between mode while the prices of the rest of the day were already known. The current price comes from the held list too, so *Import price*, *Export price* and the realized margin keep a value. A new list that reaches at least as far ahead replaces the held one. The status keeps showing the band; the new attributes `prices_held` and `prices_held_until` show when it runs on a held list. Nothing is stored across a restart. See [When it writes](docs/price_control.md#when-it-writes).
- **The version that runs, on the dashboard.** *Controller status* carries the attribute `integration_version` (not recorded), and the first tab shows it as the tile *Integration*, next to *Error*. HACS shows the version it last downloaded, which differs after a manual install; see [Installation via HACS](README2.md#installation-via-hacs).
- **A shorter status card.** The text card under *Operation mode* names the controller entity once; it shows the same.
- **Docs: Tibber via EPEX Spot**, tested by a user; EPEX Spot *Market price* can be all-in; rebuilding the dashboard with *Rebuild dashboard*. See [Other price sources](docs/price_control.md#other-price-sources-epex-spot-zonneplan-and-more) and [Dashboard](README2.md#dashboard).
- **Tests.** `tests/test_pricecontrol.py`: an outage, a source that drops tomorrow again, a held list that runs out, and the new day at midnight. `tests/test_dashboard.py`: the version tile, the status card and the version attribute.

---

## v1.6.8 — What happens with a Zendure firmware upgrade

A firmware upgrade restarts the battery, and it comes back with the limits it kept in flash. The control loop decides as before; nothing in this version writes to the battery by itself.

- **Device restarts recognised.** A `messageId` that starts again, or a `smartMode` that drops to 0 without being written, is a restart; a report that is only late is not. `messageId` counts in 8 bits and turns from 255 to 0 about every 41 minutes; that alone is not a restart. The diagnostics download lists the last five under `restarts`, with the limits and status keys before and after. In the trace the limits that came back read `restart`, not `mode` or `foreign`.
- **A repair when standby comes back with a limit.** Choosing standby again sends the standby command again and the repair goes away. In other modes the controller writes its own limit anyway.
- **New keys in the report raise a repair**, with the moment each key was first seen in the diagnostics (`unknown_keys_first_seen`).
- **Remaining discharge time** reads unknown instead of 59940 min, the value the battery reports when no discharge time applies.
- **Loads on a clean Home Assistant.** The integration imported `async_timeout` without declaring it; recent Home Assistant releases no longer bring it along. It now uses Python's own `asyncio.timeout`.
- **Ready for Home Assistant 2027.10.** The meter picker read `DeviceEntry.config_entries`, which stops working there; it reads `config_entry_id`.
- **Tests in the repository.** `tests/` holds what the integration writes per mode and the restart case above, see [Tests](tests/README.md).
- **Calmer charts.** The power charts on *History* and *Price Control* draw grid, charging, discharging and solar as areas with an even fill and a 1 px line. The state of charge is a thinner dashed line, and the grid lines are light and solid. *Last 30 minutes* and *Last 4 hours* average every series per 10 s, so a battery that switches shows a straight edge and short peaks stay visible. *Last 24 hours* and the day plan chart read the 5-minute statistics, placed in the middle of each block, with a gentle curve (ApexCharts Card 2.1 or later). To get them, tick *Rebuild dashboard* under the battery's **Configure**.
- **Docs:** a section [What happens with a Zendure firmware upgrade](README2.md#what-happens-with-a-zendure-firmware-upgrade).

---

## v1.6.7 — A smaller database

The control loop decides as before, and every reading it uses is still recorded at full resolution. What changes is how often figures derived from those readings are written.

- **Energy counters in steps.** The energy registers of an external meter (YouLess, HomeWizard) and the counters the integration integrates itself (battery, Zendure P1 meter) are written per 0.01 kWh or once a minute, instead of on every watt-hour. A register in steps of 0.001 kWh wrote a database row once a second or more. The statistics and the Energy dashboard take hourly totals and are unchanged; on a stop or reload the latest total is written first.
- **Telegram age is no longer a sensor.** It wrote a row with every telegram, a figure the timestamp of each power reading already holds. The age of the last telegram, in seconds, is in the diagnostics download (Device → Download diagnostics); the entity is removed on the first start.
- **Chart axes follow the data.** The power axis of every chart moves in steps of 500 W, with a label per 1000 W, and reaches at least a full charge below zero. A fixed axis cut off an export larger than a full discharge; a step of 1000 W added an empty band for a reading of 3003 W. In the 30-minute and 4-hour charts, charging and discharging are drawn as steps from the raw readings, so a start after a quiet spell shows as a straight edge. Recreate the dashboard to get it.
- **The database, documented.** A section on what the integration writes per day, and how to make it smaller yourself with the recorder's `exclude` or `recorder.purge_entities`. See [The database](README2.md#the-database).
- **The Zendure Smart Meter 3CT is recognised as a meter** instead of a generic SolarFlow (#7). It reports no `meterType`; a report with `total_power` and none of a battery's keys is a meter now. An entry made before this release becomes a meter entry by itself at the next start; it keeps the old entry's names, and adding the meter again gives the right ones.
- **Docs: a tested setup added.** SolarFlow 2400 AC+ with one pack and a Zendure Smart Meter 3CT, read out by a user (#7).
- **Docs: when the price source drops out.** What Price Control does without a price list, why a supplier's price service can be down for hours (as during the PHP2Shell emergency patches), and Nord Pool or EPEX Spot as a price source that keeps working.

---

## v1.6.6 — History charts and solar from outside the battery

The control loop decides as before; the dashboard, the battery's options and one entity change. After updating, restart Home Assistant, then tick *Rebuild dashboard* under the battery's **Configure** to get the new view. Your own changes to that dashboard are lost; a copy of it in another dashboard keeps them.

- **History.** The view *Measured* is now *History*: four charts on top — the last 30 minutes live, the last 4 hours, the last 24 hours and 30 days of daily totals — and the measured diagnostics under them. See [Dashboard](README2.md#dashboard). Its address is now `/zendure-restapi/history`.
- **Solar from outside the battery.** Under **Configure**, a power and an energy sensor of a micro inverter or second inverter. The PV series of the charts show it, instead of the battery's own PV while that has produced nothing, or beside it. Display only; control does not need it.
- **The grid reading in the dashboard is the meter's own sensor.** *Grid power (in control)* of v1.6.5 is gone again: it repeated a meter's reading under a new entity, without that meter's history. The grid gauge, the grid tile and the Grid line of the charts now name the sensor of the meter *Meter source* picks — the Zendure P1 meter or the external one — with its history. After switching meters, replace the dashboard to follow.
- **Pack names.** A pack entity that kept its old name *Battery N …* in the entity registry after the move to *Pack N …* gets the integration's name again. A name you chose yourself stays.
- **Price list on the price sensors.** *Import price* and *Export price* carry the price of every quarter of today and tomorrow as attribute `prices` (not recorded), for automations and your own dashboards.
- **History without the text block.** The explanation above the measured diagnostics is gone; it is in [Measured diagnostics](README2.md#measured-diagnostics).
- **Replace the dashboard.** A new option under **Configure** replaces the existing dashboard with a fresh one, instead of deleting it first.
- **Price Control tab.** The text block under *Decision* is gone (the choices are explained in [Price control](docs/price_control.md)). With solar from outside the battery, *Battery and grid* shows it next to the battery power. The day plan text and chart have a row of their own, full width; the chart shows today and tomorrow. Its state of charge axis reads 0, 25, 50, 75, 100 %; PV and state of charge there come from the 5-minute statistics, so their line no longer starts late when the value stood still.
- **Tibber.** Price Control names a Tibber price list (`price_format: tibber`), read from a template sensor filled by `tibber.get_prices`.

---

## v1.6.5 — The grid reading that steers; meters from Home Assistant; EPEX Spot and Zonneplan prices

The control loop decides as before. After updating, restart Home Assistant; to get the new dashboard, delete it and tick *Create the Zendure RestAPI dashboard* under **Configure**.

- **Grid power (in control).** A new sensor on the battery: the grid power the control loops act on, from whichever meter *Meter source* picks, with that meter as an attribute. With *Meter source* on `auto`, or after switching it, the gauge used to show the Zendure P1 meter while another meter was steering. The grid gauge, the grid tile under Price Control and the grid line in the day plan chart now show this sensor. Add it to the recorder if you filter it, or the chart line stays empty.
- **More price sources for the day plan.** Besides Nord Pool, the day plan now reads the price lists of **EPEX Spot** (HACS) and the **Zonneplan** integration, and those of ENTSO-e, Frank Energie and Energi Data Service. Nothing to set: choose the sensor in Price Control and set *The price sensor holds* ([table](docs/price_control.md#other-price-sources-epex-spot-zonneplan-and-more)). The status sensor shows the list it found in `price_format`. Replayed on one day of prices: EPEX Spot market price, EPEX Spot total price and Zonneplan gave the same plan, quarter for quarter.
- **A meter from a Home Assistant device.** The setup menu offers three meters next to the battery: the Zendure meter, an *External grid meter over IP* (HomeWizard, YouLess, EcoTracker, Shelly Pro 3EM) and an *External grid meter from Home Assistant*. The last one now takes a whole device — a Shelly, a DSMR reader, an inverter's grid meter — and recognises its power sensors: a net total, import minus export, or the sum of the phases, with profiles for Huawei, SMA, Enphase and SolarEdge and an option for meters that read export as positive. Choosing a YouLess, HomeWizard or Shelly Pro 3EM device offers it over IP instead, which is faster. Sensors chosen by hand still work as before. Every external meter now reports its `update_interval`, and one slower than 2 s raises a repair: through Home Assistant a YouLess updates every 10 s, too slow to steer. See [A meter from Home Assistant](README2.md#a-meter-from-home-assistant).
- **Which price sensor.** The *Price Control* tab of the dashboard shows the price sensor in use and the price list found in it, or that there is none.
- **Leftovers removed.** The *Net metering mode* select of v1.6.0, replaced by the in-between mode in v1.6.1, stayed in Home Assistant as "no longer provided". It is removed when Price Control starts; nothing used it.
- **Pack, not battery.** Pack entities are now named *Pack N …* instead of *Battery N …*, in all eleven languages, and the dashboard sections *Pack 1*, *Pack 2* …: *battery* is the SolarFlow itself, a *pack* one battery pack in it. **Their entity IDs change too**, from `…_battery_N_…` to `…_pack_N_…`, once, on the first start of v1.6.5; the history moves along. An entity you renamed yourself keeps its ID. A dashboard, automation or script that names an old ID has to be updated: recreate the *Zendure RestAPI* dashboard, and in your own replace `_battery_1_` with `_pack_1_` (and so on per pack). *Battery module count* reads *Pack count*, ID `…_pack_count`; *Pack N Pack type* reads *Pack N Type*, ID `…_pack_N_type`.
- **Day plan chart:** one set of colours, matching the gauges — grid blue, discharging green, charging red, PV amber (the battery's own PV inputs, where it has them), plan grey — and the state of charge as a violet line on a right axis from 0 to 100 %. Above zero is power into the house. The power axis is fixed, −3000 to 4000 W for a 3000 W battery and scaled to the device otherwise, so days compare at a glance. Recreate the dashboard to get it.
- **Docs:** the check in getting started says what a good answer looks like: a result in JSON format, not the word *JSON*; getting started reduced to *Add to HEMS* off; *Before you start* lists *Add to HEMS* off first, Custom Mode second. The Price Control view is pictured in the README.

---

## v1.6.4 — A direction change in one write, lost writes, and how fast the device follows

The control loop decides as before; it writes a direction change in one request instead of up to four. After updating, restart Home Assistant.

- **A direction change in one write.** Starting, reversing or stopping the battery set the flash flag, the other limit, `acMode` and the limit in up to four requests in a row, a few milliseconds apart; a stop wrote both limits in two. They now go in one request, the way Zendure's own integration drives every SolarFlow. A device that drops a command following the previous one within ~1.3 s can no longer lose the limit of a direction change that way. Should a device refuse several properties in one request, the integration writes them one at a time from then on, as before, and says so in the log. Trim steps were always one property and stay so.
- **Lost writes.** A new measured diagnostic checks every limit write against the device's next report and counts the ones it did not keep, by the time since the command before it (under 1.3 s, 1.3 to 2 s, 2 s or more). Zendure's own integration measured that a SolarFlow drops a command that follows the previous one within ~1.3 s; this tells whether that holds for your model and how often the trim loop runs into it. In the dashboard under *Measured → Control*.
- **Documented:** how fast the device follows a limit write, measured on the grid meter: power starts after about 8 s from standstill and stops after about 3 s, in line with the figures of Zendure's own integration (8.4 s and 2.3 s). See [How fast the device follows](README2.md#how-fast-the-device-follows).
- **Clearer setup menu.** The first option read *Zendure device (battery or P1 meter)*, and a user with a Shelly took the second one, *External P1 meter*, and never added the battery. It now reads *Zendure battery — start here (also a Zendure P1 meter)*, and the second one *External grid meter (HomeWizard, YouLess, EcoTracker, Shelly)*, in all eleven languages. The device keeps its name *External P1 meter* and its entity IDs.
- **Tile and gauge names without the device name.** The dashboard's tiles and gauges now carry `name: type: entity`, so they read *Battery 1 State of charge* instead of *Zendure SolarFlow 2400 AC Battery 1 State of charge*, cut off after a few words. The label still comes from the integration, in your language. Needs Home Assistant 2025.11 or later; on an older release the automatic dashboard leaves the names as they were. An existing dashboard is not changed: delete it and tick *Create the Zendure RestAPI dashboard* under **Configure** to get the new one.
- **A section per battery pack.** The dashboard had one section, *Battery 1*, which is all the 3000 Mix AC+ has. A device with more packs, like a 2400 AC with two, now gets *Battery 2* and further sections, and a *Battery n Power* tile next to *Battery 1 Power*, for every pack with entities. An existing dashboard is not changed: delete it and tick *Create the Zendure RestAPI dashboard* under **Configure**.
- **The dashboard fits other models better.** Tested on a 2400 AC: the automatic dashboard now leaves out entities that are disabled (such as the pack firmware), finds the external meter under its real entity ids (another language or a renamed device gives other ids than `sensor.external_p1_meter_*`), and hides the charge and discharge efficiency gauges until they hold a number instead of showing *not numeric*.
- **2400 AC: Legacy mode.** The 2400 AC reports `OldMode` where the 3000 Mix AC+ reports `oldMode`, so *Legacy mode* stayed empty on it. Both spellings now fill the same sensor.
- **Diagnostics name the pack model.** The download lists per pack the first and fourth character of the serial, `packType`, and the model and capacity read from them. The serial itself stays redacted; those two characters name a product line, not a unit.

---

## v1.6.3 — Measured diagnostics

No change to the control loop. After updating, restart Home Assistant.

- **Ten measured diagnostics.** The battery now measures what its settings assume: charge and discharge efficiency per block, round trip efficiency AC and DC per cycle, usable capacity, full cycles, standby draw, response time and grid tracking error. Price control adds the realized margin per day, next to the expected margin. They keep across restarts, appear in the dashboard in a view of their own, *Measured*, and come with their basis in the diagnostics download. See [Measured diagnostics](README2.md#measured-diagnostics).
- **Dashboard:** the measured diagnostics have a view of their own, *Measured*, each with its trend; the text under *Operation mode* adds the meter in use, foreign writes and trim writes.
- **The dashboard is made by default.** Adding a battery creates the dashboard *Zendure RestAPI* unless you untick the option; an installation updated to v1.6.3 gets it once at the next start. An existing dashboard is left alone, and one you deleted is not made again unless you ask for it under **Configure**.
- **Standby draw warning.** A repair appears when the battery draws more than 15 W at rest over at least an hour; usually Backup mode is not set to `closed`.
- **New entities keep the device's entity id prefix.** Recent Home Assistant releases put the area name in front of the entity id of a new entity, so a battery in an area got `sensor.<area>_zendure_…` for its new entities next to `sensor.zendure_…` for the rest, and the dashboard left them out. New entities now take the prefix of the device's existing ones. The entities v1.6.2 and v1.6.3 added with an area prefix are renamed once.
- **First measurements** on the reference installation: a cycle returned 86.2 % AC, where the two block efficiencies multiplied give 90.4 %. Price control's efficiencies at about 93 % each make the day plan count the real cycle.
- **Docs: a second model and meter tested.** A user report confirms the SolarFlow 2400 AC (read-out complete, `smart_matching` follows limit writes within about two seconds) and the Shelly Pro 3EM as grid meter for the control loop. *Before you start* now also covers the two ways to keep Zendure's own control out (Custom Mode without its default rule, or *Add to HEMS* off), the app's Safe power setting, the ceiling for both directions, and why *Max discharge power* and *Max charge power* start at 800 W.

---

## v1.6.2 — Price control after a reload or a slow restart, a second-controller warning, and the reference in reading order

No change to the control loop. After updating, restart Home Assistant.

- **Price control keeps working after a reload or a slow restart.** Updating from v1.6.0 to v1.6.1 could leave Price Control switched on but no longer writing the Operation mode, when it was set up after Home Assistant counted as started: on a reload of the integration, or on a restart that waits for a slow integration or a backup first: its *Status* stayed `off`, and the battery kept the last mode it had. Switching Price Control off and on again cleared it. Fixed: the one-time carry-over from v1.6.0 and the presets no longer depend on a second pass that a reload does not make.
- **Second controller warning.** When something else moves the battery limits while the integration steers — the Zendure app still on an energy plan of its own, or an automation of your own — the new binary sensor *Second controller* turns on and a repair appears under *Settings → Repairs*, saying what to do: choose **Custom Mode** under **Energy plan** in the app, or stop the other writer. Threshold five foreign writes in a quarter of an hour (the app's own control moves the limit about every 20 seconds, some 45 times); not in `standby`, where something else steering is your choice; a direction the device closes itself at its SOC bound does not count. Clears after an hour without. *Foreign writes* in the controller status now count always, not only while the trace records.
- **Documented:** the device tapers the last percent of a charge (2.8 → 1.8 → 1.2 kW, then stop at 100 %); seen three times, so now under [Device support](README2.md#device-support).
- **Dashboard:** the battery serial number is no longer on it, so a screenshot shared on a forum does not show it (the sensor stays, under diagnostics). With *Net metering* on, the export factor and surcharge tiles are hidden, as they are not used then. *Export price* has its own icon.
- **Cell voltages with two decimals** (3.51 V instead of 4 V), pack and DC bus voltage with one.
- **Documented:** *Battery state* `Discharging` at 0 W, and what *Fault level* is ([Supported entities](README2.md#supported-entities)).
- **This reference** opens with a list of contents, and its chapters follow the order you read them in: install, use, how it works, energy and measurements, reference. Every heading and link stays the same.

---

## v1.6.1 — One set of modes for fixed prices and the day plan

No change to the control loop. After updating, restart Home Assistant.

- **One set of modes for both ways of deciding.** The cheap price mode, the expensive price mode and the in-between mode now drive the day plan too, and the day plan plans with them: `smart_charge_only` plans no charging from the grid, `smart_discharge_only` plans covering the house only. In v1.6.0 the day plan always charged and discharged at full power. The *Net metering mode* select is gone; the in-between mode does its job.
- **Presets that follow your choice.** Switching *Decision* or *Net metering* fills the three modes in once: fixed prices `quick_charge` / `smart_discharge_only`, the day plan `quick_charge` / `quick_discharge`, and in between `smart_matching`, except the day plan with net metering: `standby`. Replayed on 30 days (the simpler modes replay in [Price control](docs/price_control.md); not comparable with the € 1.58 of v1.6.0): with net metering the day plan earns € 1.73 a day resting in between against € 1.67 holding the grid at zero; without, € 0.67 against € 1.02. See [Price control](docs/price_control.md).
- **Updating from v1.6.0 changes nothing in what the battery does**: the modes are set once to what v1.6.0 did (with the day plan: `quick_charge` and `quick_discharge`; with net metering on: the former net metering mode as in-between mode). The *Net metering mode* entity is left behind as unavailable; remove it under *Settings → Entities*.
- Various presentation, documentation and consistency updates. One of them can touch an automation: *SOC calibration status* now reads `normal` or `calibrating` (it showed *uncalibrated* and *calibrated*, which was wrong).

---

## v1.6.0 — Dynamic tariffs with a day plan, eleven languages and a dashboard

No change to the control loop. Builds on v1.5.6: the day plan, the history of prices, and more of the dashboard.

**Price control with a day plan**

- **Price Control**, a device of its own: **Add integration → Zendure RestAPI → Price control**, choose the battery and a price sensor, switch it on. Off by default. See [Price control](docs/price_control.md).
- Two ways to decide, chosen with *Decision*: **fixed prices** (a cheap and an expensive price, with a mode per band), and the **day plan**: over the Nord Pool prices of today and tomorrow (HACS integration) it works out per quarter of an hour whether to charge, discharge or neither, by dynamic programming over the energy in the cells.
- **The day plan trades**: it charges with `quick_charge` and discharges with `quick_discharge` at the battery's full power; the mode selects per band are for fixed prices (changed in v1.6.1: the modes drive the day plan too). The **expected house load** values the part of a discharge that covers the house at the import price.
- **Separate import and export prices**, each spot × factor + surcharge, with a *Net metering (export = import price)* switch for as long as a kWh sent to the grid is worth the import price, and a *Net metering mode* that takes the place of the in-between mode while it is on: `standby` by default, since moving energy through the battery then only costs losses and wear (changed in v1.6.1: the Net metering mode select is gone, and that reasoning was too short — see v1.6.1).
- **Conversion losses** on both sides, **wear** and a **minimum margin** per kWh, all entities. The margin is an amount per kWh, not a percentage.
- Sensors *Electricity price*, *Import price*, *Export price*, *Plan* (the charge and discharge blocks ahead, each with the power its mode runs at) and *Expected margin*, and a *Status*.
- *What the price sensor holds* — spot price incl. VAT, spot price, or the whole import price — asked when adding Price Control and under **Configure**. Prices in cents or per MWh are converted; *Electricity price* is always in Home Assistant's currency per kWh.
- Replayed on 30 days of a real installation: € 1.58 a day while net metering lasts, the same as a full home-energy planner on those days, against € 0.21 for the fixed prices.
- A step-by-step [Nord Pool setup](docs/price_control.md#setting-up-nord-pool-for-the-day-plan), with both prerequisites (Nord Pool and ApexCharts Card from HACS) and the tariff settings for other contracts and countries.

**The dashboard, created for you**

- Tick *Create the Zendure RestAPI dashboard* when adding the battery, or later under **Configure**. The dashboard **Zendure RestAPI** gets the entity IDs, gauge ranges and sections of your own devices; an existing one is never overwritten, and a section whose entities are all missing is left out with its text. See [Dashboard](README2.md#dashboard).
- Two views: *Zendure RestAPI* and *Price Control*. The *Price Control* view shows the day plan with its blocks and every setting as a tile with a slider, a select or a toggle.
- **Day plan chart**, at the bottom of the *Day plan* section: today's plan as a step line — charging below zero, discharging above — with the measured grid and battery power up to now. It uses [apexcharts-card](https://github.com/RomRider/apexcharts-card) from HACS and is added only when that card is installed.
- The *Zendure P1 Meter* section shows the energy counters; the *External P1 Meter* section shows power, status and energy.
- The dashboard file is now `dashboard/zendure_restapi.yaml`; `dashboard/zendure.yaml` is gone.

**Eleven languages**

- **Entity names are translated** — in the same eleven languages as the setup screens: `Laadtoestand`, `Ladezustand`, `État de charge`. Battery packs read as `Accu 1 temperatuur`, `Batterie 1 Temperatur`. The operation modes keep their technical names.
- **Entity IDs stay English**, whatever the language: built from the English name, so dashboards, documentation and automations match everywhere. Existing IDs are untouched. See [Languages](README2.md#languages). English names are exactly those of v1.5.5.

**Other**

- *Tested setups* moved from the short READMEs to [Supported products](README2.md#supported-products).
- The options screen of a battery is titled *Options* now that it holds more than the polling interval.

---

## v1.5.0–v1.5.6 — An external meter, several meters, eleven languages and the SOC bounds

- **An external P1 meter as the grid reading (v1.5.0).** A second meter for both loops: YouLess LS120 first, read directly and counted per telegram rather than per request. A `Meter source` select — `zendure`, `external`, or `auto` with the Zendure meter as fallback after 5 s without a telegram (default `auto` since v1.5.1, which without an external meter is the old `zendure`). Controller status `meter_source` and `meter_active`; trace columns `meter_source` and `external_w`. The README split in two: the short `README.md` and this reference.
- **More meters and models (v1.5.1).** HomeWizard P1 (local API v1), EcoTracker, Shelly Pro 3EM, and the Zendure P1 meter or Smart Meter 3CT read directly, so a Zendure P1 meter is no longer needed for the smart modes. Model names for the SolarFlow 800 Pro 2, 4000 Mix AC+ and 4000 Mix Pro; power entries up to 5,000 W; pack model and capacity from the serial number and `packType`.
- **A stale meter does not steer (v1.5.1).** An external meter counts as live only once its telegram time moves: a YouLess with its P1 cable out for 52 days kept answering with the same time and −7 W, and its first telegram after a restart was accepted. `external_w` stays empty without a current telegram.
- **One battery steers at a time (v1.5.1).** A second battery in a smart mode stands aside with status `blocked` instead of correcting the same deviation again; the first keeps steering until it leaves the smart modes.
- **The external meter as a device of its own (v1.5.2)**, added under *Add integration*, with power, status (`live`, `stale`, `unreachable`), telegram age and, for HomeWizard and YouLess, the energy registers; a reader set on the battery in v1.5.0 or v1.5.1 moves into its own entry on the first start. HomeWizard P1 meters are discovered, the address is tried before saving. Translations of the setup screens in eleven languages; minimum Home Assistant 2025.2.0; validation with HACS and hassfest on every push.
- **Several external meters (v1.5.3)**, each battery choosing one with its *External meter* select, and any Home Assistant sensor as an external meter, with an optional separate export sensor (Zonneplan, DSMR, the Home Assistant YouLess integration).
- **The SOC bounds in the control loop (v1.5.4)**, the last change to the loop in the 1.5 series. At `upper_limit` charging is not opened, at `lower_limit` discharging is not; the other direction stays open and the trim loop leaves a closed direction alone. Replayed over an hour with the device refusing one side: limit writes 309 → 130 and 177 → 0 when full, 437 → 76 and 366 → 0 when empty, with the same grid, since the device refused that energy anyway. The status names it: `charging blocked: battery full (upper limit)`.
- **Documentation (v1.5.5):** [zenSDK and this integration](README2.md#zensdk-and-this-integration), both P1 meters measured side by side (the YouLess sees a load step 0.9 s earlier; the Zendure meter repeats its previous value in 28 % of the seconds, see [Why](README2.md#why)), and [keeping the status in the history](README2.md#keeping-the-status-in-the-history).
- **Names in eleven languages, a dashboard on request, and Price Control (v1.5.6, released as part of v1.6.0):** 133 entity names translated, entity IDs kept English; the dashboard made for your own devices on request and never overwritten; Price Control as a device of its own with a cheap and an expensive price and a mode per band, writing the Operation mode only when the band changes.

---

## v1.4.0–v1.4.3 — A rest state, no settling hold, and settings from measurement

- **No settling hold.** `holding` follows `Direction change delay` (default 0) instead of a constant of its own that was armed on every start: it followed `starting` in 28 of 28 observations, 17 of them from standstill, some 280 seconds of doing nothing on a busy evening. Measured in `manual` first: a reversal costs no more dead time than an ordinary step (1–5 s against 1–6 s), and 2000 W charge to 2000 W discharge in one command took 1 second.
- **A rest state.** With both of its own limits at zero over two consecutive polls, the controller hands `smartMode` back so the inverter can drop to its low-power state: 30 W from the cells with the flag set, 5 W with it clear (Backup mode `closed`). Waking costs nothing measurable; every limit write sets the flag first. The first version could never enter (it gated on a flag that goes false on every wind-down); found on trace and fixed in v1.4.1. A `Rest delay` setting from a first attempt did nothing measurable and was removed.
- **Defaults from measurement (v1.4.2).** `Start discharging at import` 5 W instead of 30 (median error 3 W over a night, 89% of the time within 10 W); `Mode threshold` and `Trim threshold` up to 200 W; `Max charge power`, `Max discharge power` and `Manual power` in steps of 100 W.
- **Trace.** Files roll over at about 5,000 rows (an hour at a one-second meter, some 150 kB) instead of 100,000, at a point drawn per file; one recording keeps one timestamp with a sequence number per file. `soc_limit` was added as a twenty-first column (v1.4.3): read the CSV by name, not by position.
- **Findings documented (v1.4.3).** Conversion loss on discharge `P_DC = 1.027 × P_AC + 32.9`, a fixed 33 W and 97.4% at the margin; 143 to 146 W of loss when charging at 3000 W; usable capacity 93.2 Wh at the AC port and 88.3 Wh at the cells per percentage point; 5 W idle at a SOC limit, 29 W only in the seconds before the rest state takes over; when `SOC limit status` changes against what the device accepts. Known limitation: at a SOC limit the controller keeps ordering, so the rest state does not engage there.

---

<a id="v130v135--two-write-thresholds-you-can-set"></a>

## v1.3.0–v1.3.5 — Two write thresholds you can set

- **Added `Mode threshold` and `Trim threshold`**, the smallest adjustment each loop bothers to write. They replace two constants of 10 and 40 W and default to those values, so nothing changes until they are raised on purpose. Range 0 to 500 W.
- Both apply to **adjustments only**. Opening a direction is never gated: the mode loop skips the threshold while starting, and the trim loop is only entered while a direction is already running. A threshold above the day's surplus therefore cannot leave the battery idle.
- **What the numbers do, and what they do not.** Scoring 1818 writes over four hours by the grid error four seconds after each one against the three seconds before it, the optimum came out at mode 125 and trim 350: from 1818 writes to 318, and from +13.8 to +81.6 Wh. Measured again on the hardware against churn — import and export integrated separately, which is the quantity that costs money — the same settings came out **worse**:

  | | Mode 125 / trim 350 | 10 and 40 |
  |---|---|---|
  | Churn | 126 Wh/h | **110 Wh/h** |
  | Band, p5 to p95 | 481 W | **303 W** |
  | Writes per minute | 3.5 | 8.4 |

  The first measure rewards few large corrections: a write at 300 W of error scores well while the error is allowed to grow in between. What matters is that the error stays small, and only churn sees that. The two windows were not equally restless, so this is a direction rather than a verdict — but the shipped defaults stay at 10 and 40 until a run alternating the two settings in blocks says otherwise.
- The two buffers, the two start thresholds and the two minimum powers now run to 200 W rather than 1000, and every setting in watts steps by 5.
- Fixed a `TypeError` introduced with the thresholds: they read their setting with a default argument where `ZendureSettings.get_int()` takes none, so the mode loop raised on every cycle and wrote nothing at all. Observed as 74 seconds of `smart_matching` doing nothing while 900 W of surplus went to the grid. The test harness now mirrors the real signatures — it had been the lenient one, which is why the call passed there and raised on the device.

---

## v1.2.0–v1.2.2 — Standby lets the device sleep

- **Standby now hands the flash flag back.** The smart modes force `smartMode` to 1 so their frequent limit writes stay out of flash, and nothing put it back, so the device stayed awake at its full idle draw. Standby writes `smartMode` 0 once on entry and nothing after. Measured on a SolarFlow 3000 Mix AC+, cell draw with nothing running:

  | Backup mode | `smartMode` | Cell draw |
  |---|---|---|
  | economic | 1 | 36 W |
  | economic | 0 | 35 W |
  | closed | 1 | 29 W |
  | closed | 0 | **5 W** |

  Necessary but not sufficient: **Backup mode must be set to `closed` by hand**. That is a standing choice about the backup outlet — closing it gives up the sub-10 ms changeover — and not something to toggle on every standby, so the controller leaves it alone. With both applied, idle drops by roughly 0.75 kWh a day.
- An owned limit is still cleared first, on the cycle before, so the cleanup command does not land in flash. Standby continues to touch no limit at all, which is what keeps the `writer` column in the trace meaningful.

---

## v1.1.0–v1.1.3 — The trim loop and the sample trace

- **The controller became two loops.** The mode loop runs on the battery poll and owns mode, direction and safety; a trim loop subscribed to the meter adjusts the limit within the running direction once per sample. It cannot start, reverse or end a direction, so every expensive decision stays with the loop that has fresh battery data. Added `Trim strength` (30–100%, default 80): how much of the *remaining* error to correct per sample — remaining, because the loop subtracts what it has already ordered and not yet seen.
- **A fault now stops the battery.** `Meter max age` is enforced at last, and a missing, stale, non-numeric or implausible reading writes both limits to zero rather than steering on a guess.
- **Added a per-sample CSV trace** in `config/zendure_restapi/`, started and stopped by the **Trace recording** switch. One row per meter sample, recording what was measured and what was commanded, and scoring nothing: band, error in watt-hours and recovery time are all defined afterwards, on the file. The `writer` column names whoever moved a limit, including `foreign` for a setpoint this integration did not write — so a device managing itself can be recorded under the same conditions and measured against the same yardstick as the loops here. Telling the two apart needs a short history of this controller's own writes rather than only the latest, because the device's report lags a write by a sample or two.
- **Fixed the mode loop dropping reductions from its bookkeeping.** It booked what a new limit asks for beyond what the device delivers, clamped at zero, so increases were recorded and decreases were not. On a falling load or a mode change the trim loop then saw the whole deviation as fresh, ordered a second reduction on top of the one in flight, and drove the limit to zero — after which the battery stopped and the mode loop needed a start plus a settling hold, some thirty seconds of doing nothing. Measured three times with an identical signature. The difference is now taken signed.
- **Fixed `pack_dc_w` reading an AC-side field instead of the cells.** Derived from `packInputPower` and `outputPackPower`, which sit on the AC side like the rest, it duplicated `battery_ac_w` in every row and the converter loss it exists to expose stayed invisible. It now sums `packN.power` across the packs, signed by each pack's state.
- **Fixed a race in the idle test.** A payload that may predate the most recent trim write is no longer treated as idle, so a reversal cannot be written into a running inverter.
- Fixed `Battery power` being permanently unavailable since v1.0.3, and a status message that reported `within thresholds` for a direction the mode had ruled out.
- The trim loop now runs during the settling hold and on the starting cycle; it used to be disabled in both, which left short load events handled entirely at ten-second granularity.
- Every setting in watts shares one step of 5 W, and the six that express a distance from zero on the grid — the two buffers, the two start thresholds and the two minimum powers — share one range of 0 to 200 W.

---

## v1.0.0–v1.0.4 — First stable release

The point at which every defect found against live hardware had been fixed and the remaining unknowns were documented rather than suspected.

- **v1.0.0** adds `Direction change delay`, a pause between opposite directions. The smart modes already wound a direction down before starting the other, but the quick and manual modes wrote their target immediately, so a mode switch could reverse several kilowatts within one cycle. Also adds a `LICENSE` file and `DEBUG` logging of every controller decision.
- **v1.0.1** fixed a deadlock between two sources of truth: the wind-down branches trusted the controller's memory while the step function derived direction from the device. Observed as *waiting for idle before discharge* while the battery charged at 3 kW. Direction is now reconciled against the device every cycle.
- **v1.0.2** fixed two pieces of logic undoing each other — reaching the deadband cleared the remembered direction while reconciliation restored it, 98 times in 100 minutes on hardware.
- **v1.0.3** added `Battery power`, one signed figure, positive while discharging.
- **v1.0.4** characterised the P1 meter against an independent reader through a splitter, about 1,300 paired samples: accurate and phase-consistent, but 0.4 to 1.1 seconds behind, with no cumulative counters.

---

## v0.8.0–v0.9.9 — Meter, energy and thresholds

- **Fixed a permanent offset**: battery power was read on the DC side, larger than the AC side by the converter's own consumption, so the loop settled exporting by roughly that loss instead of importing by the buffer.
- **Fixed the sign of `Charge buffer`.** The two buffers carried opposite meanings under one name; both now mean watts of grid import.
- **Fixed a mode running a direction it forbids** — `smart_charge_only` discharging at 200 W because the device happened to be discharging when the mode was selected.
- **Removed `Invert meter sign`**, verified against a second meter on the same connection: 2088 W on the Zendure against 2059 W on the reference reader, both positive while importing.
- **Fixed a diagnostics leak**: the battery serial travelled in `flat_data` as `pack1.sn`, which exact-match redaction did not cover.
- Both start thresholds renamed and made positive, so which side of zero they sit on is carried in the name rather than in the sign.
- `Min charge power` and `Min discharge power` became floors that raise the target, rather than gates that decline to act. They apply in every smart mode.
- Energy counters integrate AC-side fields rather than the DC pack reading, matching the side the meter is on. Added `PV energy`, `Charge efficiency` and `Discharge efficiency`.
- `chargeMaxLimit` became writable as `Charge power limit`; brand images added; minimum Home Assistant version raised to 2024.10.0.

---

## v0.7.0–v0.7.1 — Energy dashboard

- v0.7.1: fixed the options flow resetting every controller setting, because it replaces the entire options dict rather than merging into it.
- v0.7.0: energy counters integrated trapezoidally from power, restoring across a restart. Gaps beyond five minutes are skipped and implausible readings ignored.

---

## v0.4.0–v0.6.0 — Operation-mode controller

- v0.6.0: version aligned across the integration, release script, dashboard and session reports.
- v0.5.3: settling period measured in seconds rather than polling cycles.
- v0.5.2: removed the `passive` mode; with `standby` no longer writing, the difference favoured `standby`.
- v0.5.1: smart modes deadlocked after any restart. Direction is now read from the device rather than from the controller's memory.
- v0.5.0: `standby` writes nothing at all. It previously forced both limits to zero on every poll, which on a device running its own energy manager produced a square wave at the polling period.
- v0.4.2: fixed stale readings outside the smart modes, and made the power ceiling the lower of setting and device.
- v0.4.1: discharging never started, because the idle test compared measured pack power against a 30 W band while the inverter's own draw is around 41 W.
- v0.4.0: seven operation modes executed once per poll. Corrected `gridReverse`.

---

## v0.1.0–v0.3.0 — Foundation

- v0.3.0: clearer entity names throughout.
- v0.2.1: corrected the `minSoc` range from the documented 0-50 to 0-100.
- v0.2.0: P1 meter support; corrected `socSet`, `minSoc` and `totalVol` scaling and the `oldMode` key.
- v0.1.0: local HTTP client, mDNS discovery, dynamic entity creation driven by the keys the device actually reports.

---

> **Disclaimer:** Not affiliated with or endorsed by Zendure. Provided as-is, without warranty. Use at your own risk.

Licence: Apache 2.0 since v1.7.0; v1.6.x and earlier under MIT — see [LICENSE](LICENSE) and [NOTICE](NOTICE).
