# Zendure RestAPI – Battery cluster

The battery cluster lets **up to six Zendure batteries, on any phase**, hold the grid of the whole connection at zero together. Without a cluster nothing changes: one battery steers in a smart mode and a second one reports `blocked`, as before. The same holds while the cluster steers nothing — no battery taking part, or the cluster in standby or a quick mode.

This first version is deliberately simple:

- **One group, on the total of the meter.** Meters in the Netherlands, Belgium and most of Germany add up the three phases; that total is what the cluster holds at zero.
- **Up to six batteries, on any phase** (v1.7.3; v1.7.2 four). Several batteries may share a phase: the meter measures the total, and the total is what the cluster regulates. The phase is a label for later; no decision uses it. Until v1.7.1 one battery per phase, so three at most.
- **Zendure batteries of this integration only.**

Control per phase, limits per phase (fuse protection) and other brands are not in this version (see [Limits of this version](#limits-of-this-version)).

## Contents

1. [What it does](#what-it-does)
2. [Before you start](#before-you-start)
3. [Setting up](#setting-up)
4. [How it regulates](#how-it-regulates)
5. [Entities](#entities)
6. [Reading the status](#reading-the-status)
7. [Faults and what happens](#faults-and-what-happens)
8. [Limits of this version](#limits-of-this-version)
9. [Testing your setup](#testing-your-setup)

---

<a id="what-it-does"></a>

## What it does

One battery is **primary**: it runs exactly the control loop a single battery runs, on the grid meter and with the buffers and start thresholds of the cluster. The other batteries are **secondary**: each holds a fixed limit in the primary's direction, set by the cluster at most every 30 seconds, and writes nothing else.

To the primary a secondary's step looks like a step in the house load — a kettle switching on or off — which its loop handles every day. That is the point of this design: the loop that was measured and tuned on one battery over two months is not changed, and a slow battery never slows the group down, because only the primary follows the meter second by second.

When the house asks little, the primary works alone. Every inverter costs a fixed ~40 W the moment it converts, so two batteries at a few hundred watts each throw that away twice.

---

<a id="before-you-start"></a>

## Before you start

1. **Every battery as an ordinary battery first.** Add each one with *Zendure battery — start here*, as for a single battery, and check that it reads correctly.
2. **Zendure's own steering off** on every battery, as described in README2 under *Before you start*.
3. **A grid meter for the whole connection**: the Zendure P1 meter, an external meter over IP, or a meter from Home Assistant. The cluster steers on one meter for all batteries.
4. **No second steering.** Not Zendure's own integration, not the HEMS of a Zendure PowerHub, not an automation that sets the Operation mode of the batteries. The cluster sets it.

---

<a id="setting-up"></a>

## Setting up

*Settings → Devices & services → Add integration → Zendure RestAPI → Battery cluster.*

```
Zendure SolarFlow 2400 AC+ (…3F7A)   [ L1 ▾ ]
Zendure SolarFlow 2400 AC+ (…9B12)   [ L2 ▾ ]
Zendure SolarFlow 800 Plus (…C044)   [ L3 ▾ ]
```

Give each battery that takes part the phase it is connected to, or *not taking part*. Several batteries may share a phase; more than six are refused. The serial number tail tells two of the same model apart.

**The load per phase is yours to check.** The cluster holds the total at zero and knows nothing of the groups and fuses behind it: four 800 W batteries on one phase put 3.2 kW on that phase, in both directions. Whether a group or the phase can carry that is a matter of the installation, not of this integration. Six batteries at 3 kW are 18 kW together, more than a 3 × 25 A connection carries (about 17 kW): the cluster does not watch that.

After *Submit*:

- the **Battery cluster** appears under the integration, with one **sub-entry per battery**;
- buffers, start thresholds and meter source are **taken from the first battery** chosen, so a tuned installation keeps its settings;
- the group starts in **standby**, and every battery's own Operation mode is set to standby.

Later, under the cluster in *Devices & services*:

| Action | What it does |
|---|---|
| **Add battery** | a battery that is not in the group yet, on any phase, with Priority and Max share; not when the group has six |
| **Reconfigure** (on a battery) | phase, Priority, Max share |
| **Delete** (on a battery) | the battery leaves the group and stays in standby until you choose a mode |
| **Configure** (on the cluster) | which external meter the group uses |

The cluster status names the primary and its direction in its reason, for instance *Battery A is primary, discharge*. Since v1.8.8 it adds *winding down* when nothing is asked in that direction any more: after a switch from a quick to a smart mode the primary still holds the quick limit for a moment, until its own loop takes it down.

**Priority** (1–9, default 5) decides which battery is primary. Among equals, since v1.8.5, the one with the most energy for the direction that starts: discharging the fullest, charging the emptiest (see *SoC balance* below); with *SoC balance* at 0, as before, the fastest measured battery (*Response time* on the *Profiling* tab), then the one with the most room. **Max share** caps what a battery takes on in the group, in both directions; 0 is its own maximum.

Removing the cluster returns every battery to its own settings, in standby.

---

<a id="how-it-regulates"></a>

## How it regulates

**Primary.** Runs the single-battery loop: mode loop on every battery poll, trim loop on every meter sample, the hold after a direction change, the SOC bounds and the rest state, all unchanged.

**Secondaries.** Every *Redistribute every* (30 s), or sooner when needed, the cluster works out what the group should deliver — what the batteries deliver now plus what the grid still asks — and splits it:

- below **Concentrate below** (300 W) the secondaries stop and the primary works alone; they come back once the demand has stayed above it for *Start after* (30 s, v1.7.4) — at once when the primary is at its maximum — and stop again below 80 % of it;
- above it the secondaries take the demand minus 60 % of the primary's maximum, split over them by room, so the primary keeps margin to trim both ways;
- limits are rounded to 50 W, and a secondary is only written again when its limit moves by 100 W or more. While the primary is at nothing (v1.7.4) the secondaries together never get more than the demand rounded down to 50 W, and a step down always counts when they deliver more than the house takes: the rest comes from the grid rather than going into it.

**Sooner than 30 s.** When the primary has been at its maximum for 10 s while a secondary has room, or at nothing while secondaries still run, the cluster splits at once — but never within 15 s of the last split, because a secondary takes 6 to 15 s to start from standstill.

**Load drop.** When the house load falls away while secondaries run — the oven switches off — the secondaries deliver more than the house takes. The primary goes to nothing and would like to turn. The cluster lowers the secondaries at once to what the house still takes, without waiting for the 10 or 15 seconds above, and the group keeps running in the same direction. A still-standing primary is given no share of the demand at such a split: moving load onto it would mean a cold start of 6 to 15 s with the grid uncovered. It takes its share again once it runs.

**Peaks** (v1.7.4). A boiling-water tap of 2.2 kW for 10 s, a kettle, a compressor that starts: the demand jumps above *Concentrate below* for a few seconds. A secondary needs 6 to 15 s to start from standstill and would arrive when the peak is over, then run at a few hundred watts until the next split. So the cluster waits *Start after* seconds before it adds a secondary; the primary covers the peak alone, up to its own maximum. Only when the primary is at its maximum do the secondaries come at once. The cluster status shows the wait: *secondaries wait: demand … W above … W for x of y s*. Since v1.8.3 the cluster status also carries the skipped and followed peaks of its batteries added up (`skipped_peaks`, `followed_peaks` and both for today); *Raise after* is a setting of the cluster (15 s by default), as *Start after*: the primary follows it while it takes part, outside the cluster a battery uses its own. Seen on a Virtual cluster before: two secondaries for 10 to 30 s, five times in one night, all on such peaks. With *Concentrate below* at 0 there is no threshold to count from: every demand is above it all the time, so the secondaries are not held back on a peak.

**The floor** (v1.9.9). With *Keep converter ready* on, the cluster's switch, the primary keeps the converter ready as a battery on its own does: with nothing to do it holds 30 W instead of stopping, and turns between charging and discharging at those 30 W with the relay closed, to discharging only once the demand has lasted *Raise after*. Only the primary holds it: a secondary without an order goes to 0 W and its relay opens, as before, so the cluster pays the floor's loss once. A change of primary stops the secondaries as before; the new primary starts from where it is, and a demand that is already there starts it at once. When the cluster lowers a secondary's discharge by 200 W or more, the export of the next 6 s is that secondary ramping down, and the primary does not turn to charging for it. With the switch off the cluster steers as until v1.9.8. Without a valid meter reading every battery first keeps its limit for a few seconds (v1.9.13); then the primary holds the floor until 30 s after the last reading, as a battery on its own (v1.9.10), and the secondaries stop, because they could deliver kilowatts with nothing to steer them.

**Why concentrate at all.** Every inverter that converts costs a fixed loss of about 33 W on top of a few per cent, whatever it delivers; at rest it takes about 5 W (both measured on a SolarFlow 3000 Mix AC+). At 300 W one battery loses about 41 W, three batteries at 100 W each about 107 W: more than two and a half times the loss for the same output, about 1.6 kWh a day at a steady 300 W. Spreading a low load over several batteries throws that away, which is why the primary works alone below *Concentrate below* and why the secondaries are held back on a short peak. Above a few hundred watts per battery the fixed loss matters little and spreading costs next to nothing.

**SoC balance** (v1.8.5, default 15 points). As few batteries at once as before — that is where the efficiency is — but the SoC decides which one works. When a direction starts, the battery with the most energy for it becomes primary: discharging the most above its lower SOC limit, charging the most room to full, in kWh, so a small battery and a large one compare fairly. The primary of before stays unless the other's SoC leads by more than *SoC balance* points (40 % against 25 % is 15 points). A primary that runs is never replaced for its SoC — a change costs a stop and a cold start — only, as before, when it cannot serve the direction any more. The secondaries share the same total as before, by energy: the fullest gives most, the emptiest takes most. So no battery sits empty on its floor while another is full, surplus goes to the emptiest first, and the batteries even out over days rather than within one night. Spreading a low load over more inverters to even them out faster is deliberately not done (see *Why concentrate at all*). The status shows `soc_spread` and `primary_changes_today`, and a change reads "Virtual copy 3 takes over as primary: 39 % against 13 %". 0 gives the choice of v1.8.4.

**Direction change.** All batteries in the group always go the same way. Only when the group has nothing left to do in the running direction — the secondaries' share would be about zero — and the primary wants to turn, do the secondaries stop (`reversing`), one request each, and the primary turns with its own hold.

**Quick modes.** In `quick_charge` and `quick_discharge` every battery runs at its own maximum; there is no primary.

**A secondary at its SOC bound** stops at once; its share goes to the others at the next split.

**SOC protection in the group.** On a single battery a pack below its own floor (*Minimum SoC*) is charged from the grid to 5 points above it. In the group the cluster decides instead: a battery below its floor does not discharge and is not primary in a discharge, but it is not charged from the grid on its own either — that would be one battery charging while the others discharge, on the same connection. It charges with the group when there is surplus. Once every battery taking part is 2 points or more under its floor (v1.8.6; one point under is the device's own drop at rest), none discharges and the cluster charges them all from the grid, each to its floor + 5 points, only in the smart modes and as set with the cluster's *SOC protection* select (`direct` by default, v1.7.6; `price_control` since v1.8.1: at the cheapest period within 6 hours of the cluster's own Price Control, directly without one); the cluster status then reads `protecting`. **A primary that cannot serve** the direction needed — full while there is surplus, empty while the house asks — hands over to a battery that can.

**When a battery is empty.** In a cluster a battery stops discharging when it reports itself that it has reached its lower limit, or when its state of charge falls below that limit. At exactly the limit it can go on until it reports it. Once it has reported empty, it discharges again from 5 points above that limit, and its status reads `discharging blocked: battery empty (lower limit)`.

---

<a id="entities"></a>

## Entities

**Battery cluster** (one device):

| Entity | Kind | |
|---|---|---|
| Operation mode | select | standby, smart_matching, smart_charge_only, smart_discharge_only, quick_charge, quick_discharge |
| Charge buffer / Discharge buffer | number | as on a battery, now for the group |
| Start discharging at import / Start charging at export | number | as on a battery |
| Stop charging below / Stop discharging below / Stop after / Start after | number | as on a battery (v1.7.4), with the same defaults: 50 W charging and discharging, *Stop after* and *Start after* 30 s (each 10–120 s); *Start after* also holds the secondaries back on a short peak; the primary stops, only while it works alone: capped at *Concentrate below*, off with *Concentrate below* at 0 |
| Raise after | number | as on a battery (v1.8.3): 0–120 s, 15 s by default; a running discharge of the primary goes up for a rise of more than the margin only once it has lasted this long; the batteries taking part follow the cluster's value |
| Soft start after | number | as on a battery (v1.9.3): 0–30 s, 10 s by default; from standstill a demand without a jump starts after this instead of *Start after*, 0 = off; the batteries taking part follow the cluster's value |
| Soft start above | number | as on a battery (v1.9.3): 0–500 W, 100 W by default; the soft start only for a demand that stayed at least this during the wait; the batteries taking part follow the cluster's value |
| Keep converter ready | switch | as on a battery (v1.9.9): on by default; the primary holds 30 W when the group has nothing to do and turns at those 30 W, with the turn rule of a battery; the secondaries go to 0 W without an order, as before; off, the cluster steers as until v1.9.8; the batteries taking part follow the cluster's value |
| Concentrate below | number | 0–1000 W, default 300; 0 turns concentrating off, and with it the hold on a short peak |
| SoC balance | number | 0–50 points of SoC, default 15 (v1.8.5); 0 = the choice of v1.8.4 |
| Redistribute every | number | 10–120 s, default 30 |
| Meter source | select | as on a battery |
| Controller status | sensor | *Status* until v1.10.2, named as on a battery since v1.10.3: an existing `sensor.battery_cluster_status` moves once to `sensor.battery_cluster_controller_status`, history included (an id you renamed yourself stays); see below; attributes: primary, `primary_power`, demand, `grid` (the reading the group steers on), `concentrate_below`, role, direction and limit per battery |
| Battery power | sensor | the AC power of the batteries together, positive while discharging; *Group power* until v1.7.2 |
| State of charge | sensor | weighted by capacity; attribute `spread` (highest minus lowest); *Group state of charge* until v1.7.2 |
| Control cost | sensor | the *Control cost* of the batteries added up, since the start (v1.10.3; on a Virtual cluster kept by the cluster), with `today` and `yesterday`, with each battery's share under `batteries` (v1.9.9); a relay close and the loss of a secondary count as control while the cluster steers in a smart mode |
| Relay cost / Cost price | number | as on a battery (v1.10.3), on the *Economics* tab: what *Control cost* and the books count with; the batteries taking part use the cluster's values and the prices of the cluster's Price Control, and get their own back when they leave. The first start takes them from the battery first in line for primary and names in the log any battery that had other values |
| Grid cost | sensor | v1.10.4: what the house paid the grid, as on a battery; the batteries read one meter, so the grid counts once (their average); with `without_battery` per period, see [Economics](economics.md#grid-cost) |
| Round trip efficiency AC | sensor | v1.10.4, diagnostic: AC out against AC in over the whole cycles of the batteries together, with `cycle_count`, `ac_in_kwh` and `ac_out_kwh` |
| SOC protection | select | `off`, `direct` (default) or `price_control`: what the cluster does when every battery is under its lower limit ([more](#how-it-regulates)) |
| Batteries taking part | sensor | how many are available; attributes per battery |
| Rebuild dashboard | tick under *Configure* (a button until v1.10.2), not stored | builds the dashboard *Zendure Cluster* again (v1.7.1; *Cluster* until v1.9.12) |

Since v1.7.3 *Battery power* and *State of charge* are named as on a battery; the device says it is the cluster. On an existing installation their ids move once, history included: `sensor.battery_cluster_group_power` → `sensor.battery_cluster_battery_power`, `sensor.battery_cluster_group_state_of_charge` → `sensor.battery_cluster_state_of_charge`; an id you renamed yourself stays.

**Trace recording** (switch, v1.7.5): one CSV row per decision, every 2 s, to `trace_cluster_<date>_<time>_<nnn>.csv`: the decision and, per battery, role, direction, limits, power, state of charge and status; off after a restart. See [The cluster trace](../README2.md#the-cluster-trace).

The grid reading itself has no sensor of its own here, as on a battery since v1.6.6: use the sensor of the meter, which keeps its history. Like the energy counters since v1.6.7, the cluster's figures are written only when they move: *Status* when the status, the primary or a battery's role or limit changes, *Battery power* per 50 W, *State of charge* per 0.5 %, and each at most once a minute otherwise. The decision itself is taken every 2 seconds.

**On each battery in the group:**

- *Operation mode* shows `coordinated` and refuses a choice: set the mode on the cluster. **An automation that sets the battery's Operation mode** — a planner, a schedule, Price Control's own — fails while the battery takes part (*Option … is not valid … valid options are: coordinated*) and the battery follows the cluster's mode instead. Point such an automation at the cluster's *Operation mode* (`select.battery_cluster_operation_mode`), or switch *Take part* off: the battery then returns to its own settings in standby and the automation steers it again.
- *Controller status* shows `secondary` on a secondary; its attributes carry `coordinated_by`, `role` and, for a secondary, `follow_limit`.
- **Take part** (switch): off sets the battery aside in standby, without deleting its sub-entry; its *Operation mode* keeps showing `coordinated`.
- Meter source, External meter, buffers and start thresholds of the battery are not used while it takes part; their values are kept.
- A Price Control entry of a battery in the group writes nothing and shows `paused`. The group can have a Price Control of its own (v1.8.0): see below.

**Apply profile** (v1.10.2). A tick under the cluster's **Configure**: *Stop charging below* and *SOC protection* of the group from your country and contract, and the cluster's *Cost price* (until v1.10.2 on each battery). See [The first hour](first_hour.md#on-a-cluster).

**Price Control for the group** (v1.8.0). Add Price control and choose the cluster instead of a battery. The day plan then plans for the group — the usable and stored energy of the batteries taking part added up, and the power the cluster may ask of each — and Price control writes the cluster's *Operation mode*, which the cluster divides over its batteries. Losses, house load and tariff are the Price Control's own entities, set for the group as a whole. The dashboard gets a *Price Control* tab after *Cluster*, the cluster's plan shows in the chart of the *Cluster* tab and its status in the top row (*Price Control*); a notification offers *Rebuild dashboard* when it is added or removed. See [For a battery cluster or a Virtual cluster](price_control.md#for-a-battery-cluster-or-a-virtual-cluster).

**History** (v1.8.7). After *Cluster* and *Price Control* the cluster dashboard has a *History* tab: the grid, the group discharging and charging, the group's state of charge and each battery's over 30 minutes, 4 hours, 24 hours and 30 days, in the colours of a battery's own History (grid blue, discharging green, charging red, state of charge purple; each battery's state of charge and its bars in shades of those) and drawn as there: 30 minutes and 4 hours with straight lines through the samples averaged per 10 s and per minute, 24 hours from the statistics per 5 minutes, 30 days the same series averaged per hour, as on a battery and a Virtual cluster (until v1.9.13 a battery cluster showed bars of energy per day; the energy of each battery is in its section at the end of *History*). The power axis moves in the same steps as the chart of today and tomorrow, one grid line per 500 W per battery or copy with a label every second line (v1.8.10). Without ApexCharts Card a history graph per span. **PV** (v1.8.0; in *History* since v1.8.7): the chart of today and tomorrow and every span of *History* show the solar power of the batteries as the amber *PV* series of the battery dashboard, from the source each battery uses there: the solar sensor chosen under the battery's **Configure**, otherwise the battery's own PV once it has produced something; with both, the chosen sensor follows as *PV external*, dashed. With more than one source each series carries the battery's name; a sensor chosen for more batteries shows once. Without any source there is no PV series. Display only: control does not use it. The cluster status carries the group's usage per hour of the day (`charge_share_by_hour`, `discharge_share_by_hour`, `charged_today_kwh`, `discharged_today_kwh`), the batteries' usage profiles added up.

**Dashboard.** Since v1.7.1 the cluster gets the dashboard **Zendure Cluster** (`/zendure-cluster/zendure-cluster` since v1.7.3; named *Cluster* until v1.8.9, when a *Rebuild dashboard* gives it the new name and a name you chose yourself stays; the first tab is still *Cluster*): a *Cluster* tab with the distribution over primary and secondaries (since v1.7.2 in the layout of the battery dashboard: tiles, one status text, gauges, the group's settings as sliders; since v1.10.3 *Controller status* and *Trace recording* next to the mode, as on a battery; the distribution with each battery's power, and for the primary *own loop* with the direction it runs), power and state of charge per battery; since v1.8.7 the chart of today and tomorrow is on the *Price Control* tab, or on top of *History* for a cluster without its own Price Control; and a tab per battery, named and headed after the battery, like the first page of the battery dashboard. Since v1.10.0 that tab leaves out the settings the battery takes from the cluster while it takes part (the buffers, the start and stop thresholds, *Stop after*, *Start after*, *Raise after*, the soft start, *Meter source* and the external meter); they are set on the cluster's *Settings* tab. Since v1.10.0 a battery's tab holds its *Battery*, *Settings* and *Device* sections, as the tabs of its own dashboard. With *Take part* off the battery uses its own values again, set on its own dashboard. *History* ends with a section per battery: its energy counters and efficiency from the battery's first page, and its measurements from the battery's *Profiling* (efficiency, capacity, cycles, standby draw, response time, tracking error, lost writes, peaks, relay switches), side by side; the cluster's own *Control cost* adds up the batteries. The house load profile stays on the battery's own dashboard. Since v1.10.0 a battery that takes part measures the house as the group sees it: the grid plus every battery taking part plus the solar power from outside the batteries, so each member keeps the same profile, the house's. With *Take part* off it measures on its own again. Since v1.10.1 the *Cluster* tab ends with *Energy* for the group (energy charged and discharged, remaining discharge and charge time), and an *Economics* tab follows *History*: *Control cost* and the group's books (the batteries added up), as three tables since v1.10.3 (see [Economics](economics.md#on-a-cluster)); a Virtual cluster has the same tab, with books of its own. *Battery and grid* for the group, its state of charge, power, the grid and the cluster status, is on the *Cluster* tab since v1.10.0 (on the *Price Control* tab before). The group's settings are on a *Settings* tab of their own at the end (after *Economics* on a battery cluster, after *History* on a Virtual cluster): *Controller settings* (the buffers, the start and stop thresholds, *Keep converter ready*, the waits, *Concentrate below*, *SoC balance*, *Redistribute every*) and *Cluster settings* (*Meter source*, *SOC protection*, *Trace recording*). *Grid at last distribution* on the status card is the reading the last distribution was decided on, once per *Redistribute every*. It is made once, when the cluster is set up and no such dashboard exists (a battery that is reloaded as it joins is waited for, up to a minute, v1.7.3); after a battery is added or removed a notification offers *Rebuild dashboard*, which replaces it, edits included. *Rebuild dashboard* is a tick under *Configure* on the cluster's entry (v1.7.3; also a button up to v1.10.2). The Cluster tab shows the version that runs (*Integration*); the *Meter source* is under *Cluster settings* on the *Settings* tab. Since v1.8.1 its heading gets a red badge, named after the battery, while a battery of the group reports *Error* or *Second controller*. The tabs carry an icon: the Cluster tab the house with a battery (`mdi:home-battery` since v1.10.0, as the battery dashboard), each battery a numbered one (`mdi:numeric-1-box-outline` …), the name as tooltip (v1.7.3). Deleting the last cluster removes it. A Virtual cluster has a dashboard of its own, *Virtual Cluster* at `/virtual-cluster/virtual-cluster` (v1.7.3; until v1.7.2 both shared `/zendure-cluster`): see [virtual_cluster.md](virtual_cluster.md#dashboard). **A battery cluster and a Virtual cluster exclude each other** (v1.7.3): setting up the one is refused while the other exists. Each battery of the group keeps a dashboard of its own at `/zendure-restapi-<last four of the serial>`, titled with its name and the last four (v1.8.4; a battery that had the only dashboard before keeps `/zendure-restapi`). A sample of the whole dashboard, as the integration builds it for one SolarFlow 3000 Mix AC+ with a *Price Control* tab and the default entity ids, is `dashboard/battery_cluster.yaml` (v1.8.0). For a dashboard of your own, a card to paste:

```yaml
type: entities
title: Battery cluster
entities:
  - select.battery_cluster_operation_mode
  - sensor.battery_cluster_controller_status
  - sensor.zendure_p1_meter_3_phase_grid_power_total   # or the Power sensor of your external meter
  - sensor.battery_cluster_battery_power
  - sensor.battery_cluster_state_of_charge
  - sensor.battery_cluster_batteries_taking_part
  - number.battery_cluster_concentrate_below
```

---

<a id="reading-the-status"></a>

## Reading the status

| Status | Meaning |
|---|---|
| `standby` | the group's Operation mode is standby; every battery stopped once, then hands off |
| `concentrated` | the primary works alone: the demand is below *Concentrate below*, or no secondary has room in that direction |
| `regulating` | the primary steers, the secondaries hold their share |
| `reversing` | the secondaries stop because the primary is about to turn |
| `quick` | every battery at its maximum |
| `protecting` | every battery taking part is 2 points or more under its lower limit: *SOC protection* charges them all from the grid |
| `holding` | shown as *Settling*: the meter is quiet for a few seconds, every battery keeps its limit (v1.9.13) |
| `meter_stale` | no valid grid reading: secondaries to 0, the primary stops as a single battery would |
| `idle` | no battery available; the attribute `reason` reads `no battery taking part` when none takes part (all *Take part* off, or no sub-entry). A battery outside the group then steers on its own |

**Attributes** (v1.10.3). `batteries` shows per battery what the cluster orders: role, direction and limit. The primary gets no order, it steers with its own loop: its direction reads `own loop` and its limit 0, and what it delivers is `primary_power` (W, positive discharging). `concentrate_below` is the switch of *Concentrate below*: off once the demand has risen above it, on again below 80 % of it. It is not the status: with `concentrate_below` off the status still reads `concentrated` while no secondary can take a share, such as when all others are full. Until v1.10.2 the primary read direction `none` and the switch was called `concentrated`.

---

<a id="faults-and-what-happens"></a>

## Faults and what happens

| Situation | Behaviour |
|---|---|
| a battery misses a poll | it keeps its role and its limit for two polls plus 3 s (23 s at a poll of 10 s) and is not made primary meanwhile (v1.9.13) |
| a battery does not report | after that time it drops out of the split and goes to standby; its share goes to the others |
| the primary drops out | the next battery becomes primary at the next decision (every 2 s); the secondaries stop first |
| the meter is quiet for a few seconds | every battery keeps its limit, status `holding`, reason *meter quiet for x s: limits kept* (v1.9.13) |
| no valid grid reading | after the quiet time secondaries to 0, the primary stops |
| *Take part* off | the battery goes to standby and is left out, also when it had just started |
| no battery takes part | the cluster steers nothing; a battery outside the group in a smart mode steers on its own |
| a battery below its own floor | no discharge, no grid charging against the group; charges with the group's surplus |
| every battery 2 points or more below its own floor, in a smart mode | *SOC protection* of the cluster (`direct` by default, v1.7.6): all charge from the grid at full power, each to its floor + 5; status `protecting`. With `price_control` (v1.8.1) at the cheapest period within 6 h of the cluster's own Price Control, directly without one |
| another controller writes as well | the *Second controller* warning per battery, as in v1.6.2 |

---

<a id="limits-of-this-version"></a>

## Limits of this version

| In 1.7.x | Later, in a separate product |
|---|---|
| the total of the connection | control per phase, and the total and single phases side by side |
| up to six batteries, on any phase (v1.7.3; v1.7.2 four; until v1.7.1 one per phase) | more than six |
| phase entered by hand | phase detection, phase values from the meters |
| one set of settings for the group | settings per phase group |
| split by room | split by SOC or by priority |
| Zendure batteries of this integration | other brands |
| no limits per phase | import/export limit per phase, main fuse, total output cap |
| Price Control and day plan for the group (v1.8.0); a battery's own Price Control pauses in the group | — |

---

<a id="testing-your-setup"></a>

## Testing your setup

No second battery yet? A **Virtual cluster** (v1.7.1) runs this cluster on up to three copies of your battery against your real house load, writing nothing real — see [virtual_cluster.md](virtual_cluster.md).

1. Each battery on its own first, the others in standby: an hour in `smart_matching` with *Trace recording* on. The *Profiling* tab gives response time and lost writes per battery, which decide who is primary.
2. Then the cluster in `smart_matching` for a day, with trace recording on every battery. Share the traces and the cluster's *Controller status* history.
3. A day with low demand, with *Concentrate below* at 300 W and at 0, to see what concentrating saves.
4. With a battery that has panels of its own (800 Plus, 800 Pro, 2400 Pro): one sunny afternoon as a secondary at 0 W — does it still send PV to the grid?

---

> **Disclaimer:** Not affiliated with or endorsed by Zendure. Provided as-is, without warranty. Use at your own risk.

Licence: Apache 2.0 since v1.7.0; v1.6.x and earlier under MIT — see [LICENSE](../LICENSE) and [NOTICE](../NOTICE).
