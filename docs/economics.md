# Zendure RestAPI – Economics

*Since v1.10.1.* What the battery moved, and what that was worth. The books run on every battery, with or without Price Control, and only read: they never steer.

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
| *Grid charging cost* | grid to battery × import price | no |
| *PV opportunity cost* | PV to battery × export value: the export not earned | no |
| *Avoided grid cost* | battery to home × import price | no |
| *Feed-in revenue* | battery to grid × export value | no |
| *Battery benefit* | avoided + feed-in − grid charging − PV opportunity, today | yes |
| *Economic efficiency* | (avoided + feed-in) ÷ (grid charging + PV opportunity) × 100 % since the start; shown after 1 kWh each way; 100 % is break-even | yes |
| *Stored energy cost* | what a kWh in the cells cost, weighted over grid and solar | yes |
| *Discharge value* | (avoided + feed-in) ÷ discharged kWh since the start | yes |

*Battery benefit* carries yesterday, this month and since the start as attributes, the four balances, and `including_stored_at_cost`: the result with each discharge booked against what the stored energy cost. A day that charges for tomorrow is negative; the figure since the start is the one that counts. *Stored energy cost* carries the average import price of today and, with Price Control, `break_even_price`: from that import price on, discharging the stock pays.

Wear is not in the books: it is a brake in the day plan, not a cost here. *Realized margin* of Price Control stays next to *Expected margin*; *Battery benefit* is the result.

---

<a id="reset-and-limits"></a>

## Reset and limits

- **Reset economics** starts the books afresh: the flows, the balances and the stored cost.
- Energy that was in the battery when the books started counts as neither gain nor loss when it is discharged.
- With panels on the device and charging from the grid at the same time, the split between grid and solar is an estimate.

---

<a id="on-a-cluster"></a>

## On a cluster

*Battery benefit since start* is the benefit since the start as a running total. Home Assistant's statistics turn it into the benefit per day, week and month: the *Result* section of the *Economics* tab shows those as bars. The *Price Control* tab puts *Expected margin*, *Realized margin* and *Battery benefit* side by side under *Plan and result*.

A battery cluster adds up its batteries: *Energy charged*, *Energy discharged*, *Remaining discharge time*, *Remaining charge time*, *Relay switches*, *Lost writes*, *SOC limit status*, the four flows, *Battery benefit*, *Economic efficiency* and *Stored energy cost*, on its *Cluster* and *Economics* tabs. A Virtual cluster counts what its virtual P1 imported and exported, *Energy imported* and *Energy exported*, kept across a restart. It keeps books of its own: what the copies together charged and discharged against the virtual P1, at the prices of its own Price Control (net metering on or off), else at *Cost price* of the real battery, with the same flows and amounts as a battery and *Reset economics* under *Configure*. One set for the group: copies that run at the same time share one grid. A battery cluster adds up the books of its batteries, each against the same meter; while several charge from solar and the grid at once, its grid share can come out too high.

---

> **Disclaimer:** Not affiliated with or endorsed by Zendure. Provided as-is, without warranty. Use at your own risk.

Licence: Apache 2.0 since v1.7.0; v1.6.x and earlier under MIT — see [LICENSE](../LICENSE) and [NOTICE](../NOTICE).
