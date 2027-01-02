# Zendure RestAPI – Economics

*Since v1.10.1.* What the battery moved, and what that was worth. The books run on every battery, with or without Price Control, and only read: they never steer. **Which figure answers which question,** what to do with it and what it is not: [Reading the figures](faq.md#reading-the-figures). This page is the reference: how each is counted.

<a id="the-energy-flows"></a>

## The energy flows

Per battery poll, from the battery's AC power and the grid meter:

| Entity | What it counts | On by default |
|---|---|---|
| *Grid to battery* | the part of charging the grid supplied, at most the import of that moment | yes |
| *PV to battery* | the rest of charging: solar surplus that would otherwise have gone to the grid; with panels on the device also what the cells take beyond the AC side | yes |
| *Battery to home* | the part of discharging the house used | yes |
| *Battery to grid* | the part of discharging that went to the grid, at most the export of that moment | yes |
| *Grid export* | everything that went to the grid | no |
| *Grid while empty* | the import while the battery reported itself empty: what a larger battery could have covered | no |

Each is a counter in kWh since the start, usable in the Energy dashboard; today, yesterday and this month are attributes.

---

<a id="what-it-is-worth"></a>

## What it is worth

At the prices of the moment: with Price Control its import price and export value, otherwise *Cost price* for both, as with net metering. The attribute `price_source` says which.

| Entity | Formula | On by default |
|---|---|---|
| *Grid charging cost* | grid to battery × import price, since the start | no |
| *PV opportunity cost* | PV to battery × export value: the export not earned, since the start | no |
| *Avoided grid cost* | battery to home × import price, since the start | no |
| *Feed-in revenue* | battery to grid × export value, since the start | no |
| *Battery benefit* | avoided + feed-in − grid charging − PV opportunity, since the start (v1.10.3; until v1.10.2 today's, next to *Battery benefit since start*) | yes |
| *Economic efficiency* | (avoided + feed-in) ÷ (grid charging + PV opportunity) × 100 % since the start; shown as soon as energy went both ways, settling as the books grow; 100 % is break-even | yes |
| *Stored energy cost* | what a kWh in the cells cost, weighted over grid and solar | yes |
| *Discharge value* | (avoided + feed-in) ÷ discharged kWh since the start | yes |

*Battery benefit* carries today, yesterday, this month and since the start as attributes, each with the four balances, the day the books started (`since`), and `including_stored_at_cost`: the result with each discharge booked against what the stored energy cost. A day that charges for tomorrow is negative; the figure since the start is the one that counts. Every amount runs since its start (v1.10.3): *Battery benefit*, the four balances, *Realized margin* (the days' results added up) and *Control cost* (the days added up), each monetary with its start as last reset, so Home Assistant's statistics make the bars per day, week and month; today's figure is an attribute. *Reset economics* starts *Battery benefit*, the balances, *Realized margin* and *Control cost* afresh. *Realized margin* added up over days is not exactly the profit: each day values the stock at that day's average price; the exact figure is *Battery benefit*. On updating, today's *Battery benefit* goes with its history, and *Battery benefit since start* takes its entity id with its own history; *Realized margin* and *Control cost* start their total with yesterday, the days before are in the statistics. *Stored energy cost* carries the average import price of today and, with Price Control, `break_even_price`: from that import price on, discharging the stock pays.

<a id="grid-cost"></a>

**Grid cost** (v1.10.4) is what the house paid the grid, from the same samples as the books: grid import × import price − grid export × export value, since the start, at the prices of the moment (`price_source` as above). Its attributes carry today, yesterday, this month and since the start, each with `imported_kwh`, `exported_kwh`, `import_cost`, `export_revenue`, the average import price and export value, and `without_battery`: *Grid cost* + *Battery benefit*, what the grid would have cost without the battery at the same prices. Only the part that varies with the meter: gas, fixed charges and bonuses of a contract are not in it. Books started before v1.10.4 begin *Grid cost* on the day of the update (attribute `since`); `without_battery` stays empty for a period the grid does not cover in whole. On a battery cluster the batteries read one meter, so the grid counts once (their average); a Virtual cluster counts its virtual P1. *Reset economics* starts it afresh with the rest.

<a id="payback"></a>

**Payback** (v1.10.4): with *Investment* set (what the battery and its installation cost, on the *Economics* tab), the years until the battery has earned it: investment ÷ (*Battery benefit* since the start per day × 365), from the first full day of books or the first whole round trip, `settled` after 30 days. Attributes: `earned`, `earned_share`, `benefit_per_year`, `days`, `since`, and `wear_cost_advice`, also a sensor of its own, *Wear cost advice*, on the *Economics* tab before *Payback* (investment ÷ (usable capacity × rated cycles × 0.85), advice only; *Rated cycles* 0 takes the model's: 10,000 for the Mix series, 6,000 for the others, see [the FAQ](faq.md#what-is-the-wear-cost-advice-based-on)). A battery cluster and a Virtual cluster have their own *Investment* and *Payback*. See [How long until the battery has paid for itself?](faq.md#how-long-until-the-battery-has-paid-for-itself)

Wear is not in the books: it is a brake in the day plan, not a cost here. *Realized margin* of Price Control stays next to *Expected margin*; *Battery benefit* is the result.

---

<a id="reset-and-limits"></a>

## Reset and limits

- **Reset economics** (under *Configure*) starts the books afresh: the flows, the balances and the stored cost, and since v1.10.3 *Realized margin* and *Control cost*, leaving out what today had before the reset (today's diagnostics of the control cost stay). It also clears what Home Assistant recorded of them, their history and long-term statistics, so the trends and the bars per day, week and month start at the reset; this cannot be undone. The history of *Expected margin* goes too, so the margins start at the reset together; its value is the plan's and stays. It is a tick under *Configure* (a button until v1.10.2), the last and heaviest of the steps there. On a Virtual cluster the same tick does this for the cluster's books; a battery cluster adds up its batteries, so a reset there is a reset of each battery.
- Energy that was in the battery when the books started counts as neither gain nor loss in `including_stored_at_cost` and *Realized margin* when it is discharged; *Battery benefit* counts it as revenue without a charging cost until the battery charges again ([FAQ](faq.md#battery-benefit-is-high-right-after-reset-economics)). All resets: [FAQ](faq.md#what-do-the-reset-buttons-do).
- With panels on the device and charging from the grid at the same time, the split between grid and solar is an estimate.

---

<a id="on-a-cluster"></a>

## On a cluster

<a id="the-economics-tab"></a>

**The Economics tab** (v1.10.3; tiles and bar charts until v1.10.2) shows the books as three tables, each with the period in its columns. Every cell carries its unit, as a tile does: amounts with the currency sign, energy in kWh, prices per kWh; the last column is headed *Overall* (*Since start* until v1.10.3), as are *Discharge value* and *Economic efficiency* (the day itself is the `since` attribute; *Reset economics* clears the history with the books, so the start is the start of everything shown). Above them *Relay cost*, *Cost price* and *Control cost* with a week's trend; under them, as on *Profiling*, tiles over the full width with a week's trend in three groups: *Margins* (*Expected margin*, *Realized margin*, *Round trip margin* since v1.10.4, *Battery benefit*; on a cluster those of its own Price Control and books), *Overall* (*Economic efficiency*, *Discharge value* on a battery, *Stored energy cost*, *Round trip efficiency AC*) and *Energy overall* (the four flows):

- **Result:** *Avoided grid cost* and *Feed-in revenue* as gains, *Grid charging cost* and *PV opportunity cost* as costs (negative), and *Battery benefit*, their sum, for today, yesterday and since the start; under it the same with the energy still stored counted at what it cost. A day that charges for later is negative, the last row shows what it is worth. Since v1.10.4 two rows more, as costs: *Grid cost* and *Without the battery*; the difference is the battery benefit.
- **Energy flows:** the four flows today, yesterday and since the start, and the stock in the books: the energy stored since the books started, with its share from solar (energy that was in the battery before does not count).
- **Per kWh:** *Stored energy cost* now, the average import price today, the break-even price now (with Price Control), *Discharge value* and *Economic efficiency* since the start, and (v1.10.4) *Round trip efficiency AC* as measured; a value that is not there yet shows as a dash.

*Battery benefit* is a running total: Home Assistant's statistics keep it per day, week and month for a card of your own. The *Price Control* tab puts *Expected margin*, *Realized margin* and *Battery benefit* side by side under *Plan and result*; on a cluster the same three, with *Realized margin* as its batteries or copies added up, each at the prices of the cluster's Price Control (v1.10.3; while several run at once the grid share can come out too high, as in the books; with net metering that makes no difference). *Battery benefit*, *Control cost* and the balances are monetary sensors that run since their start, with today's amount as an attribute, so they show the currency sign like *Realized margin* (v1.10.3).

A battery cluster adds up its batteries: *Energy charged*, *Energy discharged*, *Remaining discharge time*, *Remaining charge time*, *Relay switches*, *Lost writes*, *SOC limit status*, the four flows, *Battery benefit*, *Economic efficiency* and *Stored energy cost*, on its *Cluster* and *Economics* tabs; the *Economics* tab of a cluster has the same three tables (without *Discharge value* and what is stored now), and the group's flows carry today, yesterday and this month as attributes (v1.10.3). A Virtual cluster counts what its virtual P1 imported and exported, *Energy imported* and *Energy exported*, kept across a restart. It keeps books of its own: what the copies together charged and discharged against the virtual P1, at the prices of its own Price Control (net metering on or off), else at its own *Cost price* (v1.10.3; until v1.10.2 that of the real battery), with the same flows and amounts as a battery and *Reset economics* under *Configure*. One set for the group: copies that run at the same time share one grid. A battery cluster adds up the books of its batteries, each against the same meter; while several charge from solar and the grid at once, its grid share can come out too high.

---

> **Disclaimer:** Not affiliated with or endorsed by Zendure. Provided as-is, without warranty. Use at your own risk.

Licence: Apache 2.0 since v1.7.0; v1.6.x and earlier under MIT — see [LICENSE](../LICENSE) and [NOTICE](../NOTICE).
