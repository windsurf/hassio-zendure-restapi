# Zendure RestAPI – Virtual cluster

A **Virtual cluster** shows how a cluster of batteries would regulate in your house, before you buy a second one. It makes up to three copies of one of your batteries, groups them in a cluster of their own and lets them steer on a **virtual P1 meter** fed by your real house load.

**Nothing happens for real.** The Virtual cluster writes nothing to your battery, does not claim the grid, and your battery keeps doing exactly what it does now — with its own Operation mode, its own automations, its own meter. The test costs computing power and a little database, nothing else.

```
real (unchanged)                       virtual (writes nothing real)
P1 meter ──┐                           virtual P1 = house load × Load factor − copies
           ├─► house load ────────────►        │
battery ───┘   (P1 + battery power)     Virtual cluster
                                        ├─ Virtual copy 1  twin (offsets 0 by default)
                                        ├─ Virtual copy 2  twin SoC + offset
                                        └─ Virtual copy 3  twin SoC + offset
```

## Contents

1. [How a copy works](#how-a-copy-works)
2. [Setting up](#setting-up)
3. [Settings](#settings)
4. [Entities](#entities)
5. [Dashboard](#dashboard)
6. [Using it](#using-it)
7. [What it does not test](#what-it-does-not-test)

---

<a id="how-a-copy-works"></a>

## How a copy works

Each copy is this integration's own controller — mode loop, trim loop, hold after a direction change, SOC bounds, measured diagnostics — on a model of the device instead of the network. It starts with your battery's settings: maxima, minimum and maximum SOC, buffers, thresholds, trim strength, everything you tuned.

The model of the device copies your battery's report once — product, firmware, every static value — and moves the rest itself, as a SolarFlow 3000 Mix AC+ was measured to:

| | |
|---|---|
| A written limit is in the device after | 1.8 s |
| From standstill, the first power after a write | ~8 s |
| From standstill, full power after the first | ~2 s (1500 W/s; since v1.7.2, before 200 W/s) |
| A running battery changes its power at | 200 W/s |
| A stop is complete after | ~3 s |
| Conversion, discharging | a fixed ~33 W plus 2.7 %: cells = 1.027 × AC + 32.9 W (since v1.7.4; before, 95 % both ways) — 37 W of loss at 150 W, ~111 W at 3 kW |
| Conversion, charging | cells = 0.967 × AC − 44 W (since v1.7.4): 2856 W into the cells at 3 kW as measured; the fixed ~44 W from a second, independent series on the same model (at 50 W AC next to nothing reaches the pack, measured on the DC side) — 41 % stored at 80 W, 53 % at 100 W |
| Draw at rest | 29 W with smartMode 1, 5 W with 0 |
| Energy per percent, discharging | the usable capacity measured on your battery over the range it was measured on (e.g. 7.97 kWh over 100 → 5 %: 84 Wh) |
| Energy per percent, charging | that divided by the measured round trip efficiency of the cells (0.96: 87.5 Wh) |
| Without measurements | the nominal pack capacity over 100 %, both ways |

**Why the fixed part matters** (v1.7.4). With one 95 % a copy lost about 8 W at 150 W, a quarter of what the real inverter loses there. A night at the base load drained a copy far too slowly, so the Virtual cluster could not show what stopping at low demand or concentrating saves. Since v1.7.4 a copy at 150 W draws about 187 W from its cells, as your battery does; the grid figures of the Virtual cluster do not change, only how fast a copy's state of charge falls or rises. The measurements are of a SolarFlow 3000 Mix AC+; another model may have another fixed part.

Since v1.7.2 the copies follow your battery's state of charge in step. Measured with `follow_source`: before, a copy ran 8 % fast charging and 4 % fast discharging, so it was full about 13 minutes early over a whole charge; a copy also reached full power in a quick mode some 15 s after your battery did. *Virtual cluster start* in the log and the diagnostics show which energy per percent the copies use (`measured` or `nominal`).

**The virtual P1 meter** is a device of its own, *Virtual P1 meter*, under the Virtual cluster:

- **House load** = real grid + AC power of your battery.
- **Power** = house load × *Load factor* − what the copies deliver. This is what the copies steer on.

It is computed on every sample your battery's own trim loop gets, so it is as fast as your real meter. Your battery's power comes from its last poll: for up to one poll after your battery changes its power, the house load is off by that change. Since v1.8.7 the *House load* sensor counts these phantom peaks: a jump of 300 W or more while your battery's reading stayed the same, taken back by its next reading within 15 s. The attributes `phantom_peaks_today`, `phantom_peaks` and `phantom_wh_today` show how often it happens and how much energy it is; the copies are not corrected for it.

---

<a id="setting-up"></a>

## Setting up

*Settings → Devices & services → Add integration → Zendure RestAPI → Virtual cluster (simulated).*

Not next to a battery cluster (v1.7.3): the two exclude each other, since the Virtual cluster is the test before you buy. With a battery cluster set up, adding a Virtual cluster is refused, and the other way round.

Choose the battery to copy. That is all: the Virtual cluster appears with three copies, follows your battery's Operation mode, and the dashboard **Virtual Cluster** is made.

One Virtual cluster at a time. Delete it like any entry; its devices and entities go with it, and the dashboard *Virtual Cluster* when no cluster is left.

**Your battery steered by something else.** When this integration only monitors your battery — Operation mode `standby`, and your own automation or a HEMS sets the limits — `follow_source` runs the copies in standby too. Choose a mode for the Virtual cluster yourself, `smart_matching` for instance: the copies then regulate on the virtual P1 while your battery carries on as before.

---

<a id="settings"></a>

## Settings

On the device *Virtual cluster*, and per copy on the copy's own device (*Virtual copy 1/2/3*, since v1.7.3):

| Entity | Values | Default | |
|---|---|---|---|
| Operation mode | the cluster's modes, and `follow_source` | `follow_source` | `follow_source` runs the mode your battery runs, so also what your planner or Price Control chose; `manual` on your battery means standby here. A Price Control of the Virtual cluster itself (v1.8.0) writes a mode of its own here, which ends `follow_source`; switched off, it sets `follow_source` again |
| Copies | 1–3 | 3 | another number sets the cluster up again; *Clones* until v1.7.2 |
| Load factor | 1–3, step 0.5 | 1 | 1 is your house; 3 gives each copy about what your battery gets now |
| *Virtual copy n* SoC offset (copy 1 / 2 / 3) | −50 … +50 % | 0 / −20 / +15 | applied at the start and at *Reset copies* only; only the differences count, since the set is centred on your battery (v1.7.2, see [Where the copies start](#where-the-copies-start)); copy 1 since v1.7.2 |
| *Virtual copy n* Extra response time (copy 1 / 2 / 3) | 0–10 s, step 0.5 | 0 / 1 / 3 s | a write is in that copy this much later than the measured 1.8 s, as another unit or firmware might answer; applies at once; copy 1 since v1.7.2. With both offsets of copy 1 at 0 it is the twin of your battery |
| *Virtual copy n* Max share (copy 1 / 2 / 3) | 0–5000 W, step 50 | 0 | the most that copy gives or takes in the group, as *Max share* on a battery under a real cluster; 0 is its own maximum; applies at once, in every mode — also quick and `follow_source`, so leave it at 0 to compare a copy with your battery (v1.7.2) |
| Reset copies | tick under *Configure* (since v1.7.3; *Reset copies* since v1.7.4; until v1.10.2 also the button *Reset*), not stored | | every copy still, both limits 0, the copies started again around your battery's state of charge of that moment |
| Charge/Discharge buffer, Start discharging at import, Start charging at export | as on a battery | your battery's | |
| Stop charging below, Stop discharging below, Stop after, Start after | 0–500 W; 10–120 s (v1.7.4) | 50 W, 50 W, 30 s, 30 s | capped at *Concentrate below*, as on a battery cluster; *Start after* also holds the secondaries back on a short peak (see [Peaks](cluster.md#how-it-regulates)) |
| Raise after | 0–120 s (v1.8.3) | 15 s | as on a battery: a running discharge of a copy goes up for a rise of more than the margin only once it has lasted this long; every copy follows this value |
| Soft start after | 0–30 s (v1.9.3) | 10 s | as on a battery: from standstill a demand without a jump starts after this instead of *Start after*, 0 = off; every copy follows this value |
| Soft start above | 0–500 W (v1.9.3) | 100 W | as on a battery: the soft start only for a demand that stayed at least this during the wait; every copy follows this value |
| Keep converter ready | switch (v1.9.9) | on | as on the [cluster](cluster.md#entities): the primary copy holds 30 W with nothing to do and turns at those 30 W; the other copies go to 0 W without an order |
| Concentrate below, SoC balance, Redistribute every | as on the cluster | 300 W, 15 points (v1.8.5), 30 s | |
| Rebuild dashboard | tick under *Configure* (since v1.7.3; until v1.10.2 also a button), not stored | | builds *Virtual Cluster* again |
| Reset settings | tick under *Configure* (v1.7.3), not stored | | every setting above and on the copies back to its default: Copies 3, Load factor 1, the offsets, response times and Max share of the table, Operation mode *Follow source*, buffers, start thresholds, stop limits, *Stop after*, *Start after*, *Raise after*, *Soft start after* and *Soft start above*, *Keep converter ready* (v1.9.9), *Concentrate below* and *Redistribute every*; your battery and Price Control are not touched; the copies keep running, tick *Reset copies* as well to start them with the new offsets |
| Apply profile | tick under *Configure* (v1.10.2), not stored | | *Stop charging below* and *SOC protection* of the group from your country and contract; the cluster's *Cost price* (v1.10.3); your own battery is not touched. See [The first hour](first_hour.md#on-a-cluster) |
| Reset economics | tick under *Configure* (v1.10.3; until then a button), not stored | | the books of the cluster, its *Realized margin* and *Control cost* start afresh, their history and statistics are deleted; see [Economics](economics.md#reset-and-limits) |

Since v1.10.3 every step is a tick under *Configure* on the Virtual cluster's entry and none is a button: a deliberate step rather than a tap away, with the lightest first — *Apply profile*, *Reset copies*, *Rebuild dashboard*, *Reset settings*, *Reset economics*. Until v1.10.2 *Reset*, *Rebuild dashboard* and *Reset economics* were also buttons; an automation that pressed one needs another way.

**Updating to v1.7.3: delete and add again.** Note your settings, delete the Virtual cluster while still on v1.7.2 (its dashboard at `/zendure-cluster` goes with it), update, restart Home Assistant and add the Virtual cluster again. It then starts with the names, entity ids and the dashboard `/virtual-cluster/virtual-cluster` of v1.7.3 at once; nothing of value is lost but the history of the test. Kept instead, it is moved over as below.

**Names since v1.7.3.** A copy is *Virtual copy n* whatever the model you copy, so its entity ids stay the same when you copy another battery; until v1.7.2 it was *Virtual Mix n*, or *Virtual battery n* for a model without "Mix", and its ids move once from `…virtual_mix_n_…` to `…virtual_copy_n_…`. Copy 1 with its offsets at 0 is the twin of your battery. The three settings of a copy moved from the device *Virtual cluster* to the copy's own device and lost "clone n" from their name; *Response offset* is now *Extra response time*, as the dashboard always called it. On an existing installation the entity ids move once, history included: `number.virtual_cluster_soc_offset_clone_2` → `number.virtual_copy_2_soc_offset`, `number.virtual_cluster_response_offset_clone_2` → `number.virtual_copy_2_extra_response_time`, `number.virtual_cluster_max_share_clone_2` → `number.virtual_copy_2_max_share`, `number.virtual_cluster_clones` → `number.virtual_cluster_copies`. An id you renamed yourself stays. Tick *Rebuild dashboard* afterwards. With fewer copies, the settings of a copy that goes are removed with it; their values are kept for when it comes back.

---

<a id="entities"></a>

## Entities

**Virtual cluster:** the settings above, and Controller status (*Status* until v1.10.2; `sensor.virtual_cluster_status` moves once to `sensor.virtual_cluster_controller_status`, history included), Battery power, State of charge (*Group power* and *Group state of charge* until v1.7.2; ids `sensor.virtual_cluster_battery_power` and `sensor.virtual_cluster_state_of_charge`), Batteries taking part, *Control cost* (v1.9.9), *Relay cost* and *Cost price* (v1.10.3: the books and the copies count with these, no longer with the values of your real battery; the first start takes them from it once) — as on the [cluster](cluster.md#entities). A copy keeps its own write against a report fetched too soon, as a battery does (v1.9.9). **Trace recording** (`switch.virtual_cluster_trace_recording`, v1.7.5): one CSV row per decision with each copy's role, limits, power, state of charge and status, plus the house load, the real meter, the virtual P1 and the Load factor; the only trace of the copies. See [The cluster trace](../README2.md#the-cluster-trace). Since v1.10.3 the status shows the primary copy as `own loop` with its power as `primary_power`, see [Reading the status](cluster.md#reading-the-status), and the diagnostics download of the Virtual cluster holds the last 15 minutes of these rows as `recent_trace`, also with *Trace recording* off.

**Virtual P1 meter** (model marked *(simulated)*):

| Entity | |
|---|---|
| Grid power | the virtual P1: house load × Load factor − copies; attributes `source`, `telegrams` and `load_factor` (the factor in use) |
| House load | real grid + AC power of your battery |
| Real grid power | your real P1 meter, as the copies' meter samples it |

Until v1.7.2 these were *Power* and *Real grid*, and *Load factor* was a sensor of its own, a copy of the setting; its entity is removed. The ids move once: `sensor.virtual_p1_meter_power` → `sensor.virtual_p1_meter_grid_power`, `sensor.virtual_p1_meter_real_grid` → `sensor.virtual_p1_meter_real_grid_power`.

**Each copy** (*Virtual copy 1/2/3*, model marked *(simulated)*): State of charge, Battery power, Controller status (with its role and limit, and since v1.7.5 the counters a battery has as entities: `skipped_peaks`, `skipped_peaks_today`, `relay_switches`, `relay_switches_today`, `short_runs_today`), Charge limit, Discharge limit, Response time, and its settings Max share, SoC offset and Extra response time. No energy counters, so the Energy dashboard never sees a battery that does not exist, and no Price Control.

---

<a id="where-the-copies-start"></a>

## Where the copies start

When the Virtual cluster is added, at *Reset copies*, and at a start in Operation mode *Follow source* — and only then — every copy gets a state of charge of its own (v1.7.2):

1. **Centred on your battery.** Each copy gets your battery's SoC plus its own offset minus the mean offset (copy 1 at 0 by default). With one copy its offset centres away: it starts on your battery's SoC. The copies then average your battery: the cluster's *State of charge* starts on it.
2. **Shifted into 5–100 %.** When that leaves a copy below 5 % or above 100 %, the whole set moves until it fits, so the differences between the copies stay the offsets you set.
3. **Cut only when the set is wider than 95 points** (offsets −50 and +50): the lowest starts on 5 %, the rest at most 100 %.

With offsets 0 / −20 / +15:

| Your battery | Virtual copy 1 / 2 / 3 | Average |
|---|---|---|
| 46 % | 47.7 / 27.7 / 62.7 | 46.0 |
| 4 % | 25 / 5 / 40 (shifted +19.3) | 23.3 |
| 95 % | 85 / 65 / 100 (shifted −11.7) | 83.3 |

With one copy, or offsets that add up to 0, Virtual copy 1 starts on your battery's SoC. After a shift it does not: compare it with your battery on the change in state of charge, not on the level. For such a comparison, tick *Reset copies* while your battery is in the middle (with these offsets between 23 and 83 %), where nothing shifts.

What happened is on the entities: the cluster status carries `start_soc_real`, `start_centre` and `start_shift`, each copy's *State of charge* `start_offset_vs_real`. A changed offset counts from the next start or *Reset copies*.

**Across a restart the copies keep their state (v1.8.2).** In every Operation mode but *Follow source* a restart of Home Assistant or a reload picks up where the copies were: their state of charge (one decimal) and whether a copy had stopped charging or discharging. It is kept in the options of the Virtual cluster, where its settings are kept too: written when a copy changed, checked every 5 minutes and when Home Assistant or the cluster stops; no file of its own, no entity, no history. The time Home Assistant was down is not simulated: the copies go on from where they were. The cluster status then shows `start_soc_real` without `start_centre` and `start_shift`. *Follow source* follows your battery and so starts centred on it, as before. Another number of copies, or a saved state that cannot be read, also starts centred.

---

<a id="dashboard"></a>

## Dashboard

**Virtual Cluster** (`/virtual-cluster/virtual-cluster`, a dashboard of its own since v1.7.3; until v1.7.2 it shared `/zendure-cluster` with the battery cluster). The tabs: *Cluster* with the house with a battery of its heading (`mdi:home-battery-outline`), *Virtual copy 1*, *2* and *3* with a numbered icon, the name as tooltip. Each copy is called by its device name throughout. A dashboard a Virtual cluster made at `/zendure-cluster` under v1.7.2 is left as it is, edits included; a notification says it can be removed under *Settings → Dashboards*. The first section is headed *Virtual Cluster (simulated)*, like the copies' *Virtual copy n (simulated)*; the sliders of a copy are half a row wide, as elsewhere (v1.7.3). The file `dashboard/virtual_cluster.yaml` is this dashboard for three copies, with the default entity ids and a *Price Control* tab, generated with the integration's own code (since v1.8.0).


Since v1.7.2 in the layout of the battery dashboard: sections with a heading and badges, a slider for every number you can set, gauges for what is measured, and ApexCharts for the chart. What you set for the group is on the *Cluster* tab, what you set per copy on that copy's tab. Your battery's Price Control and the device itself stay on your battery's own dashboard; a Price Control of the Virtual cluster itself (v1.8.0) gets a *Price Control* tab here, after *Cluster*. Since v1.10.0 the settings of the group are on a *Settings* tab after *History*, as on a battery.

- **Virtual Cluster:** state of charge and battery power of the cluster, batteries taking part, the virtual P1, the house load and the real grid; badges for state of charge, status and mode.
- **Operation mode:** one status text — status and reason; primary, how many run, demand and *Grid at last distribution* (the grid reading the last distribution was decided on, once per *Redistribute every*); the virtual P1 as the sum it is (house × Load factor − copies) and the spread of the copies' state of charge. The mode as buttons; *Reset copies* and *Rebuild dashboard* are under *Configure* (v1.7.3).
- **Overview:** gauges for the virtual P1, the state of charge and the battery power of the cluster, and the real P1.
- **Battery and grid** (v1.10.0): the state of charge and power of the cluster, the virtual P1, the house load, the real grid and the cluster status.
- **Energy** (v1.10.1): *Energy imported* and *Energy exported* of the virtual P1, kept across a restart.
- **Economics** (a tab of its own since v1.10.1, after *History*): *Control cost* (moved there from *Operation mode*), *Relay cost* and *Cost price* (v1.10.3), the books of the cluster against its virtual P1 (*Battery benefit* since the start, *Grid cost* since v1.10.4, *Economic efficiency*, *Stored energy cost*, the four flows), as three tables since v1.10.3 (result, energy flows, per kWh, each per period); see [Economics](economics.md#on-a-cluster). *Reset economics* is under *Configure*.
- **Distribution:** a row per copy with role, direction, limit and power. A secondary shows the limit the cluster gives it. The primary gets no limit from the cluster — it runs its own loop on the meter — so its limit reads *own loop* and its direction comes from its measured power, more than 25 W either way.
- **Settings** (a tab of its own since v1.10.0): *Controller settings* (the buffers, the start thresholds, *Keep converter ready*, *Concentrate below*, *Redistribute every*) and *Cluster settings* (*Copies*, where another number sets the Virtual cluster up again, *Load factor*, *SOC protection*, *Trace recording*), as sliders.
- **Today and tomorrow** (since v1.8.7 not on this tab: on the *Price Control* tab of the Virtual cluster, or without one on top of *History*): like the day plan chart of the battery dashboard — the virtual P1, the cluster discharging and charging, your battery, its day plan (*Plan (real battery)*; the copies follow it in `follow_source`), the day plan of the Virtual cluster's own Price Control (*Plan (cluster)*, v1.8.0, grey; your battery's plan then turns light grey and dashed), the solar power of your battery (*PV*, v1.8.0: the solar sensor chosen under its **Configure**, otherwise its own PV once that has produced something; the copies have none), and the state of charge of the cluster (*SoC cluster*) and of your battery. One grid line per 500 W per copy. *History* shows the same PV series in every span, over 30 days as power per hour. Without ApexCharts Card a history graph of the last 24 hours instead.
- **A tab per copy:** headed *Virtual copy n (simulated)* with its state of charge, power, controller status and response time; its status text; gauges for the virtual P1 it steers on, its state of charge and its limits; *Copy settings* as sliders — *Max share*, *SoC offset* and *Extra response time* (copy 1 too since v1.7.2); and its measured response time over 24 hours.

Your own battery gets no tab here: it is no member of the Virtual cluster and keeps its own dashboard. Its power, state of charge and day plan show in the chart of today and tomorrow, for comparison: on top of *History*, or on the *Price Control* tab of the Virtual cluster without your battery's plan (v1.8.7; until then on the *Cluster* tab).

Made once. After another number of copies a notification offers *Rebuild dashboard* (a tick under *Configure* on the entry); it replaces this dashboard, edits included, and leaves the battery cluster's alone. It goes when the last Virtual cluster is deleted.

---

<a id="using-it"></a>

## Using it

1. **Model check first.** Copies 1, Load factor 1, `follow_source`. Copy 1 now does what your battery does: their power should run alongside on the Cluster tab. The difference is how well the model matches your battery — look at it before trusting a cluster result.
2. **Your house.** Copies 3, Load factor 1. With most house loads below one battery's maximum, the primary works alone most of the time; the secondaries join at peaks and for large solar surpluses. This shows concentrating, the quick join, and what a second or third battery would add.
3. **The split under load.** Copies 3, Load factor 3: each copy gets about what your battery gets now. Splits, redistributions, direction changes and load drops with running secondaries come up all the time.
4. **All three at a low load.** The primary keeps 60 % of its own maximum before the others get a share, so with copies of a 3 kW battery the secondaries hardly ever run at a normal house load. Set *Concentrate below* to 0 and *Max share* of *Virtual copy 1* to, say, 300 W: the primary keeps 180 W and the rest is split over copies 2 and 3. Not what a real cluster would do for its yield, but it shows the split all day (v1.7.2).
5. **State of charge.** Large offsets, for example −40 and +35: a secondary that is empty or full early.
6. *Reset copies* between runs, so a run can be repeated. For a run you want to read back second by second, switch on the Virtual cluster's *Trace recording* and the real battery's at the same time (v1.7.5).
7. **Peaks and low load** (v1.7.4). A night at your base load shows two things of the copies' model: a primary that stops below *Stop discharging below* and rests, and short peaks that the primary covers alone while the secondaries wait *Start after*. Raise *Stop discharging below* just above your base load to see the stops; set *Concentrate below* to 0 to see the secondaries join every peak. What concentrating saves follows from the fixed loss of about 33 W per converting inverter; see [Why concentrate at all](cluster.md#how-it-regulates).
8. **A day plan for the group** (v1.8.0). Add Price control and choose the Virtual cluster: one day plan for all copies together, on your own price sensor and tariff, writing the Virtual cluster's mode instead of following your battery. The *Price Control* tab shows what the plan would earn with two or three batteries; your battery and its planner are not touched. Switch it off to compare with your battery again: the Virtual cluster returns to `follow_source`.

The day of a test is not a different day for your battery: its energy, its logger and its daily result are what they would have been.

---

<a id="what-it-does-not-test"></a>

## What it does not test

- A real inverter holding a fixed limit as a secondary.
- Real writes to a second device, and their losses.
- Real communication faults.

That is for a test with real batteries — see [Testing your setup](cluster.md#testing-your-setup).

---

> **Disclaimer:** Not affiliated with or endorsed by Zendure. Provided as-is, without warranty. Use at your own risk.

Licence: Apache 2.0 since v1.7.0; v1.6.x and earlier under MIT — see [LICENSE](../LICENSE) and [NOTICE](../NOTICE).
