# Zendure RestAPI – Price control

*Part of the [technical reference](../README2.md). The short version is in the [README](../README.md).*

![\<image of the Price Control tab\>](../images/dashboard_price.png)

*The Price Control view: the day plan for today and tomorrow, measured up to now and planned after it, which quarters charge and which discharge, and the expected margin. With net metering on, the export price follows the import price.*

Three ways to decide, chosen with *Decision*:

- **Price bands** (`price_bands`; called *Fixed prices*, `fixed_prices`, until v1.8.1). At or below the **cheap price** the battery charges, at or above the **expensive price** it discharges, and in between it follows the meter or rests. Any sensor that gives the current price per kWh will do: EPEX Spot, Nord Pool, Zonneplan, Frank Energie, or a template of your own.
- **Day plan.** Over the prices of today and tomorrow from a price sensor with a price list — **EPEX Spot** or **Nord Pool** from HACS, the **Zonneplan** integration and [others](#other-price-sources-epex-spot-zonneplan-and-more) — it works out for every quarter of an hour whether to charge, discharge or neither — with an import price and an export price each from a formula of their own, the conversion losses on both sides, wear, and a minimum margin per kWh that every cycle has to clear.
- **Fixed tariff** (`fixed_tariff`, v1.8.2). For a fixed-price contract, without a price sensor: one mode by day and one by night, by the sun. See [Fixed tariff](#fixed-tariff).

## Modes per band

Both ways of deciding drive the battery through three modes, chosen per band: the *cheap price mode* when it is time to charge, the *expensive price mode* when it is time to discharge, and the *in-between mode* the rest of the time. Either way the battery is driven exactly as by hand. The day plan also plans with them, so it plans only what the modes can do:

| Mode | What it does | What the day plan counts on |
|---|---|---|
| Cheap: `quick_charge` | charges from the grid at full power | charging from the grid |
| Cheap: `smart_charge_only` | charges from solar surplus only | no charging from the grid; it shares out what the battery holds |
| Expensive: `quick_discharge` | discharges at full power, the surplus to the grid | selling at full power |
| Expensive: `smart_discharge_only` | covers the house, exports nothing | covering the expected house load only |
| In between: `smart_matching` | holds the grid at zero | — |
| In between: `standby` | rests | — |

<a id="presets-the-modes-follow-your-choice"></a>

### Presets: the modes follow your choice

Switching *Decision*, or switching *Net metering* on or off, fills the three modes in once with the presets for that choice. After that they are yours to change; the next switch fills them in again.

| Choice | Cheap price mode | Expensive price mode | In-between mode |
|---|---|---|---|
| Price bands, net metering off | `quick_charge` | `smart_discharge_only` | `smart_matching` |
| Price bands, net metering on | `quick_charge` | `smart_discharge_only` | `smart_matching` |
| Day plan, net metering on | `quick_charge` | `quick_discharge` | `standby` |
| Day plan, net metering off | `quick_charge` | `quick_discharge` | `smart_matching` |

The fixed tariff has two modes of its own, filled in the same way: see [Fixed tariff](#fixed-tariff).

<a id="without-net-metering-cover-the-house-rather-than-sell"></a>

**Without net metering, cover the house rather than sell.** Without net metering a kWh sent to the grid earns about the spot price, while a kWh the battery gives the house saves the import price: in an evening peak easily 15 cents per kWh more. With `quick_discharge` as the expensive price mode, everything above the house load goes to the grid in the dearest quarters at that low value; with `smart_discharge_only` the battery covers the house and keeps the rest for the next dear quarter. So without net metering set *Expensive price mode* to `smart_discharge_only` and leave the *In-between mode* at `smart_matching`, unless the export value itself is high enough to make selling pay (an export price close to the import price). The preset still fills in `quick_discharge`; set it yourself after switching *Net metering* off. *Round trip margin* shows both spreads, to the house and to the grid ([Round trip margin](#round-trip-margin)).

Why these. *Price bands* knows only the price now, so it covers the house rather than sells, and holds the grid at zero in between: that is how the battery fills with solar surplus at all. The day plan knows the day ahead, and selling at full power in the dearest quarters is where its value is. With net metering the day plan does best with the battery resting in between: the plan already moves the energy to where the spread is, and holding the grid at zero would spend energy it set aside for a dearer quarter. Once net metering ends, solar surplus sent to the grid fetches far less than it saves later, and holding the grid at zero in between pays again. The figures are in [Replays](#replays).

<a id="why-not-fill-the-battery-with-free-solar-in-between"></a>

### Why not fill the battery with free solar in between?

Because under net metering solar is not free: a kWh sent to the grid is credited at the export price, which under net metering is the import price of that quarter ([more](#net-metering-and-the-export-price)). Store it instead and you give that up, and get back about 0.90 kWh later (95 % charging × 95 % discharging), minus the wear cost. Storing pays only when the later price is some 10 % higher plus two cents.

The day plan already does that, and more cheaply: with `quick_charge` as cheap price mode (the preset) it charges from the grid at full power in the cheapest quarters, which on a sunny day are the sunny hours. The battery is only so large, so solar caught in the morning takes the place of grid energy the plan would have bought a few hours later at the same or a lower price. Nothing is won; the conversion loss remains. Replayed (the modes replay of [Replays](#replays)), with in between only catching solar (`smart_charge_only`, not offered as an in-between mode):

| In between the blocks | Net metering | 2027 rules |
|---|---|---|
| `standby` | **1.73** | 0.67 |
| catch solar only | 1.71 | 0.79 |
| `smart_matching` (catch solar and cover the house) | 1.67 | **1.02** |

With net metering, catching solar earns nothing, and covering the house in between costs more: it spends at night and in the morning what the plan set aside for the evening peak. Without net metering it turns round. Solar sent to the grid then fetches, with the default export formula, spot + € 0.02, far less than a kWh saves in the evening, and holding the grid at zero in between earns the most. The difference under net metering is small, about € 20 a year; choose `smart_matching` anyway if you prefer the battery to follow the sun.

---

## Setting it up

Price control is a device of its own, linked to one battery or, since v1.8.0, to a battery cluster or a Virtual cluster — this integration's own steering, not a Zendure product, so it is simply called **Price Control**. Add it under **Add integration → Zendure RestAPI → Price control**, choose the battery or cluster, the price sensor and what that sensor holds; both can be changed later under its **Configure**. Then switch it on. Everything else is an entity of the device, editable live and shown in the *Price Control* tab of the dashboard. Entity IDs start with `price_control`; a second Price Control, for a second battery or a cluster, carries its name in its name and IDs, such as `price_control_battery_cluster` or `price_control_virtual_cluster`.

| Entity | What it does | Default |
|---|---|---|
| Price Control (`switch.price_control`) | on or off | off |
| Decision | `price_bands` (Price bands), `day_plan`, `day_plan_solar` (Day plan with solar, since v1.10.0) or `fixed_tariff`; a stored `fixed_prices` of v1.8.1 and earlier reads as `price_bands` and is stored anew | `price_bands` |
| Cheap price | Price bands: at or below, the cheap-price mode, in the currency Home Assistant is set to | 0.15 |
| Expensive price | Price bands: at or above, the expensive-price mode | 0.35 |
| Cheap price mode | both: `quick_charge` (from the grid at full power) or `smart_charge_only` (surplus only) | preset |
| Expensive price mode | both: `smart_discharge_only` (cover the house, no export) or `quick_discharge` (sell at full power) | preset |
| In-between mode | both: `smart_matching` (grid at zero) or `standby`; also without a usable price | preset |
| Net metering (export = import price) | day plan: how exports are valued, see [Net metering](#net-metering-and-the-export-price); both: switching it fills in the presets | off |
| Import factor, Import surcharge | day plan: import price = spot × factor + surcharge | 1.21, 0.1308481 |
| Export factor, Export surcharge | day plan: export price = spot × factor + surcharge, when net metering is off | 1.00, 0.02 |
| Wear cost | day plan: per kWh taken from the cells when discharging; charging carries none | 0.02 |
| Minimum margin | day plan: per kWh, below this no cycle | 0.02 |
| Expected house load | day plan: the part of a discharge that covers the house and is worth the import price; the rest is sold. The steady load in the discharge hours, without short peaks ([more](#a-cherry-picker-not-a-whole-house-battery)) | 400 W |
| Charge efficiency, Discharge efficiency | day plan: grid to cells, cells to house | 95 %, 95 % |
| Electricity price | the price the sensor gives, per kWh in Home Assistant's currency | — |
| Import price, Export price | now, from the formulas; with the fixed tariff the fixed prices | — |
| Fixed import price, Fixed export price | fixed tariff: the prices of the contract per kWh; export = feed-in compensation minus feed-in costs, may be negative | 0.25, 0.01 |
| Sunrise mode, Sunset mode | fixed tariff: `smart_charge_only`, `smart_matching`, `smart_discharge_only` or `standby` | preset |
| Sunrise offset, Sunset offset | fixed tariff: minutes after sunrise and after sunset (negative: before) | 60, −30 min |
| Solar forecast source | Day plan with solar: `energy_dashboard` (the solar sources of the Energy dashboard), `solcast` (Solcast directly, when installed) or `none` (the day plan without sun) | `energy_dashboard` |
| Solar forecast | Day plan with solar: the solar energy expected today, kWh; the accuracy over the last 14 days as attributes | — |
| Plan | day plan: `charge`, `discharge` or `idle` now; the charge and discharge blocks ahead, each with the power its mode runs at, as attributes; `none` (*No day plan*) with Price bands, Fixed tariff or while the day plan cannot plan, with the reason as attribute `reason` (v1.8.10) | — |
| Expected margin | day plan: what the plan earns over the prices known, after losses and wear; since v1.10.4 with what it is made of as attributes, named as on *Realized margin* (`revenue`, `cost`, `wear`, `stock_change_kwh`, `stock_value`, the kWh per flow, `full_cycles`, `stock.valued_at`), see [the FAQ](faq.md#expected-realized-margin-and-battery-benefit) | — |
| Status | `off`, `paused` (the battery takes part in a cluster), `no_price`, `no_plan`, `cheap`, `between` or `expensive`, with the fixed tariff `sun_up` or `sun_down`; the target mode and both prices as attributes, and `prices_held` / `prices_held_until` while it runs on a held price list | — |

The tariff defaults are a Dutch dynamic contract in 2026: VAT of 21 % over the spot price, plus supplier surcharge and energy tax; and for export, from 2027, the spot price plus two cents, without VAT. The defaults do not change by themselves on 1 January: from 2027, set *Import surcharge* to the energy tax of 2027 plus your purchase cost ([table](#import-surcharge-per-supplier-netherlands)). Set them to your own contract, as [below](#your-tariff). Surcharges, wear and margin are per kWh including VAT.

**What the price sensor holds.** The day plan works back to the bare spot price, because the formulas start there; tell it whether the sensor gives the spot price with or without VAT, or the whole import price. See [Setting up spot prices for the day plan](#setting-up-spot-prices-for-the-day-plan).

---

<a id="how-the-day-plan-decides"></a>

## How the day plan decides

Every period can charge, discharge or do neither, as far as the modes allow: with the presets, charge and discharge at full power. The full power is the lower of the battery's *Charge power limit* and the controller's *Max charge power*, and likewise *Inverter power limit* and *Max discharge power* — what `quick_charge` and `quick_discharge` themselves run at. By dynamic programming over the energy in the cells, working back from the last known price, the plan finds the best of the three for every period; energy still stored at the end counts at the median import price ahead. A kWh through the battery is worth discharging only when

    value × discharge efficiency − import price ÷ charge efficiency − wear ≥ minimum margin

with value the import price for the expected house load, and the export price for the rest. An amount per kWh, not a percentage: a percentage of a price near zero or below means nothing. The plan is made again every quarter of an hour, on every price change and when a setting changes, each time from the actual state of charge, and runs outside the event loop.

<a id="round-trip-margin"></a>

### Round trip margin

*Since v1.10.4.* **What it tells you:** whether a cycle is worth it with the prices ahead, per kWh, and why the battery waits when it is not. What to do with it and what it is not: [Reading the figures](faq.md#what-does-round-trip-margin-say). This section is the reference: the rule above, made readable. *Round trip margin* on the Price Control device shows, per kWh out of the battery, how far the next round trip lies above what it must bring; it is shown, never steered on, and works with the same *Charge efficiency*, *Discharge efficiency*, *Wear cost* and *Minimum margin* as the plan. The figures:

| Attribute | What it is |
|---|---|
| `with_settings` | with *Charge efficiency* and *Discharge efficiency*, as the plan uses them: `round_trip` (their product), `break_even` (what selling must bring above buying before a round trip pays: buy × (1 ÷ round trip − 1) + wear ÷ discharge efficiency), `hurdle` (`break_even` plus the minimum margin ÷ discharge efficiency: below it the plan leaves a round trip out) and `margin` (the state) |
| `measured` | the same with what the battery measured: `round_trip` AC in to AC out over its last whole cycles (`basis` `cycles`: converter, cells, battery management and standby together), or before a whole cycle the converter alone (`basis` `inverter`); `inverter_charge`, `inverter_discharge` next to it. What the plan would see with the measurement; Price Control keeps planning with the settings |
| `next_round_trip` | the next charge block of the plan and the block after it that gives the energy back: a discharge, or with *Day plan with solar* following the meter while the battery covers the house (at the import price); times, the weighted buying and selling price, the spread and the kWh |
| `best_spread_home`, `best_spread_grid` | the largest selling minus buying price over the prices ahead with the buying quarter first, selling to the house (import price) and to the grid (export value), with both times |
| `ahead` | `raw_spread` (the highest minus the lowest import price ahead, without the order: context only) and `next_discharge_from` (when the plan next gives energy) |

The figures are grouped because Home Assistant shows a bare number among the attributes with two decimals only. The state is the spread of the next round trip minus its `break_even`. Without a round trip in the plan it is that of `best_spread_home` (attribute `source`: `best_possible`): negative says the prices ahead do not pay for the loss and the wear, positive but below `hurdle − break_even` says the minimum margin holds it back. A worked example: buying at €0.20 and selling to the house at €0.30 with 95 % each way and €0.02 wear gives a break-even of 0.20 × (1 ÷ 0.9025 − 1) + 0.02 ÷ 0.95 = €0.043 per kWh, so a margin of 0.10 − 0.043 = €0.057 per kWh. With *Price bands* and the fixed tariff there is no plan: `next_round_trip` stays empty and the state follows the best spread, or without a price list only `break_even` at the price of now.

*Price Control Status* carries the reason for the mode of now in one sentence, attribute `explanation`, from these figures: for example `Waiting: the best round trip ahead stays EUR 0.012 per kWh below break-even.` `Charging: selling from 17:45 brings EUR 0.110 per kWh above break-even.` or, with the sun, `Following the meter; charging from 15:00 to cover the house from 16:30, EUR 0.056 per kWh above break-even.` With *Price bands* and the fixed tariff it names the band or the part of the day. The *Price Control* tab shows it under the status, and *Round trip margin* next to *Expected margin* and *Realized margin*, with the figures under them as two tables: break-even, hurdle and margin with the settings and as measured, and the next round trip and the best spreads with their prices and times.

<a id="why-dynamic-programming"></a>

### Why dynamic programming

A simpler rule — charge in the cheapest hours, discharge in the dearest — looks at the prices one by one. It does not know that the battery is full after a few cheap hours, that a cheaper hour may still come tomorrow, that some 10 % is lost on the way in and out, or that every cycle wears the cells. Dynamic programming weighs all of that at once. The energy in the cells is divided into 100 steps of 1 % of the usable capacity. Starting at the last known price and working back to now, the plan works out for every period and every step the best that can still be earned from there: charge, discharge or wait, within what the battery can move in that period. The first step of the best path from the actual state of charge is what Price Control does now. For the prices and settings it is given this is the best plan, not an approximation, and it takes milliseconds: two days of quarters are at most 192 periods × 101 steps × 3 choices. It is only as good as what it is given — the prices ahead, the expected house load, and the wear and margin you set — which is why it is made again every quarter of an hour from the measured state of charge.

---

<a id="day-plan-with-solar"></a>

## Day plan with solar

*Since v1.10.0.* The day plan counts the sun as well. Per quarter of an hour it takes the net demand, the house load less the solar power expected, and between the cheap and the expensive mode it chooses between standby and following the meter (`smart_matching`): following the meter charges the battery from a solar surplus and covers the house from it, as far as the battery is full or empty. A sunny afternoon then fills the battery in the plan without buying from the grid at night, and a full battery before a sunny day is no longer valued too high. With a negative export price the plan makes room before the surplus comes.

- **The forecast** comes from the solar sources set up in the Energy dashboard (Forecast.Solar, Solcast and the like; more than one are added up), as an hourly or half-hourly forecast for today and tomorrow, spread over the quarters. *Solar forecast source* can choose Solcast directly when the Solcast integration is installed; when it is not, the Energy dashboard is used.
- **Without a forecast** the day plan of *Day plan*, and *In-between mode* as there.
- ***Solar forecast*** shows what is expected today. Its attributes keep the accuracy: the forecast of the morning against what the solar sensor measured, over the last 14 days.
- **The chart** of today and tomorrow shows the forecast as *PV forecast*.
- **Replayed** on recorded quarters with prices of 2027 (no net metering): about 14 % lower cost than *Day plan*.
- **Limits:** the forecast is used as the source gives it. A grey day the source sees as sunny is planned as sunny; the measured accuracy is shown, not yet used.

---

<a id="for-a-battery-cluster-or-a-virtual-cluster"></a>

## For a battery cluster or a Virtual cluster

Since v1.8.0 Price control can steer a [battery cluster](cluster.md) or a [Virtual cluster](virtual_cluster.md) instead of one battery: choose the cluster when you add it. It works as for a battery, with three differences.

- **It plans for the group.** The day plan adds up what the batteries taking part hold: the usable and the stored energy, each between its own lower and upper SOC limit, and the power the cluster may ask of each, its own ceiling or its *Max share*, whichever is lower. A battery with *Take part* off, or one that does not report, adds nothing; with none left there is no plan (`no_plan`). Conversion losses, *Expected house load*, wear and the tariff are the Price Control's own entities, as for a battery: set them for the group as a whole, the house load for the whole house.
- **It writes the cluster's Operation mode.** The cluster divides the mode over its batteries as it does a mode chosen by hand: `quick_charge` and `quick_discharge` on every battery at its own maximum, the smart modes through the primary and its secondaries. A Price Control of a battery in the group still pauses (`paused`): the cluster is the one that steers.
- **A Virtual cluster leaves *Follow source*.** Once Price control writes a mode, the copies run the plan of the cluster instead of your battery's mode. That is a test of a day plan for two or three batteries you do not own; your real battery is not touched. Switching Price control off sets the Virtual cluster back to `follow_source`, so the copies follow your battery again.

The cluster dashboard gets a *Price Control* tab, the same as on the battery dashboard but for the cluster: the switch, the decision, the day plan, the bands and the tariff, and a chart of the grid, the cluster charging and discharging, its state of charge and its plan. The *Cluster* tab shows the plan in its chart too: *Plan*, or on a Virtual cluster *Plan (cluster)* in grey next to *Plan (real battery)* in light grey, dashed. The *Cluster* tab also shows its status in the top row, as *Price Control*. Adding or removing the cluster's Price control brings a notification offering *Rebuild dashboard*. Since v1.10.1 the device of a Price control is linked under the battery or cluster it steers (*Connected via* on its device page); it stays an entry of its own.

---

<a id="a-cherry-picker-not-a-whole-house-battery"></a>

## A cherry picker, not a whole-house battery

The day plan does not try to run the house from the battery. It uses the battery where the invoice gains from it, and leaves the rest to the grid.

**What the battery is for.** Charging in the cheapest quarters and discharging in the dearest, where the difference pays for the conversion loss and the wear (*Minimum margin*). Without net metering, from 2027, also taking in solar surplus and covering the house between the blocks with `smart_matching`; the [replays](#replays) show that this is where the plan earns under the 2027 rules.

**What comes from the grid, on purpose.**

- **Short peaks:** a tap or kettle reheating, a coffee machine, an induction hob that pulses. From standstill the battery needs 6 to 15 seconds before it delivers, so it would arrive when the peak is over. In the smart modes *Start after* leaves them to the grid, in `standby` they come from the grid anyway; a battery that already discharges goes up for one only after *Raise after* (v1.8.3; 15 s with net metering, 60 s without); during a quick block the battery already runs at full power and covers them ([docs/low_demand.md](low_demand.md)).
- **Very low demand:** below the stop limits (50 W charging and discharging) the fixed loss of the converter takes most of the energy.
- **Large loads outside the planned blocks:** a car, a heat pump, electric heating, a dryer. With `standby` between the blocks (the preset under net metering) the battery serves them only in the quarters the plan has chosen on price. With `smart_matching` between the blocks (the preset from 2027) it also covers a load that lasts, up to its power and as long as it holds energy; that can spend what the plan set aside for the dearest quarters. The plan does not see such a load coming.

**Why not cover everything.** To run every load from the battery, battery and inverter would have to match the largest loads and the whole day's use, and that energy has to be bought or caught first. A home battery of a few kWh has a limited number of kWh to shift each day; the plan spends them where the price difference is largest. Whether a larger battery pays off depends on your prices and your use; the day plan does not assume one.

**What it costs.** Whatever comes from the grid is paid at the import price of that quarter. For the peaks of a 2.2 kW boiling-water tap at night that is about 0.12 kWh; the battery could not have covered them anyway.

**For the settings.** *Expected house load* is the load the battery actually covers while it discharges: the steady part in those hours, without the short peaks. With `quick_discharge` (the preset) it only decides which part of a discharge counts at the import price and which part is sold; with `smart_discharge_only` it is all the plan counts on. How much energy the short peaks take is in the measured diagnostic *Skipped peaks* (attribute `wh_today`).

---

<a id="peaks-negative-prices-and-the-sun"></a>

## Peaks, negative prices and the sun

What the day plan and the smart modes do with three things that often come up.

**Peaks.** `smart_matching` covers demand up to the battery's output power, so a large load is lowered by that much, whatever the price. There is no setting that holds the grid under a target power, as a capacity tariff on the monthly quarter-hour peak would ask (Flanders, see [Other countries](#other-countries)); for that the battery's power counts far more than its capacity. Peaks shorter than *Start after* (30 s) are left to the grid by a battery at rest, see [A cherry picker](#a-cherry-picker-not-a-whole-house-battery); they barely move a quarter-hour average.

**Negative prices.** The day plan charges in the cheapest quarters, and a negative import price is the cheapest there is: it charges there if the battery has room. It counts what a discharge sends to the grid at the export price, so with a negative export price it does not discharge into the grid. It does not switch solar panels off: with a full battery, surplus goes to the grid at whatever the price is, unless the inverter of the panels limits export. That is outside this integration.

An example from the day plan itself (v1.10.3): a battery of 7.9 kWh at 25 %, 3 kW both ways, `quick_discharge` as the expensive mode, no net metering, import = spot × 1.21 + 0.13, export = spot + 0.02, wear and minimum margin 0.02 each.

| Quarter | Spot | Import | Export | Plan | SoC after |
|---|---:|---:|---:|---|---:|
| 12:00 | 0.06 | 0.203 | 0.08 | idle | 25 % |
| 12:15 | 0.02 | 0.154 | 0.04 | idle | 25 % |
| 12:30 | -0.08 | 0.033 | -0.06 | charge | 34 % |
| 12:45 | -0.15 | -0.051 | -0.13 | charge | 43 % |
| 13:00 | -0.12 | -0.015 | -0.10 | charge | 52 % |
| 13:15 | 0.01 | 0.142 | 0.03 | idle | 52 % |
| 13:30 | 0.22 | 0.396 | 0.24 | discharge | 42 % |
| 13:45 | 0.30 | 0.493 | 0.32 | discharge | 31 % |

It charges in the three quarters with the lowest import price, at 12:30 already at a small positive price, and sends nothing to the grid while the export value is negative. The table is tested, so it stays what the plan does.

**The sun.** *Day plan with solar* counts the expected sun per 15-minute slot, see [Day plan with solar](#day-plan-with-solar). *Day plan* plans on the prices, not on the weather: it does not hold back a cheap night charge because tomorrow will be sunny, and it does not keep room for solar surplus. Under net metering that costs nothing: solar sent to the grid is worth the import price. Once net metering ends, choose *Day plan with solar* when you have a solar forecast, or `smart_charge_only` as the cheap-price mode if you want the cheap 15-minute slots to charge from solar only.

---

<a id="replays"></a>

## Replays

**Strategies.** 30 consecutive days: a SolarFlow 3000 Mix AC+ on a Dutch dynamic contract, quarter prices, the measured house load and solar, net metering. Every strategy on the same simulated battery:

| Strategy | Per day | Under the 2027 rules |
|---|---|---|
| `smart_matching` only | € 0.07 | € 0.41 |
| Price bands 0.15 / 0.35 | € 0.21 | € 0.49 |
| Day plan (trading at full power) | **€ 1.58** | **€ 0.83** ¹ |
| For comparison: the same plan discharging only to cover the house | € 0.33 | € 0.54 |
| The owner's own home-energy planner, as it ran | € 1.58 | — |

¹ With net metering off and the export formula, as it will be set from 2027.

Trading at full power is where the value is: while net metering lasts the day plan earned as much as a full home-energy planner did on the same days, and under the 2027 rules it still earned more than covering the house alone.

**Modes per band.** The same 30 days, replayed again for the [presets](#presets-the-modes-follow-your-choice), in euro per day:

| Modes | Net metering | 2027 rules |
|---|---|---|
| Price bands, in between `smart_matching` | 0.22 | 0.45 |
| Price bands, in between `standby` | 0.04 | 0.05 |
| Day plan `quick_charge` / `quick_discharge`, in between `smart_matching` | 1.67 | **1.02** |
| Day plan `quick_charge` / `quick_discharge`, in between `standby` | **1.73** | 0.67 |
| Day plan `quick_charge` / `smart_discharge_only` (house only), `smart_matching` | 0.51 | 0.79 |
| Day plan `smart_charge_only` / `quick_discharge`, `smart_matching` | 0.21 | 0.59 |

This replay is simpler than the one above: it leaves out the standby draw and the fixed discharge loss, so its figures run up to € 0.2 higher. Compare its rows with each other, not with the table above.

---

<a id="when-it-writes"></a>

## When it writes

**When the price sensor drops out.** A price list once read is held (since v1.6.9). When the sensor becomes unavailable, loses its list, or gives a shorter one, the day plan and the current price carry on from the held list until its last period has passed; the status keeps showing the band, and the attributes `prices_held` and `prices_held_until` say that it runs on the held list. A new list that reaches at least as far ahead replaces it, so the new day at midnight and a corrected list are taken over. Nothing is stored: after a restart of Home Assistant there is nothing to hold until the sensor gives a list again.

**When it cannot plan.** Without a price list (`no_price`) or without battery data (`no_plan`), the in-between mode applies. So it does without a usable price, and with Price bands when the cheap price is at or above the expensive one. The battery's own SOC limits still apply: the smart modes do not order into a full or empty battery, and the quick modes report the refusal.

**Only on a change.** Price control writes the Operation mode only when its target changes, or when it is switched on: a mode set by hand holds until then.

**One writer.** Leave price control off when an automation or planner of your own already sets the Operation mode; two writers would undo each other's choices.

---

<a id="fixed-tariff"></a>

## Fixed tariff

*Since v1.8.2.* For a fixed-price contract with solar panels: Price Control without a price sensor, switching the battery between a mode for the day and one for the night.

**The day** runs from sunrise plus *Sunrise offset* to sunset plus *Sunset offset*, from the sun at the location set in Home Assistant, checked every minute. The defaults, 60 minutes after sunrise and 30 minutes before sunset, leave the first hour of weak sun to the house and start covering it before it is dark. Offsets that close the window (a short winter day) leave no day; where the sun does not rise or set, `sun.sun` decides.

**The modes.** *Sunrise mode* runs by day, *Sunset mode* by night, each `smart_charge_only`, `smart_matching`, `smart_discharge_only` or `standby`. Switching *Decision* to **Fixed tariff**, or *Net metering* on or off, fills them in once:

| Net metering | Sunrise mode | Sunset mode | Why |
|---|---|---|---|
| off | `smart_charge_only` | `smart_matching` | by day the surplus goes into the battery and nothing comes out, so it is full for the evening; by night it covers the house |
| on | `standby` | `standby` | a kWh sent to the grid earns the import price, so storing solar earns nothing |

`smart_matching` all day also works, but discharges at every cloud and every load, and can be empty by the evening; `smart_charge_only` keeps the sun for later.

**The prices.** *Fixed import price* and *Fixed export price* are the prices per kWh of the contract: the export price is the feed-in compensation minus the feed-in costs and may be negative. With *Net metering* on the export price is the import price. They show as *Import price* and *Export price*, give the realized margin of the battery, and give the advice for *Stop charging below* in the status: the lowest charging power at which storing beats exporting, from the losses measured on the reference device (about 44 W fixed while charging). At 0.25 and 0.01 that is 50 W; at a third of the import price 80 W; none when export is worth the import price. Set *Stop charging below* on the battery by hand.

**The status** is `sun_up` or `sun_down`, with `day_from` and `day_until` (as HH:MM: today's day until the evening switch, from then tomorrow's, so never a day that is over) and `stop_charging_below_advice` ("50 W", or "storing does not pay") as attributes. There is no day plan and no expected margin; a price sensor that is still set only shows its price. SOC protection `price_control` waits for the sun here instead of a price: it charges from solar surplus by day, and from the grid at the end of the day or after 6 hours, whichever comes first; at night it first waits for daylight if that comes within those 6 hours ([more](controller.md#soc-protection-when-and-at-what-price)).

**A cluster** works the same: Price Control sets the cluster's Operation mode by day and by night.

---

<a id="setting-up-spot-prices-for-the-day-plan"></a>

## Setting up spot prices for the day plan

The day plan needs a price sensor with the prices of today and tomorrow. Price bands works with any price sensor; the fixed tariff needs none. The day-ahead price is one price per price area, set once a day for all of Europe, so every dynamic contract works with the bare spot price and your own tariff in Price Control, whatever the supplier is called (see [Your tariff](#your-tariff)). This section uses **EPEX Spot** from HACS ([mampfes/ha_epex_spot](https://github.com/mampfes/ha_epex_spot)), the recommended source: its *Market price* sensor carries the attribute `data`, per quarter of an hour where the source has them, with tomorrow's prices from about 13:00. **Nord Pool** works just as well ([below](#nord-pool-instead-of-epex-spot)); Zonneplan and Frank Energie customers can also use their supplier's own integration ([other price sources](#other-price-sources-epex-spot-zonneplan-and-more)).

> **Recommended price sensor:** `sensor.epex_spot_data_market_price` (EPEX Spot, Market Price) with *The price sensor holds* set to **Spot price excl. VAT**. The integration applies VAT and supplier and tax surcharges itself, so the result is correct in every country. Prefer it to the Total Price sensor, whose VAT setting differs per installation and can give double or missing VAT. Netherlands (Zonneplan, 2026): import = spot × 1.21 + 0.1308481 €/kWh; feed-in from 2027 = spot + 0.02 €/kWh.

What to install, both from HACS:

| | For | Install |
|---|---|---|
| **EPEX Spot** (integration) | the day-ahead prices, or another [price source](#other-price-sources-epex-spot-zonneplan-and-more) | [open in HACS](https://my.home-assistant.io/redirect/hacs_repository/?owner=mampfes&repository=ha_epex_spot&category=integration), or **HACS → search *EPEX Spot* → Download**; restart Home Assistant |
| **ApexCharts Card** (dashboard card) | the chart of the plan on the *Price Control* tab and the charts on the *History* tab (version 2.1 or later); without it the day plan runs and the dashboard shows a note instead | [open in HACS](https://my.home-assistant.io/redirect/hacs_repository/?owner=RomRider&repository=apexcharts-card&category=plugin), or **HACS → search *ApexCharts Card* → Download**; refresh the browser |

Install ApexCharts Card **before** the dashboard is created: the integration adds the charts only when the card is there. Already have the dashboard? Tick *Rebuild dashboard* under the battery's **Configure**.

**1. Install** both, as above.

**2. Add the integration.** **Settings → Devices & services → Add integration → EPEX Spot**, with the market area of your contract: `NL`, `BE`, `DE-LU`, `AT`, … It makes the sensor *Market price*, `sensor.epex_spot_data_market_price`. Check under **Developer tools → States** that it has the attribute `data`.

**3. Point Price Control at it.** Add Price Control (**Add integration → Zendure RestAPI → Price control**) or, if you have one, open its **Configure**. Choose *Market price* and set *The price sensor holds* to **Spot price excl. VAT**. Set the import factor and surcharge as in [Your tariff](#your-tariff).

**4. Choose the day plan.** Set **Decision** to **Day plan**; in the Netherlands, switch **Net metering** on until 1 January 2027 (it is off by default). Switching either fills in the modes per band with their presets. Straight away the *Plan* sensor shows what it would do, and the *Price Control* tab of the dashboard the charge and discharge periods ahead. Price Control writes nothing while its own switch is off, so you can watch the plan first.

**5. Check the price.** Compare **Import price** with what your supplier charges for the current quarter (app or website). A difference of a few tenths of a cent is rounding; more means a surcharge or the VAT setting is off.

<a id="setting-up-nord-pool-for-the-day-plan"></a>

<a id="nord-pool-instead-of-epex-spot"></a>

### Nord Pool instead of EPEX Spot

Nord Pool publishes the same day-ahead price. Install **Nord Pool** from HACS ([custom-components/nordpool](https://github.com/custom-components/nordpool), [open in HACS](https://my.home-assistant.io/redirect/hacs_repository/?owner=custom-components&repository=nordpool&category=integration)) instead of EPEX Spot, restart, and add it under **Add integration → Nord Pool** bare, without VAT or costs:

| Field | Choose | Why |
|---|---|---|
| Region | your price area: `NL`, `BE`, `GER` (Germany), `FR`, `AT`, `SE3`, `DK1`, … | the day-ahead prices your contract follows |
| Currency | the currency of your contract, `EUR` in the euro area | Price Control works in Home Assistant's currency |
| Include VAT | **off** | Price Control applies the VAT, as with EPEX Spot |
| Decimal rounding precision | **`7`** | the bare price, not rounded |
| Low price percentage | **`0`** | not used |
| Price in cents | **off** | euros per kWh read most easily |
| Energy scale | `kWh` | as above |
| Template for additional costs | leave as it is (`{{0.0\|float}}`) | the tariff goes into Price Control, not here |

The sensor is called `sensor.nordpool_kwh_<area>_<currency>_<precision>_<cutoff>_<vat>`, in the Netherlands `sensor.nordpool_kwh_nl_eur_7_00_0`. Check under **Developer tools → States** that it has the attribute `raw_today`. In Price Control choose it with *The price sensor holds* on **Spot price excl. VAT**, then steps 4 and 5 as above.

A Nord Pool sensor set up otherwise also works, as long as *The price sensor holds* matches it:

| The Nord Pool sensor is set up with | The price sensor holds |
|---|---|
| Include VAT off, no additional costs (recommended) | **Spot price excl. VAT** |
| Include VAT on, no additional costs | **Spot price incl. VAT**; the import factor is then taken as the VAT factor to find the spot price, so set it to 1 + your VAT rate |
| Your whole tariff in *additional costs* (VAT on) | **Import price (whole tariff)** |

A sensor with VAT and 3 decimals, such as `sensor.nordpool_kwh_nl_eur_3_10_021`, is rounded to a tenth of a cent and carries the VAT: fine for a first look, less exact for the plan.

<a id="other-price-sources-epex-spot-zonneplan-and-more"></a>

### Other price sources: EPEX Spot, Zonneplan and more

**One price per country.** The day-ahead price is set once a day, for all of Europe in one auction. EPEX Spot and Nord Pool both publish its outcome, so for the same price area and the same quarter they give the same price. A dynamic contract is that price plus your supplier's surcharge, energy tax and VAT, which you set in [Your tariff](#your-tariff). That is why any dynamic contract works with **EPEX Spot** or **Nord Pool** as the price sensor, whatever the supplier is called. EPEX Spot is the easier of the two to set up and is the recommended source. Some suppliers bill per quarter, others per hour (the average of the four quarters): the day plan plans per quarter either way; with hourly billing the quarters within an hour cost the same on your bill, so a choice between them gains nothing, but it costs nothing either.

Price Control recognises the price list itself; you only choose the sensor. The status sensor shows which list it found in the attribute `price_format`.

| Integration | Sensor to choose | Attribute | `price_format` | The price sensor holds |
|---|---|---|---|---|
| **EPEX Spot** (HACS), recommended | *Market price* | `data` | `epex_spot` | **Spot price excl. VAT** |
| **EPEX Spot** (HACS), also possible | *Total price* | `data` | `epex_spot` | **Import price (whole tariff)** |
| **Nord Pool** (HACS) | `sensor.nordpool_kwh_…` | `raw_today`, `raw_tomorrow` | `nord_pool` | see the table above |
| **Zonneplan** | *Current quarter-hourly electricity tariff* (`…_current_quarter_hourly_electricity_tariff`) | `forecast` | `zonneplan` | **Import price (whole tariff)** |
| Frank Energie (HACS) | the current electricity price | `prices` | `frank_energie` | as set up |
| ENTSO-e (HACS) | the *current price* sensor | `prices_today`, `prices_tomorrow` | `entso_e` | as set up in ENTSO-e |

EPEX Spot, Nord Pool and Zonneplan are tested on a live installation; Frank Energie and ENTSO-e are read from their documented attributes. Another list with a start time and a price per period is read as well and shows `price_format: other`, but it is not supported: for any other supplier, choose EPEX Spot or Nord Pool and set your supplier's surcharge in [Your tariff](#your-tariff).

**Suppliers.** Examples of dynamic contracts that follow the day-ahead price, and so work with EPEX Spot or Nord Pool (market area `NL` or `DE-LU`):

| Country | Supplier (contract) | Billed per |
|---|---|---|
| Netherlands | Vattenfall (FlexPrijs), Eneco (Dynamisch), Essent, Budget Energie, NextEnergy | hour |
| Netherlands | Zonneplan, Tibber, Frank Energie (optional), Coolblue Energie | quarter |
| Netherlands | Vandebron, ANWB Energie, EnergyZero | see your contract |
| Germany | Tibber, Ostrom (SimplyDynamic) | hour |
| Germany | E.ON (dynamic tariff) | see your contract |

Zonneplan and Frank Energie customers can also choose their supplier's own integration (table above). Contract terms change: what counts is your own contract.

**EPEX Spot** ([mampfes/ha_epex_spot](https://github.com/mampfes/ha_epex_spot)) fetches the day-ahead prices for many market areas, per quarter of an hour where the source has them. Install it from HACS ([open in HACS](https://my.home-assistant.io/redirect/hacs_repository/?owner=mampfes&repository=ha_epex_spot&category=integration)), restart, and add it under **Add integration → EPEX Spot** with your market area. It makes two sensors that both work:

- **Market price** — the bare spot price. Choose **Spot price excl. VAT** and set the import factor and surcharge in Price Control, as in [Your tariff](#your-tariff). With a supplier as the source in the EPEX Spot options (some offer one, with an API token), *Market price* is that supplier's total price, all-in: choose **Import price (whole tariff)** instead.
- **Total price** — the market price with the surcharge, tax and VAT you enter in the EPEX Spot options. Choose **Import price (whole tariff)**; the import surcharge in Price Control is then only used to work back to the spot price for the export formula.

**Zonneplan** customers already have their own prices: the Zonneplan integration's quarter tariff sensor carries a list of today and tomorrow, all-in, exactly what Zonneplan bills. Choose **Import price (whole tariff)**.

Compare **Import price** with your supplier's price for the current quarter, as in step 5.

**When the price source drops out.** A price sensor that depends on your supplier's web service goes *unavailable* when that service is down, sometimes for hours: for maintenance, or when web services are taken offline to install emergency security fixes, as many were for the PHP2Shell vulnerabilities in PHP (CVE-2026-109618 and CVE-2026-109619, fixed in PHP 8.5.12, 8.4.27, 8.3.36 and 8.2.35; see [Help Net Security](https://helpnetsecurity.com/2026/10/21/php2shell-php-vulnerabilities-patched-cve-2026-109618-cve-2026-109619)). This integration runs inside Home Assistant, in Python, and does not use PHP. Without a price list from the start, Price Control shows `no_price` and uses the In-between mode. Once it has read a list, it holds that list through an outage until it runs out (since v1.6.9, see [When it writes](#when-it-writes)). To have prices from the start and beyond the held list, choose **Nord Pool** or **EPEX Spot** (both HACS) as the price sensor: they read the day-ahead market prices themselves and keep working when a supplier's service is down. With your supplier's surcharge set as in [Your tariff](#your-tariff), they give the same import price.

<a id="your-tariff"></a>

### Your tariff

Import price = spot × *import factor* + *import surcharge*; export price = spot × *export factor* + *export surcharge*, or the import price while *Net metering* is on ([more](#net-metering-and-the-export-price)). All per kWh including VAT.

| Contract | Import factor | Import surcharge | Export | Net metering |
|---|---|---|---|---|
| Dutch dynamic contract, 2026 (default tariff) | 1.21 | energy tax + your supplier's purchase cost, incl. VAT: 0.1108481 + the [purchase cost](#import-surcharge-per-supplier-netherlands); default 0.1308481 | — | **switch on** until 31 December 2026 (default off) |
| The same from 2027 | 1.21 | energy tax + purchase cost, incl. VAT: 0.10648 + the [purchase cost](#import-surcharge-per-supplier-netherlands), for instance 0.12648; set by hand, the default stays the 2026 value | factor and surcharge from your contract, default 1.00 and 0.02 (spot + 0.02, no VAT) | off |
| Other country | 1 + VAT rate, see [other countries](#other-countries) | grid fees, taxes and supplier surcharge per kWh, incl. VAT | factor and surcharge from your contract | off |

Your supplier's price page or invoice lists the surcharge and the energy tax per kWh. A supplier that adds a percentage on top of the spot price instead of a fixed amount: multiply it into the import factor, for instance 1.21 × 1.02. Contract bonuses (such as a bonus on solar feed-in) are paid on the invoice and are left out of the day plan.

<a id="import-surcharge-per-supplier-netherlands"></a>

#### Import surcharge per supplier (Netherlands)

On a Dutch dynamic contract the import price per kWh is **spot price × 1.21 + energy tax + purchase cost**. The spot price is the day-ahead price excl. VAT (EPEX Spot *Market price*), and 1.21 adds 21 % VAT. The energy tax is the same for every supplier: in 2026 € 0.09161 per kWh excl. VAT, **€ 0.1108481 incl. VAT**; in 2027 € 0.08800 per kWh excl. VAT, **€ 0.10648 incl. VAT** (Tax Plan 2027 as presented in September 2026; check the final rate on your supplier's price page in January). The purchase cost is your supplier's fixed fee per kWh, incl. VAT. Enter the import factor and the surcharge of the year in Price Control; the 2027 column applies from 1 January 2027 and is not switched by the integration.

| Supplier | Purchase cost per kWh | Import factor | Import surcharge 2026 | Import surcharge 2027 |
|---|---|---|---|---|
| Budget Thuis | 0.0170 | 1.21 | 0.1278481 | 0.12348 |
| Zonneplan | 0.0200 | 1.21 | 0.1308481 | 0.12648 |
| Pure Energie | 0.0200 | 1.21 | 0.1308481 | 0.12648 |
| Vandebron | 0.0260 | 1.21 | 0.1368481 | 0.13248 |
| Powerpeers | 0.0090 | 1.21 | 0.1198481 | 0.11548 |
| Vattenfall | 0.0260 | 1.21 | 0.1368481 | 0.13248 |
| Energiedirect | 0.0210 | 1.21 | 0.1318481 | 0.12748 |
| Essent | 0.0250 | 1.21 | 0.1358481 | 0.13148 |
| Noord Energie | 0.0190 | 1.21 | 0.1298481 | 0.12548 |
| Energiek | 0.0180 | 1.21 | 0.1288481 | 0.12448 |

Source: [energievergelijk.nl, dynamic energy contracts](https://www.energievergelijk.nl/dynamisch-energiecontract), purchase costs per kWh as published in October 2026, the ten lowest monthly costs. Prices change; what counts is your own contract. Standing charges and the tax reduction (*heffingskorting*) are per month or per year and do not change a plan per quarter, so they are left out. From 1 January 2027 the energy tax changes: the import surcharge becomes the new energy tax incl. VAT + the purchase cost, and *Net metering* goes off.

<a id="other-countries"></a>

#### Other countries

The formula is the same everywhere: the bare spot price of your price area, times 1 + VAT, plus every cost per kWh on your invoice incl. VAT. What differs is the VAT rate and what goes into the surcharge. A cost per kWh that is the same at every hour fits the surcharge; a cost that changes with the time of day, or a subsidy that depends on the price, does not, and the plan is then only as good as the average you enter.

| Country | Price area | Import factor | Import surcharge per kWh, incl. VAT | Where to find it on your bill | Does not fit a fixed surcharge |
|---|---|---|---|---|---|
| Belgium | `BE` | 1.06 (6 % VAT) | supplier fee, distribution and transmission per kWh, levies and excise | *distributiekosten* / *frais de distribution*, *transmissiekosten*, *bijzondere accijns* / *accise spéciale*, *energiebijdrage* / *cotisation énergie*, and your supplier's fee per kWh | Flanders: part of the grid fee follows the highest quarter-hour peak of the month (capacity tariff). `smart_matching` covers the house up to the battery's output power, which lowers that peak; a peak limit of its own is not built in |
| Germany | `DE-LU` (Nord Pool `GER`) | 1.19 | grid fee (*Netzentgelt*, per postcode), electricity tax, concession fee, levies, supplier fee | the *Arbeitspreis* of the *Netzentgelt* (your grid operator's *Preisblatt*), *Stromsteuer*, *Konzessionsabgabe*, *Umlagen*, and your supplier's fee; a dynamic supplier's app often shows them together as *Netzentgelte, Steuern und Abgaben* | time-variable grid fees for controllable devices (§ 14a EnWG, module 3) |
| Austria | `AT` | 1.20 | grid fees, levies and supplier fee | *Netznutzungsentgelt*, *Netzverlustentgelt*, *Elektrizitätsabgabe*, and your supplier's fee per kWh | — |
| Denmark | `DK1`, `DK2` | 1.25 | electricity tax, supplier fee | *elafgift*, *Energinet* tariffs and your supplier's fee; the *nettarif* changes by the hour | the grid tariff changes by the hour, highest from 17:00 to 21:00 |
| Sweden | `SE1`–`SE4` | 1.25 | energy tax, grid fee per kWh, supplier fee | *energiskatt*, the *överföringsavgift* of your *elnät* bill, and your supplier's *påslag* | — |
| Norway | `NO1`–`NO5` | 1.25 | grid fee per kWh, electricity tax, supplier fee | *energiledd* of the *nettleie*, *elavgift* (*forbruksavgift*), and your supplier's *påslag* | electricity support that depends on the price; a grid fee in capacity steps |
| Finland | `FI` | 1.255 | electricity tax, grid fee per kWh, supplier fee | *sähkövero*, the *siirtomaksu* of your grid bill, and your supplier's *marginaali* | — |

Add up the amounts per kWh **incl. VAT**. An amount listed without VAT: multiply it by the import factor first. Amounts per month or per year (standing charges, metering) are left out: they do not change a plan per quarter.

**Example, Germany 2026.** Averages for a household from the [BDEW electricity price analysis](https://www.bdew.de/media/documents/BDEW_Strompreisanalyse_082026.pdf), in ct per kWh excl. VAT: grid fee 9.24, electricity tax 2.05, concession fee 1.67, special grid use levy 1.56, offshore grid levy 0.94, CHP levy 0.45; together 15.91, or **0.1893 €/kWh incl. VAT**. Add your supplier's fee per kWh incl. VAT, and set *Import factor* 1.19 and *Import surcharge* 0.1893 + that fee. Your own figure differs: the grid fee depends on your postcode, the concession fee on the size of your municipality, and the average includes part of the standing charge. Take the *Arbeitspreis* from your grid operator's *Preisblatt* for the exact value.

The United Kingdom bills per half hour, in pounds, with regional network charges; no UK price list has been tested with the day plan. VAT rates as of 2026; your invoice decides.

<a id="on-a-fixed-price-contract"></a>

#### On a fixed-price contract

The battery needs no price sensor and no Price Control on a fixed-price contract: `smart_matching` soaks up the solar surplus and gives it back to the house in the evening. Price Control's [Fixed tariff](#fixed-tariff) does it by the sun: `smart_charge_only` by day, `smart_matching` by night. Leave *Stop charging below* and *Stop discharging below* at their default of 50 W, so small surpluses and small demand are taken too; below that the battery's own losses (about 44 W charging, 33 W discharging, fixed) take most of the energy, which is why they stay above 0.

Storing pays when the round-trip efficiency is above (feed-in compensation − feed-in costs) / import price. Example: import 0.25, feed-in compensation 0.16 and feed-in costs 0.15 per kWh: (0.16 − 0.15) / 0.25 = 4 %. The round trip depends on the power, because the converter loses about 44 W while charging and 33 W while discharging, whatever it delivers: about 7 % at 50 W, 40 % at 100 W, over 70 % from 300 W (see [Conversion efficiency](../README2.md#conversion-efficiency)). At 50 W that is just above the 4 % of the example, so storing still pays there, barely; below it, it no longer does. That is why the stop limits stay at 50 W and not lower. Under Dutch net metering an exported kWh is worth the import price, so storing earns little until 1 January 2027; from then on every kWh stored instead of exported is worth almost the full import price.

<a id="net-metering-and-the-export-price"></a>

### Net metering and the export price

With **Net metering** on, the export price is the import price of the same quarter: a kWh you send to the grid is credited at what a kWh from the grid costs at that moment. The *Export price* sensor then shows the same as *Import price*, and the export factor and surcharge are not used. With it off, the export price follows its own formula, spot × export factor + export surcharge.

- **The Netherlands until the end of 2026** (*salderen*): switch it on. From 1 January 2027 switch it off; the day plan then makes fewer cycles, each with a larger spread.
- **Elsewhere in Europe** exports earn their own, lower price (*net billing*): leave it off and set the export factor and surcharge from your contract.
- Switching it also sets `Raise after` of the battery or cluster: 15 s on, 60 s off ([Raise after](controller.md#raise-after), v1.9.8).
- Dutch net metering is settled per year, up to your own consumption. The switch values every exported kWh at the import price, so with a large yearly surplus it is too optimistic.

Switching it also fills in the modes per band with their presets (see [Price control](../README2.md#price-control)).

<a id="when-the-day-plan-does-not-plan"></a>

### When the day plan does not plan

| Status | Cause | What to do |
|---|---|---|
| `no_price` | the sensor has no price list (`price_format` empty): a sensor with the current price only, or not yet loaded | choose a sensor from the [table above](#other-price-sources-epex-spot-zonneplan-and-more); wait for the first prices after a restart |
| `no_plan` | the battery reports no state of charge or pack yet | wait for the battery; check that it is online |
| plan stops at midnight | tomorrow's prices are not out yet | normal before about 13:00 |
| *Import price* far off | VAT counted twice or not at all | match *The price sensor holds* to the sensor, as in the tables above |

**The built-in Nord Pool integration.** Home Assistant also has a Nord Pool integration of its own. Its sensors have no price list, so the day plan cannot use them. The HACS integration has the same name and takes its place once installed; anything set up with the built-in one has to be set up again.

---

> **Disclaimer:** Not affiliated with or endorsed by Zendure. Provided as-is, without warranty. Use at your own risk.

Licence: Apache 2.0 since v1.7.0; v1.6.x and earlier under MIT — see [LICENSE](../LICENSE) and [NOTICE](../NOTICE).
