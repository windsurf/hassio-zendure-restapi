# Zendure RestAPI – Home Assistant Integration

[![Zero export](https://img.shields.io/badge/zero-export-2ea44f.svg)](#why-this-integration) [![HACS Default](https://img.shields.io/badge/HACS-Default-41BDF5.svg)](https://hacs.xyz) [![GitHub Release](https://img.shields.io/github/release/windsurf/hassio-zendure-restapi.svg)](https://github.com/windsurf/hassio-zendure-restapi/releases) [![100% local](https://img.shields.io/badge/100%25-local-brightgreen.svg)](#why-this-integration) [![Works with HomeWizard](https://img.shields.io/badge/works%20with-HomeWizard%20P1-1e90ff.svg)](#supported-meters) [![Dynamic tariffs](https://img.shields.io/badge/dynamic-tariffs-f5a623.svg)](#price-control) [![Day plan: dynamic programming](https://img.shields.io/badge/day%20plan-dynamic%20programming-8a2be2.svg)](docs/price_control.md#why-dynamic-programming)

🇳🇱 [Nederlandse versie](README.nl.md) · 🇩🇪 [Deutsche Version](README.de.md)

**Your Zendure SolarFlow battery in Home Assistant, 100% local, in three steps.** No cloud account, no MQTT broker, no YAML packages to copy. Install it from HACS, add your battery, pick a mode: that's it.

**🎯 What this integration aims at.** Two goals, weighed against each other. The lowest bill: hold the grid at zero, so nothing is spilled to the grid that the battery could have stored and nothing drawn from it that the battery could have delivered. The lowest cost per kWh delivered: a battery is an investment that wears with every relay switch, every turn and every watt lost in conversion, so the same hardware should deliver as many kWh as it can over its life.

**⚖️ Zero export? Once a second.** The battery holds your grid connection at zero. A fast loop reads your meter every second and corrects evenly on both sides of zero: what your solar panels would send to the grid goes into the battery, and what the house would take from the grid comes out of it, without swinging from one to the other. Why it pays: a kWh you export earns less than a kWh you import costs — and once net metering ends, exporting can even cost you. Every kWh kept at home is worth the full import price.

**☀️ Fixed-price contract with solar panels? Supported.** No price sensor, no Price Control: `smart_matching` soaks up your solar surplus and gives it back to the house in the evening. When net metering ends (the Netherlands, 2027) and your supplier charges feed-in costs, every kWh you store instead of export is worth almost the full import price. [More](docs/price_control.md#on-a-fixed-price-contract)

**💶 Dynamic tariff? Built in.** Zonneplan, Tibber, Frank Energie, Vattenfall, Essent or any other supplier: Price Control plans charging and discharging per quarter of an hour over today's and tomorrow's prices, with losses and wear in the sum. Net metering included while it lasts. Switch it on — no automation to write.

**🔌 Works with HomeWizard, and others.** Already have a HomeWizard P1 meter? That is all you need — no Zendure meter required. YouLess, EcoTracker, Shelly Pro 3EM, the Zendure meters and others work too.

![\<image of the dashboard\>](images/dashboard.png)

*`smart_matching` puts the solar surplus into the battery: it charges at 902 W and the controller keeps the grid within 10 W of zero, steering on the external meter. The integration creates this dashboard for you, with two more views: Price Control and History.*

**Quick start below** · full details in the [Technical reference](#technical-reference)

---

## 📌 Supported products

| Device | Status |
|---|---|
| **SolarFlow 3000 Mix AC+** | ✅ Tested daily by the author |
| **SolarFlow 4000 Mix AC+** | ✅ Supported — same platform and battery as the 3000 Mix |
| **SolarFlow 2400 AC** | ✅ Tested by a user — read-out and `smart_matching` confirmed |
| **SolarFlow 2400 AC+** | ✅ Tested by a user — read-out with a Zendure Smart Meter 3CT |
| **SolarFlow 1600 AC+** | ✅ Supported — same AC-coupled design as the 2400 AC |
| **SolarFlow 800 · 800 Plus · 800 Pro · 800 Pro 2 · 2400 Pro** | 🧪 Works, smart modes experimental (solar panels on the device) |
| **SolarFlow 4000 Mix Pro** | 🧪 Works, smart modes experimental (solar panels on the device) |
| Hyper 2000 · Hub 1200/2000 · AIO 2400 · Ace 1500 | ❌ No local API on these models |

**🙋 Own a model marked ✅ or 🧪? You are exactly who this project needs.** Install it, and if anything looks off — or if it all just works — open a [New model report](https://github.com/windsurf/hassio-zendure-restapi/issues/new?template=new_model.yml) with the diagnostics download attached. One report is enough to move a model from 🧪 to ✅.

---

<a id="supported-meters"></a>

## 🔌 Supported meters

The battery needs to know what your home draws from or returns to the grid. Use the meter you already have.

| Meter | Status |
|---|---|
| **HomeWizard P1 meter** (local API v1) | ✅ **Works with HomeWizard** — found automatically on your network; documented local API, read every second |
| **YouLess LS120** | ✅ Measured by the author — sees every load step up to a second earlier than the Zendure meter |
| **Zendure P1 meter** | ✅ Tested daily by the author |
| **Zendure Smart Meter 3CT** | 🧪 Same API as the Zendure P1 meter |
| **EcoTracker** (everHome) | 🧪 Documented local API, one reading per second |
| **Shelly Pro 3EM** (clamps on the grid connection) | ✅ Tested by a user as grid meter for the control loop, one reading per second |
| **Any meter in Home Assistant** (Shelly, DSMR, SMA, Huawei, Zonneplan, …) | 🧪 Choose the device, its sensors are recognised (v1.6.5); steers only if it updates every second or two |

Set it up in one go: **Add integration → Zendure RestAPI → External grid meter over IP**, choose your meter, enter its IP address. A HomeWizard P1 meter shows up under *Discovered* by itself. It becomes a device of its own with power, status and energy sensors, and since the **Meter source** select is on `auto`, the battery uses it straight away. HomeWizard: switch on *Local API* in the HomeWizard Energy app first.

*Not affiliated with HomeWizard, YouLess, everHome or Shelly; these are compatibility notes.*

---

<a id="why-this-integration"></a>

## 💡 Why this integration

- **100% local.** Talks straight to the battery's own HTTP server on your network. Keeps working when the internet or the Zendure cloud does not.
- **Zero-export control, once a second.** A fast loop follows your meter every second; a slower one handles direction and safety. Built and tuned on measurements, not guesses.
- **Seven operation modes** — from hands-off `standby` to `smart_matching`, charge-only, discharge-only, quick charge/discharge and manual. Drive them by hand, from Price Control or from your own automation.
- **Dynamic tariffs, built in.** Price Control steers the battery on a cheap and an expensive price, on a day plan over the prices of today and tomorrow, or on a fixed tariff by day and night — see [Price control](#price-control).
- **Fixed-price contracts too.** With solar panels and a fixed price, `smart_matching` alone stores the surplus for the evening; no prices needed. Price Control's *Fixed tariff* switches between a day and a night mode by the sun.
- **Keeps working when the web doesn't.** Control runs locally on your network, without a cloud. Prices can come from EPEX Spot or Nord Pool, which kept working while web services were offline for the PHP2Shell emergency patches, and Price Control holds the last prices it read through an outage (v1.6.9).
- **Settings are entities.** Every setting survives a restart and can be changed live from the dashboard or an automation. Updates through HACS leave your own configuration alone.
- **Your own meter.** HomeWizard, YouLess, EcoTracker, Shelly Pro 3EM or Zendure — found on your network or added by IP, read directly once a second, not through a slower Home Assistant sensor. Or any power sensor Home Assistant already has.
- **Safe by design.** No valid meter reading, no movement: the battery stops. Two batteries never fight over the same meter; each has its own controller, meter choice and price control.
- **Low standby draw, measured.** Hands the battery back to its low-power state when there is nothing to do: about 5 W instead of 29–36 W (Backup mode `closed`), for every idle hour.
- **Easy on the hardware.** Frequent adjustments are not written to the battery's permanent memory, so they do not wear it ([how](docs/controller.md#safety)).
- **Leaves a full battery alone.** At the device's own SOC bounds nothing is ordered into the closed direction: a whole night at 100 % took two limit writes, and the status says why.
- **Everything visible.** Ready-made dashboard, a controller status that says *why*, charge and discharge efficiency as sensors, and an optional per-second CSV trace for the curious.
- **Every change measured before release.** Changes to the control loop are replayed against recorded per-second runs first; the measurements and the corrections to Zendure's documentation are public in the technical reference.
- **Speaks your language.** Setup screens, entity names and states in English, Nederlands, Deutsch, Français, Italiano, Español, Português, Polski, Čeština, Svenska and Dansk.

---

## 🚀 Get started

**1. Enable the local API and switch Zendure's own control off** — under EN 18031 the API is off by default. In the Zendure app:
- add **HEMS** — this switches the local API on;
- on the device page, switch **Add to HEMS** off — so Zendure's own control stays out of the way. Other ways and the app's power settings: [Before you start](./README2.md#before-you-start).

Then exit the app. Check it from any browser: `http://<battery-ip>/properties/report` should show a result in JSON format: text in braces `{ … }` with `"properties"` in it.

<img src="images/app_add_to_hems.png" width="300" alt="&lt;image of the Add to HEMS switch&gt;"> <img src="images/app_safe_power_setting.png" width="300" alt="&lt;image of the Safe power setting&gt;">

*Left: **Add to HEMS** off on the device page. Right: the **Safe power setting** (hexagon icon at the top right of the HEMS page → Home settings), the ceiling for charging and discharging that Home Assistant does not raise.*

**2. Install**

[![Open in HACS](https://my.home-assistant.io/badges/hacs_repository.svg)](https://my.home-assistant.io/redirect/hacs_repository/?owner=windsurf&repository=hassio-zendure-restapi&category=integration)

Or by hand: on Home Assistant 2026.11 or later, **Settings → Marketplace**, search for **Zendure RestAPI** and install it. On earlier versions, **HACS**, search for **Zendure RestAPI**, download it and restart Home Assistant.

[![Add integration](https://my.home-assistant.io/badges/config_flow_start.svg)](https://my.home-assistant.io/redirect/config_flow_start/?domain=zendure_restapi)

**3. Add your devices** Home Assistant usually finds the battery and the P1 meter by itself under **Settings → Devices & Services**. Otherwise add **Zendure RestAPI**, choose **Zendure battery** (the first option) and enter the IP address. The dashboard **Zendure RestAPI** appears in your sidebar by itself; an existing one is left alone. Set **Operation mode** to `smart_matching` and watch the grid go to zero.

**One controller only.** Switch off whatever else steers the battery: Zendure's own control in the app (ZENKI — *Add to HEMS* off, or *Custom Mode* without rules), another integration, or a Home Assistant automation that sets the battery's mode or limits. Two controllers on one battery undo each other; the integration warns you with the *Second controller* sensor. See [Before you start](./README2.md#before-you-start).

**Your meter:** a HomeWizard P1 meter is offered under *Discovered*; click **Add**. Others: **Add integration → Zendure RestAPI → External grid meter over IP**, choose YouLess, EcoTracker, Shelly or Zendure and enter the IP address. A meter that is already in Home Assistant: add it with **Add integration → Zendure RestAPI → External grid meter from Home Assistant**; `auto` then picks it up. A Zendure P1 meter is found as a device of its own and needs nothing more.

---

<a id="operation-modes"></a>

## 🧭 What you can do

| Your situation | Start with | Read more |
|---|---|---|
| Fixed contract, solar panels | *Operation mode* `smart_matching`: the battery stores your surplus and covers the house | [Fixed tariff](./docs/price_control.md#fixed-tariff) |
| Dynamic contract | *Price Control* with the day plan: charge in the cheapest quarters, discharge in the dearest | [Price control](./docs/price_control.md) |
| A P1 meter other than Zendure's | an external P1 meter: YouLess, HomeWizard, EcoTracker, Shelly Pro 3EM or a Home Assistant sensor | [An external P1 meter](./README2.md#an-external-p1-meter) |
| More than one battery | a battery cluster: one primary steers, the others follow | [Battery cluster](./docs/cluster.md) |
| Your own planner or automation | *Operation mode* from your automation; the integration does the balancing | [Guides](./docs/guides.md) |
| Something does not look right | the FAQ starts at what you see | [FAQ & Troubleshooting](./docs/faq.md) |

## 🎛️ Operation modes

The mode names stay the same in every language, so automations and documentation can refer to them.

| Mode | What the battery does |
|---|---|
| `standby` | Nothing — stops once, then leaves the device alone |
| `smart_matching` | Charges from surplus and discharges for demand, holding the grid at zero |
| `smart_charge_only` | Only soaks up surplus, never discharges |
| `smart_discharge_only` | Only covers demand, never charges |
| `quick_charge` / `quick_discharge` | Full power, ignoring the meter |
| `manual` | Follows a fixed setpoint |

**Fixed-price contract with solar panels:** choose `smart_matching` and leave Price Control off; *Stop charging below* and *Stop discharging below* stay at their default of 50 W, so small surpluses and small demand are taken too. Or let Price Control switch by the sun: **Decision** on **Fixed tariff**, `smart_charge_only` by day and `smart_matching` by night ([Fixed tariff](docs/price_control.md#fixed-tariff)). When storing pays: [On a fixed-price contract](docs/price_control.md#on-a-fixed-price-contract).

---

<a id="price-control"></a>

## 💶 Price control

![\<image of the Price Control tab\>](images/dashboard_price.png)

*The Price Control view: the day plan for today and tomorrow, measured up to now and planned after it, which quarters charge and which discharge, and the expected margin. With net metering on, the export price follows the import price.*

Three ways to steer the battery, in a device of its own:

- **Price bands** (called *Fixed prices* until v1.8.1) — at or below a **cheap price** the battery charges (from the grid, or from solar only), at or above an **expensive price** it discharges, in between it holds the grid at zero (the modes per band are yours to change). Any price sensor will do: EPEX Spot, Nord Pool, Zonneplan, Frank Energie or your own.
- **Day plan** (new in v1.6.0) — over the prices of today and tomorrow from [EPEX Spot](https://github.com/mampfes/ha_epex_spot), Nord Pool or your supplier's own integration it works out per quarter of an hour whether to charge, discharge or neither, with separate import and export prices, conversion losses, wear and a minimum margin per kWh. By default it trades: charging and discharging at the battery's full power; the modes per band can make it cover the house only or charge from solar only. Ready for the end of Dutch net metering in 2027: switch *Net metering* off and the export price follows its own formula.
- **Fixed tariff** (new in v1.8.2) — for a fixed-price contract, without a price sensor: a fixed import and export price, one mode by day and one by night, the day from sunrise plus an offset to sunset plus an offset. By default `smart_charge_only` by day and `smart_matching` by night, so the battery fills with solar surplus and covers the evening; both `standby` while net metering is on. The status advises *Stop charging below* from the two prices.

Replayed on 30 days of a real installation, the day plan earned **€ 1.58 a day** — as much as a full home-energy planner on the same days.

**Set it up in four steps:** EPEX Spot (or Nord Pool) and ApexCharts Card from HACS, Price Control with the *Market price* sensor on **Spot price excl. VAT**, **Decision** on **Day plan**, and your own tariff — walk-through in [Setting up spot prices](docs/price_control.md#setting-up-spot-prices-for-the-day-plan). The day-ahead price is one price per country, so every dynamic contract works, whatever the supplier is called. In the Netherlands in 2026: *Import factor* 1.21, *Import surcharge* 0.1108481 (energy tax incl. VAT) + your supplier's purchase cost per kWh ([table](docs/price_control.md#import-surcharge-per-supplier-netherlands)), and **Net metering** on until 1 January 2027; from 2027 the energy tax is 0.10648 incl. VAT, which you enter yourself, and **Net metering** goes off; other countries in [Your tariff](docs/price_control.md#your-tariff). Without ApexCharts Card the day plan runs as usual; the dashboard shows a note instead of the chart.

**Add it:** **Add integration → Zendure RestAPI → Price control**, choose the battery and your price sensor (none for the fixed tariff). The device **Price Control** appears next to your battery; switch it on there. Every setting can be changed live, on that device or in the *Price Control* tab of the dashboard.

Off by default, and it writes the Operation mode only when its decision changes, so a mode set by hand holds. If an automation or planner of your own already steers the Operation mode, leave it off. Details in the [technical reference](docs/price_control.md).

---

## 📏 Measured on the reference device

SolarFlow 3000 Mix AC+, one internal pack. Method and raw figures in the technical reference.

| | Measured |
|---|---|
| [Charge efficiency](./README2.md#conversion-efficiency) at 3 kW, AC → cells | **95.2 %** (three windows, 95.1–95.2 %) |
| [Discharge losses](./README2.md#conversion-efficiency) | a fixed ~33 W plus 97.4 % conversion — 95 %+ at high power, 81–84 % at 100–200 W |
| [Usable capacity](./README2.md#usable-capacity) | **8.8 kWh** at the cells; 9.3 kWh at the AC port for 0 → 100 % |
| [Idle draw](./README2.md#known-limitations) | 29–36 W while awake; about 5 W once `standby` lets the device sleep (Backup mode `closed`) |
| [Zendure P1 meter delay](./README2.md#the-delay) | 0.4–1.1 s behind a YouLess on the same port; repeats its previous value in 28 % of the seconds |

---

<a id="technical-reference"></a>

## 📖 Technical reference

Everything this page leaves out is in **[README2.md – Technical reference](./README2.md)**:

- [FAQ & Troubleshooting](./docs/faq.md) — start from what you see: a status text, a notification, a number
- [Supported products](./README2.md#supported-products) — confidence per model and what it rests on
- [Device support](./README2.md#device-support) — what differs between models, and why solar panels on the device are experimental
- [How the controller works](docs/controller.md) — the two loops, the bookkeeping, the safeguards, solar at the SOC bounds
- [Price control](./docs/price_control.md) — the day plan, the modes per band, the tariff and the price sources
- [External meters](./README2.md#an-external-p1-meter) — HomeWizard, YouLess, EcoTracker, Shelly Pro 3EM, Zendure 3CT
- [Languages](./README2.md#languages) — eleven, corrections welcome
- [Supported entities](./README2.md#supported-entities) and [The Energy dashboard](./README2.md#the-energy-dashboard) — every entity per category, and how the kilowatt-hours are counted
- [Debug logging and the sample trace](./README2.md#debug-logging) — what the controller logs, and how to record a trace
- [zenSDK and this integration](./README2.md#zensdk-and-this-integration) — what Zendure's SDK lists, and what this integration adds and corrects
- [Battery cluster](./docs/cluster.md) — up to six batteries, on any phase, as one system
- [Guides](./docs/guides.md) — choosing a mode for your contract, steering from an own planner, large loads
- [Changelog](CHANGELOG.md) — every release: what changed and what stayed the same

---

**The 1.9 series** is about **how the battery is controlled**: when the battery starts, stops and changes direction between charging and discharging. The battery starts on lasting demand, keeps its converter ready instead of switching the relay off and on, changes direction only when that pays off, and acts only on fresh readings. *Control cost* shows each day, in money, what the controller could still have avoided. The series builds on the day plan and the peak handling of the 1.8 series and leaves them unchanged. Every rule is weighed against two goals: no energy sent to the grid or drawn from it that the battery could have handled, and fewer relay switches, fewer direction changes and less conversion loss. Each version changes one rule and is replayed on recorded days before release.

**Latest release – v1.9.14:** Solar at the SOC bounds. A battery with its own PV inputs keeps its output open at its lower SOC limit while the device reports solar, so the solar goes to the house instead of into the pack. A full battery with solar opens without waiting for *Start after*.

- **v1.9.13:** A device that does not answer: first nothing, then hold, then give up. A battery or meter that misses a poll keeps the last values of its entities for at least a minute, and a cluster battery keeps its role and its limit in the meantime.
- **v1.9.12:** A quiet meter: first nothing, then the floor; no false restart warning. A meter reading older than two of the meter's polls plus a second is treated as no reading: the controller first sends nothing, then holds the 30 W floor, then stops.
- **v1.9.11:** Documentation: a FAQ, two pages of their own, the changelog apart. FAQ & Troubleshooting starts from what you see, Price control and the controller have pages of their own, and the changelog is in [CHANGELOG.md](CHANGELOG.md).
- **v1.9.10:** Without a meter, first the floor. When the meter has no valid reading for a moment, a running battery holds 30 W with the relay closed for up to 30 s instead of stopping at once, and follows the first valid reading.
- **v1.9.9:** The floor on a battery cluster and a Virtual cluster. With nothing to do, the primary holds the 30 W floor instead of stopping and the other batteries go to 0 W, so the group pays the converter loss of the floor only once.
- **v1.9.8:** Raise after set by net metering. With Price Control, switching *Net metering* sets how long a running discharge waits before it increases for a rise in demand: 15 s with net metering, 60 s without.
- **v1.9.7:** A direction change at the floor only when it pays. While the battery charges at the 30 W floor, a short peak no longer changes it to discharging: the direction change waits *Raise after* (15 s).
- **v1.9.6:** An outdated status report no longer overrides a limit the integration just sent. For 3 s after the integration sends a limit, the controller keeps the value it sent, so a starting battery is no longer read as standing still.
- **v1.9.5:** Keep converter ready. With nothing to do in a smart mode, the battery holds the 30 W floor instead of stopping and changes direction at the floor with the relay closed. The new switch *Keep converter ready* turns this off.
- **v1.9.4:** Control cost: what control costs per day. A new diagnostic, *Control cost*, shows per day, in money, what the controller could have avoided: grid import and export the battery could have covered, relay switches and conversion loss.
- **v1.9.3:** Soft start becomes two settings. A battery at standstill starts after *Soft start after* (10 s) for a demand of at least *Soft start above* (100 W) without a jump; a jump of 500 W or more still waits *Start after*.
- **v1.9.2:** Only a sudden jump waits for Start after. A battery at standstill starts after 3 s for a demand that stays under 500 W in those seconds; a jump of 500 W or more, like a kettle, still waits *Start after*.
- **v1.9.1:** No wait when a smart mode starts. Demand that is already there when a smart mode starts, after a restart or a change of Operation mode, starts the battery at once instead of after *Start after*.
- **v1.9.0:** Start after on every reading, and no small limit left standing. A battery that still runs a small limit is balanced until it stops, and *Start after* counts on every meter reading, so a start comes after 30 s instead of 30 to 40 s.

**New in 1.10:** the 1.10 series is about **use**: what you see, set and understand. It builds on how the battery is controlled in the 1.9 series and leaves that as it is: a version that changes how the battery is controlled changes one rule and is replayed on recorded days before release. New are a dashboard in tabs, in a fixed order and with the icons of its entities; a day plan that takes the sun into account and a house load that includes every source; economics figures for a battery, a battery cluster and a Virtual cluster, with the result per day, week and month and plan and result side by side on the *Price Control* tab; each pack as a device of its own; and both meters in one section on the *Device* tab.

<a id="more"></a>

## 🔗 More

- 🐞 [Issues](https://github.com/windsurf/hassio-zendure-restapi/issues) — bugs, questions and [model reports](https://github.com/windsurf/hassio-zendure-restapi/issues/new?template=new_model.yml).
- 💬 [Forum topic](https://community.home-assistant.io/t/zendure-restapi-local-zero-export-control-for-solarflow-batteries/1029076) — questions, setups and experiences.
- ⭐ Useful? A star on this repository helps others find it.

---

> **Disclaimer:** Not affiliated with or endorsed by Zendure. Provided as-is, without warranty. Use at your own risk.

Licence: Apache 2.0 since v1.7.0; v1.6.x and earlier under MIT — see [LICENSE](LICENSE) and [NOTICE](NOTICE).
