# Zendure RestAPI – The first hour

*Since v1.10.2.* From a battery in the Zendure app to a battery that holds your grid at zero, with the few settings that follow from your contract. Everything else can stay at its default until you have watched a few days.

<a id="before-you-start"></a>

## Before you start

- **The local API is on** in the Zendure app (under EN 18031 it is off by default).
- **One controller only.** Zendure's own control is off (*Add to HEMS* off, or *Custom Mode* without rules), and no other integration or automation sets the battery's mode or limits. See [Before you start](../README2.md#before-you-start).
- **A grid meter** that the integration reads every second or two: a Zendure P1 meter, or an external one (HomeWizard, YouLess, EcoTracker, Shelly Pro 3EM, a meter already in Home Assistant). See [Supported meters](../README.md#-supported-meters).

<a id="add-the-battery"></a>

## Add the battery

Home Assistant usually finds the battery under **Settings → Devices & Services**; otherwise add **Zendure RestAPI**, choose **Zendure battery** and enter its IP address. Adding asks nothing about your contract: the battery starts with the defaults, in `standby`, and the dashboard **Zendure RestAPI** appears in the sidebar. Set **Operation mode** to `smart_matching` and the grid goes to zero.

<a id="apply-profile"></a>

## Apply profile

Under the battery's **Configure**, tick **Apply profile**. Three short forms follow; nothing is stored until the last one is submitted.

1. **Country.** It fills in the most common contract and typical prices. Home Assistant's own country is chosen first.
2. **Contract.** How you pay for imported energy (*Dynamic*, *Time of use*, *Fixed*), what exported energy earns (*Net metering*, *Spot*, *Fixed feed-in*, *None*), the average import price and export value per kWh, and an optional *Price sensor*. The prices are typical values with the month they were checked; enter your own when you know them. With a currency other than the euro the form asks for the export value as a share of the import price instead.
3. **What changes.** Each setting with its value now and after, advice for the *Operation mode* and Price Control, and how well the control is known on your model. Submit to apply; close the form to change nothing.

A battery cluster and a Virtual cluster have the same tick under their own **Configure**; see [On a cluster](#on-a-cluster).

<a id="what-the-profile-sets"></a>

## What the profile sets

| Setting | From | Value |
|---|---|---|
| *Stop charging below* | r = export value ÷ import price | The lowest charging power at which storing solar beats exporting it, rounded up to 10 W, from 50 W up to at most 100 W. With *Net metering*, or when storing never pays, it stays at 50 W |
| *SOC protection* | how you pay for imported energy | `price_control` with a dynamic price, or with time of use and a price sensor: a battery under its floor waits for the cheapest quarter within 6 hours. Otherwise `direct` |
| *Cost price* | the import price | Set with a fixed price or time of use; with a dynamic price Price Control supplies the price |

The stop limit comes from the measured conversion loss of the 3000 Mix AC+: charging at low power loses a fixed part to the converter, so below a certain power the stored kWh is worth less than the kWh exported. The higher the export value compared with the import price, the higher that power.

| r | 0 | 0.1 | 0.2 | 0.3 | 0.4 and more |
|---|---|---|---|---|---|
| *Stop charging below* | 50 W | 60 W | 70 W | 80 W | 100 W |

<a id="what-the-profile-leaves-alone"></a>

## What it leaves alone

*Operation mode*, *Max charge power* and *Max discharge power*, the meter, the battery's own SoC limits, *Inverter power limit* and *Charge power limit*, and Price Control. The waits (*Start after*, *Stop after*, *Raise after*), the soft start, *Keep converter ready*, the thresholds and buffers were measured and do not depend on the contract.

**Max charge and discharge power** stay at 800 W, the safe default: raise them only on a dedicated circuit, up to the *Inverter power limit*.

<a id="advice-per-contract"></a>

## Advice per contract

The profile only advises the operation mode; set it yourself.

| Import | Export | Advice |
|---|---|---|
| Dynamic | anything but net metering | Price Control with *Day plan*; *Day plan with solar* with a solar forecast; *Expensive price mode* `smart_discharge_only`, *In-between mode* `smart_matching` ([why](price_control.md#without-net-metering-cover-the-house-rather-than-sell)) |
| Dynamic | Net metering | Price Control with *Day plan*, `standby` between the blocks |
| Time of use | – | Price Control with *Price bands* on a price sensor that follows the periods; without one `smart_matching` and a schedule of your own |
| Fixed | Net metering | `standby`, or Price Control with *Fixed tariff* and `standby` |
| Fixed | anything else | Price Control with *Fixed tariff*: `smart_charge_only` by day, `smart_matching` at night |

See [Price control](price_control.md) and [Choosing a mode](guides.md#choosing-a-mode-and-its-settings).

<a id="countries"></a>

## Countries

What the country fills in, as of November 2026. The import price is the average household price including taxes (2,500–5,000 kWh a year); the export value is the usual compensation for exported solar. Your contract decides.

| Country | Import | Export | Import / kWh | Export / kWh |
|---|---|---|---|---|
| Netherlands, 2026 | Dynamic | Net metering, until the end of 2026 | €0.244 | – |
| Netherlands, from 2027 | Dynamic | Spot, at least half the bare supply price until 2030 | €0.244 | €0.07 |
| Germany | Fixed | Fixed feed-in (EEG surplus up to 10 kW); none for an unregistered balcony system | €0.362 | €0.077 |
| Belgium | Fixed | Spot-like injection per supplier; about €0.08 with a dynamic contract | €0.358 | €0.04 |
| Austria | Fixed | Spot (market price) or supplier | €0.326 | €0.085 |
| France | Fixed | Fixed feed-in (surplus) | €0.249 | €0.011 |
| Switzerland | Fixed | Per grid operator | – | 22 % of import |
| Italy | Time of use | Spot (zonal price) | €0.314 | €0.10 |
| Spain | Dynamic | Spot, per quarter, up to the energy cost | €0.251 | €0.07 |
| Poland | Fixed | Spot (net billing at the hourly price) | – | 15 % of import |
| Czechia | Fixed | Spot, per supplier | – | 14 % of import |
| Finland | Dynamic | Spot | €0.269 | €0.04 |
| Denmark, Sweden, Norway | Dynamic | Spot | – | 15 % of import |
| United Kingdom | Dynamic | None for plug-in solar (the Smart Export Guarantee needs MCS) | – | – |

With a currency other than the euro only the share is filled in.

<a id="on-a-cluster"></a>

## On a cluster

- **Battery cluster:** *Stop charging below* and *SOC protection* are set on the cluster, which hands them to its batteries; so is *Cost price* (v1.10.3; until v1.10.2 on each battery).
- **Virtual cluster:** *Stop charging below* and *SOC protection* are set on the Virtual cluster; so is its *Cost price* (v1.10.3; until v1.10.2 it used your battery's). Your own battery is not touched.

<a id="the-first-day"></a>

## The first day

- **Grid at zero.** In `smart_matching` the meter stays within a few watts at rest. A kettle comes from the grid for a few seconds: the battery waits *Raise after* before it follows, so short peaks do not move it ([FAQ](faq.md#a-kettle-comes-from-the-grid-while-the-battery-is-discharging)).
- ***Skipped peaks*** counts the peaks the battery left alone; ***Relay switches*** how often the relay clicked, and *short_today* the runs under two minutes.
- ***Control cost*** shows each day in money what the control could still have avoided.
- **The profile** shows as the attribute `profile` of *Controller status*: country, contract, prices, r and the date. *Reset settings* puts the settings back to their defaults and keeps the profile as history, marked not applied.

<a id="when-to-change-something"></a>

## When to change something

Watch a few days first. Change *Start after* or *Raise after* only when the battery visibly starts on loads that are over before it delivers; change the stop limits only when the relay clicks many times a day. The reasons and the measurements are in [Low demand, short peaks and hunting](low_demand.md).

---

> **Disclaimer:** Not affiliated with or endorsed by Zendure. Provided as-is, without warranty. Use at your own risk.

Licence: Apache 2.0 since v1.7.0; v1.6.x and earlier under MIT — see [LICENSE](../LICENSE) and [NOTICE](../NOTICE).
