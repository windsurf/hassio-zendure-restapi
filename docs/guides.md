# Zendure RestAPI – Guides: choosing a mode, an own planner, large loads

Three short guides for the settings that matter most. They describe what the integration does; the numbers behind it are in the [technical reference](../README2.md).

<a id="choosing-a-mode"></a>

## Choosing a mode and its settings

Start from your contract and your meter; the rest can stay at its default until you have watched a few days. Since v1.10.2 *Apply profile* under the battery's **Configure** sets the few settings that follow from the contract and gives this advice for your country; see [The first hour](first_hour.md).

| Your situation | Operation mode | Price Control | Where to read on |
|---|---|---|---|
| Solar panels, no price sensor, **net metering off** (export earns less than import) | *Fixed tariff*: `smart_charge_only` by day, `smart_matching` by night (the preset) | on, *Decision* `Fixed tariff` | [Fixed tariff](price_control.md#fixed-tariff) |
| Solar panels, fixed price, **net metering on** | `standby`: a kWh sent to the grid earns the import price, so storing solar earns nothing | off, or *Fixed tariff* with its preset `standby` | [Why not fill the battery with free solar](price_control.md#why-not-fill-the-battery-with-free-solar-in-between) |
| Dynamic contract with a price sensor that has a price list (EPEX Spot, Nord Pool, Zonneplan) | set by the day plan | on, *Decision* `Day plan` | [Price control](price_control.md), [Setting up spot prices](price_control.md#setting-up-spot-prices-for-the-day-plan) |
| A price sensor without a price list | set by the price bands | on, *Decision* `Price bands` | [Price control](price_control.md) |
| Only zero on the meter, nothing else | `smart_matching` | off | [How the controller works](controller.md) |
| An own planner or energy manager | set by your planner | off | [below](#an-own-planner) |
| Several batteries | set the mode on the cluster, not on the batteries | on the cluster, if wanted | [Battery cluster](cluster.md) |

**Settings to leave alone at first.** *Start after*, *Stop after* and *Raise after* keep short peaks (a kettle, a boiling-water tap, a pulsing hob) away from the battery, and the stop limits keep it out of the range where the converter's own loss takes most of the energy. The defaults come from measurement; change one at a time and look at *Skipped peaks*, *Followed peaks* and *Relay switches* the next day ([Stopping at low demand](controller.md#stopping-at-low-demand), [docs/low_demand.md](low_demand.md)). The *Trim threshold* adapts to the noise of your meter by itself.

**SOC protection.** `direct` (the default) charges a battery that fell 2 points under its *minSoc* back from the grid; `price_control` waits for the cheapest quarter within 6 hours; `off` leaves the lower bound to the device ([SOC protection](controller.md#soc-protection-when-and-at-what-price)).

---

<a id="an-own-planner"></a>

## Steering from an own planner or energy manager

The integration can be the hands of a planner that runs elsewhere: an automation of your own, a day-ahead optimizer, a home energy manager. The planner decides what to do and when; the integration does it, fast and with the safety rules of the device.

- **Switch Price Control off** for that battery or cluster, so the two do not both set the Operation mode.
- **Set the Operation mode**, nothing else. `quick_charge` and `quick_discharge` for a block at full power (capped by *Max charge power* and *Max discharge power*), `smart_matching` to hold the grid at zero, `smart_charge_only` or `smart_discharge_only` for one direction only, `standby` to rest. For a fixed setpoint use `manual` with *Manual power*: a positive value charges, a negative one discharges.
- **Do not write the battery's limits yourself** while the integration steers it. Two controllers on one battery fight each other; the integration notices it and turns on *Second controller* with a repair ([Before you start](../README2.md#before-you-start)).
- **Write only on a change.** Setting the same mode again does nothing, but a planner that switches every minute costs a start each time, and a smart mode waits *Start after* before it starts from standstill.
- **SOC protection:** `off` when your planner charges at the lower bound itself; otherwise `direct`, so an empty battery is not left there.
- **Plan for the planner failing.** When it stops, the battery keeps the last mode it was given, for hours if need be. Let your automation fall back to `smart_matching` or `standby` when its plan is older than it should be.
- **Several batteries:** set the Operation mode of the cluster; it shares the work over the batteries itself ([Battery cluster](cluster.md)).
- **Wear in your own sums:** the day plan of Price Control counts wear per kWh taken from the cells when discharging; charging carries none. Count it on one side only in your planner too, or you count it twice.

---

<a id="large-loads"></a>

## Large loads: a heat pump, a car, electric heating

A home battery of a few kWh and a few kW cannot carry every load of the house, and should not try: what it gives to a car in the afternoon it does not have in the dear evening ([A cherry picker, not a whole-house battery](price_control.md#a-cherry-picker-not-a-whole-house-battery)).

- **`smart_matching`** covers a load that lasts longer than *Start after*, up to *Max discharge power* and as long as there is energy. A car charging at 11 kW takes the battery's whole power and empties it.
- **`smart_discharge_only`** with a lower *Max discharge power* caps what the battery gives to such a load.
- **`standby`** while the car charges keeps the energy for later. A simple automation on the charger's state switches the Operation mode and back.
- **Under the day plan** the battery serves large loads only in the quarters the plan has chosen, with `standby` between the blocks (the preset under net metering); with `smart_matching` between the blocks it also covers them, and can spend what the plan set aside. The plan does not see such a load coming.

---

> **Disclaimer:** Not affiliated with or endorsed by Zendure. Provided as-is, without warranty. Use at your own risk.

Licence: Apache 2.0 since v1.7.0; v1.6.x and earlier under MIT — see [LICENSE](../LICENSE) and [NOTICE](../NOTICE).
