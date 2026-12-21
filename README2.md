# Zendure RestAPI – Technical reference

*The short version with installation in three steps is in [README.md](README.md) — 🇳🇱 [Nederlands](README.nl.md) · 🇩🇪 [Deutsch](README.de.md). This page is the full reference: how the controller works, what was measured, every entity, and the changelog. Questions and experiences: the [forum topic](https://community.home-assistant.io/t/zendure-restapi-local-zero-export-control-for-solarflow-batteries/1029076).*

[![Zero export](https://img.shields.io/badge/zero-export-2ea44f.svg)](README.md#why-this-integration) [![HACS Default](https://img.shields.io/badge/HACS-Default-41BDF5.svg)](https://hacs.xyz) [![GitHub Release](https://img.shields.io/github/release/windsurf/hassio-zendure-restapi.svg)](https://github.com/windsurf/hassio-zendure-restapi/releases) [![100% local](https://img.shields.io/badge/100%25-local-brightgreen.svg)](README.md#why-this-integration) [![Works with HomeWizard](https://img.shields.io/badge/works%20with-HomeWizard%20P1-1e90ff.svg)](README.md#-supported-meters) [![Dynamic tariffs](https://img.shields.io/badge/dynamic-tariffs-f5a623.svg)](#-price-control) [![Day plan: dynamic programming](https://img.shields.io/badge/day%20plan-dynamic%20programming-8a2be2.svg)](#why-dynamic-programming)

> **Disclaimer:** This software is not affiliated with or endorsed by Zendure in any way. It is provided "as-is" without warranty or support, for the educational use of developers and enthusiasts. Use at your own risk.

Local monitoring and control of Zendure SolarFlow batteries over the zenSDK HTTP API, with the Zendure P1 meter, a HomeWizard P1 meter, a YouLess, an EcoTracker, a Shelly Pro 3EM, or any power sensor already in Home Assistant as grid reading. No cloud account, no MQTT broker, no Bluetooth pairing — the device runs a plain JSON REST server on your LAN and this integration talks to it directly.

Beyond reading the device, the integration runs its own **controller**: seven operation modes, from hands-off standby to tracking the meter towards zero grid exchange in both directions, set by hand, by your own automation or by the built-in **Price Control**, which plans the day on dynamic prices, price bands or a fixed tariff, with or without net metering. Around the modes sits what makes it work in a real house: a trim loop on every meter reading, waits that keep a kettle or a boiling-water tap from starting or chasing the battery, SOC protection at the lower bound, and a battery that learns its own efficiency per power, usable capacity and house load. Several batteries run as one **cluster** that shares the load by state of charge, and a **Virtual cluster** of simulated copies lets you try that with a single battery. Every decision can be recorded second by second in a trace, and the integration builds its own dashboards.

> **Actively tested with:** Zendure SolarFlow 3000 Mix AC+ (`solarFlow3000MixAC+`) and the Zendure P1 meter (three-phase, meterType 3)

![\<image of the dashboard\>](images/dashboard.png)

*The example dashboard: `smart_matching` puts the solar surplus into the battery, charging at 902 W while the controller keeps the grid within 10 W of zero on the external meter. Three views are included — the battery, Price Control and History — see [Dashboard](#dashboard).*

---

<a id="contents"></a>

## 📑 Contents

- **Install:** [Supported products](#-supported-products) · [Before you start](#before-you-start) · [Installation via the Marketplace or HACS](#installation-via-hacs) · [Manual Installation](#manual-installation) · [Setup](#setup)
- **Use:** [Dashboard](#dashboard) · [Price control](#price-control) · [Guides: choosing a mode, an own planner, large loads](docs/guides.md) · [An external P1 meter](#an-external-p1-meter) · [What happens with a Zendure firmware upgrade](#what-happens-with-a-zendure-firmware-upgrade) · [Several batteries](#several-batteries)
- **How it works:** [How the controller works](#how-the-controller-works) · [What the P1 meter does and does not give you](#what-the-p1-meter-does-and-does-not-give-you) · [zenSDK and this integration](#zensdk-and-this-integration) · [Notes on correctness](#notes-on-correctness)
- **Energy and measurements:** [The Energy dashboard](#the-energy-dashboard) · [Measured diagnostics](#measured-diagnostics)
- **Reference:** [Supported Entities](#supported-entities) · [The database](#the-database) · [Debug logging](#debug-logging) · [Tests](#tests) · [Reporting an unsupported property](#reporting-an-unsupported-property) · [Brand images](#brand-images) · [Known limitations](#known-limitations)
- **History:** [Changelog](#changelog) · [Inspiration & Acknowledgements](#inspiration--acknowledgements) · [Disclaimer](#disclaimer) · [Licence](#licence)

---

## 📌 Supported products

Every SolarFlow on the local zenSDK API speaks the same protocol, so every model below can be installed and read out. What differs is how much of the control loop has been proven on it. Only the 3000 Mix AC+ has been run by the author; everything else rests on the shared protocol, Zendure's property documentation and Zendure's own Home Assistant integration, which drives these models over the same local API. Models without DC solar inputs are AC-coupled: their panels sit behind an external inverter. Models with MPPT inputs can also take panels directly; that is the part of the control loop that has not been proven yet, hence *experimental*.

| Model | DC solar inputs (MPPT) | Confidence | Basis |
|---|---|---|---|
| SolarFlow 3000 Mix AC+ | none (AC-coupled) | **reference** | developed and measured on it, with an external inverter and AC-coupled PV |
| SolarFlow 4000 Mix AC+ | none (AC-coupled) | **high** | same platform and internal 8 kWh pack (`packType` 70); driven locally by Zendure's integration |
| SolarFlow 2400 AC | none (AC-coupled) | **tested** | user report: read-out complete, `smart_matching` with a Shelly Pro 3EM, follows limit writes within ~2 s |
| SolarFlow 2400 AC+ | none (AC-coupled) | **tested** | user reports, read-out complete:<br>with a Smart Meter 3CT (one pack)<br>with a Zendure P1 meter (one pack, four extra packs)<br>with a Tasmota reader from Home Assistant |
| SolarFlow 1600 AC+ | none (AC-coupled) | **tested** | user report: two packs, firmware 2.0.5, meter from Home Assistant |
| SolarFlow 800 Plus | 2 (750 W each) | **experimental** | user report: two devices run as a cluster, AC-coupled, with no panels on their own inputs; the control loop has not run with panels connected to the device |
| SolarFlow 800, 800 Pro, 800 Pro 2 | yes | **experimental** | same protocol, but the control loop has only run on devices without panels on their own inputs — see [Device support](#device-support) |
| SolarFlow 2400 Pro | 4 (3 kW DC) | **experimental** | user reports: panels on the device, firmware 2.0.4 and 2.0.5, Shelly Pro 3EM; read-out complete; PV pass-through at the SOC limits is still being examined — see [Device support](#device-support) |
| SolarFlow 4000 Mix Pro | 2 (4 kW each) | **experimental** | as above, and not yet in Zendure's own integration either |
| Zendure P1 meter | – | **reference** | the grid meter this integration was built on |
| YouLess LS120 (external grid meter) | – | **high** | measured against the Zendure meter, 0.4–1.1 s faster |
| HomeWizard P1 meter, API v1 (external grid meter) | – | **high** | documented local API, read every second |
| Shelly Pro 3EM (external grid meter) | – | **tested** | user report: grid meter for the control loop, 11,350 readings, 3 failures |
| EcoTracker (external grid meter) | – | **experimental** | documented local API |
| Smart Meter 3CT | – | **experimental** | reports no `meterType`; recognised as a meter by its fields since v1.6.7, user report (issue #7): read-out confirmed. Same `/properties/report` and `total_power` as the P1 meter; can also be read as external meter type *Zendure*. The control steers on `total_power`, the sum of the three clamps as they are installed: a clamp on a solar feed-in, or one mounted reversed on an EV charger circuit, keeps that circuit out of the demand the battery covers |
| Hyper 2000, Hub 1200/2000, AIO 2400, Ace 1500 | – | **not possible** | no local HTTP API; MQTT or Bluetooth only |

**Own one of these?** Every model above the line *not possible* is worth trying — install it, and open a [New model report](https://github.com/windsurf/hassio-zendure-restapi/issues/new?template=new_model.yml) with the diagnostics download attached, whether it works or not. One report is enough to move a model up a level. Details on what differs per model are under [Device support](#device-support).

### ✅ Tested setups

Three levels: **Validated** — measured with a trace on the device itself; **Family-supported** — the same platform as a validated model, not measured here; **User-reported** — a user ran it and reported back, with the issue or discussion.

| Device | Level | Firmware (local API) | Meter | Home Assistant | Reported by |
|---|---|---|---|---|---|
| SolarFlow 3000 Mix AC+ | **Validated** | 3, pack 4142 | Zendure P1 meter, YouLess LS120 | 2026.10 | maintainer, daily |
| SolarFlow 4000 Mix AC+ | **Family-supported** | – | – | – | same platform and pack as the 3000 Mix AC+ |
| SolarFlow 2400 AC, two packs | **User-reported** | 2.0.3 (local API 3), pack 4109 | Shelly Pro 3EM; solar from an external micro inverter, measured by a smart plug | 2026.10 | user report (issue #4, discussions #2 and #5): `smart_matching` with the grid within ±25 W 66 % of the time |
| SolarFlow 2400 AC+, one pack | **User-reported** | 2.0.2, pack 4355 | Zendure Smart Meter 3CT (V1.0.1) | 2026.10 | user report (issue #7) |
| SolarFlow 2400 AC+, one pack | **User-reported** | 2.0.4 | Zendure P1 meter | – | user report (issue #15): runs daily over Wi-Fi at −85 dBm, at the edge of the range; about one battery poll in ten slow |
| SolarFlow 2400 AC+, four extra packs | **User-reported** | – | – | – | user report (issue #18), runs with dynamic prices |
| SolarFlow 1600 AC+, two packs | **User-reported** | 2.0.5 | meter from Home Assistant | – | user report (issue #21) |
| SolarFlow 2400 AC+ | **User-reported** | 4 | Tasmota reader (E220) from Home Assistant, power published every 2 s | – | user report (issues #20, #22): the reader's default 10 s is too slow, a Tasmota script publishes the power every 2 s |
| SolarFlow 800 Plus, two devices, AC-coupled, one phase | **User-reported** | – | Zendure P1 meter (the smart meter behind it updates every 10 s) | – | user report (issue #8): runs as a battery cluster, each on a group of its own; primary and secondary as designed |
| SolarFlow 3000 Mix AC+ | **User-reported** | – | – | – | user report (discussion #11): Wi-Fi with an access point next to the battery, Enphase micro-inverters; in `smart_matching` 0.2 kWh imported and 0.2 kWh exported over 6 hours, 58 lost writes on 4,130 trim writes once a second integration no longer polled the battery |
| SolarFlow 2400 Pro, panels on the device | **User-reported** | 2.0.4 | Shelly Pro 3EM | – | two user reports (issues #17, #9), **experimental**: behaviour at the SOC limits is still being worked out |
| SolarFlow 2400 Pro, one pack, panels on the device | **User-reported** | 2.0.5 | Shelly Pro 3EM | – | user report (issue #27): read-out complete; the control loop has not run on it yet |

Running it on another setup? Add yours in the [forum topic](https://community.home-assistant.io/t/zendure-restapi-local-zero-export-control-for-solarflow-batteries/1029076) or with a model report.

---

<a id="before-you-start"></a>

## ✅ Before you start

Under EN 18031 the local HTTP API is **disabled by default**. In the Zendure app, add **HEMS** and exit the app: that switches the API on. Check it from a terminal:

```bash
curl "http://<device-ip>/properties/report"
```

```powershell
Invoke-RestMethod "http://<device-ip>/properties/report" | ConvertTo-Json
```

If that returns JSON, the integration will work. If it times out or returns nothing, the local API is still off and no amount of configuration will help.

**Then keep Zendure's own control out**, or two controllers steer one battery. Two ways, both keep the API on:

1. **Add to HEMS off.** On the device page, switch **Add to HEMS** off: the device is then "no longer automatically controlled by the system". The simplest way; tested on a 3000 Mix AC+ and a 2400 AC.
2. **Custom Mode.** Leave the device in HEMS, choose **Energy plan → Custom Mode** and **delete its default rule**. Handy if you hand control back to Zendure now and then: going back to ZENKI is one tap.

<img src="images/app_add_to_hems.png" width="400" alt="&lt;image of the Add to HEMS switch&gt;"> <img src="images/app_add_to_hems_info.png" width="400" alt="&lt;image of the Add to HEMS explanation&gt;">

Forget it, and the integration notices: the binary sensor *Second controller* turns on and a repair appears under *Settings → Repairs* once something else has moved the limits five times in a quarter of an hour while the integration steers. Both clear by themselves after an hour without such writes.

**The Safe power setting is the ceiling.** On the HEMS main page, the hexagon icon at the top right → *Home settings* → *Safe power setting* holds the maximum discharge and charge power, set for regulations and breaker capacity. The battery reports them as `inverseMaxPower` and `chargeMaxLimit`, shown in Home Assistant as *Inverter power limit* and *Charge power limit*, and *Max discharge power* and *Max charge power* of the controller cannot go above them.

**800 W is the default on purpose.** *Max discharge power* and *Max charge power* start at 800 W: in most countries, for safety reasons, that is what you may feed back through an ordinary wall socket. Above that the battery needs its own circuit: a fixed connection or a dedicated cable with its own fuse. Raise them only when your installation allows it, up to *Inverter power limit* and *Charge power limit*; for more than that, raise the Safe power setting in the app first.

**The Inverter power limit and the Charge power limit are not raised from Home Assistant** (the Inverter power limit since v1.6.10, the Charge power limit since v1.7.6; read back since v1.7.3). It is the battery's ceiling for feeding into the grid, set by the grid code and what you registered with your grid operator, and the guard rail that holds while Home Assistant is not running. From Home Assistant it can be lowered; its slider goes up to the value the battery reports, and raising it is done in the app. The Charge power limit, the other half of the Safe power setting, is handled the same way: the app allows per battery type how high it may go, and a new battery has both at 800 W. Home Assistant itself refuses a value above the slider's maximum, with its own message about the valid range, before the integration is asked. While the battery reports no value the entity is unavailable and a call to it does nothing. Every change of it, and of the Charge power limit and the two SOC limits, is read back from the battery and noted in the logbook — confirmed or not, and by whom.

<img src="images/app_hems_settings_icon.png" width="400" alt="&lt;image of the HEMS settings icon&gt;"> <img src="images/app_safe_power_setting.png" width="400" alt="&lt;image of the Safe power setting&gt;">


---

<a id="installation-via-hacs"></a>

## 📦 Installation via the Marketplace or HACS

[![Open your Home Assistant instance and open a repository inside the Home Assistant Community Store.](https://my.home-assistant.io/badges/hacs_repository.svg)](https://my.home-assistant.io/redirect/hacs_repository/?owner=windsurf&repository=hassio-zendure-restapi&category=integration)

- **Home Assistant 2026.11 or later:** Settings → Marketplace → search for **Zendure RestAPI** → install.
- **Earlier versions:** HACS → search for **Zendure RestAPI** → download → restart Home Assistant.

The Marketplace (HACS) shows the version it last downloaded. After a manual install, or a copy of the files over such an install, that is not the version that runs: the tile *Integration* on the first tab of the dashboard (since v1.6.9, the attribute `integration_version` of *Controller status*) and the integration's page under **Settings → Devices & services** show the one that runs. A *Redownload* in HACS puts its own version back.

**Pre-releases.** A new version comes out as a pre-release first, and the Marketplace offers it only when you ask for it: open *Zendure RestAPI* in the Marketplace, open the three-dot menu and choose *Include pre-releases*; the page then shows *Pre-releases included* and the update offers pre-releases too. *Exclude pre-releases* in the same menu returns to the latest release only. In HACS on Home Assistant before 2026.11, enable the *Pre-release* switch of the repository (disabled by default) and turn it on.

---

<a id="manual-installation"></a>

## 🛠️ Manual Installation

Copy `custom_components/zendure_restapi/` into your Home Assistant `config/custom_components/` directory and restart. A full restart is required — a reload leaves stale bytecode in `__pycache__`.

---

<a id="setup"></a>

## ⚙️ Setup

Devices broadcast over mDNS, as `_zendure._tcp` or, depending on model and firmware, as `_http._tcp` with a name starting with Zendure, so Home Assistant usually discovers them and offers them under **Settings → Devices & Services**. If discovery does not fire, add the integration manually and enter the device IP.

Add the battery and, if you have one, the Zendure P1 meter as **separate entries**. The controller links to the Zendure meter automatically when exactly one is present. A HomeWizard, YouLess, EcoTracker or Shelly Pro 3EM is an entry of its own too — **Add integration → Zendure RestAPI → External grid meter** — and is linked the same way; see [An external P1 meter](#an-external-p1-meter). *Add integration* adds one entry and leaves the existing entries as they are.

The polling interval is configurable from 1 to 60 seconds under **Configure**. The default is 10 seconds, and it doubles as the control interval.

### Languages

The setup and options screens, error messages, entity names and the states of selects and status sensors are translated into English, Dutch, German, French, Italian, Spanish, Portuguese, Polish, Czech, Swedish and Danish. Screens follow the language of your user profile; entity names follow the language of the system (*Settings → System → General*).

**Entity IDs stay English in every language.** For most languages Home Assistant would build a new entity ID from the translated name — `sensor.…_laadtoestand` on a Dutch system, `…_ladezustand` on a German one — and the dashboard, the documentation and every shared automation would stop matching. This integration builds the ID from the English name instead, so `sensor.…_state_of_charge` is the same everywhere. Existing entity IDs never change: Home Assistant keeps them in its registry. The operation modes keep their technical names (`smart_matching`, …) in every language, because automations and documentation refer to them by those names. Translations other than English and Dutch were made without a native speaker: corrections are very welcome as an issue or pull request against `custom_components/zendure_restapi/translations/`.

### Device support

Entity creation is driven by the properties the device actually reports, not by a hard-coded model list. Every SolarFlow device on the local zenSDK API shares one property set, so an unlisted or brand-new model still gets full entity coverage; it is simply labelled `SolarFlow (generic)` until its name is added to `registry.py`. Power ceilings come from the device itself (`chargeMaxLimit`, `inverseMaxPower`), and every power entry runs to 5,000 W.

Model naming prefers the `product` field in the report payload, which is authoritative. The mDNS service name is only a fallback.

The confidence per model is listed under [Supported products](#-supported-products) at the top of this page.

**Why PV on the device is experimental.** The loop reads the battery's contribution as `outputHomePower − gridInputPower`. On an AC-coupled device that is the battery and nothing else. With panels on the device's own inputs it includes their output, so what the loop treats as battery power is battery plus PV. That may well be the right quantity for holding the grid at zero, but it has not been tested, and a trace from such a device is what would settle it. A user observation on a SolarFlow 2400 Pro (not measured here): with a full battery and export blocked, a model with panels on the device throttles its MPPTs down to the output limit, so a lower output limit also caps the harvest.

**One battery steers at a time, unless a battery cluster steers them.** Two batteries in a smart mode would each see the whole grid deviation and correct it twice between them, so the second battery to enter a smart mode is stopped with status `blocked` and a reason naming the first. Manual, quick and standby are unaffected. One Home Assistant instance is assumed to be one grid connection. Since v1.7.0 several batteries can steer together under a **battery cluster** — up to four since v1.7.2, on any phase — see [Several batteries](#several-batteries).

**The device tapers the last percent when charging, not when discharging.** Charging at 3 kW, the 3000 Mix AC+ holds full power to about 98–99 %, then steps down by itself — roughly 2.8, 1.8 and 1.2 kW, each held for about a minute — and stops at 100 %, the charge limit still at 3000 W. Seen three times in the same pattern. Discharging runs at full power down to the lower limit and stops there; no taper. The last percent of a charge therefore takes three to four minutes instead of under two; nothing in the integration causes or needs to correct it.

**Battery packs** get a `Model` sensor derived from the serial number and `packType`, with the nominal capacity as an attribute. The table follows Zendure's own integration; on this installation only the Mix series' internal pack (`I8000`) has been confirmed.

**Have a model that is not marked reference?** Open a *New model report* issue and attach the diagnostics download (device page → three dots → Download diagnostics). Serial numbers and addresses are redacted, and the file lists every property this version has no entity for.

### The P1 meter

The meter reports a flat payload with a `deviceId` and **no serial number at all**. Identity therefore falls back to `deviceId`, and no writable entities are created because writes require a serial. It is read-only by nature.

---

<a id="dashboard"></a>

## 📊 Dashboard

With one battery the dashboard is **Zendure RestAPI** at `/zendure-restapi`. With more than one, every battery has a dashboard of its own at `/zendure-restapi-<last four characters of the serial number>`, titled with its name and the last four — for example **Zendure SolarFlow 3000 Mix AC+ (…a1b2)** at `/zendure-restapi-a1b2` — as a cluster names its members (v1.8.4). A dashboard keeps the address it was made at: when a second battery is added, the first one's dashboard stays at `/zendure-restapi` and only its title changes, at the next start; back to one battery, the title is **Zendure RestAPI** again. A title you gave a dashboard yourself is left alone. *Rebuild dashboard* on a battery rebuilds that battery's own. `dashboard/zendure_restapi.yaml` is the dashboard **Zendure RestAPI** in three views, built from standard Home Assistant cards only. The view **Price Control** holds the Price Control device: the switch, its status and decision, the day plan with its charge and discharge periods and the expected margin, a chart of the plan for today and tomorrow (with apexcharts-card), the cheap and the expensive price and the three modes per band (used by both Price bands and the day plan), the fixed tariff when it is chosen, the tariff, losses and margin — every setting a tile with a slider, a select or a toggle (see [Price control](#price-control)) — and the battery and grid now. The view **History** holds four charts (with [apexcharts-card](https://github.com/RomRider/apexcharts-card) installed) and, under them, the [measured diagnostics](#measured-diagnostics): efficiency, battery, and control with the realized margin (one section since v1.7.4). Counters and values that move carry their trend; the efficiencies, the usable capacity and the standby draw show their value only (v1.8.8), as a trend that scales to its own range drew a change of 0.1 point as a deep dip. The view **Zendure RestAPI** has fifteen sections:

| Section | Content |
|---|---|
| Zendure Home Battery | state of charge, battery power, state, Skip flash write (shown, not switched: the integration sets it, v1.7.6), SOC limit, remaining time, error |
| Operation mode | what the controller does and why, the meter it steers on, foreign and trim writes, the mode select, controller status, trace recording, trim strength, direction change delay |
| Overview | gauges for grid, state of charge, AC input and output, both limits, and the conversion efficiencies once measured |
| Device control | converter mode and Meter source, SOC protection (a select, full width), SOC limits, charge and discharge limit, manual power |
| Controller settings | the fourteen controller settings, from Max charge power to Trim threshold |
| Power flow, Energy, Configuration | readings and device settings |
| Advanced settings | device settings that are off by default; a card shows once its entity is enabled (v1.7.4) |
| Pack 1 (and further packs) | the pack's readings and type |
| Device data | the raw device values as tiles: timestamps, message id, connection and state codes (v1.7.4) |
| System status, Diagnostics | readings |
| Zendure P1 Meter | grid power, the three phases, energy imported and exported |
| External P1 Meter | the External meter select, power, status and, for HomeWizard and YouLess, the energy registers; shown only when an external meter is configured |

**The History view.** Four charts, each in the same colours: grid, discharging, charging, PV and state of charge.

![\<image of the History tab\>](images/dashboard_history.png)

*The History view: charging at 3 kW in the cheap hours around noon, with solar from a second inverter, then following the solar surplus; the last 24 hours with several cycles, and 30 days of daily totals.*

| Chart | Shows |
|---|---|
| Last 30 minutes | live, every 10 s |
| Last 4 hours | per minute (since v1.7.4; every 10 s before) |
| Last 24 hours | the past day, from the 5-minute statistics |
| Last 30 days | energy charged, discharged and from PV, per day |

Every power axis, the day plan chart on *Price Control* included, follows the data in steps of 500 W (200 W for a battery under 1 kW), with the zero line always in view; below zero it goes only as far as charging or export reaches (since v1.8.2; before, it always reached a full charge below zero). Without apexcharts-card a note takes the place of the charts. The charts read the recorder: if you filter it, include the grid power of the meter that steers, *Home output power*, *Grid input power*, *PV input power*, *State of charge*, *Energy charged*, *Energy discharged* and *PV energy*, or their lines stay empty.

**Created for you.** The dashboard **Zendure RestAPI** appears in the sidebar by itself once the battery is added, unless you untick *Create the Zendure RestAPI dashboard* while adding it (since v1.6.3; an installation updated to v1.6.3 gets it once at the next start). Later, under the battery's **Configure**, *Rebuild dashboard* makes it again if it is gone. It is an ordinary dashboard, editable like any other. Before saving it, the integration fits the view to this installation: the entity IDs of your battery and Zendure P1 meter, power gauges up to the battery's own AC limit, and no cards for entities your model does not report; a section whose entities are all missing goes with its text. Without a Zendure P1 meter the grid gauge reads the external meter and the P1 section is left out. An existing dashboard at `/zendure-restapi` is left as it is. To rebuild it, tick *Rebuild dashboard* under the battery's **Configure** (since v1.6.6; one tick since v1.7.4, until then together with *Create the Zendure RestAPI dashboard*): it gets a fresh configuration, and your own changes to it are lost. A notification says what happened.

**Solar from outside the battery** (since v1.6.6). A micro inverter on a smart plug, or a second inverter, is not seen by the battery. Control does not need it: your grid meter already sees that power. To see it in the charts, choose its power sensor (W) and, for the daily totals, its energy sensor (kWh) under the battery's **Configure**, and tick *Rebuild dashboard*. The PV series of every chart then show it: instead of the battery's own PV while that has produced nothing, or beside it as *PV external* when the battery has panels of its own. *Battery and grid* on the Price Control tab gets a tile for it, next to the battery power. The charts of a battery cluster or a Virtual cluster take the PV from the same source (v1.8.0).

Home Assistant has no public call for an integration to add a dashboard. The integration uses the same route the frontend uses when you create one; should that route ever be missing, the notification gives the manual route instead and nothing else changes.

**By hand.** The power gauges in the file run to 3000 W, the AC limit of the 3000 Mix AC+; for another model change `max:` to its limit, as the comment at the top of the file explains. Create a dashboard, open **Edit dashboard → three-dot menu → Raw configuration editor** and replace its content with the file below its comment block.

Cards carry no `name:` override on purpose, so every label comes from the integration. Renaming an entity in Home Assistant changes the dashboard along with it and the two cannot drift apart.

Entity IDs in the file were derived from the device name *Zendure SolarFlow 3000 Mix AC+*. Home Assistant deviates on a name clash — appending `_2` — or after the device is renamed, so verify under **Developer tools → States** filtered on `zendure` if cards come up empty.

**Unknown or missing sensors.** If the dashboard shows *unknown* or missing sensors, Home Assistant may have put the room name into the entity IDs. The dashboard is built on the prefix of the entity IDs: open *Configure*, tick *Rebuild dashboard* and save. If that does not help, open an issue with the diagnostics download attached.

---

<a id="price-control"></a>

## 💶 Price control

![\<image of the Price Control tab\>](images/dashboard_price.png)

*The Price Control view: the day plan for today and tomorrow, measured up to now and planned after it, which quarters charge and which discharge, and the expected margin. With net metering on, the export price follows the import price.*

Three ways to decide, chosen with *Decision*:

- **Price bands** (`price_bands`; called *Fixed prices*, `fixed_prices`, until v1.8.1). At or below the **cheap price** the battery charges, at or above the **expensive price** it discharges, and in between it follows the meter or rests. Any sensor that gives the current price per kWh will do: EPEX Spot, Nord Pool, Zonneplan, Frank Energie, or a template of your own.
- **Day plan.** Over the prices of today and tomorrow from a price sensor with a price list — **EPEX Spot** or **Nord Pool** from HACS, the **Zonneplan** integration and [others](#other-price-sources-epex-spot-zonneplan-and-more) — it works out for every quarter of an hour whether to charge, discharge or neither — with an import price and an export price each from a formula of their own, the conversion losses on both sides, wear, and a minimum margin per kWh that every cycle has to clear.
- **Fixed tariff** (`fixed_tariff`, v1.8.2). For a fixed-price contract, without a price sensor: one mode by day and one by night, by the sun. See [Fixed tariff](#fixed-tariff).

### Modes per band

Both ways of deciding drive the battery through three modes, chosen per band: the *cheap price mode* when it is time to charge, the *expensive price mode* when it is time to discharge, and the *in-between mode* the rest of the time. Either way the battery is driven exactly as by hand. The day plan also plans with them, so it plans only what the modes can do:

| Mode | What it does | What the day plan counts on |
|---|---|---|
| Cheap: `quick_charge` | charges from the grid at full power | charging from the grid |
| Cheap: `smart_charge_only` | charges from solar surplus only | no charging from the grid; it shares out what the battery holds |
| Expensive: `quick_discharge` | discharges at full power, the surplus to the grid | selling at full power |
| Expensive: `smart_discharge_only` | covers the house, exports nothing | covering the expected house load only |
| In between: `smart_matching` | holds the grid at zero | — |
| In between: `standby` | rests | — |

#### Presets: the modes follow your choice

Switching *Decision*, or switching *Net metering* on or off, fills the three modes in once with the presets for that choice. After that they are yours to change; the next switch fills them in again.

| Choice | Cheap price mode | Expensive price mode | In-between mode |
|---|---|---|---|
| Price bands, net metering off | `quick_charge` | `smart_discharge_only` | `smart_matching` |
| Price bands, net metering on | `quick_charge` | `smart_discharge_only` | `smart_matching` |
| Day plan, net metering on | `quick_charge` | `quick_discharge` | `standby` |
| Day plan, net metering off | `quick_charge` | `quick_discharge` | `smart_matching` |

The fixed tariff has two modes of its own, filled in the same way: see [Fixed tariff](#fixed-tariff).

Why these. *Price bands* knows only the price now, so it covers the house rather than sells, and holds the grid at zero in between: that is how the battery fills with solar surplus at all. The day plan knows the day ahead, and selling at full power in the dearest quarters is where its value is. With net metering the day plan does best with the battery resting in between: the plan already moves the energy to where the spread is, and holding the grid at zero would spend energy it set aside for a dearer quarter. Once net metering ends, solar surplus sent to the grid fetches far less than it saves later, and holding the grid at zero in between pays again. The figures are in [Replays](#replays).

#### Why not fill the battery with free solar in between?

Because under net metering solar is not free: a kWh sent to the grid is credited at the export price, which under net metering is the import price of that quarter ([more](#net-metering-and-the-export-price)). Store it instead and you give that up, and get back about 0.90 kWh later (95 % charging × 95 % discharging), minus the wear cost. Storing pays only when the later price is some 10 % higher plus two cents.

The day plan already does that, and more cheaply: with `quick_charge` as cheap price mode (the preset) it charges from the grid at full power in the cheapest quarters, which on a sunny day are the sunny hours. The battery is only so large, so solar caught in the morning takes the place of grid energy the plan would have bought a few hours later at the same or a lower price. Nothing is won; the conversion loss remains. Replayed (the modes replay of [Replays](#replays)), with in between only catching solar (`smart_charge_only`, not offered as an in-between mode):

| In between the blocks | Net metering | 2027 rules |
|---|---|---|
| `standby` | **1.73** | 0.67 |
| catch solar only | 1.71 | 0.79 |
| `smart_matching` (catch solar and cover the house) | 1.67 | **1.02** |

With net metering, catching solar earns nothing, and covering the house in between costs more: it spends at night and in the morning what the plan set aside for the evening peak. Without net metering it turns round. Solar sent to the grid then fetches, with the default export formula, spot + € 0.02, far less than a kWh saves in the evening, and holding the grid at zero in between earns the most. The difference under net metering is small, about € 20 a year; choose `smart_matching` anyway if you prefer the battery to follow the sun.

### Setting it up

Price control is a device of its own, linked to one battery or, since v1.8.0, to a battery cluster or a Virtual cluster — this integration's own steering, not a Zendure product, so it is simply called **Price Control**. Add it under **Add integration → Zendure RestAPI → Price control**, choose the battery or cluster, the price sensor and what that sensor holds; both can be changed later under its **Configure**. Then switch it on. Everything else is an entity of the device, editable live and shown in the *Price Control* tab of the dashboard. Entity IDs start with `price_control`; a second Price Control, for a second battery or a cluster, carries its name in its name and IDs, such as `price_control_battery_cluster` or `price_control_virtual_cluster`.

| Entity | What it does | Default |
|---|---|---|
| Price Control (`switch.price_control`) | on or off | off |
| Decision | `price_bands` (Price bands), `day_plan` or `fixed_tariff`; a stored `fixed_prices` of v1.8.1 and earlier reads as `price_bands` and is stored anew | `price_bands` |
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
| Plan | day plan: `charge`, `discharge` or `idle` now; the charge and discharge blocks ahead, each with the power its mode runs at, as attributes; `none` (*No day plan*) with Price bands, Fixed tariff or while the day plan cannot plan, with the reason as attribute `reason` (v1.8.10) | — |
| Expected margin | day plan: what the plan earns over the prices known, after losses and wear | — |
| Status | `off`, `no_price`, `no_plan`, `cheap`, `between` or `expensive`, with the fixed tariff `sun_up` or `sun_down`; the target mode and both prices as attributes, and `prices_held` / `prices_held_until` while it runs on a held price list | — |

The tariff defaults are a Dutch dynamic contract in 2026: VAT of 21 % over the spot price, plus supplier surcharge and energy tax; and for export, from 2027, the spot price plus two cents, without VAT. The defaults do not change by themselves on 1 January: from 2027, set *Import surcharge* to the energy tax of 2027 plus your purchase cost ([table](#import-surcharge-per-supplier-netherlands)). Set them to your own contract, as [below](#your-tariff). Surcharges, wear and margin are per kWh including VAT.

**What the price sensor holds.** The day plan works back to the bare spot price, because the formulas start there; tell it whether the sensor gives the spot price with or without VAT, or the whole import price. See [Setting up spot prices for the day plan](#setting-up-spot-prices-for-the-day-plan).

### How the day plan decides

Every period can charge, discharge or do neither, as far as the modes allow: with the presets, charge and discharge at full power. The full power is the lower of the battery's *Charge power limit* and the controller's *Max charge power*, and likewise *Inverter power limit* and *Max discharge power* — what `quick_charge` and `quick_discharge` themselves run at. By dynamic programming over the energy in the cells, working back from the last known price, the plan finds the best of the three for every period; energy still stored at the end counts at the median import price ahead. A kWh through the battery is worth discharging only when

    value × discharge efficiency − import price ÷ charge efficiency − wear ≥ minimum margin

with value the import price for the expected house load, and the export price for the rest. An amount per kWh, not a percentage: a percentage of a price near zero or below means nothing. The plan is made again every quarter of an hour, on every price change and when a setting changes, each time from the actual state of charge, and runs outside the event loop.

#### Why dynamic programming

A simpler rule — charge in the cheapest hours, discharge in the dearest — looks at the prices one by one. It does not know that the battery is full after a few cheap hours, that a cheaper hour may still come tomorrow, that some 10 % is lost on the way in and out, or that every cycle wears the cells. Dynamic programming weighs all of that at once. The energy in the cells is divided into 100 steps of 1 % of the usable capacity. Starting at the last known price and working back to now, the plan works out for every period and every step the best that can still be earned from there: charge, discharge or wait, within what the battery can move in that period. The first step of the best path from the actual state of charge is what Price Control does now. For the prices and settings it is given this is the best plan, not an approximation, and it takes milliseconds: two days of quarters are at most 192 periods × 101 steps × 3 choices. It is only as good as what it is given — the prices ahead, the expected house load, and the wear and margin you set — which is why it is made again every quarter of an hour from the measured state of charge.

### For a battery cluster or a Virtual cluster

Since v1.8.0 Price control can steer a [battery cluster](docs/cluster.md) or a [Virtual cluster](docs/virtual_cluster.md) instead of one battery: choose the cluster when you add it. It works as for a battery, with three differences.

- **It plans for the group.** The day plan adds up what the batteries taking part hold: the usable and the stored energy, each between its own lower and upper SOC limit, and the power the cluster may ask of each, its own ceiling or its *Max share*, whichever is lower. A battery with *Take part* off, or one that does not report, adds nothing; with none left there is no plan (`no_plan`). Conversion losses, *Expected house load*, wear and the tariff are the Price Control's own entities, as for a battery: set them for the group as a whole, the house load for the whole house.
- **It writes the cluster's Operation mode.** The cluster divides the mode over its batteries as it does a mode chosen by hand: `quick_charge` and `quick_discharge` on every battery at its own maximum, the smart modes through the primary and its secondaries. A Price Control of a battery in the group still pauses (`paused`): the cluster is the one that steers.
- **A Virtual cluster leaves *Follow source*.** Once Price control writes a mode, the copies run the plan of the cluster instead of your battery's mode. That is a test of a day plan for two or three batteries you do not own; your real battery is not touched. Switching Price control off sets the Virtual cluster back to `follow_source`, so the copies follow your battery again.

The cluster dashboard gets a *Price Control* tab, the same as on the battery dashboard but for the cluster: the switch, the decision, the day plan, the bands and the tariff, and a chart of the grid, the cluster charging and discharging, its state of charge and its plan. The *Cluster* tab shows the plan in its chart too: *Plan*, or on a Virtual cluster *Plan (cluster)* in grey next to *Plan (real battery)* in light grey, dashed. The *Cluster* tab also shows its status in the top row, as *Price Control*. Adding or removing the cluster's Price control brings a notification offering *Rebuild dashboard*.

### A cherry picker, not a whole-house battery

The day plan does not try to run the house from the battery. It uses the battery where the invoice gains from it, and leaves the rest to the grid.

**What the battery is for.** Charging in the cheapest quarters and discharging in the dearest, where the difference pays for the conversion loss and the wear (*Minimum margin*). Without net metering, from 2027, also taking in solar surplus and covering the house between the blocks with `smart_matching`; the [replays](#replays) show that this is where the plan earns under the 2027 rules.

**What comes from the grid, on purpose.**

- **Short peaks:** a tap or kettle reheating, a coffee machine, an induction hob that pulses. From standstill the battery needs 6 to 15 seconds before it delivers, so it would arrive when the peak is over. In the smart modes *Start after* leaves them to the grid, in `standby` they come from the grid anyway; a battery that already discharges goes up for one only after *Raise after* (15 s, v1.8.3); during a quick block the battery already runs at full power and covers them ([docs/low_demand.md](docs/low_demand.md)).
- **Very low demand:** below the stop limits (50 W charging and discharging) the fixed loss of the converter takes most of the energy.
- **Large loads outside the planned blocks:** a car, a heat pump, electric heating, a dryer. With `standby` between the blocks (the preset under net metering) the battery serves them only in the quarters the plan has chosen on price. With `smart_matching` between the blocks (the preset from 2027) it also covers a load that lasts, up to its power and as long as it holds energy; that can spend what the plan set aside for the dearest quarters. The plan does not see such a load coming.

**Why not cover everything.** To run every load from the battery, battery and inverter would have to match the largest loads and the whole day's use, and that energy has to be bought or caught first. A home battery of a few kWh has a limited number of kWh to shift each day; the plan spends them where the price difference is largest. Whether a larger battery pays off depends on your prices and your use; the day plan does not assume one.

**What it costs.** Whatever comes from the grid is paid at the import price of that quarter. For the peaks of a 2.2 kW boiling-water tap at night that is about 0.12 kWh; the battery could not have covered them anyway.

**For the settings.** *Expected house load* is the load the battery actually covers while it discharges: the steady part in those hours, without the short peaks. With `quick_discharge` (the preset) it only decides which part of a discharge counts at the import price and which part is sold; with `smart_discharge_only` it is all the plan counts on. How much energy the short peaks take is in the measured diagnostic *Skipped peaks* (attribute `wh_today`).

### Peaks, negative prices and the sun

What the day plan and the smart modes do with three things that often come up.

**Peaks.** `smart_matching` covers demand up to the battery's output power, so a large load is lowered by that much, whatever the price. There is no setting that holds the grid under a target power, as a capacity tariff on the monthly quarter-hour peak would ask (Flanders, see [Other countries](#other-countries)); for that the battery's power counts far more than its capacity. Peaks shorter than *Start after* (30 s) are left to the grid by a battery at rest, see [A cherry picker](#a-cherry-picker-not-a-whole-house-battery); they barely move a quarter-hour average.

**Negative prices.** The day plan charges in the cheapest quarters, and a negative import price is the cheapest there is: it charges there if the battery has room. It counts what a discharge sends to the grid at the export price, so with a negative export price it does not discharge into the grid. It does not switch solar panels off: with a full battery, surplus goes to the grid at whatever the price is, unless the inverter of the panels limits export. That is outside this integration.

**The sun.** The day plan knows the prices, not the weather. It does not hold back a cheap night charge because tomorrow will be sunny, and it does not keep room for solar surplus. Under net metering that costs nothing: solar sent to the grid is worth the import price. Once net metering ends, choose `smart_charge_only` as the cheap-price mode if you want the cheap quarters to charge from solar only.

### Replays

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

### When it writes

**When the price sensor drops out.** A price list once read is held (since v1.6.9). When the sensor becomes unavailable, loses its list, or gives a shorter one, the day plan and the current price carry on from the held list until its last period has passed; the status keeps showing the band, and the attributes `prices_held` and `prices_held_until` say that it runs on the held list. A new list that reaches at least as far ahead replaces it, so the new day at midnight and a corrected list are taken over. Nothing is stored: after a restart of Home Assistant there is nothing to hold until the sensor gives a list again.

**When it cannot plan.** Without a price list (`no_price`) or without battery data (`no_plan`), the in-between mode applies. So it does without a usable price, and with Price bands when the cheap price is at or above the expensive one. The battery's own SOC limits still apply: the smart modes do not order into a full or empty battery, and the quick modes report the refusal.

**Only on a change.** Price control writes the Operation mode only when its target changes, or when it is switched on: a mode set by hand holds until then.

**One writer.** Leave price control off when an automation or planner of your own already sets the Operation mode; two writers would undo each other's choices.

### Fixed tariff

*Since v1.8.2.* For a fixed-price contract with solar panels: Price Control without a price sensor, switching the battery between a mode for the day and one for the night.

**The day** runs from sunrise plus *Sunrise offset* to sunset plus *Sunset offset*, from the sun at the location set in Home Assistant, checked every minute. The defaults, 60 minutes after sunrise and 30 minutes before sunset, leave the first hour of weak sun to the house and start covering it before it is dark. Offsets that close the window (a short winter day) leave no day; where the sun does not rise or set, `sun.sun` decides.

**The modes.** *Sunrise mode* runs by day, *Sunset mode* by night, each `smart_charge_only`, `smart_matching`, `smart_discharge_only` or `standby`. Switching *Decision* to **Fixed tariff**, or *Net metering* on or off, fills them in once:

| Net metering | Sunrise mode | Sunset mode | Why |
|---|---|---|---|
| off | `smart_charge_only` | `smart_matching` | by day the surplus goes into the battery and nothing comes out, so it is full for the evening; by night it covers the house |
| on | `standby` | `standby` | a kWh sent to the grid earns the import price, so storing solar earns nothing |

`smart_matching` all day also works, but discharges at every cloud and every load, and can be empty by the evening; `smart_charge_only` keeps the sun for later.

**The prices.** *Fixed import price* and *Fixed export price* are the prices per kWh of the contract: the export price is the feed-in compensation minus the feed-in costs and may be negative. With *Net metering* on the export price is the import price. They show as *Import price* and *Export price*, give the realized margin of the battery, and give the advice for *Stop charging below* in the status: the lowest charging power at which storing beats exporting, from the losses measured on the reference device (about 44 W fixed while charging). At 0.25 and 0.01 that is 50 W; at a third of the import price 80 W; none when export is worth the import price. Set *Stop charging below* on the battery by hand.

**The status** is `sun_up` or `sun_down`, with `day_from` and `day_until` (as HH:MM: today's day until the evening switch, from then tomorrow's, so never a day that is over) and `stop_charging_below_advice` ("50 W", or "storing does not pay") as attributes. There is no day plan and no expected margin; a price sensor that is still set only shows its price. SOC protection `price_control` has no price list here and charges directly.

**A cluster** works the same: Price Control sets the cluster's Operation mode by day and by night.

### Setting up spot prices for the day plan

The day plan needs a price sensor with the prices of today and tomorrow. Price bands works with any price sensor; the fixed tariff needs none. The day-ahead price is one price per price area, set once a day for all of Europe, so every dynamic contract works with the bare spot price and your own tariff in Price Control, whatever the supplier is called (see [Your tariff](#your-tariff)). This section uses **EPEX Spot** from HACS ([mampfes/ha_epex_spot](https://github.com/mampfes/ha_epex_spot)), the recommended source: its *Market price* sensor carries the attribute `data`, per quarter of an hour where the source has them, with tomorrow's prices from about 13:00. **Nord Pool** works just as well ([below](#nord-pool-instead-of-epex-spot)); Zonneplan and Frank Energie customers can also use their supplier's own integration ([other price sources](#other-price-sources-epex-spot-zonneplan-and-more)).

> **Recommended price sensor:** `sensor.epex_spot_data_market_price` (EPEX Spot, Market Price) with *The price sensor holds* set to **Spot price excl. VAT**. The integration applies VAT and supplier and tax surcharges itself, so the result is correct in every country. Do not use the Total Price sensor: its VAT setting differs per installation and causes double or missing VAT. Netherlands (Zonneplan, 2026): import = spot × 1.21 + 0.1308481 €/kWh; feed-in from 2027 = spot + 0.02 €/kWh.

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

#### Nord Pool instead of EPEX Spot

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

#### Other price sources: EPEX Spot, Zonneplan and more

**One price per country.** The day-ahead price is set once a day, for all of Europe in one auction. EPEX Spot and Nord Pool both publish its outcome, so for the same price area and the same quarter they give the same price. A dynamic contract is that price plus your supplier's surcharge, energy tax and VAT, which you set in [Your tariff](#your-tariff). That is why any dynamic contract works with **EPEX Spot** or **Nord Pool** as the price sensor, whatever the supplier is called. EPEX Spot is the easier of the two to set up and is the recommended source. Some suppliers bill per quarter, others per hour (the average of the four quarters): the day plan plans per quarter either way; with hourly billing the quarters within an hour cost the same on your bill, so a choice between them gains nothing, but it costs nothing either.

Price Control recognises the price list itself; you only choose the sensor. The status sensor shows which list it found in the attribute `price_format`.

| Integration | Sensor to choose | Attribute | `price_format` | The price sensor holds |
|---|---|---|---|---|
| **EPEX Spot** (HACS), recommended | *Market price* | `data` | `epex_spot` | **Spot price excl. VAT** |
| **EPEX Spot** (HACS), recommended | *Total price* | `data` | `epex_spot` | **Import price (whole tariff)** |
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

#### Your tariff

Import price = spot × *import factor* + *import surcharge*; export price = spot × *export factor* + *export surcharge*, or the import price while *Net metering* is on ([more](#net-metering-and-the-export-price)). All per kWh including VAT.

| Contract | Import factor | Import surcharge | Export | Net metering |
|---|---|---|---|---|
| Dutch dynamic contract, 2026 (default tariff) | 1.21 | energy tax + your supplier's purchase cost, incl. VAT: 0.1108481 + the [purchase cost](#import-surcharge-per-supplier-netherlands); default 0.1308481 | — | **switch on** until 31 December 2026 (default off) |
| The same from 2027 | 1.21 | energy tax + purchase cost, incl. VAT: 0.10648 + the [purchase cost](#import-surcharge-per-supplier-netherlands), for instance 0.12648; set by hand, the default stays the 2026 value | factor and surcharge from your contract, default 1.00 and 0.02 (spot + 0.02, no VAT) | off |
| Other country | 1 + VAT rate, see [other countries](#other-countries) | grid fees, taxes and supplier surcharge per kWh, incl. VAT | factor and surcharge from your contract | off |

Your supplier's price page or invoice lists the surcharge and the energy tax per kWh. A supplier that adds a percentage on top of the spot price instead of a fixed amount: multiply it into the import factor, for instance 1.21 × 1.02. Contract bonuses (such as a bonus on solar feed-in) are paid on the invoice and are left out of the day plan.

##### Import surcharge per supplier (Netherlands)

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

##### Other countries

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

##### On a fixed-price contract

The battery needs no price sensor and no Price Control on a fixed-price contract: `smart_matching` soaks up the solar surplus and gives it back to the house in the evening. Price Control's [Fixed tariff](#fixed-tariff) does it by the sun: `smart_charge_only` by day, `smart_matching` by night. Leave *Stop charging below* and *Stop discharging below* at their default of 50 W, so small surpluses and small demand are taken too; below that the battery's own losses (about 44 W charging, 33 W discharging, fixed) take most of the energy, which is why they stay above 0.

Storing pays when the round-trip efficiency is above (feed-in compensation − feed-in costs) / import price. Example: import 0.25, feed-in compensation 0.16 and feed-in costs 0.15 per kWh: (0.16 − 0.15) / 0.25 = 4 %. The round trip depends on the power, because the converter loses about 44 W while charging and 33 W while discharging, whatever it delivers: about 7 % at 50 W, 40 % at 100 W, over 70 % from 300 W (see [Conversion efficiency](#conversion-efficiency)). At 50 W that is just above the 4 % of the example, so storing still pays there, barely; below it, it no longer does. That is why the stop limits stay at 50 W and not lower. Under Dutch net metering an exported kWh is worth the import price, so storing earns little until 1 January 2027; from then on every kWh stored instead of exported is worth almost the full import price.

#### Net metering and the export price

With **Net metering** on, the export price is the import price of the same quarter: a kWh you send to the grid is credited at what a kWh from the grid costs at that moment. The *Export price* sensor then shows the same as *Import price*, and the export factor and surcharge are not used. With it off, the export price follows its own formula, spot × export factor + export surcharge.

- **The Netherlands until the end of 2026** (*salderen*): switch it on. From 1 January 2027 switch it off; the day plan then makes fewer cycles, each with a larger spread.
- **Elsewhere in Europe** exports earn their own, lower price (*net billing*): leave it off and set the export factor and surcharge from your contract.
- Switching it also sets `Raise after` of the battery or cluster: 15 s on, 60 s off ([Raise after](#raise-after), v1.9.8).
- Dutch net metering is settled per year, up to your own consumption. The switch values every exported kWh at the import price, so with a large yearly surplus it is too optimistic.

Switching it also fills in the modes per band with their presets (see [Price control](#price-control)).

#### When the day plan does not plan

| Status | Cause | What to do |
|---|---|---|
| `no_price` | the sensor has no price list (`price_format` empty): a sensor with the current price only, or not yet loaded | choose a sensor from the [table above](#other-price-sources-epex-spot-zonneplan-and-more); wait for the first prices after a restart |
| `no_plan` | the battery reports no state of charge or pack yet | wait for the battery; check that it is online |
| plan stops at midnight | tomorrow's prices are not out yet | normal before about 13:00 |
| *Import price* far off | VAT counted twice or not at all | match *The price sensor holds* to the sensor, as in the tables above |

**The built-in Nord Pool integration.** Home Assistant also has a Nord Pool integration of its own. Its sensors have no price list, so the day plan cannot use them. The HACS integration has the same name and takes its place once installed; anything set up with the built-in one has to be set up again.

---

<a id="an-external-p1-meter"></a>

## 🔌 An external P1 meter

The control loops can take their grid reading from a P1 reader other than the Zendure meter. The structure is generic — one adapter per reader, an endpoint and a parser — so readers are added without touching the loops. **A Zendure P1 meter is not required**: with an external reader configured and the meter source on `auto` (the default), the smart modes run on that reader alone.

| Reader | Endpoint | Field | Telegram time | Poll interval | Status |
|---|---|---|---|---|---|
| HomeWizard P1 meter, local API v1 | `/api/v1/data` | `active_power_w` | no | 1 s | supported; documented local API |
| YouLess LS120 | `/e?f=j` | `pwr` | yes, `tm` | 250 ms (100–1000) | measured by the author |
| Zendure P1 meter / Smart Meter 3CT | `/properties/report` | `total_power` | no | 1 s | P1 measured by the author; 3CT: user report |
| EcoTracker (everHome) | `/v1/json` | `power` | no | 1 s | experimental |
| Shelly Pro 3EM | `/rpc/EM.GetStatus?id=0` | `total_act_power` | no | 1 s | tested by a user; the clamps must sit on the grid connection |

### Adding it

**Settings → Devices & Services → Add integration → Zendure RestAPI → External grid meter over IP**: choose the type, enter the IP address and, for a YouLess, the poll interval. The address is tried once before the entry is saved, so a wrong address or a wrong type is caught on the form. A HomeWizard P1 meter is **discovered** by itself: it is offered under *Discovered* as soon as its local API is on. Its sockets, kWh meters and water meters announce themselves on the same service and are ignored. Address and interval can be changed later under **Configure** on the entry.

The entry is a device named **External P1 meter**, whatever the reader, with these sensors:

| Sensor | Entity ID | Notes |
|---|---|---|
| Power | `sensor.external_p1_meter_power` | W, import positive; unavailable unless status is `live` |
| Status | `sensor.external_p1_meter_status` | `live` (telegram younger than 5 s), `stale`, or `unreachable` (eight failed polls in a row) |
| Energy imported / exported | `sensor.external_p1_meter_energy_imported` / `_exported` | kWh, HomeWizard and YouLess only; usable in the Energy dashboard; written in steps of 0.01 kWh or once a minute |

The age of the last telegram, in seconds, is in the diagnostics download (Device → Download diagnostics); until v1.6.6 it was a sensor of its own.

### Several external meters

Any number of external meters can be added — a YouLess, a HomeWizard and a Home Assistant sensor side by side on one splitter, say. Each battery has an **External meter** select, next to **Meter source**, listing them by type and address plus `none`:

| Situation | Meter used |
|---|---|
| One external meter, nothing chosen | that one |
| Several, nothing chosen | none, with a warning in the log, until one is chosen |
| One chosen | that one; `Meter source` still decides between it and the Zendure meter |
| `none` chosen | none: `auto` uses the Zendure meter, `external` stops the battery |
| The chosen meter is removed | as if nothing was chosen |

The select shows the meter the battery is actually linked to, so a choice that cannot be honoured reads `none` rather than a wish. Switching takes effect on the next sample, without a restart.

The first external meter keeps the device name **External P1 meter** and its entity IDs `sensor.external_p1_meter_*`. Later ones carry their type in the name — *External P1 meter (YouLess LS120)*, entity IDs `sensor.external_p1_meter_youless_ls120_*` — so the dashboards keep showing the first one and the others are easy to add. A meter from a Home Assistant device carries that device's name: *External P1 meter (Grid meter)*.

### A meter from Home Assistant

**Add integration → Zendure RestAPI → External grid meter from Home Assistant** turns a meter that is already in Home Assistant into an external meter, in one of two ways:

- **A device** (since v1.6.5). Choose the device that measures the grid connection — a Shelly, a DSMR reader, an inverter's grid meter — and its power sensors are recognised: a net total, or import minus export, or the sum of the phases when there is no total; an average, such as the Zonneplan Connect's *Elektriciteitsgemiddelde*, only when there is nothing else. kW is converted to W. The next page shows which sensors make the total and the reading of that moment, so the sign can be checked: with sun on the panels and little use in the house it should read export. Tick *The meter reads export as positive* if import and export come out the wrong way round. A few integrations are recognised by name: Huawei (sign inverted), SMA, Enphase and SolarEdge. Phase readings are kept as attributes of the meter's *Power* sensor.
- **Sensors chosen by hand**, as before v1.6.5: one power sensor, import positive, and where import and export are separate sensors, both positive, the export sensor too.

A meter from Home Assistant is only as fast as its integration updates it. With *Meter source* `auto` the control loops accept a reading for at most 5 s and then turn to the Zendure meter, or, without one, hold the floor for up to 30 s and then stop the battery; with `external` a reading counts for up to 60 s before the battery stops. A sensor that updates every 10 s is too slow; one that updates every 2 s works. Many meter readers can publish more often than their default; see the documentation of your reader. Choose the reader over IP where this integration has one:

| Meter | Over IP (this integration) | Through Home Assistant |
|---|---|---|
| YouLess LS120 | 4 readings a second | every 10 s (YouLess integration) |
| HomeWizard P1 meter | once a second | depends on the HomeWizard integration |
| Shelly Pro 3EM | once a second | depends on the Shelly integration |
| Other Shelly models, DSMR, SMA, Huawei, Enphase, SolarEdge | — | depends on the integration |
| Zonneplan Connect | — | about every 5 minutes, for the dashboard only |

**Offered over IP when it can be.** Choosing a YouLess, a HomeWizard P1 meter or a Shelly Pro 3EM device offers to read it over IP instead, at the address its integration already has.

**Measured, not assumed.** The *Status* sensor of every external meter carries the attribute `update_interval`: the median time between new readings. A reading counts as new when the sensor's `last_reported` moves, also when the value is unchanged. It is known after ten readings, or for a slow meter after two readings a minute or more apart. A meter slower than 2 s raises a repair, *… reports every 10 s*; it disappears by itself once readings come faster. With *Meter source* on `auto` the battery then steers on the Zendure meter between readings; with `external` it stops when a reading is older than 5 s. A sensor that turns `unavailable` reads as `unreachable` after two seconds.

**Upgrading from v1.5.0 or v1.5.1**, where the reader was configured on the battery under **Configure**: on the first start of v1.5.2 it moves into an entry of its own, with the same type, address and interval, and the battery's options lose the three fields. Nothing needs doing; the **Meter source** setting is kept.

### Readers

Endpoints and fields follow each maker's documentation. HomeWizard needs *Local API* switched on in the HomeWizard Energy app, EcoTracker its local HTTP server switched on in its app.

**Telegram time matters for the interval.** A reader that reports when each telegram arrived — the YouLess with `tm` — can be polled faster than the telegram without counting the same measurement twice; only a moved `tm` is a sample. A reader without it cannot tell a new telegram from the same one fetched again, so every poll is a reading and the integration holds it to one poll a second whatever the interval setting says. HomeWizard's API v2 does report the telegram time, and offers a websocket that pushes each new one; it needs a token and HTTPS and is planned for a later release.

Not affiliated with HomeWizard, YouLess, everHome or Shelly; these are compatibility notes.

### Why

Measured through a splitter on one P1 port, the YouLess and the Zendure meter are equally accurate and refresh equally often, once per telegram. The YouLess sees every load step **0.4 to 1.1 s earlier** (see [The delay](#the-delay)). The battery itself takes about five seconds to respond, so this is a modest share of the total — but it is won on every edge, and it is the part of the chain that costs nothing to shorten.

The YouLess integration that ships with Home Assistant refreshes every ten seconds, which would throw that away nine times over. This integration therefore polls the reader itself, on `/e?f=j`, four times a second by default. Four polls per one-second telegram is not wasteful: it cuts the time between a telegram arriving and being seen from 0–1 s to 0–0.25 s. Only a new telegram — a moved `tm` — counts as a sample, so the trim loop and the trace still run once a second.

**Measured again with both meters read by this integration** (one hour, one sample per second, battery in `standby` so the controller did not move the grid; the grid ranged from −860 to +1,757 W):

| | YouLess | Zendure P1 meter |
|---|---|---|
| Difference YouLess − Zendure | median 0 W, p5–p95 −20 to +24 W | — |
| Load steps above 250 W (11) | reference | **0.9 s later** on average (0 s 4×, 1 s 5×, 2 s 1×, 3 s 1×) |
| Same value as the second before | 5 % of seconds | **28 %** of seconds |
| Longest run of the same value | 3 s | 9 s; 4 s 123×, 5 s 19× |

Equally accurate, as through the splitter; the difference is timing. The Zendure meter repeats its previous telegram in more than a quarter of the seconds, sometimes for four or five in a row, so a loop reading it sees a load change about a second later on average and occasionally several.

### Choosing the meter

The **Meter source** select decides which meter feeds both loops:

| Source | Behaviour |
|---|---|
| `zendure` | The Zendure P1 meter only, as in every version before 1.5.0. |
| `external` | The external reader only. When it goes quiet the battery stops, exactly as with a silent Zendure meter. Use this for comparison runs, where a silent fallback would mix two meters in one block. |
| `auto` | **Default.** The external reader while it delivers telegrams; the Zendure meter as soon as it has been silent for 5 s; back again on the next telegram. Without an external reader configured this is exactly `zendure`. |

The controller status carries `meter_source` (the setting) and `meter_active` (the meter in use at this moment). The dashboard's grid gauge, the grid tile under Price Control and the Grid line of the charts read the meter that *Meter source* picks — the Zendure P1 meter's *Grid power total*, or the external meter's *Power* (with `auto`, the external one) — so what you see is what steers, with that meter's own history. After switching *Meter source* or *External meter*, tick *Rebuild dashboard* under **Configure** to follow. The sections *Zendure P1 Meter* and *External P1 Meter* keep showing each meter on its own, for comparison. Both meters stay subscribed whatever the setting, and the choice is made per sample, so a fallback takes effect on the next Zendure sample rather than after a resubscription. On every change of meter the trim loop's previous reading is dropped: the step between two meters is their offset and their lag, not movement of the grid.

All the existing safeguards apply to either meter unchanged: a reading older than 60 s, missing, non-numeric or beyond the connection's 17.25 kW counts as no reading. **Without any reading** (v1.9.10) a running direction first holds 30 W with the relay closed, for up to 30 s, with the status *no valid meter reading for x of 30 s*; a meter back within that time is followed on its first reading, and the relay never opened. After 30 s, with nothing running, or with *Keep converter ready* off, both limits go to 0, as before v1.9.10. A Zendure P1 meter that restarts can be gone for a few seconds; until v1.9.9 that stopped the battery at once, the relay opened some 10 s later and the next demand waited for a cold start. *Control cost* counts these times (`meter_holds`, `meter_out_s`).

### Failure behaviour

A reader that does not answer is retried every 5 s after eight failed polls in a row, with one warning in the log; it does not keep four requests a second going to an address that is not there. A frozen `tm` counts as silence even when requests succeed — with the P1 cable pulled the YouLess was seen to keep answering while `tm` stood still, once for 52 days. The first telegram after a start is not trusted either: a reader counts as live from the first `tm` that moves.

### Adding a reader

Subclass `ExternalMeter` in `p1meter.py`, set `kind` and `path`, implement `parse()` returning the telegram stamp, net power in W with import positive, and any extra fields; add the class to `ADAPTERS` and a label to `EXTERNAL_TYPE_LABELS` in `const.py`. A reader without a telegram stamp of its own returns `None` and keeps the default `min_interval_ms` of 1000; one with a stamp may lower it.

---

<a id="what-happens-with-a-zendure-firmware-upgrade"></a>

## 🔄 What happens with a Zendure firmware upgrade

When the Zendure app installs new firmware, the battery is gone for a few minutes and comes back as if it had been switched off and on. Measured on a 3000 Mix AC+ with Operation mode on `standby` (battery pack firmware 4142 to 4144):

| | What the battery does |
|---|---|
| Unreachable | about 4½ minutes without a report; Home Assistant shows the entities as unavailable |
| Back | `messageId` starts again from a low number after the time unreachable, `smartMode` is 0 |
| Limits | the ones it last stored in flash, not the ones it had a minute before: `acMode` 1, `inputLimit` 3000 W, while standby had set both limits to 0 |
| First report | `socLimit` 2 (lower limit) at 94 %, 10 s later 0 again |
| Then | it charges at 3000 W, from the grid, until 100 % |
| Status keys | `socStatus` stays 0 (no calibration); `faultLevel` went to 2 at 100 %; `remainOutTime` reads 59940 |

**Why the limits come back.** A limit written while `smartMode` is 1 stays in RAM, written while it is 0 it goes to flash as well. Standby writes its zeros while the smart modes still have the flag at 1, and sets it to 0 last; the first write after a standby, with the flag still at 0, is the one that ends up in flash. After a restart the battery runs that. Whether the flag counts as it stands when a request arrives or in the order of the request has not been measured; either way the standby zeros are not in flash.

**What the integration does** (since v1.6.8):

- **Nothing to the battery, with one exception** (v1.7.4). It cannot tell from the report whether an upgrade or a calibration is still running, so it writes nothing because of a restart. The exception: in standby, when the limits the battery came back with are ones this integration wrote itself since Home Assistant started (among its last six writes of that limit), it writes its own last setting back once — in standby the standby command, both limits 0 and `smartMode` 0. It waits one poll after the restart, and longer while the battery reports an update running (`OTAState` not 0); the status reads *restored after a restart: charge 0 W, discharge 0 W*, and no repair comes. Limits it did not write — a battery only watched, limits set by hand — and every case after a restart of Home Assistant, when it remembers nothing, get the repair below as before. Measured: the battery charged from the grid for 12½ minutes until the planner chose standby again at the next quarter; with this it stops about 20 s after it is back.
- **It recognises the restart:** a `messageId` lower than last time, or a `smartMode` that drops to 0 without being written. A report that is only late is not a restart. `messageId` counts in 8 bits and turns from 255 to 0 about every 41 minutes while the battery keeps running; a drop from a high to a low number that fits the time since the previous report, with no poll failed in between, is that turn and not a restart. Since v1.7.2 a battery that starts its `messageId` again while it stays reachable and reports the same state (mode, limits, smartMode, SoC limit and status, fault level; state of charge at most one step apart) is not a restart either: it does so about once a day while it keeps running. That goes to the log at INFO and to `message_id_resets` in the diagnostics. Since v1.7.3 a P1 meter is treated the same way when no poll failed: the Zendure P1 meter starts its `messageId` again every 15 to 19 hours while it keeps reporting every second, at no fixed count (it has been seen past 65 535 without turning over); a meter that really restarts misses polls.
- **It records it** in the diagnostics download under `restarts`: when, how long the battery was unreachable, and the limits and status keys before and after.
- **One repair** when the battery came back with a limit while Operation mode is standby, with the limits it holds. In any other mode the controller writes its own limit on the next cycle.
- **It passes on what the battery reports**, the wrong `socLimit` of the first report included. Automations that act on *SOC limit status* see it.

**What you do:**

1. Before the upgrade, switch off your own automations that steer the battery.
2. Let the upgrade finish in the app.
3. Check *Add to HEMS* is off and the energy plan is on *Custom Mode*; updates have switched these back before. The integration warns with a repair when something else steers.
4. Choose the operation mode again. Choosing `standby` while it is already selected sends the standby command again (v1.6.8) and stops a limit the battery brought back. If the battery is still charging to full on its own and you want that, let it finish first.
5. Switch your automations back on.

New keys in the report after an upgrade raise a repair as well, see [Reporting an unsupported property](#reporting-an-unsupported-property).

---

<a id="several-batteries"></a>

## 🔋 Several batteries

*Since v1.7.0.* A **battery cluster** lets up to six batteries (v1.7.3; v1.7.2 four; until v1.7.1 three, one per phase) hold the grid of the whole connection at zero together. Several may share a phase: the cluster regulates the total the meter measures, and the phase is a label. The load per phase or group is not watched — four 800 W batteries on one phase put 3.2 kW on it; whether that fits is up to the installation. One battery is primary and runs the loop described below, unchanged; the others are secondary and hold a fixed limit that the cluster sets at most every 30 seconds. Below 300 W of demand the primary works alone. Add it under *Add integration → Zendure RestAPI → Battery cluster*; the batteries become its sub-entries.

Everything about it — setting up, how it regulates, its entities, its status and its limits — is in its own guide: **[docs/cluster.md](./docs/cluster.md)**.

*v1.7.1.* A **Virtual cluster** shows what a cluster would do in your house without a second battery: up to three copies of one of your batteries under a cluster of their own, steering on a virtual P1 meter — a device of its own: the house load times a *Load factor*, minus what the copies deliver. Each copy runs this integration's own controller on a model of the device, with the real battery's tuning. Nothing is written to the real battery and it is never `blocked`; the test costs only computing power. Add it under *Add integration → Zendure RestAPI → Virtual cluster (simulated)*. Guide: **[docs/virtual_cluster.md](./docs/virtual_cluster.md)**.

The cluster gets the dashboard **Zendure Cluster** (`/zendure-cluster/zendure-cluster`; named *Cluster* until v1.8.9, a *Rebuild dashboard* gives it the new name, a name you chose yourself stays): a *Cluster* tab in the layout of the battery dashboard (v1.7.2) — tiles, one status text, gauges, the distribution over primary and secondaries and the group's settings as sliders — then *Price Control* when the cluster has its own, *History* with the group over 30 minutes to 30 days (v1.8.7), and a tab per battery like the first page of the battery dashboard. The Virtual cluster gets a dashboard of its own, **Virtual Cluster** (`/virtual-cluster/virtual-cluster`, v1.7.3), with a tab per copy (*Virtual copy 1, 2, 3*) and none for the real battery, which keeps its own. The tabs carry an icon, numbered for the batteries and copies. Each is made once; after a change in the group a notification offers *Rebuild dashboard*, which touches only that kind's dashboard. Two sample files show both dashboards as the integration builds them, with the default entity ids and each with its *Price Control* tab. The chart of today and tomorrow is on the *Price Control* tab; a cluster without one has it on top of *History* (v1.8.7): `dashboard/battery_cluster.yaml` for a battery cluster of one SolarFlow 3000 Mix AC+ (since v1.8.0) and `dashboard/virtual_cluster.yaml` (since v1.7.4) for three copies. A reference of the layout, or to paste into the raw configuration editor by hand; `scripts/build_dashboard_yaml.py` generates them with the integration's own code.

<a id="how-the-controller-works"></a>

## 🧠 How the controller works

The strategy is a single `select` entity, `Operation mode`:

| Mode | Behaviour |
|---|---|
| `standby` | Hands off. Reads and reports, writes nothing |
| `manual` | Follows the `Manual power` number; its sign picks charge or discharge |
| `smart_matching` | Tracks the grid meter towards zero exchange, both directions |
| `smart_charge_only` | Absorbs surplus only; never discharges |
| `smart_discharge_only` | Covers demand only; never charges |
| `quick_charge` | Charges at the configured maximum, ignoring the meter |
| `quick_discharge` | Discharges at the configured maximum, ignoring the meter |

The default is `standby`, so nothing moves until a mode is chosen deliberately.

### What the controller aims at

Two goals, weighed against each other. **The lowest bill:** hold the grid at zero, so nothing is spilled to the grid that the battery could have stored and nothing drawn from it that the battery could have delivered. **The lowest cost per kWh delivered:** a battery is an investment that wears with every relay switch, every turn and every watt lost in conversion, so the same hardware should deliver as many kWh as it can over its life. Exactly zero is not reachable: a control loop needs a deviation to act on, and a battery steered from outside sees a new limit only seconds after it was written. A short overshoot on a load step is therefore normal; what counts is the exchange that lasts. The controller follows a lasting demand at once and lets a short one pass, takes a lower limit at once and a higher one only after the demand has held, and keeps the converter ready between two demands instead of opening the relay. *Control cost* shows per day in money what was still left over.

### Two loops, because the two decisions have different tempos

Which mode applies and which direction runs changes on the scale of minutes. Following the house between those decisions is a per-second job. Run on the battery poll, a meter reporting every second would be read once every ten and nine samples would go in the bin.

**The mode loop** runs at the end of each battery refresh, so it always acts on readings from that same cycle. It owns everything that needs the device to be believed: mode, direction, when a direction may start, stop or reverse, SOC protection, and the ceilings.

**The trim loop** runs once per meter sample and may do exactly one thing — adjust the limit *within* the direction already running. It never starts a direction, never reverses one, and never overrules a mode. Reaching zero is its floor, not a reversal: the limit is released and the mode loop decides what happens next.

That restriction is the fix rather than a compromise. A 1700 W coffee machine was measured producing a swing of +1750, −1700, +1550, −1500 W across 80 seconds. Those reversals were not wrong decisions — by the time the mode loop looked, the grid genuinely had been at −1700 W for several seconds, and charging was the right answer to that reading. The fault was lateness, not logic, and a loop that trims every second never reaches the state where the reversal looks reasonable.

The two loops use the same equation in different forms:

```
mode loop (absolute):     target = (grid + battery − buffer) × factor
trim loop (incremental):  target = limit + (grid − buffer) × trim strength
```

They agree whenever the device is holding the limit it was given, and they fail differently when it is not. The absolute form needs a fresh battery reading, which only the mode loop has. The incremental form needs only the limit last written, which the controller knows exactly because it wrote it — but it would drift if the device silently failed to follow. Hence the pairing: the trim loop follows, and every battery poll resynchronises against measured truth.

A single timer running both would be the worst of the two: it would correct twice for one deviation at the fast rate, and poll the battery ten times more often than anything needs.

### Does the trim loop earn its place

Yes, and speeding the mode loop up is not an alternative. Simulated across the devices the measurements admit:

| | Wrong-way energy | Residual at constant load |
|---|---|---|
| Mode loop only, ten seconds | 37.1 Wh | 44 W, settled |
| Mode loop at one second, no trim loop | 35.1 Wh | **2103 W, ringing** |
| **Mode loop ten seconds plus trim loop** | **14.5 Wh** | **44 W, settled** |

The trim loop more than halves the error. Running the mode loop faster instead does not work: its absolute formula reads measured battery power, which lags the limit it was given, so at one second it re-derives a target from a device that has not caught up.

### One rule: never order the same watts twice

Every sample is a fresh **measurement**, but not a fresh **error**. Part of what it shows has already been ordered and is still on its way, so the loop keeps that amount and corrects only the remainder. See 1000 W too much with 800 W already on order, and it corrects 200.

That single piece of bookkeeping is what makes the loop device-independent. There is no dead time, response fraction, timeout or noise estimate anywhere in the controller, because it does not matter whether the device answers in one sample or in ten — the loop simply does not ask again for what it has already asked for.

The mode loop takes part in the same bookkeeping. It knows the outstanding amount exactly, because it has the measured battery power: whatever the new limit asks for beyond what the device is actually delivering is still on its way. Without that, the two loops order the same watts, which is measurable as a slow limit cycle of several hundred watts.

Two things remain, and neither describes the device:

**A threshold**, `Trim threshold`, default 40 W, with `Mode threshold` at 10 W for the other loop. Do not write a correction smaller than the house wanders by on its own, or the loop chases the household into a limit cycle — observed at a load of about 200 W as 19 writes a minute with the grid swinging between −106 and +122 W. The wander in a quiet house is roughly −30 to +20 W, which is where 40 comes from.

Both are settings rather than constants because the right value is a property of the house: the wander measured on this one varied between 4 and 146 W median over a single afternoon, a factor of thirty-five. Raising them is worth trying and easy to undo — see the notes under [v1.3.0–v1.3.5](#v130v135--two-write-thresholds-you-can-set) for what was measured at 125 and 350 W, and why it is not the recommendation it first appeared to be.

**On a noisy meter the threshold follows the noise** (v1.8.4). Some meters jump by a hundred watts or more from one reading to the next while the house does not change. Below that, every reading looks like an error, and the battery chases the noise with a write almost every second. The trim loop therefore keeps the median step of the meter over its last 300 readings and ignores a correction smaller than twice that step; `Trim threshold` stays the floor, and a higher value you set yourself always wins. A quiet meter, a step of a few watts, keeps 40 W; a meter with steps of about 90 W gets about 180 W. The controller status shows both as attributes: `meter_noise_w`, the median step, and `trim_threshold_w`, the threshold in use. A change of meter starts the count again. The mode loop and starting are not affected.

**Advice for `Mode threshold`** (v1.8.7). From the same readings the controller status shows `mode_threshold_advice_w`: the upper quartile of the meter's step per reading, rounded up to 5 W and never under the default 10 W. It is advice only; the setting stays yours. A quiet meter shows 10 W.

**A gain**, `Trim strength`, default 80%. Below 100 for the reason any feedback loop is: the bookkeeping removes double-counting, not the meter's own delay.

That setting kept its name and its entity id through the rewrite, but its meaning changed: it used to be 80% of the *deviation*, applied upward only, with downward corrections always at full strength. It is now 80% of the *remaining* error — remaining after subtracting what is already on order — in both directions. The asymmetry is gone because the bookkeeping makes it unnecessary: a downward correction can no more be ordered twice than an upward one. The id was left alone deliberately; renaming it would break every dashboard and template that references it, and this integration has been bitten by that before.

### Why the device is not modelled

Measured in manual mode, where no controller is in the loop, the device gave no consistent rate: 750, 820, 1083 and 1500 W per second across six steps, with a dead time of nought to one sample. Four separate attempts to pin that down to a number were wrong, each derived from a single interval. A real load step — a 2330 W boiling-water tap, with nothing written at all — arrives in a single sample, so the meter passes a sharp edge cleanly and the spread belongs to the device.

Simulated against the real integration code across the range those measurements admit — dead time nought to one sample, 700 W/s to instant, meter one to two samples behind — the loop settles within 44 W on every one. Widened well past what was measured, to three samples of dead time and 400 W/s, one corner degrades to a slow 727 W cycle; that is outside anything the hardware has shown.

### Faults stop the battery

A closed loop with no feedback is worse than no loop. When the meter cannot be believed, both limits are written to zero and the controller reports itself blocked. That covers a missing meter, a coordinator that has stopped updating, a reading older than `METER_MAX_AGE`, a missing or non-numeric value, and a reading beyond the grid connection's capacity.

That last bound is the connection, not the battery. This meter reads the whole house: an inverter ceiling of 3.6 kW would be quite wrong here, since the installation's own measurements record an evening peak of 4384 W from an oven and a dryer together and a boiling-water tap alone draws 2330 W. 3×25 A at 230 V is 17.25 kW, and nothing past that can be real. The check earns its place because scale and sign errors are a live risk on this API — six of them were found in the zenSDK documentation for this device alone.

### When the connection drops

This integration steers the battery over your local network. If the Wi-Fi to the battery or Home Assistant itself goes away, the battery keeps the last limit it was given and runs on without control: in a smart mode usually at a modest power, in `quick_charge` or `quick_discharge` at full power, to or from the grid if the house does not take it. It stops only at its own *Lower SOC limit* or *Upper SOC limit*, kept in the device, or when the connection is back; then the integration takes over again. Keep the Wi-Fi to the battery reliable, and do not leave a quick mode running unattended where an outage would cost you.

**The log shows "Error fetching zendure_restapi_coordinator data: timeout …" or "connection failed …", followed by "Zendure device … restarted (messageId, unreachable for 18 s)". Is something wrong?** Usually not. The battery, or a Zendure meter, did not answer for a moment. Home Assistant logs the first failed poll of an integration as an error; when the device answers again with its message counter started from the beginning, it has restarted, and the integration logs that as a warning with the limits it came back with. A gap of seconds up to a minute or two, about once a day, is normal for these devices: a Wi-Fi reconnect, a restart of the device itself or a firmware update. A restart does not change how the integration steers: in a controlling mode it sets its own limit again on the next cycle; for standby see [What happens with a Zendure firmware upgrade](#what-happens-with-a-zendure-firmware-upgrade). The diagnostics download lists every restart under `restarts`. Look further when it happens several times a day or lasts for minutes: give the battery a fixed address in your router (a DHCP reservation), check the Wi-Fi signal at the battery, and check in the Zendure app whether a firmware update ran at that time.

### Standby stops the battery, once

Selecting `standby` sends one command and then goes quiet:

```json
{"inputLimit": 0, "outputLimit": 0, "smartMode": 0}
```

The limits go to zero whether or not this controller set them — selecting standby should stop the battery, not hand it over. `smartMode` goes back to 0 in the same breath, because the smart modes force it to 1 to keep their frequent limit writes out of flash and the device will not drop to its low-power state while that flag is set. See [Standby draw](#known-limitations).

**Once, and only once.** A zero is still a command, and repeating it every poll would do harm: on a device running its own energy manager the manager sets its limit back a second later, the integration overwrites it on the next poll, and the two produce a square wave in grid power at the polling interval. After the command the controller is passive again, and a limit that appears afterwards is left alone.

**Not at startup** (v1.6.10). When standby is already the chosen mode as Home Assistant starts or the entry reloads, nothing is written: a battery that is only watched, or whose limits were set by hand, keeps them. The command goes out when you switch into standby from another mode, or choose standby again (also from an automation, for instance one that sets standby when Home Assistant starts). One exception: if this integration wrote a limit earlier in the same Home Assistant session and has not stopped it yet (a reload right after a smart mode ran), the command is still sent once, so the battery is not left charging or discharging at a limit nothing controls anymore.

That is also what keeps the `writer` column in the trace meaningful: outside that one command, every limit change in `standby` came from somewhere else. A change across a device restart reads `restart` (v1.6.8): those are the limits the battery kept in flash, see [What happens with a Zendure firmware upgrade](#what-happens-with-a-zendure-firmware-upgrade).

**Choosing standby again sends the command again** (v1.6.8). It skips what the battery already holds, so it writes nothing when nothing is wrong.

**A limit left behind in standby** (v1.8.7). In standby this integration sets no limits of its own: switching to standby sends one stop, and a start of Home Assistant in standby writes nothing at all. So a limit that another automation, the Zendure app, a manager on the device or another Home Assistant leaves behind keeps the battery running. When a limit above zero that this integration did not write is still there after five minutes, a repair appears under *Settings → Repairs*: *… keeps a limit in standby*. The repair explains where the limit comes from and writes nothing: to stop the battery, choose standby again or another operation mode yourself. Its button sends nothing to the battery and only hides the repair for as long as the battery stays in standby on that Home Assistant, after a restart too; leaving standby ends the ignore, so a limit left behind later is reported again. A restart holding a limit has a repair of its own. If the limit comes back, something else is steering: see *Second controller* above. A second Home Assistant on the same battery, such as a test installation next to your own, counts as something else: there, use the button to hide the repair and leave the battery to the other one.

**A limit this integration wrote is stopped even if the report does not show it yet** (v1.7.0; v1.6.10 on the stable line). The report can lag behind a write. If you switch to standby right after the integration wrote a limit, the last report may still read 0; skipping the command as a no-op would leave the battery running at that limit while the status reads *passive*. When this integration wrote a limit, the command is therefore sent in full (both limits and `smartMode`), whatever the last report shows. A battery this integration wrote nothing to is still left alone when it already rests.

### The smart control loop

```
charging:    target = clamp( (-grid - battery + charge_buffer)    * factor , floor , max )
discharging: target = clamp( ( grid + battery - discharge_buffer) * factor , floor , max )
```

Four details do the real work.

**The first step is undershot** (factor 0.75 rather than 1.00). The device's actual response is not yet known, so committing the full correction invites overshoot. Once the direction holds, the mode loop balances at 1.00 and hands the direction to the trim loop.

**Direction is read from the device, not from memory.** The controller's own record is empty after a restart, a reload or a mode switch, while the device carries on with the limit it was last given. Deriving direction from which limit is non-zero avoids waiting for an idle state that cannot arrive.

**Start thresholds gate starting, not continuing.** A direction already running keeps being balanced whatever the grid does, so it winds down to zero when the load disappears. A direction the mode forbids is cleared and released.

**Idle means a direction change is safe, not that no direction is running.** A limit of 30 W sits inside the deadband while the device is still charging, so the running direction is only considered over when the device reports both limits at zero. Such a direction is still balanced, and still stops at its [stop limit](#stopping-at-low-demand): a battery delivering 40 W against a 50 W limit stops after *Stop after* (v1.7.4).

**Idle is decided by what is commanded**, not by measured power. An inverter draws its own standby power continuously — a 3000 Mix AC+ idles at 29 to 36 W depending on Backup mode, and only reaches a few watts with both that setting and the flag clear — so the pack never reads zero. Both limits at zero means a direction change is safe regardless.

### Buffers and thresholds

Both buffers mean the same thing: how many watts of grid **import** to aim for. The default is 5 W on each side, so the loop settles just on the consuming side of zero. That is deliberate — overshooting into import wastes the difference between the import tariff and the value of the stored energy, while undershooting into export gives away energy worth the import tariff for the [export price](#net-metering-and-the-export-price), often a third of it or less once net metering ends.

Both start thresholds are a distance from zero, expressed as a positive number of watts. Which side of zero they sit on is in the name: `Start discharging at import` counts import, `Start charging at export` counts export.

Keep each start threshold further from zero than its buffer, or the direction never starts.

**All buffers, thresholds and waiting times together** (v1.8.4), with what each one holds back:

| Setting | Default | What it holds back |
|---|---|---|
| `Discharge buffer`, `Charge buffer` | 5 W | the aim of the loop: this much import, so it settles just on the consuming side of zero |
| `Start discharging at import`, `Start charging at export` | 5 W | a start on a few watts of import or export |
| `Stop discharging below`, `Stop charging below` | 50 W | running at a power where the battery mostly feeds its own converter ([Stopping at low demand](#stopping-at-low-demand)) |
| `Start after` | 30 s | a start on a peak shorter than this (a kettle, a toaster) |
| `Stop after` | 30 s | a stop on a dip shorter than this |
| `Keep converter ready` | on | the relay opening when there is nothing to do: a direction holds 30 W instead, and turns at those 30 W when the turn pays ([Keep converter ready](#keep-converter-ready)); off, the stop rule above applies |
| `Raise after` | 15 s | a running discharge going up for a peak shorter than this ([Raise after](#raise-after)); with Price Control 15 s with net metering, 60 s without, set when *Net metering* is switched (v1.9.8) |
| `Soft start after` | 10 s | a start from standstill without a jump before this; never longer than `Start after`, 0 = every start waits `Start after` |
| `Soft start above` | 100 W | the soft start for a demand that dipped under this during the wait: a small surplus waits `Start after` |
| `Direction change delay` | 10 s | reversing at once: the limit is cleared and this many seconds pass before the other direction is written |
| `Mode threshold` | 10 W | a write of the mode loop smaller than this |
| `Trim threshold` | 40 W, or twice the meter's noise | a write of the trim loop smaller than this ([the threshold](#one-rule-never-order-the-same-watts-twice)) |

### Minimum power

`Min charge power` and `Min discharge power` raise the target above what the meter asks for, in every smart mode. Both default to 0, which disables the floor.

With a 150 W charge floor and 100 W of surplus, the device charges 150 W: 100 from the surplus, 50 bought from the grid. That is the point — the energy is cheap now and worth more later. Note that zero-on-the-meter only holds while both floors are at 0.

The two directions are not symmetric in value. Overcharging is compared against the future import tariff, the full retail price; overdischarging exports at the [export price](#net-metering-and-the-export-price). Setting the charge floor is usually worthwhile, setting the discharge floor rarely is.

### Keep converter ready

While a smart mode steers, a battery with nothing to do holds 30 W instead of stopping, and turns between charging and discharging at those 30 W (v1.9.5). With both limits at 0 W the relay of a 3000 W battery opens and the next start takes 5 to 6 s; at 30 W it stays closed, also across a turn, and the battery answers in 2 to 3 s. A turn comes once the grid has asked for the other direction past its start threshold long enough (v1.9.7): to charging for 3 s, to discharging for `Raise after` (15 s by default, at least 3 s), as long as discharging would wait to go up anyway. A short peak while charging is therefore left to the grid and charging goes on; a demand that lasts gets the battery at once after the turn. Within 6 s after the battery lowers its discharge limit by 200 W or more, export is its own ramp-down (it follows a lower limit only after 2 to 3 s) and starts no turn to charging. The first turn within 30 s after a smart mode begins waits 3 s either way: entering a mode is no peak. From the floor charging goes up at once. The floor costs some 20 to 45 W of conversion loss while nothing else is asked; against it stand the relay switches and the waits it saves. The relay still opens when the battery is full or empty, or when a mode sets both limits to 0; a change between a smart mode and a quick mode turns the direction with the relay closed. Switch *Keep converter ready* off for the stop rule below, for a battery whose converter does not hold such a small limit. **In a battery cluster and a Virtual cluster** (v1.9.9) the switch is the cluster's: the primary holds the floor and turns at it as described here, the secondaries go to 0 W without an order, so the group pays the floor's loss once; when the cluster lowers a secondary's discharge by 200 W or more, the primary does not turn to charging on the export of the next 6 s. Until v1.9.8 a cluster steered without the floor ([docs/cluster.md](docs/cluster.md)).

### Looked at and left out

Two ideas for the converter at the floor were worked out, replayed on the recorded days and left out, because they gave too little in return (v1.9.8).

**Letting go of the floor after a while.** A direction that holds the floor with nothing to do loses some 40 W discharging and 18 W charging; ending it costs a relay close later, plus the import while the next start waits. At € 0.35 per kWh and the default *Relay cost* of € 0.005, letting go pays only after some 20 minutes discharging and 50 minutes charging, or about twice that counting the start. On every recorded day the longest stretch without work at the floor was under a quarter of an hour, so the rule never acted; a shorter limit gave more cold starts and a slightly higher cost. The floor stays until there is work again, or until the battery is full or empty.

**Holding the floor when the battery is full.** At full the device itself closes the charging side and opens the relay, also in `smart_matching`, and the next demand starts cold. A discharge limit of 30 W would keep the relay closed, but costs some 40 W of loss and sends 30 W to the grid. That pays only for a full spell shorter than about 20 minutes; a sunny afternoon at full costs more than the one cold start it saves. The relay is left to open at full.

Earlier in the series, before the rules above were settled, five more were worked out and replayed on the same recorded days, and left out:

- **Filtering the demand** over 15 or 30 s before following it. It gained nothing: the timers already keep a short peak out, and a filter only made every real change late.
- **Following the lower edge in both directions.** Charging from a surplus pays at once, so holding it back only lost energy to the grid; it also tripled the relay closes. Only the discharging side kept the lower edge, which is `Raise after` ([per regime](#raise-after)).
- **Net zero per quarter of an hour**, settling the energy of each quarter instead of the moment. With net metering it was the cheapest of all, by about 0.3 %; without it about 8 % dearer, because making up for an import earlier in the quarter sends battery energy to the grid, where it is sold cheap. Not worth a second way of steering for a few tenths of a percent today.
- **Waiting on the reported power** after the battery lowers its discharge limit, instead of a fixed 6 s, before a turn to charging. The battery reports every 10 s, too slow and too coarse for a window of a few seconds.
- **A longer wait for every turn**, charging included. Charging from a surplus would then start some 12 s later and export meanwhile; only the turn to discharging waits longer.

Three more were looked at for v1.9.10, next to holding the floor without a meter, and left out:

- **Taking over from the other meter with a fixed *Meter source*.** `auto` already falls back from the external reader to the Zendure meter. A fixed `zendure` or `external` is chosen to steer on one meter only, for a comparison or because the other is not trusted; switching it silently would mix two meters in one run. The floor bridges a short gap on the chosen meter instead.
- **Spotting a meter that hangs.** A meter can keep reporting its last value for a few seconds while the poll still succeeds. Comparing two meters would show it, but a steady house load looks the same, and two meters always differ a little; a check would raise false alarms for a gap of a few seconds.
- **No `quick_charge` just under full.** At full the device closes the charging side and opens the relay in any mode, so a smart mode at, say, 95 % saves no relay close; it only leaves the last percent to the sun instead of the grid. Whether the sun will fill the battery today is a question for the day plan with a solar forecast, not for a limit in the control. The same holds at the bottom: `quick_discharge` to empty sends the last kWh to the house at the dear price, which is the point of the band.

### Stopping at low demand

Why it waits on both sides, with pictures of always on, hysteresis and timers, how it avoids hunting after short peaks, and why two loops: [docs/low_demand.md](docs/low_demand.md).

`Stop charging below` and `Stop discharging below` (W, 0 to 500, default 50, 0 = off) and `Stop after` (s, 0 to 600, default 30) stop a running direction whose demand stays under its limit for that many seconds; `Start after` (s, 0 to 600, default 30, 0 = at once) lets a direction start only once the demand has stayed past its start threshold for that many seconds (v1.7.4). Without them a direction that has started keeps running at whatever the house asks, down to a few watts, until the flow changes direction; that is how most battery controls for Home Assistant work.

- **Demand** is the target before the maximum and the floor: what the battery needs to keep the grid at zero. The grid itself reads about zero while the battery runs and says nothing.
- **The stop** writes both limits to 0 in one request. The battery then rests: after two polls the controller hands back `smartMode`, and the inverter drops to its low-power state. Measured on a 3000 Mix AC+: about 5 W at rest, against about 37 W of conversion loss while discharging 145 W.
- **Starting** waits until the demand has stayed past the threshold for `Start after` seconds. The threshold is the larger of the start threshold and the stop limit plus a gap, always: a start below the stop limit would only stop again. The gap (v1.7.6) is a fifth of the stop limit, at least 20 W: 50 W stops, 70 W starts; 80 W stops, 100 W starts; 150 W stops, 180 W starts; 250 W stops, 300 W starts. In a battery cluster the gap is taken from the stop limit after it is capped at `Concentrate below`: 250 W with `Concentrate below` at 200 W stops below 200 W and starts above 240 W. Until v1.7.5 the start lay at the stop limit itself, and a load hovering just above it, 55 W on a 50 W limit, started the battery, fell under the limit and stopped it again after `Stop after`. With the stop limit at 0 there is no gap. That also holds after a restart of Home Assistant, a reload or a mode change, when the controller knows of no stop of its own. A peak shorter than `Start after` starts nothing and is covered by the grid. With `Start after` at 0 a direction starts at once once the demand is past that threshold; with the stop limits at 0 as well, exactly as before v1.7.4.
- **The floor** (`Min … power`) counts after the stop: under the stop limit the battery stops, between the stop limit and the floor the floor holds.
- **A running direction ends before the other starts** (v1.9.0). A battery that still runs a small limit, under the deadband of 60 W, is balanced like any running direction: its stop limit is checked, the trim loop stays on, and it ends the usual way, by the stop rule or after two mode cycles with nothing to do. The other direction starts after that, once the demand has asked for it for `Start after` seconds; the wait runs meanwhile. Until v1.8.9 a quiet direction gave way as soon as the grid asked 5 W the other way, to start logic that waited for the start threshold and left the small limit standing unbalanced: up to 12 minutes discharging 48 W into an exporting grid, or 7 minutes charging 31 to 48 W from an importing one.
- **Entering a smart mode** (v1.9.1). After a restart or a reload of Home Assistant, and when the Operation mode changes from standby, a quick mode, manual or follow, or from one smart mode to another, a demand that stands at that moment starts a battery at rest at once, without `Start after`: no peak has just begun, the demand was there already and nothing steered it. A demand that begins later in the mode waits `Start after` as always, and a direction still running at the switch ends first and the other one then waits, as any change of direction does. A planner or energy manager that switches to a smart mode gets the battery moving at once instead of 30 s later.
- **Only a jump waits** (v1.9.2; the window and the minimum as settings since v1.9.3). From standstill, a demand without a jump starts the battery after `Soft start after` (10 s by default) instead of `Start after`, provided it stayed at least `Soft start above` (100 W by default) on every reading of the wait: sunset, a fridge or a base load that grows is no peak, and waiting `Start after` for it only leaves it to the grid. A jump of 500 W or more within `Soft start after`, the way a kettle, a coffee machine or an oven begins, waits `Start after` as before. A small surplus of a cloudy afternoon, under `Soft start above`, waits `Start after` too: it would only start a run that stops again within a minute or two. A change from a direction that still runs always waits `Start after`. Never longer than `Start after`: with 2 s it is 2 s, with 0 at once. `Soft start after` at 0 turns the soft start off: every start waits `Start after`, as in v1.9.1; `Soft start after` 3 with `Soft start above` 0 is the fixed window of v1.9.2. Both settings take effect at once, without a restart. The status shows the time that applies, *discharge waits: demand … for 1 of 10 s* or *… of 30 s*, and after a stop of its own both times: *starts again above 70 W for 30 s, 10 s from 100 W without a jump*.
- **The timers:** `Start after` counts on every meter reading, whatever runs (v1.9.0): one reading that does not ask for that direction starts its time again, and a peak met while the battery runs the other way is counted under *Skipped peaks* with its real length. The start comes on the reading the time is over, not at the next poll: 30 s starts after 30 s, and with `Start after` at 0 the first reading past the threshold starts the battery. Until v1.8.9 it counted once per poll and only while nothing ran, so a start came 30 to 40 s after the demand began, and the start time of an earlier peak could stand for minutes and a single reading later start or reverse the battery at once. `Stop after` has the resolution of the poll interval (10 s by default): 25 s works as 30 s.
- **Only the smart modes.** Manual, quick, standby and Price Control's day plan ignore it.
- **In a battery cluster** the primary stops, and only while it works alone: the limit is capped at `Concentrate below`, and with `Concentrate below` at 0 there is no stop.
- **On by default, on a battery and on a cluster alike:** 50 W charging and discharging, `Stop after` and `Start after` 30 s (on a cluster each 10 to 120 s, like `Redistribute every`). Under 50 W less than two thirds of what leaves the pack reaches the house (a fixed loss of about 33 W), and 50 W lies under the base load of nearly every house, so a day plan that covers the base load is not in the way. Charging has a larger fixed part, about 44 W: at 50 W AC about 8 % reaches the pack, at 80 W about 41 %, at 100 W about 53 %. On a fixed-price contract with feed-in costs exporting earns next to nothing, so even 8 % is worth storing. On a dynamic contract from 2027 a kWh charged at 80 W is worth about as much later (41 % × ~80 % discharge × the import price) as exporting it now; below that exporting is better, so set *Stop charging below* to 80 W there. The controller itself steers on AC watts at the plug and adds no loss of its own: the limits are where the loss is taken into account. 30 s lets peaks of about 10 s pass to the grid with room to spare. A cluster at low demand is its primary alone, so it stops as a battery does. A new cluster does not take the values from its first battery.

**What it gains, and when.** On a quiet night with 120 to 150 W of base load, stopping below 150 W keeps about 0.2 kWh in the battery that would otherwise go to conversion loss, and the house takes its 145 W from the grid instead. That is only worth it when the energy kept is used later at a higher power, before the battery is full again; when the battery fills up anyway, or the grid is dearer now than later, running on is better. Charging at 100 W stores only about 55 %: with net metering stopping is the better choice, without it exporting earns too little to say so in general. Hence 50 W by default: it stops the moments that cost in every season, and leaves the base load to the battery or to a day plan. To rest through a quiet night, set the limit just above the base load.

**Choosing the values.** Look at the house load on a quiet night. A limit below the base load never acts; one just above it stops for most of the night, and the battery starts again only above the limit plus the gap: with 150 W only above 180 W, so a base load of 120–150 W stays on the grid until the demand has been above 180 W for `Start after`. Keep `Start after` above the length of the peaks the house makes. A boiling-water tap that reheats at 2.2 kW for 9 to 10 s, every 7 to 30 minutes, is the typical case: from stand-still the battery needs 6 to 15 s before it delivers, so the peak is over before it helps, and every start for it is a wasted cycle. With a 10 s timer such peaks gave 19 stops in a night, with 30 s 4, with 60 s 3.

**Hysteresis is the same settings with both timers at 0:** stop below 80 W, start at 120 W. Inside the band the battery keeps whatever state it has. That works in a house without short peaks; with them, every peak starts the battery once the band sits above the base load, and a band below the base load never stops at night. A level and a time are both needed: the level says how little is too little, the time says how short is too short.

**Everything at 0** is how it worked before v1.7.4: the battery never switches, follows short peaks about 1 s late at a good efficiency, but covers the base load all night at its worst efficiency. With net metering, standby is the better choice for those hours; without it, let a day plan decide.

#### After a short peak

*Since v1.7.5.* When a short peak ends, the battery is still delivering what the peak asked for and takes a few seconds to come down; the grid shows that as export, while the battery power the integration reads lags the device by a sample. Grid + battery − buffer then comes out below zero although the house still takes its base load. Until v1.7.4 that took the limit to 0: the direction ended, and the next base load waited `Start after` before a new start — measured on a Virtual cluster after about one boiling-water peak in four, each time some 30 s of base load from the grid and an extra start. Now a running direction is ended only by two mode cycles in a row with nothing to do, or by the stop rule; the first such cycle keeps 30 W running, and the trim loop never takes a running limit to 0. When the surplus is real (the sun comes out), the change to charging follows one mode cycle later.

#### Raise after

*Since v1.8.3.* `Start after` holds a start from standstill; a battery that already discharges used to follow every peak at once. It arrives a few seconds late, and when a short peak ends it still delivers the peak and exports it while it comes down: measured on a 3000 Mix AC+ with a 2.2 kW boiling-water tap of about 10 s at a base load of 145 W, about 3 Wh from the grid and 2.7 Wh back to the grid per peak, and seven writes. With net metering that export is a wash; without it, every exported watt-hour is battery energy sold at the export price.

`Raise after` (s, 0 to 120, default 15, 0 = at once) holds such a rise. A running discharge goes up for a demand more than a margin above its running limit only once that demand has lasted `Raise after` seconds; the margin is a fifth of the limit, at least 100 W. Lower goes at once, and so does a small rise within the margin, so the base load is still followed closely. A short peak is left to the grid and counted under *Skipped peaks* as *while running*; an oven or a hob that stays is followed after 15 s, at once at that moment. Charging is not held: a sunny spell is taken in at once. Both loops hold, the trim loop as well as the mode cycle; the status reads *discharge holds at … W: demand higher for x of y s*.

![Raise after on a running battery](./images/control_raise_after.png)

**Per regime (v1.9.8).** With net metering an exported kWh earns the import price, so a battery that follows a peak and exports while it comes down loses nothing; without it, that export is sold for far less than the import it replaced. Price Control therefore writes `Raise after` of the battery or cluster it steers when *Net metering* is switched: 15 s with net metering, 60 s without, and once on the first start of v1.9.8. The value shows in `Raise after` and can be changed by hand; it is written again at the next switch only. Without Price Control the setting stays as it is. Replayed on the recorded days, 60 s instead of 15 s gave about half the turns and a lower cost in both regimes, most without net metering. The turn from charging to discharging at the floor waits as long ([Keep converter ready](#keep-converter-ready)).

*Followed peaks* counts what is left: a rise of at least 500 W of a running discharge that comes back within 60 s, with the energy the grid gave and took meanwhile. The 500 W is also the floor for a held rise to count under *Skipped peaks*: a fridge starting on a low base load is held like any rise above the margin, but it is no peak, and a noisy meter that jumps 100 to 200 W between samples is none either. With `Raise after` at 0 it shows how many peaks the battery chases and what they export; with 15 s it should stay near zero.

A replay of three recordings of measured house load on the controller itself, with the response of a 3000 Mix AC+ as the trace shows it (a limit written while the battery runs lands after about 4 s, then in one step): an afternoon and evening with 19 peaks (3.4 h), and two nights with 35 and 50 peaks (13 and 15 h):

| Recording | Import | Export | Writes | Battery out | Cost, export at ⅓ of import |
|---|---|---|---|---|---|
| afternoon and evening, 3.4 h, 19 peaks | 100 → 172 Wh | 78 → 25 Wh | 1,157 → 1,006 | 828 → 703 Wh | −4.0 % |
| night, 13 h, 35 peaks | 186 → 310 Wh | 130 → 38 Wh | 1,655 → 1,358 | 2,437 → 2,221 Wh | −2.4 % |
| night, 15 h, 50 peaks | 250 → 467 Wh | 189 → 64 Wh | 1,456 → 1,069 | 3,416 → 3,074 Wh | −2.3 % |

Each figure reads `Raise after` 0 (as before) → 15 s.

The export of the peaks is two thirds gone and there are 13 to 27 % fewer writes; the peaks themselves now come from the grid, and the battery keeps that energy for later. With net metering the two cost the same; with an export price of a third of the import price the hold is 2 to 4 % cheaper. The replay of `Raise after` 0 matches what the meter recorded per peak (2.7 Wh in, 2.9 Wh out, 7 writes). Set `Raise after` to 0 to follow every peak as before. A battery cluster and a Virtual cluster have a *Raise after* of their own (15 s by default), which every battery taking part follows, the copies of a Virtual cluster included, as with *Start after*; the cluster status adds up the skipped and followed peaks of its batteries.

### Reversing direction

`Direction change delay` pauses between opposite directions: the current limit is cleared, the configured number of seconds elapses, then the new direction is written. It defaults to 10 seconds, matching the default polling interval; set it to 0 to reverse immediately.

**Measured on a 3000 Mix AC+: a reversal costs nothing an ordinary step does not.** Eleven commands in `manual` with PV and the largest intermittent load switched off, scored on the P1 meter because the battery reading lags 5 to 10 s. Three reversals against eight same-direction steps of equal amplitude: dead time 1 to 5 s against 1 to 6 s, and not one sample resting near zero on the way through. The largest — 2000 W charge to 2000 W discharge in a single command, 4000 W across zero — had the shortest dead time of the run at 1 second. On this hardware the setting belongs at 0. Other inverters may differ, which is why it is a setting.

The smart modes already wind a direction down before starting the other one, but `quick_charge`, `quick_discharge` and `manual` write their target straight away — so a mode switch could take several kilowatts from full charge to full discharge inside one cycle. A 3000 Mix AC+ handles that; an older or smaller inverter may not.

The pause is timed rather than counted in polls, and the clock starts when the opposite limit is actually cleared rather than when the mode changed, so it cannot elapse while the old direction is still running. A pause already under way outranks the device state — clearing the limits is the first thing it does, and reading the resulting "no direction" as nothing to reverse from would end the pause on the next cycle. Controller status shows `reversing` with the seconds remaining.

At a polling interval coarser than the delay the pause lasts one full cycle: it is never shorter than configured, only longer.

### Safety

If the meter stops reporting, both limits go to zero — a closed loop without feedback is worse than no loop.

At the device's own SOC bounds the smart modes respect the direction the device has closed: at `upper_limit` charging is not opened, at `lower_limit` discharging is not, and a direction already running is cleared once. The other direction stays open, as it does on the device. Before v1.5.4 the loop kept ordering into a battery that accepted nothing — at 100 % 59 trim writes in a quarter of an hour, at 5 % a discharge limit averaging 1,353 W with nothing flowing — and the status read "within 10 W". `quick` and `manual` keep their order, which is the operator's, and the status adds that the device refuses it. A missing or unreadable `socLimit` counts as no bound.

Below the lower SOC bound the battery is charged back regardless of strategy, except in `manual` and `quick_discharge` where the operator's intent is explicit; *SOC protection* `off` switches it off.

#### Keeping distance from the SOC bounds

*Since v1.7.5.* A battery that reaches a bound stays away from it for 5 percentage points:

- **SOC protection charges to the lower bound + 5.** Below *minSoc* the battery charges at full power until *minSoc* + 5 (15 % with a lower bound of 10 %), not just back to the bound. Stopping at the bound itself left the battery on the edge, where the next discharge took it under again. Only in a smart mode, as before: not in `standby`, `manual` or `quick_discharge`. In a battery cluster only once every battery is under its bound, see [SOC protection: when and at what price](#soc-protection-when-and-at-what-price).
- **Empty stays empty until the lower bound + 5.** Once the device reports *lower limit*, the smart modes discharge again only from *minSoc* + 5. The device itself reopens discharging one point above its bound: at 11 % the battery discharged a few hundred watts, was back at 10 % within a minute, closed, and charged a little from the grid by itself — every few seconds *Discharging / Standby / Charging* in the Zendure app, and the grid swinging between export and import. Charging stays open all the time.
- **Full stays full until the upper bound − 5.** Likewise, after *upper limit* the smart modes charge again only from *socSet* − 5 (95 % with an upper bound of 100 %). Discharging stays open. The cost: up to 5 % of the capacity that a little more sun could have filled goes to the grid instead.
- **In a battery cluster** a battery held empty or full counts as such for the distribution: it gets no discharging or charging share until it is past the margin.
- **The status says where it opens again:** `discharging blocked: battery empty (lower limit), discharges again from 15 %`.
- **The device's own protection is left alone.** At its lower bound the device may set a small charge limit itself (about 27 W measured on a SolarFlow 800 Plus) to charge from the grid. A battery held at 0 no longer writes 0 over that every cycle, and such a 0 does not count as a *lost write*. A limit of that size the integration wrote itself is not the device's: that one goes to 0 (v1.8.7).
- **What does not change:** `quick_*` and `manual` keep the operator's order at a bound, as before; an automation or planner that steers with those modes keeps its own limits. The 5 points are fixed.

#### SOC protection: when and at what price

*Since v1.7.6.* Below *minSoc* SOC protection charges from the grid. *SOC protection* is a select since v1.7.6, on a battery and on a cluster; until v1.7.5 it was a switch on a battery only.

> **In short:** a battery that drops 2 points under its *minSoc* is charged from the grid to its *minSoc* + 5 (since v1.8.6; one point under is the device's own drop at rest and is left alone). `direct` does that at once; `price_control` waits for the cheapest quarter within the next 6 hours, or under the *Fixed tariff* for the sun, unless there are no prices or the battery drops 3 points under *minSoc*. In a cluster this happens only once every battery is that far down. `off` leaves it to the device; with a planner of your own that charges the battery itself, `off` is the setting to use.

**A battery on its own.** *SOC protection* (`select.…_soc_protection`) offers:

- **`off`**: never charges from under *minSoc*; the device guards its own bound. The switch when off.
- **Why 2 points under, not 1** (v1.8.6): the device closes discharging at *minSoc* itself, and at rest it then reports one point lower within the hour and stays there — seen on a 3000 Mix AC+ for twelve hours without falling further. Charging from there bought energy from the grid only to discharge it again, often in the expensive evening. Until v1.8.5 protection started at one point under.
- **`direct`** (default): charges as soon as the battery is 2 points under *minSoc*, at full power, to *minSoc* + 5. The switch when on, as in v1.7.5.
- **`price_control`**: waits for the cheapest period within 6 hours of the moment the battery fell 2 points under *minSoc*, from the price list of this battery's [Price control](#price-control) — whether or not Price control steers the Operation mode. One period is enough: from just under the bound to 5 points above it takes a few minutes at full power. Once it charges, it carries on to *minSoc* + 5 whatever the price. While it waits, the device keeps the battery from discharging and the smart modes still charge it from surplus; the *Controller status* carries `soc_protection_waits` (`SOC 9% under the floor 10%: charges at 03:15, 0.21 per kWh (now 0.34)`).
- **Under the *Fixed tariff*** (since v1.8.2) every quarter costs the same, so `price_control` waits for the sun instead of a price: by day it charges from solar surplus and only from the grid at the end of the day (sunset plus its offset), or after the 6 hours if that comes first; under *minSoc* at night it first waits for the day (sunrise plus its offset) if that comes within the 6 hours. The status reads `SOC 4% under the floor 5%: charges from solar, from the grid at 15:09 at the latest`, or `waits for daylight at 08:32, …`.
- **Falls back to `direct`**, with the reason in the status, when there is no Price control or no price list, when the 6 hours are over, or when the battery sits 3 points or more under *minSoc* (2 until v1.8.5). A battery at its lower bound is a battery in need, not a trade.

**A battery cluster: when every battery is under its bound.** The cluster has a *SOC protection* select of its own, `off`, `direct` (default) or, since v1.8.1, `price_control`. While at least one battery still has charge, nothing changes: a battery under its bound gets no discharging share and is not charged from the grid, because it would take what the other discharges (measured in v1.7.0: 2,400 W from one battery into the other for 55 s). Once every battery taking part is 2 points or more under its *minSoc* (since v1.8.6), none discharges, and the cluster charges them all from the grid at full power, each to its own *minSoc* + 5; one that is there stands still until the last one is. The cluster status reads `protecting`, the batteries' status `protecting` with `cluster: every battery under its SOC floor`. Only in the smart modes: not in `standby` or the quick modes. With `price_control` the cluster waits for the cheapest period within 6 hours of the moment every battery was under its bound, from the price list of the cluster's own [Price control](#for-a-battery-cluster-or-a-virtual-cluster), and charges directly without one, after 6 hours, or once a battery sits 3 points or more under its bound — the same rules as for a single battery, including the wait for the sun under the *Fixed tariff*. While it waits, the cluster's *Status* carries `soc_protection_waits` (`every battery under its SOC floor: charges at 03:15, 0.21 per kWh (now 0.34)`) and the group runs as usual: no battery discharges, surplus still charges them. Once it charges it carries on to *minSoc* + 5 whatever the price, and the reason says why it charged (`cheapest price within 6 h: 0.21 per kWh`, or `direct: …`). Without SOC protection, all batteries empty means the house runs on the grid until the sun, `quick_charge` or a planner fills them, and the device's own small charge at its bound is all that happens. A Virtual cluster has the same select.

**From the switch to the select.** On updating, a switch that was on reads as `direct`, one that was off as `off`; nothing to set. The entity changes domain: `switch.…_soc_protection` is removed, `select.…_soc_protection` takes its place. An automation that switched it on or off now uses `select.select_option` with `off` or `direct`.

`smartMode` is set to RAM before writing limits, so frequent adjustments never reach flash. At a ten second interval that is tens of thousands of limit writes a year. `standby` hands it back on entry, because the device stays awake while it is set.

---

<a id="what-the-p1-meter-does-and-does-not-give-you"></a>

## 📡 What the P1 meter does and does not give you

The meter is the only feedback the control loop has, so it is worth being precise about what it can tell you. What follows was measured on a three-phase meter (`meterType` 3, `protocolType` 51) against a second, independent P1 reader on the same connection point through a splitter — so both saw the same electricity at the same instant. Roughly 1,300 paired samples at 0.36 s and 1.1 s intervals, in two runs, one with the controller in `standby` so nothing was steering the grid.

### What it gets right

**The reading is accurate.** Over 60 samples at rest, the two meters averaged −22.6 W and −18.6 W with a spread of 16.5 W on both. The 4 W gap is smaller than the sample-to-sample noise, so there is no measurable systematic error.

**The phase readings are consistent with the total.** `a_aprt_power + b_aprt_power + c_aprt_power` matches `total_power` to within 0.2 W on average. Single snapshots disagree by tens of watts because the fields are not sampled at the same instant, but there is no offset.

**The sign convention holds.** Positive is import, negative is export, confirmed against the reference meter across the full range from −1,700 W to +2,250 W.

**Fast to query.** Round trips average 23 ms with a worst case of 31 ms and no failures over 30 consecutive requests. The network is never the bottleneck.

### The refresh rate

**`total_power` updates roughly once per second**, in step with the meter's own P1 telegram. Sampled four times a second, each value repeats about three times before changing.

Polling faster than 1 s therefore returns the same number again. Below that there is nothing to gain, and the same holds for the reference meter — this is a property of the telegram, not of the device.

### The delay

**The meter lags a second reader by 0.4 to 1.1 seconds.** This is the finding that matters most for control, and it is consistent rather than occasional.

| Load step | Delay behind the reference |
|---|---|
| 2,234 W, rise | 1,111 ms |
| 1,414 W, rise | 740 ms |
| 1,900 W, rise | 389 ms |
| 2,250 W, rise | 0 ms |

That last one is not a contradiction: the step happened to coincide with a refresh. A single observation would have concluded the meters were equally fast, which is exactly what the first run did conclude before the other three were measured.

Cross-correlating every sample rather than only the steps confirms it independently. The best agreement between the meter and the reference is at a shift of one to two samples — 0.4 to 0.7 s — and it holds in both runs, so it is not an artefact of the controller acting on the grid.

Visible in the raw samples, where the meter holds a stale value for three cycles after a load appears:

```
T+0.000   reference 2234 W    meter  -69 W
T+0.376   reference 2234 W    meter  -69 W
T+0.742   reference 2234 W    meter  -69 W
T+1.111   reference 2179 W    meter 2179 W
```

**What this means in practice.** A control loop reading this meter is acting on a picture of the grid that is up to a second old. At a 10 s control interval that is a fraction of the cycle and hardly matters; at a 1 s interval it is the dominant source of error. It also sets a floor on how tightly any loop can hold the grid at zero, no matter how fast it writes.

### What it does not have

**No cumulative counters.** The meter reports instantaneous power only. Every sample taken between two polls is gone — poll at 10 s while the meter refreshes at 1 s and nine readings are discarded. A meter that counts loses nothing at any polling rate, because the difference between two readings still covers the whole interval.

**No import and export registers.** The smart meter's own `1.8.1`, `1.8.2`, `2.8.1` and `2.8.2` are in every P1 telegram, and the reference reader exposes all four. This meter exposes none of them, not even their net sum.

That matters more than it used to. Where import and export are settled separately — as they will be under some tariff regimes — the net figure hides what you are billed on. In one two-minute window the reference registers showed 5 Wh imported and 14 Wh exported: a net of −9 Wh concealing 19 Wh of actual exchange.

**No second endpoint.** `/properties/report` is all there is. `/properties/list`, `/device/info`, `/meter/report` and `/properties/get` all return 404, and a port scan finds only 80 open — no MQTT, no Modbus. There is no richer channel hiding behind another protocol.

### Suggestions for the device firmware

Each of these is something the hardware already has and the API does not expose. They are listed in the order they would help a control loop.

**Expose a timestamp for the reading itself.** The payload carries `timestamp` and `messageId`, but nothing that says when the underlying measurement was taken. A consumer cannot tell a fresh value from one repeated for the third time, and so cannot correct for the delay or detect a stalled telegram feed.

**Reduce the delay, or document it.** Up to a second of lag on a meter sold for closed-loop control is significant. If it is inherent to the design, saying so in the documentation would let integrators compensate rather than discover it by measurement.

**Expose the four energy registers.** `1.8.1`, `1.8.2`, `2.8.1`, `2.8.2` arrive in every telegram. Publishing them costs nothing and gives consumers an exact energy balance over any interval, independent of polling rate, plus the import/export split that billing increasingly requires.

**Report a serial number.** The device identifies itself only by `deviceId`. Home Assistant and comparable systems key device identity on a serial; without one, an integration must invent a fallback, and no writable entities can be offered safely.

**Document the units and conventions.** `a_aprt_power` is labelled apparent power but tracks real power in practice. `protocolType` 51 and `meterType` 3 are undocumented. A short table of fields, units and sign conventions would remove a class of integration errors entirely.

---

<a id="zensdk-and-this-integration"></a>

## 🧩 zenSDK and this integration

[Zendure/zenSDK](https://github.com/Zendure/zenSDK) is the protocol source: the local HTTP API and the property reference. Its property document was last changed on 17 February 2026, the repository on 27 March 2026. Its product list names eight devices; the SolarFlow 3000 Mix AC+ — the reference device here — and the 4000 Mix AC+, 800 Pro 2 and 4000 Mix Pro are not on it. This integration covers those models as well, and corrects the document where live hardware disagrees with it: see [Notes on correctness](#notes-on-correctness).

---

<a id="notes-on-correctness"></a>

## 🎯 Notes on correctness

The zenSDK document is wrong or incomplete in several places. Each correction below was found by comparing it against live hardware.

**Temperatures** are stored in tenths of a Kelvin: `(raw - 2731) / 10`.

**Pack voltage** (`totalVol`) is in centivolts despite the document listing whole volts. A raw 2688 is 26.88 V.

**SOC setpoints** (`socSet`, `minSoc`) are in tenths of a percent. The document's `minSoc` range of 0–50 is also wrong; a live sample read 800, meaning 80.0%.

**Pack current** (`batcur`) is a 16-bit two's complement value in deciampere. Read unsigned, every discharge becomes roughly 6500 A.

**`gridReverse`** value 2 forbids PV export and 1 allows it. The document offers no labels; reading 2 as `auto` would be permissive on a device that is actually blocking export.

**The key is `oldMode`,** not `OldMode` as documented.

Three independent checks confirm the voltage and current scales, across samples at very different power levels:

| Check | Sample 1 | Sample 2 |
|---|---|---|
| `totalVol` × `batcur` vs reported pack power | 26.88 V × 22.8 A = 613 W vs 612 W | 26.80 V × 1.7 A = 45.6 W vs 46 W |
| Cell voltage × 8 vs `totalVol` | 3.36 V × 8 = 26.88 V | 3.35 V × 8 = 26.80 V |

The cell-count agreement also identifies the pack as 8S LFP.

---

<a id="the-energy-dashboard"></a>

## ⚡ The Energy dashboard

The device publishes no cumulative counters, so kilowatt-hours are integrated here.

| Entity | Source | Feeds |
|---|---|---|
| Energy charged | `outputPackPower` | Home battery storage, energy in |
| Energy discharged | `packInputPower` | Home battery storage, energy out |
| PV energy | `solarInputPower` | Solar production, DC-connected panels only |
| Energy imported / exported | meter `total_power` | Grid consumption and return |

Integration is trapezoidal: each interval uses the average of the previous and current reading, which is exact for any linear ramp. Gaps beyond five minutes are skipped rather than bridged, and readings that are negative or above 20 kW are ignored. Totals persist across restarts and are never reset on reload — the Energy dashboard reads a drop as a meter replacement and would double-count.

All sources are AC-side fields, matching the side the meter is on. Conversion loss therefore stays visible as the gap between the grid figures and the battery figures rather than being absorbed into them.

**In short**, measured on a SolarFlow 3000 Mix AC+ with one internal pack; method and raw figures in the sections below:

| | Measured |
|---|---|
| [Charge efficiency](#the-charge-side-has-its-own-characteristic) at 3 kW, AC → cells | **95.2 %** |
| [Discharge losses](#separating-the-fixed-and-proportional-parts) | a fixed ~33 W plus 97.4 % conversion: 95 %+ at high power, 81–84 % at 100–200 W |
| [Usable capacity](#usable-capacity) | **8.8 kWh** at the cells; 9.3 kWh at the AC port for 0 → 100 % |
| [Idle draw](#known-limitations) | 29–36 W while awake; about 5 W once `standby` lets the device sleep (Backup mode `closed`) |
| [Zendure P1 meter delay](#the-delay) | 0.4–1.1 s behind a YouLess on the same port; repeats its previous value in 28 % of the seconds |

### Conversion efficiency

Two diagnostic sensors surface that loss. `Charge efficiency` is DC over AC, `Discharge efficiency` is AC over DC. Only packs in the matching state contribute.

The figure drops sharply at low power, because the converter's own consumption is nearly constant. How large that fixed part is depends on Backup mode — see [Standby draw](#known-limitations). On a 3000 Mix AC+ with `Backup mode = closed` it is around 33 W (a loss of 36–40 W at 30–190 W); with `economic` it is around 41 W.

Measured over eight uninterrupted hours at a stable discharge, 29,239 samples with `closed`:

| Band | AC delivered | DC from cells | Efficiency | Loss |
|---|---|---|---|---|
| 100–150 W | 596.3 Wh | 738.7 Wh | **80.7%** | 32 W |
| 150–200 W | 569.4 Wh | 681.0 Wh | **83.6%** | 31 W |

The loss is flat across that range, so the proportional term cannot be read from it. Round-trip over the lifetime counters was 80.8%.

#### Separating the fixed and proportional parts

A later run isolated the two. Rather than integrating over hours — which mixes in the sampling offset between the AC and cell readings — it takes **paired values that each held still for at least five seconds**, so both columns describe the same moment. Thirty-three such pairs, `closed`:

| AC | DC | Loss | Efficiency |
|---|---|---|---|
| 31 W | 68 W | 37 W | 45.6% |
| 94 W | 133 W | 39 W | 70.7% |
| 131 W | 170 W | 39 W | 77.1% |
| 152 W | 190 W | 38 W | 80.0% |
| 170 W | 208 W | 38 W | 81.7% |
| 190 W | 227 W | 37 W | 83.7% |

Least squares over all thirty-three:

```
P_DC = 1.027 × P_AC + 32.9
```

**A fixed term of 33 W and a marginal conversion of 97.4%.** Stronger than the fit: the loss itself sits between 36 and 40 W across the whole range, median 38. There is no poor efficiency at low power — there is one fixed cost that dominates when little is flowing.

That fixed loss is not a measurement error, and it cuts both ways: trickle-discharging is expensive, but so is leaving the converter awake with nothing to do. Whichever is worse depends on how long it sits idle — and on whether your tariff still nets import against export.

#### The charge side has its own characteristic

Three `quick_charge` windows at a fixed 3000 W limit, on two different days and across a state of charge from 26% to 99%:

| Duration | AC in | DC in | Loss | Efficiency |
|---|---|---|---|---|
| 24.6 min | 2999 W | 2856 W | 144 W | 95.2% |
| 14.3 min | 2999 W | 2853 W | 146 W | 95.1% |
| 18.6 min | 2980 W | 2837 W | 143 W | 95.2% |

The discharge fit above predicts about 100 W at this power; measured is 143 to 146 W, three times, with a spread of 3 W. **The discharge curve does not describe the charge side** — either the proportional term is larger there, or the fixed term is. Three points at one power level cannot separate the two.

### Usable capacity

The device publishes no capacity figure, so it is derived from charge windows: energy in against the change in state of charge.

| Window | Duration | SOC | AC in | Wh AC per point | Wh DC per point |
|---|---|---|---|---|---|
| 1 | 15.0 min | 22 → 30 | 750 Wh | 93.7 | 89.3 |
| 2 | 25.3 min | 30 → 39 | 764 Wh | 84.9 | 80.3 |
| 3 | 116.5 min | 39 → 99 | 5702 Wh | 95.0 | 90.4 |
| 4 | 352.8 min | 9 → 100 | 8436 Wh | 92.7 | 87.3 |

**Median 93.2 Wh AC per percentage point**, or 88.3 Wh on the cell side.

| | 3000 Mix AC+, one internal pack (`I8000`) |
|---|---|
| Usable capacity, cell side | **8.8 kWh** |
| Energy needed at the AC port for 0 → 100% | **9.3 kWh** |

Which of the two you want depends on the question. Planning purchases in metered kilowatt-hours needs the AC figure; sizing what the battery can deliver needs the cell figure. Eleven further discharge windows gave 86 to 88 Wh per point on the cell side, consistent with the table.

Short windows are unreliable here: window 2 spans nine points, where rounding of the whole-percent scale weighs heavily. The two long windows, 60 and 91 points, are the ones to trust.

<a id="measured-diagnostics"></a>


---

<a id="measured-diagnostics"></a>

## 📏 Measured diagnostics

The settings of price control are figures you type in once: a charge and a discharge efficiency, a wear cost. Since v1.6.3 the integration measures what the battery actually does while it runs, so those figures can be checked against the battery itself. Nothing here steers: compare, and adjust the settings yourself.

The sensors sit on the battery device as diagnostics; *Realized margin* sits on the Price Control device. The dashboard shows them on the *History* view, below the charts; the counters, response time, tracking error and margin with their trend, the efficiencies, usable capacity and standby draw as a value only (v1.8.8). They survive a restart, and the diagnostics download carries them with the blocks and cycles they rest on.

| Sensor | What it measures | Counts | Use it for |
|---|---|---|---|
| Measured charge efficiency | DC into the cells against AC from the grid, weighted by energy over the last five blocks | a block of charging of at least 1 kWh AC | *Charge efficiency* |
| Measured discharge efficiency | AC to the house against DC from the cells, the same way | a block of discharging of at least 1 kWh AC | *Discharge efficiency* |
| Round trip efficiency AC | AC out against AC in over a whole cycle | from a SOC bound back to the same bound (full to full, or empty to empty) with at least 2 kWh each way, within 72 hours; empty until the first such cycle | what a cycle really returns |
| Round trip efficiency DC | DC out against DC in over the same cycles | the same | the cells and the battery management; the gap to the AC figure is the converter |
| Usable capacity | DC out from the upper to the lower SOC limit in one discharge | a full discharge with at most 10 % charging in between | against nominal capacity × SOC range |
| Full cycles | DC discharged divided by the nominal capacity of the packs, counted from v1.6.3 | always | the wear cost |
| Standby draw | median DC draw at rest (both limits zero, AC below 10 W, after 30 s), last 24 hours, by time | at rest | Backup mode: a repair appears above 15 W over at least an hour of rest |
| Response time | from a limit write of 200 W or more until the grid has moved 90 % of that step, median of the last 20; start and stop separately as attributes | every step; without a meter on the battery poll, which is only as fine as the poll interval | *Direction change delay*, buffers |
| Grid tracking error | median distance between the grid and the buffer while a smart mode balances, last 24 hours, by time | only while the battery can still follow: not at its ceiling, not with the limit at zero | *Trim strength*, thresholds |
| Lost writes | limit writes the device did not keep, with the checked and lost counts by the time since the command before it: under 1.3 s, 1.3 to 2 s, 2 s or more; `echo_delay_s`: the median time until a report showed a write, the middle between the last report that did not show it yet (`echo_delay_low_s`) and the first that did (`echo_delay_high_s`), the last 20 as pairs in `echo_delay_recent` (v1.9.8; until then the first report alone, which measured the poll); `stale_reports`: reports fetched too soon after an own write, in which the written value was kept (v1.9.6) | every limit write, against the first report fetched 3 s or more after it (2 s until v1.9.5); a direction the device closes at its SOC bound does not count, nor a 0 over the small charge limit the device sets itself at its lower bound (v1.7.5) | how fast the controller may write (see below) |
| Skipped peaks | starts that *Start after* held back and that never came, because the demand fell back in time; today per direction, the energy the grid gave meanwhile and the longest, and the total (v1.7.4); since v1.8.3 also the rises *Raise after* held back on a running discharge, as *while running*; since v1.9.0 also a peak asking for the other direction while one runs, with its real length, and only a wait in which the demand reached 500 W on two readings at least a second apart | a smart mode with *Start after* or *Raise after* above 0 |
| Followed peaks | rises of at least 500 W of a running discharge that came back within 60 s: today the count, the energy the grid gave and took meanwhile and the longest, and the total (v1.8.3) | a smart mode | *Raise after* |
| Relay switches | starts from standstill and changes of direction the integration ordered, in every mode; today per kind, and *short*: runs that stopped or turned again within 2 minutes, the trace of hunting (v1.7.4). Counted from what the integration writes, not heard: whether a relay clicks each time is not reported by the device and differs per model, and what the device switches by itself is not counted, so the count is an upper limit and the figure to compare between settings | every direction write |
| Control cost | today, in the currency of Home Assistant: what the control could have avoided. Grid import the battery could still have covered and export it gave or could have taken, at Price Control's price of each moment (else *Cost price*, 0.25 by default), export at the import price; plus *Relay cost* (0.005 by default) for every relay close; plus the conversion loss above the draw at rest while the converter is on. The attributes split it (grid, relay, loss) and keep *out of reach* apart: the rest of the grid exchange, above the battery's power, with the battery empty or full, or outside the smart modes. They also hold the relay as the device reports it (*AC state*: closes, opens, and flips of direction with the relay closed), the share of the running time within 20 W of the buffer, how long after a stop of its own the demand came back (by hour of the day), how long a demand from standstill lasted (by size), one-second meter spikes just after a stop, and yesterday (v1.9.4); since v1.9.5 a relay close and the loss outside the smart modes count as out of reach, and `floor_drops` counts the relay opening while the own limit stands at the floor; since v1.9.8 `grid_net_metering` and `grid_no_net_metering` give the grid share per regime: with net metering only the avoidable import, without it also the avoidable export at the import price less what an export earns (from Price Control, else nothing); since v1.9.9 a relay close and the loss of a secondary count as control while its cluster steers in a smart mode, and the cluster has a *Control cost* of its own: its batteries added up; since v1.9.10 `meter_holds` and `meter_out_s`: how often and how many seconds the loops had no valid meter reading | every meter sample and every battery poll | comparing settings and versions on one figure; the count of relay closes as the device reports it, against *Relay switches* |
| Realized margin | today: what discharging brought in minus what charging cost, at the prices of each moment, plus the change in stored energy at the day's average import price after discharge loss | with a Price Control entry that has a price, whoever steers the battery | against *Expected margin* |
| Efficiency per power (attributes of Measured charge and discharge efficiency, v1.8.7) | `curve`: the spot efficiency per band of AC power (from 50 W up to 3000 W and above, a power counting at the nearest band edge), only from stretches where the AC power held within 5 % (or 20 W) for 15 s; `loss_fit`: the loss as a + b·P + c·P² over the bands, weighted by energy; `round_trip_factor`: the square root of the measured round trip against the product of the spot figures, applied to both sides; `stages`: power and corrected efficiency from 250 W, only within the bands measured, the format a planner that takes stages per power reads | a band from 0.2 kWh AC; the fit from two bands of which the highest power is at least twice the lowest (linear), or three bands and four times (quadratic); bands closer together give no fit and no stages; the correction once there is a round trip | which power is worth charging and discharging at; the efficiency settings of Price Control |
| House load profile (v1.8.7) | the house load (grid plus battery) per quarter of the day, workdays and weekends apart: the average and the low quartile within the quarter (base load); per day the house energy, the energy above *Stop discharging below* in stretches that lasted *Start after* or longer (coverable), and what the battery gave to the house (covered); state: what the profile expects for this quarter, else for this quarter of the other kind of day, else the last quarter filled in the two hours before; `expected_from` says which (`profile`, `other_days`, `earlier_quarter`) | every meter reading with a battery reading less than a minute old; a quarter from ten minutes of readings | the expected house load of Price Control; how much of the house a battery can cover at all |
| Usage profile (v1.8.7) | AC charged and discharged per hour of the day, as a share; state: discharged today | every battery poll | when the battery works; on a cluster the status carries the group's hours |

The three profiles of v1.8.7 learn while the battery runs and let older days count less: every sum fades with a half-life of 30 days, the quarters and hours of the profiles take a new day in at one seventh. On the History tab of the battery dashboard, *Reference and profiles* shows the reference figures of the model next to this battery's own, and the efficiency per band of power as a table.

**Blocks and cycles.** A block is a stretch of charging or discharging; a pause of up to two minutes does not end it. A SOC bound counts when the device flags it (*SOC limit status*) or when the battery stands still at its lower or upper SOC limit. The day plan stops at the lower limit itself, so the device never flags it there.

**Realized margin**, in detail. Charging costs the import price for the part the grid supplied and the export price for the part that was surplus. Discharging earns the import price for the part the house used and the export price for the part that went to the grid. The change in stored energy is valued, so a day that ends fuller is not counted as a loss. Wear is not deducted: it is an attribute, as are the energy flows and yesterday's result. The sensor resets at midnight. It measures the battery whatever steers it, so another planner can be judged on the same yardstick.

**First measurements**, reference installation, one night on the day plan at 3 kW:

| | Measured |
|---|---|
| Charge efficiency | **95.2 %** (one block, 7.95 kWh AC) |
| Discharge efficiency | **95.0 %** (one block, 5.25 kWh AC) |
| Round trip AC | **86.2 %** (8.70 kWh in, 7.50 kWh out, full to full) |
| Round trip DC | **95.9 %** |
| Usable capacity | **7.92 kWh** from 100 to 5 % |
| Standby draw | **5 W** |
| Response time | **8 s** to start, **3 s** to stop, on the meter |

**What it means for the settings.** The day plan counts a cycle as charge efficiency × discharge efficiency. Set from the block figures that is 90.4 %, while the whole cycle returned 86.2 %. The difference is the cells, the battery management and the idle draw between charging and discharging. To have the plan count what a cycle really returns, set both efficiencies to the square root of the AC round trip: here about 93 %. One cycle is one measurement; look again after a few.

The two older sensors *Charge efficiency* and *Discharge efficiency* stay: they show the converter at one moment, and read unknown at rest.

### How fast the device follows

Measured on the grid meter (1 s), not on the battery report: that one is polled every ten seconds and measures the poll.

| From a limit write | 3000 Mix AC+, zenSDK, this integration | SolarFlow fleet, Zendure's own integration (2400, 1600, 800) |
|---|---|---|
| Power starts from standstill | 7–9 s, median **8 s** | 6–15 s, median **8.4 s** |
| A stop lands | 2–5 s, median **3 s** | **2.3 s** |
| Setpoint in the device | — | 1.8 s (1.1–2.4) |
| Ramp | — | ~200 W/s |

Two independent measurements on different models that agree. Zendure's own integration also reports that a device takes one command per ~1.3 s and drops one that follows sooner: 25 % lost at one command a second, none at one every two seconds. The trim loop here can write once a second, so **Lost writes** checks it on this installation: every limit write is compared with the device's next report and filed by the time since the request before it. A write the controller has to repeat with the same value counts as lost too, because it only repeats one when a report showed something else. Run a smart mode for a few hours, where the trim loop writes most, and the *under 1.3 s* counts answer the question for your model.

**A report that comes too soon (v1.9.6).** The device shows a new limit in its report only after some 2 to 3 s, and a poll that was already on its way when the controller wrote comes back with the value from before the write. Until v1.9.5 such a report replaced what the controller had just written: a start read as nothing running, a new wait began and the trim loop stood still until the next poll, while the battery ran. Now the own written value stays until a report fetched 3 s or later after the write; the rest of the report (state of charge, power, AC state) is taken as reported, and a change of direction waits for such a report too. A start and a turn get one extra report 3 s later, so the controller sees whether the battery follows without waiting a whole poll interval; trim steps do not. *Lost writes* compares from 3 s on as well, so a report that simply had not caught up no longer counts as a lost write.

Until v1.6.3 a direction change went out as up to four requests a few milliseconds apart, so its limit always followed another command within 1.3 s. Since v1.6.4 it is one request. Measured against a simulated device that drops such a follower: four lost limits in one charge and one discharge with v1.6.3's writes, none with one request.

---

<a id="supported-entities"></a>

## 📋 Supported Entities

**Terms.** *Battery* is the SolarFlow itself: the home battery as one device, a cabinet with the inverter, the BMS and a battery pack, possibly with expansion packs next to it. A *pack* is one battery pack in or next to it — one entry of `packData` in the zenSDK report, numbered 1 to N. In Zendure's words a *Pack* is a battery or expansion battery (AB2000, AB3000L); the *Battery* is the device Zendure calls the SolarFlow. Not to be confused with Zendure's *SolarFlow Hub* (an inverter hub for balcony panels) or the *PowerHub* (a cabinet that connects several home batteries, solar and an EV). A *battery cluster* is several Batteries as one system; a *copy* is a simulated Battery in a Virtual cluster. In the Dutch and German texts: *batterij*/*Batterie* is the device, *accu*/*Akku* the cell side, and packs keep *Pack N*. Pack entities are named *Pack 1 …*, *Pack 2 …*, with entity IDs to match, for example `sensor.zendure_solarflow_2400_ac_pack_2_state_of_charge` for *Pack 2 State of charge*.

| Group | Count | Entities |
|---|---|---|
| **Sensor** | 50 | AC coupling status, AC state, Backup output power, Backup output power 2, Battery charge power, Battery discharge power, Pack count, Battery state, DC bus voltage, DC state, Enclosure temperature, Fan level, Fan speed step, Fault level, Battery power, Grid input power, Home output power, PV input power, PV state, PV string 1–6, Remaining discharge time, SOC calibration status, SOC limit status, Signal strength, State of charge · *disabled by default:* Activation voltage, Bind state, Device timestamp, Factory mode state, Grid HD status, HV battery voltage (raw), IoT connection state, LCN state, Legacy mode, Message id, OTA state, Off-grid state, Phase switch, Powerhub status, Report timestamp, Slave address, Timezone, Timezone offset, Voltage wake-up, Write response |
| **Per pack** (*Pack N …*) | 12 + 1 | Model, Current, Max cell voltage, Min cell voltage, Power, State, State of charge, Temperature, Voltage · *disabled by default:* Firmware version, Type, Serial number · binary sensor: Heating |
| **Energy** | 5 | Energy charged, Energy discharged, PV energy, Energy imported, Energy exported |
| **Efficiency** | 2 | Charge efficiency, Discharge efficiency |
| **Measured** | 15 | Measured charge efficiency, Measured discharge efficiency, Round trip efficiency AC, Round trip efficiency DC, Usable capacity, Full cycles, Standby draw, Response time, Grid tracking error, Lost writes, Skipped peaks, Followed peaks, Relay switches, House load profile, Usage profile |
| **Binary sensor** | 13 | Data ready, Dry contact, Error, Fan, Grid connected, Heating, Lamp, Pass-through, Reverse flow, Second controller · *disabled by default:* HV battery control, PV-AC coupling, SOC compensation |
| **Number** | 7 | Charge limit (AC), Charge power limit, Discharge limit, Inverter power limit, Lower SOC limit, Upper SOC limit · *disabled by default:* Calibration interval |
| **Select** | 5 | Backup mode, Converter mode, PV export · *disabled by default:* Fan speed mode, Grid standard |
| **Switch** | 2 | Skip flash write · *disabled by default:* Fan forced on |
| **Controller** | 29 | Operation mode, Meter source, External meter, Controller status, Manual power, Direction change delay, Max charge power, Max discharge power, Min charge power, Min discharge power, Start discharging at import, Start charging at export, Stop charging below, Stop discharging below, Stop after, Start after, Raise after, Soft start after, Soft start above, Relay cost, Cost price, Keep converter ready, Charge buffer, Discharge buffer, Trim strength, SOC protection (select: off, direct, price_control), Trace recording, Mode threshold, Trim threshold |
| **Battery cluster entry** | 24 | Operation mode, Meter source, SOC protection (select: off, direct), Keep converter ready (v1.9.9), Status, Battery power, State of charge, Batteries taking part, Control cost (v1.9.9), Charge buffer, Discharge buffer, Start discharging at import, Start charging at export, Stop charging below, Stop discharging below, Stop after, Start after, Raise after, Soft start after, Soft start above, Concentrate below, SoC balance, Redistribute every, Rebuild dashboard — see [docs/cluster.md](./docs/cluster.md#entities). On each battery in the group: *Take part* (switch). |
| **Price Control entry** | 24 | Price Control (switch), Net metering (export = import price), Decision, Status, Plan, Expected margin, Realized margin, Electricity price, Import price, Export price, Cheap price, Expensive price, Cheap price mode, Expensive price mode, In-between mode, Import factor, Import surcharge, Export factor, Export surcharge, Wear cost, Minimum margin, Expected house load, Charge efficiency, Discharge efficiency |
| **P1 meter entry** | 6 | Grid power total, Phase A/B/C apparent power, Meter type · *disabled by default:* Protocol type |
| **External P1 meter entry** | 2–4 | Power, Status · *HomeWizard and YouLess:* Energy imported, Energy exported. One entry per meter; a meter from Home Assistant gets the first two. *Status* carries `update_interval`, *Power* the phases where the meter has them. |

Entities appear only when the device reports the underlying key. `PV string 3`–`6`, `Fan level` and `Fan` are documented in zenSDK but absent from the 3000 Mix AC+ payload, so they are never created on that model.

**Battery state can read `Discharging` at 0 W.** In `standby`, and at a full or empty battery, the pack still supplies the device's own draw of about 5 W ([Standby draw](#known-limitations)), and reports that as discharging. *Battery power* rounds it to 0 W on the device and shows it on the pack sensor (5–7 W). Nothing is wrong.

**Fault level is a raw device value.** zenSDK does not say what the levels mean. On the reference installation it reads 2 while *Error* reads OK and nothing is amiss. Go by *Error*; treat a change in *Fault level* as something to report with diagnostics, not as an alarm.

### SOC limit status

`socLimit` maps to three values: `none`, `upper_limit` and `lower_limit`. All three occur in practice, and the sensor is early enough to act on.

| Transition | Behaviour |
|---|---|
| To `upper_limit` | one second before the device stopped accepting charge |
| To `lower_limit` | in the same sample as the meter, ten seconds before `Battery power` followed |

That ten-second lag is the battery poll interval, not the sensor: the meter and the flag change together, the cell readings catch up on the next payload.

Over three days the sensor produced eight transitions — four to each limit, each with a return to `none` in between, no chattering and no intermediate states.

The smart modes act on it themselves; see [Safety](#safety).

**Treat `unavailable` separately from `none`.** The sensor spent ten seconds unavailable once in those three days. Anything keying off this entity should distinguish "no limit active" from "no value", or a brief gap will read as the limit having cleared.

---

<a id="the-database"></a>

## 🗄️ The database

Home Assistant writes a row to its database every time a state changes, and keeps those rows for 10 days (`purge_keep_days`). The statistics behind the Energy dashboard and the longer charts are kept apart, per 5 minutes and per hour, and stay small.

**What this integration writes.** Every reading the control loops use is kept at full resolution: the power of the meters and the battery, the state of charge, the limits. Figures derived from them are written sparingly (since v1.6.7):

| Entity | Written | Rows per day, roughly |
|---|---|---|
| Power of an external meter | every new reading, about once a second | 60,000–80,000 |
| Grid power total of the Zendure P1 meter | every new reading | 50,000–60,000 |
| Battery powers, state of charge, status | every battery poll (10 s) | a few thousand each |
| Energy counters (meters and battery) | per 0.01 kWh or once a minute | up to 1,440 each |
| Timestamps, message id, protocol type | disabled by default | — |

With one external meter and the battery that comes to some 150 MB over the 10 days, almost all of it the meter's power.

**Making it smaller is your choice.** An integration cannot leave entities out of the recorder; only your `configuration.yaml` can. Two ways:

```yaml
recorder:
  exclude:
    entities:
      # a meter that does not steer, once you no longer compare the two
      - sensor.zendure_p1_meter_3_phase_grid_power_total
```

or keep a busy entity for a shorter time, with an automation that runs daily:

```yaml
action: recorder.purge_entities
target:
  entity_id: sensor.zendure_p1_meter_3_phase_grid_power_total
data:
  keep_days: 2
```

The statistics are not affected by either. For the raw readings at full resolution beyond those days, switch on **Trace recording**: it writes every sample of the meters and the battery to CSV, a new file every 5,000 rows or so (some 80 minutes at one sample a second), outside the database.

<a id="debug-logging"></a>

## 🐞 Debug logging

The controller logs every decision it makes at `DEBUG`: which property is written and what it held before, which writes are skipped because the device already holds the value, why a reversal pause started and how long remains, and the resulting state with the readings behind it.

```yaml
# configuration.yaml
logger:
  default: warning
  logs:
    custom_components.zendure_restapi: debug
```

A typical reversal reads:

```
write inputLimit: 3000 -> 0
skip outputLimit=0, device already holds it
reversal charge -> discharge: cleared both limits, pausing 10s
reversing | pausing 10s before discharge | dir=none target=0W grid=0.0W battery=-3000.0W
reversing | pausing 5s before discharge  | dir=none target=0W grid=0.0W battery=-3000.0W
reversal pause elapsed, discharge may start
write acMode: 1 -> 2
write outputLimit: 0 -> 3000
quick | discharging at maximum | dir=discharge target=3000W grid=0.0W battery=-3000.0W
```

The status sensor shows the outcome; this shows the reasoning that led there, which is what you need when a mode does something unexpected three steps into a sequence.

### Keeping the status in the history

Many setups keep the recorder small by excluding chatty sensors with a glob such as `sensor.zendure_*`. That also drops the controller status — the one sensor that says *why* the battery did what it did — and with it any way to look back at a night. Keep it in: an entity listed under `include` wins over an `exclude` glob.

```yaml
# configuration.yaml
recorder:
  include:
    entities:
      - sensor.<device>_controller_status
  exclude:
    entity_globs:
      - sensor.zendure_*
```

The status changes only when the state or the reason changes, so it adds little to the database. The five energy sensors are worth keeping for the same reason: without them the Energy dashboard has no history for the battery.

### The sample trace

The **Trace recording** switch writes one CSV row per meter sample to `config/zendure_restapi/trace_<serial>_<date>_<time>_<nnn>.csv`, where `<serial>` is the last four characters of the battery's serial number, so two batteries' files are told apart (since v1.7.5; before, `trace_<date>_<time>_<nnn>.csv`), and `<nnn>` counts the files of one recording, which rolls over to the next file at about 5,000 rows. Switching it on always starts a new file; switching it off flushes the buffer and releases the file, so a measurement run is one file. The switch shows the file and its row count in its attributes, updated every 30 rows (since v1.7.5; before, only on switching and at a new file). It reports off after a restart whatever it was doing before — a recording that silently resumes is worse than one you have to start yourself.

The switch is the only control. Hanging it on the debug log level would need no new entity, but that level cannot be lowered again without a restart, so every recording would run until the next one and no file would ever be closed properly.

The row is the measurement and the command side by side — grid power as accepted for control and as the meter reported it, battery power on both the AC side and at the cells with the pack state that signs it, state of charge and the SOC limit flag, both limits, `acMode`, `smartMode`, the age of the battery payload, and the loop's own bookkeeping. The row also names the meter the reading came from (`meter_source`) and carries the external meter's raw power next to the Zendure one (`external_w` beside `grid_raw_w`), so the lag between the two is measured continuously rather than in one test. `grid_raw_w` is always the Zendure meter.

Having the AC and cell readings in the same row is what makes conversion loss measurable without a second instrument — but the two are 5 to 10 seconds out of step, so only pairs that hold still for several seconds give a usable ratio. `soc_limit` carries the raw 0, 1 or 2 rather than the sensor's text, in keeping with the rest of the row. Nothing is averaged, scored or derived, because a definition of "how well did that go" is worth changing after you have looked at the data, and one written into the file cannot be.

The `writer` column names whoever last moved a limit: `mode`, `trim`, `none`, or `foreign` for a setpoint this integration did not write. Telling those apart needs a short history of this controller's own writes rather than just the latest one: the device's report lags a write by a sample or two, so at a one-second battery poll an older value of our own comes back after a newer one, and matching on the latest write alone reads that as somebody else's setpoint. That last case is the useful one. With the operation mode in `standby` this controller writes nothing at all, so a device running its own energy manager can be recorded under exactly the same conditions and scored on exactly the same yardstick as the loops here. Set the operation mode to `standby`, let the device manage itself, and compare the two files.

Two things to watch when doing that. The battery poll interval sets the resolution at which a foreign write becomes visible, so a manager that evaluates on the same period as the poll will be undercounted — for a measurement run, poll the battery every second or two. And entering `standby` costs two writes of its own — clearing a limit it still owned, then handing back `smartMode`; give it a minute before the run starts.

At one sample a second a day of recording is roughly 86,000 rows and some 15 MB. Rows are buffered for half a minute at a time, so an abrupt restart loses that half minute.

In a battery cluster or a Virtual cluster a battery's row ends with `role` (primary, secondary or quick) and `cluster_limit_w` (the limit the cluster gave it); outside one both stay empty (v1.7.5).

### The cluster trace

A battery cluster and a Virtual cluster have a **Trace recording** switch of their own (v1.7.5). It writes one row per decision of the cluster, every 2 seconds, to `config/zendure_restapi/trace_cluster_<date>_<time>_<nnn>.csv`, and behaves as on a battery: a new file when switched on, closed when switched off, off after a restart.

| Columns | |
|---|---|
| `ts`, `mode`, `status`, `reason` | time (local, milliseconds, as in the battery trace), the cluster's Operation mode, status and reason |
| `grid_w`, `primary`, `group_power_w`, `group_soc` | the meter the decision was taken on (the virtual P1 on a Virtual cluster), the primary, and power and state of charge of the group |
| `b1_…`, `b2_…`, … | per battery, in the cluster's order: `name`, `available`, `role`, `direction` and `cluster_limit_w` as decided; `input_limit`, `output_limit`, `power_w` and `soc` as read for this decision, before its writes; `status` and `reason` of the battery's own controller, so a primary that stops or waits shows as well |
| `house_w`, `real_grid_w`, `virtual_p1_w`, `load_factor` | Virtual cluster only: the real house load, the real meter, what the virtual P1 shows the copies (house load × Load factor − copies), and the factor |

The cluster file and the batteries' files share the time column `ts`, so they can be laid side by side afterwards. On a Virtual cluster the cluster trace is the only trace of the copies; the trace of your real battery runs on its own switch.

---

<a id="tests"></a>

## 🧪 Tests

Since v1.6.8 the repository has a `tests/` folder. The tests pin thirteen things:

- **What the integration writes to the battery**, per mode and in which order: standby, the direction changes, and choosing a mode again. The order decides what the battery keeps in flash. Since v1.7.0 also standby after a mode in which the integration set the limits: the stop for both limits goes out even when the last poll already reads 0, with smartMode 0 last. Since v1.6.10 standby that is already chosen at startup writes nothing; after a reload with a limit of its own still running it sends the stop once. A limit written moments before standby is still stopped, both limits and `smartMode` in one request, although the report reads 0 (v1.8.9, guarding the behaviour of v1.6.10); a switch to standby with nothing of its own written leaves a resting battery alone.
- **A device restart**: recognised from `messageId` or `smartMode`, recorded, shown as a repair in standby, and never answered with a write; a report that is only late is not a restart, and neither is `messageId` turning from 255 to 0.
- **Prices held through an outage** (v1.6.9): a price list once read carries the day plan when the sensor drops out or gives a shorter list, until it runs out; a list that reaches as far replaces it.
- **The dashboard template** (v1.6.9): the version tile next to *Error*, and the status card naming the controller entity once.
- **A meter recognised by its report** (v1.6.7, issue #7): the Smart Meter 3CT without `meterType` is a meter, the P1 meter is unchanged, and a battery stays a battery, also without `product`.
- **Several batteries on one phase** (v1.7.2): the cluster takes up to four on any phase, refuses a fifth, and splits over four exactly as over two or three; the phase changes no decision. A Virtual cluster's Max share per copy counts at once and brings the copies in at a low load; the Distribution table shows the primary's own loop and every battery's power. The model behind the copies starts from standstill in about 2 s and takes the measured energy per percent each way.
- **Price lists of other integrations**: ENTSO-e and Frank Energie keep their own names; any other list with a start time and a price is read and named `other`.
- **The change of clocks** (v1.6.10): the night with 25 hours and the night with 23 give every quarter once and a quarter of an hour long, with Nord Pool and with prices as text.
- **The Inverter power limit** (v1.6.10; read-back v1.7.3): its slider reaches the reported value, a higher value is refused and not written, lowering is written, without a reported value nothing is written, the same for the *Charge power limit* since v1.7.6, and a write of a setting the battery keeps is read back and noted in the logbook.
- **A former battery entry** (v1.6.10): a Smart Meter 3CT that was added as a battery loses the battery entities it no longer has; the meter's own entities, also the disabled ones, stay; the generic meter name has no brand in it. The clean-up looks only at the meter entry, never at a cluster or a Virtual cluster.
- **Reset settings of a Virtual cluster** (v1.7.3): every setting with an entity is in the reset; each falls back to its default, the Operation mode to *Follow source*, the rest of the options stays; another number of copies is reported.
- **Skipped peaks and relay switches** (v1.7.4): a short run and a long one; today starts again, the totals stay and survive a restart; a peak shorter than *Start after* is filed with its energy and length; a start after the time is not; direction writes count starts and reversals, a step does not, a reversal 50 s after the start is short.
- **Restart of the battery in standby** (v1.7.4): its own limit comes back → no repair, one stable poll, then the last own setting in one request, once; an update running holds it; a limit it never wrote → the repair and no write.
- **Conversion of a copy** (v1.7.4): the measured pairs at 31, 131 and 190 W within 4 W, 2856 W into the cells at 3 kW charging, ~4 W at 50 W charging, ~37 W of loss at 150 W discharging; 9 hours at 150 W drain a copy by 9 × 187 Wh.
- **No start below the stop limit** (v1.7.4): without a stop of its own (after a restart) a demand between the start threshold and the stop limit holds the start, past the stop limit it starts; a changed mode ends a stop of its own, but a start still needs the stop limit.
- **Peaks in a cluster** (v1.7.4): a 10 s peak above `Concentrate below` takes no secondary; demand that stays above it brings them after `Start after`, at once at that moment rather than a split later; a primary at its maximum gets them at once; `Start after` 0 adds them at the first split.
- **Secondaries at low load** (v1.7.4): with the primary at nothing the secondaries together stay within the demand rounded down to 50 W, and a small step down counts while they deliver too much; with a running primary rounding and step stay as they were.
- **Stopping at low demand** (v1.7.4): 50 W charging and discharging, `Stop after` and `Start after` 30 s on a battery and on a cluster, `Stop after` and `Start after` on a cluster 10–120 s; `Start after` holds a start from stand-still and after a stop, per direction, and at 0 s starts at once; a stop only after `Stop after` seconds under the limit, with both limits in one request; demand back above the limit starts the time again; after a stop a short peak does not start it again, the demand above the larger threshold for the time does; the other direction starts as always; a changed mode or a limit at 0 ends the stop; in a cluster the limit is capped at `Concentrate below`.
- **The Start after clock and a running direction** (v1.9.0): a kettle while charging is a skipped peak of its real length and leaves no start time behind, so a single reading minutes later starts nothing; a quiet charge under import and a quiet discharge into an exporting grid are balanced and end within two mode cycles, without a start wait in the status; a quiet charge gives way to discharging only after `Start after`; one reading under the threshold starts the wait again; a meter without a reading and a mode other than a smart one clear the wait; in `smart_charge_only` nothing waits to discharge; surplus under the deadband ends a discharge first and charges after; the start comes on the reading the wait is over, once, and with `Start after` at 0 on the first reading, never while a direction runs; a wait under 500 W is no skipped peak, and neither is a single reading; a quiet direction ends also with a mode threshold above the run floor.
- **Only a jump waits** (v1.9.2, v1.9.3): the defaults are 10 s and 100 W; a demand without a jump starts after `Soft start after`, also on the reading; a demand that dips under `Soft start above` once, or stays under it, waits `Start after`; a kettle from standstill waits and is a skipped peak; an oven that stays starts after `Start after`; a jump within the window waits, a jump after it comes after the start; a `Start after` shorter than the window stays the limit, 0 starts at once; `Soft start after` 0 turns it off; a change from a running direction waits `Start after`; the status shows the time that applies, and after a stop of its own both times.
- **Control cost** (v1.9.4): import the battery could have covered is a control error, import above its power is out of reach; export the battery gave counts at the import price; nothing counts outside the smart modes; a relay close costs *Relay cost*, a flip of direction costs nothing; the loss is measured above the draw at rest, and charging on a floor of 30 W is all loss; how long after a stop the demand comes back, also when it first asks the other way; demand episodes by size and length; a one-second meter spike just after a stop is counted, a kettle is not; the share within 20 W; a new day keeps yesterday; stored and loaded with the measurement, and an older store loads.
- **Raise after per regime** (v1.9.8): 15 and 60 s; without net metering 60 s, with it 15 s; the first start sets it once and marks it, a value set by hand afterwards stays; no battery yet, not marked; a cluster gets its own `Raise after`; without an entry nothing happens.
- **Control cost per regime** (v1.9.8): avoidable export counts nothing with net metering and the import price less the export price without it; avoidable import counts in both; an unknown export price earns nothing.
- **The echo delay between two bounds** (v1.9.8): the last report without the write and the first with it.
- **Without a meter, first the floor** (v1.9.10): 30 s; a discharge and a charge without a meter hold 30 W, a limit under the floor stays as it is; after the hold both limits go to 0, one episode however long; a meter back within the hold is followed from the floor and the seconds are counted; with the switch off, or with nothing running, the battery stops at once; the trim loop hands a meter that is back to the mode loop at once; the counters are in the day and an older store loads; the mode loop no longer stops on the first missing reading.
- **The floor on a cluster** (v1.9.9): *Keep converter ready* comes from the cluster, on by default and in the reset of a Virtual cluster; the primary holds the floor with the cluster's switch whatever its own, a secondary and a battery charged to its floor do not, a battery on its own keeps its own switch; the switch writes the cluster's setting; a secondary lowered by 200 W or more from discharging, or stopped, marks the primary, a smaller step or a charging secondary does not, and the mark comes before the roles; a copy keeps its own write after the measurement and before its loop; a secondary in a smart cluster counts its relay as control, in standby not, a primary and a battery on its own by their own loop; *Control cost* of the cluster adds up its batteries, today and yesterday, and is empty without any; a new primary enters the smart mode.
- **The turn rule** (v1.9.7): fixed values 200 W, 6 s and 30 s; a short peak while charging at the floor does not turn and charging goes on after it; a demand that lasts `Raise after` turns to discharging and discharging then goes up without a second wait; `Raise after` 0 keeps the 3 s; a turn to charging still after 3 s; the first turn after an entry keeps the 3 s and only the first; an own step down of the discharge limit by 200 W or more marks the ramp, a smaller step or a charge step does not; no turn to charging within 6 s of the step, after it the 3 s start counting.
- **A report that comes too soon** (v1.9.6): a report already on its way, or fetched within 3 s of a write, keeps the written limit, and the rest of the report stays as reported; from 3 s on the report is taken as it is; a start is not idle until such a report; a start and a turn ask for one extra report after 3 s, a trim step does not, never two at once and none after the entry unloaded; the time until a report shows a write is measured, a report 2.5 s after a write is no lost write, one still missing after 3 s is; the echo times and the count of kept reports survive a restart.
- **Keep converter ready** (v1.9.5): on by default and reset with the other settings; a direction with nothing to do holds the floor and is not stopped by the stop rule, off it stops as before; a turn to the other direction at the floor after 3 s, in one request, not before and not when the demand falls back within the 3 s, never into a direction the device has closed, never with the switch off; after a turn charging goes up at once and discharging waits `Raise after`; in a cluster only the primary holds the floor, with the cluster's switch (v1.9.9); an empty battery with a discharge limit is rest at the entry, off it is not; an end by the zero rule counts as a stop of its own; a relay that opens with the own limit at the floor is a floor drop, after an own 0 W it is not; outside the smart modes relay and loss are out of reach.
- **Entering a smart mode** (v1.9.1): a demand standing at the entry into a battery at rest starts at once, also after a switch between two smart modes and after leaving the smart modes and coming back; a demand that begins later waits `Start after`; a direction running at the entry ends first and the other one waits.
- **Price control for a cluster** (v1.8.0): the day plan adds up the energy and the power of the batteries taking part, leaves out one that does not take part or report, and has no plan without any; it writes the cluster's Operation mode, never pauses for a cluster, finds the copies of a Virtual cluster, switched off it sets a Virtual cluster back to *Follow source* and leaves a battery cluster's mode alone; the cluster dashboard gets a *Price Control* tab with the cluster's own chart, its plan in the *Cluster* tab and its status under *Operation mode*, and is unchanged without one.
- **Sample dashboards** (v1.8.0): the three files in `dashboard/` are what the integration's own code builds, each with the version of the manifest, and both clusters have their *Price Control* tab.
- **Adaptive trim threshold** (v1.8.4): a quiet meter keeps *Trim threshold*, a noisy one gets twice its median step, not before 60 readings; one large peak does not move it; a higher setting wins; a change of meter starts again; the trim loop ignores a step within the noise and follows a real one.
- **A dashboard per battery** (v1.8.4): one battery `/zendure-restapi` titled Zendure RestAPI; more than one each at the last four of the serial, titled with the name and the last four; an address kept when a battery is added, only the title follows; a title of your own left alone; not made unasked where no dashboard was wanted.
- **SOC protection in the status** (v1.8.4): a wait is added to the status text once, not while charging.
- **SoC balance** (v1.8.5): discharge starts on the fullest, charge on the emptiest, priority first; the primary stays within the balance and changes beyond it only when a direction starts, never while it runs, but an empty one is still replaced; 0 is the choice of before; the secondaries share the same total by energy; energy counts the lower SOC limit and the capacity.
- **What goes to GitHub** (v1.8.7): no work codes, paragraph signs or local paths in any file; only fictional serial numbers; no private addresses or email; one version in the manifest, the code and the example dashboards; a changelog section for that version; every text in every language; every link to a heading finds it.
- **Adding an entry** (v1.8.7): a battery gets its data and the dashboard request, or is never offered one when unticked; a meter is added as a meter; a Price Control expects the spot price excl. VAT.
- **One source for the defaults** (v1.8.7): the day plan takes its defaults from the settings; the tables in this document show the same numbers; the reset texts name no numbers in any language; Price Control keeps a surcharge to seven decimals.
- **Profiles** (v1.8.7): the efficiency per band of power only from stable stretches, the fit of the loss on a published curve, the round-trip correction, fading with the days; the house load per quarter with its base load; coverable load only after *Start after*; usage per hour, and the group's sum; *Mode threshold* advice.
- **Visible** (v1.8.7): the reference section on History and its removal without measured diagnostics; the cluster's History tab; the repair for a limit left behind in standby and its one stop; phantom peaks in the virtual P1 meter.
- **SOC protection thresholds** (v1.8.6): one point under the floor charges nothing, with `direct` and `price_control`, on a battery and on a cluster; two points under starts (direct, or the wait of `price_control`); three points under charges at once.
- **SOC protection of a cluster at the cheapest price** (v1.8.1): it waits for the cheapest period within 6 hours of its own Price control, charges at once without prices, after 6 hours or 2 points under the floor, carries on once it charges, and forgets the wait when a battery is back above its floor; a fault of a battery shows as a badge on the Cluster tab, a Virtual cluster gets none.
- **Raise after** (v1.8.3): 15 s by default; a 10 s peak on a running discharge is held at the running limit and counted as a skipped peak while running; a held rise under 500 W is not counted; a load that stays is followed after the time; lower and a rise within the margin (a fifth of the limit, at least 100 W) go at once; 0 follows at once as before; charging is not held; the trim loop holds too; a followed peak is counted with its export, a long load, a rise under 500 W and a rise while charging are not; a battery in a cluster follows the cluster's *Raise after*, alone its own; the cluster status adds up the counts of its batteries.
- **Cluster status while winding down** (v1.8.8): a primary that still holds a limit no longer asked for (after a switch from a quick to a smart mode) is reported as winding down; one that is still asked keeps the plain reason. The parts of the controller are checked by the whole suite, unchanged.
- **A copy across a restart** (v1.8.8): kept to two decimals; 4.52 % shows 5 % before and after, 4.5 shows 5, 4.49 shows 4.
- **A new installation writes nothing** (v1.8.8, guarding the behaviour of v1.6.10): the controller is built through its own constructor with the settings of an entry without options, so in standby, and runs the mode loop and the trim loop for 30 polls: nothing is written with the battery at rest, discharging on a limit of the Zendure app, charging on a limit from flash, under its lower limit or full; choosing standby afterwards still stops it once.

Run them from the root of the repository:

```bash
pip install homeassistant pytest
pytest tests
```

No running Home Assistant is needed: the battery, the meter and the repairs are stand-ins. Measurements with real household load are not in the repository. HACS installs only `custom_components/zendure_restapi/`, so the tests never reach your Home Assistant.

---

<a id="reporting-an-unsupported-property"></a>

## 📨 Reporting an unsupported property

The integration logs every reported key it has no entity for, once each, at `INFO` level. For a complete picture, download diagnostics from the device page: the file contains the device report plus the full list of unrecognised keys.

**When a key first appeared** (v1.6.8). The diagnostics list each unrecognised key with the moment it was first reported (`unknown_keys_first_seen`), kept across restarts of Home Assistant. A key that appears later, usually after a firmware upgrade, raises one repair naming it. The first time v1.6.8 runs, the keys the battery already reports are written down without a repair.

Diagnostics files end up attached to public issues, so identifying values are stripped first. That covers both the plain keys and their flattened per-pack form — `pack1.sn` is redacted along with `sn`, which an exact-match filter would miss. The MQTT status is summarised rather than copied, because its contents are undocumented and may carry a broker address or device key.

---

<a id="brand-images"></a>

## 🎨 Brand images

The integration ships its own icon and logo in `custom_components/zendure_restapi/brand/`. Home Assistant 2026.3 and later picks these up directly, taking priority over the brands CDN; older versions ignore the folder and fall back to the default placeholder. No submission to `home-assistant/brands` is needed.

---

<a id="known-limitations"></a>

## ⚠️ Known limitations

**No failsafe if Home Assistant stops.** A limit written before the outage keeps executing — the device has no watchdog that returns it to zero. Keep `Max charge power` and `Max discharge power` at values you would accept running unattended.

**Standby draw needs two settings, not one.** With limits at zero the inverter still drew 36 W from the cells — measured as a median with quartiles at 35 and 36, and confirmed against the raw cell values, 26.48 V at 1.3 A. Over a day that is 0.86 kWh, about a quarter of a 3.8 kWh household.

Two settings together bring it down, and neither works alone:

| Backup mode | `smartMode` | Cell draw |
|---|---|---|
| economic | 1 | 36 W |
| economic | 0 | 35 W |
| closed | 1 | 29 W |
| closed | 0 | **5 W** |

`standby` writes the flag; **Backup mode must be set to `closed` by hand**, and that gives up the sub-10 ms changeover on the backup outlet. Earlier releases of this README attributed the whole 36 W to mandatory grid monitoring under VDE-AR-N 4105 and UL 1741. That cannot be the full story: grid monitoring does not stop when the backup outlet is closed, and the draw does.

**The flag is only worth those 25 W at a zero limit.** Once the converter is actually converting it is awake regardless: measured at 500 W of charging, the cells gave 453 W with the flag set and 453 W with it clear. The 47 W of loss there is close to what the discharge fit gives (`32.9 + 0.027 × 500` ≈ 46 W), though the charge side has its own characteristic. The flag governs where limit writes are stored, not the power state.

**At a state-of-charge limit the device drops to 5 W on its own, flag or no flag.** Over 58.9 hours of trace, 116,534 samples with the battery delivering nothing:

| State | Samples | Cell draw |
|---|---|---|
| Limits zero, flag clear (resting) | 37,671 | 5 W |
| Limit set but device refusing — full or empty | 78,762 | **5 W** |
| Limits zero, flag still set | 101 | 30 W |

The 29 W figure from the table above is real but short-lived: it exists only in the window between the controller releasing a direction and the rest state taking effect, which is ten seconds. Within a zero-limit stretch the cell draw reads 0 W for the first ten seconds, 31 W for the next ten, and 5 W from twenty seconds on. **Idle cost is therefore 5 W in almost every idle situation**, not 29, and a standing-loss estimate that multiplies 29 W by all awake time overstates it by a wide margin.

**And the device does not clear the flag by itself.** In `manual` with both limits at zero it stayed clear for as long as nothing wrote to it. What sets it back is this controller: at the start of every smart cycle, and again before any limit write in any mode — so a limit and a set flag cannot be separated from Home Assistant. Reports elsewhere of the device reverting the flag on its own were not reproducible here; what looked like that turned out to be the device's own energy manager still running alongside.

**At a state-of-charge limit `quick_*` and `manual` keep their order.** The device refuses it — not a taper, a flat zero — and the status adds `refused by device: battery full (upper limit)` or `… empty (lower limit)`. The smart modes no longer order into a closed direction (see [Safety](#safety)). Before v1.5.4 they did: 630 samples in `quick_charge` at 100% with an ordered 3000 W and `battery_ac_w` exactly 0, and 4380 samples in `smart_discharge_only` at 9% with an ordered 58–178 W and the same flat zero.

Nothing breaks, but two things follow. In `quick_charge` at the top the discharge limit stays at zero, so the battery cannot cover a household peak while sitting full; at the bottom the mirror applies to solar surplus. And the rest state never engages, because the limit is not zero. Watch `SOC limit status` rather than the reported power if you need to know whether an order is landing.

**`acCouplingState` bit 15 is undocumented.** It is set on every sample from a 3000 Mix AC+ and its meaning is unknown. Reported as-is.

**Efficiency is not constant.** The converter's overhead has a fixed part and a proportional one, and the fixed part dominates. Treating it as a constant, in either direction, gives wrong answers at the other end of the range. The fixed part also depends on Backup mode: around 33 W with `closed`, around 41 W with `economic`, so a curve measured under one does not describe the other. Discharging under `closed` it works out at `P_DC = 1.027 × P_AC + 32.9`; charging does not follow that line and needs its own figures — see [Conversion efficiency](#conversion-efficiency).

**Efficiency cannot be read off a trace with transients in it.** `battery_ac_w` and `pack_dc_w` are 5 to 10 seconds out of step, so on any edge the same division returns nonsense — in one otherwise clean night, 43% and 104% on bands with 70 and 130 samples. Only long stretches at a stable power level give a usable number, and the shape of the curve above 200 W is not established under `closed`. That needs a run holding several fixed power levels for long enough to average out the sampling offset between the AC and cell readings.

**Time axis on the day the clocks change.** On the two days a year when the clocks change (a day of 25 or of 23 hours), the time labels under a chart that starts at midnight, such as the day plan chart on *Price Control*, can be one hour off after the change. ApexCharts Card counts the labels from the start of the range in days of a fixed length. Only the labels are affected: the data, the *now* line and the tooltip, which is worked out per point, show the real time. The labels correct themselves as soon as the range no longer holds the change, for a chart of 48 hours from midnight at 00:00 the next day. At the change to summer time the labels are one hour early instead of late. Nothing in the integration is changed for this.

---

<a id="changelog"></a>

## 📝 Changelog

Recent releases are listed in full. Earlier ones are grouped by minor version, keeping the findings and the fixes that changed behaviour and dropping the housekeeping.

### v1.9.10 — Without a meter, first the floor

**One change to the control.** It concerns what a battery does when its meter has no valid reading for a moment.

- **The cause:** a meter that is gone for a few seconds, a Zendure P1 meter that restarts or a lost connection, stopped the battery at once: both limits 0, the relay open some 10 s later, and a cold start for the next demand while the meter had long been back. Regulation also resumed only on the next battery poll, up to 10 s after the meter returned.
- **Now:** with *Keep converter ready* on, a running direction holds 30 W with the relay closed for up to 30 s; the first valid reading is followed at once, from the floor. After 30 s without a reading, with nothing running, or with the switch off, both limits go to 0 as before. In a cluster the primary holds the floor; the secondaries still stop at once.
- **Replayed** with meter outages put into the recordings: an outage of 3, 10 or 30 s no longer costs a relay close and a cold start (none against one each before), one of 60 s still does; without an outage the same as v1.9.9, turn for turn.
- **Measuring:** *Control cost* gives `meter_holds` and `meter_out_s`.
- **Unchanged:** *Meter source*: `auto` falls back from the external reader to the Zendure meter as before, a fixed source keeps its one meter. The safeguards on a reading (age, value, 17.25 kW) are the same.
- **Looked at and left out:** taking over with a fixed source, spotting a meter that hangs, and no `quick_charge` just under full ([Looked at and left out](#looked-at-and-left-out)).

### v1.9.9 — The floor on a battery cluster and a Virtual cluster

**One change to the control, in two parts.** It brings the floor and the turn rule of v1.9.5 – v1.9.8 to the cluster.

- **The cause:** in a cluster the primary ran without the floor: with nothing to do it ended at 0 W and its relay opened, and the next demand waited for a cold start, as on a battery before v1.9.5.
- **First, no change to the control of a battery cluster:** a copy in a Virtual cluster keeps its own write against a report fetched too soon, as a battery has since v1.9.6. *Control cost* on the cluster: its batteries added up, today and yesterday, with each battery's share; a relay close and the loss of a secondary now count as control while the cluster steers in a smart mode, no longer as out of reach.
- **Then the floor:** a new switch on the cluster, *Keep converter ready*, on by default. The primary holds the floor and turns at it with the turn rule of a battery; the secondaries go to 0 W without an order, as before, so the group pays the floor's loss once. When the cluster lowers a secondary's discharge by 200 W or more, the primary does not turn to charging on the export of the next 6 s. A change of primary stops the secondaries as before.
- **Replayed** on all recordings of a battery on its own: the same as v1.9.8, turn for turn. The cluster is covered by the tests and is followed live on a Virtual cluster.
- **Dashboard:** *Rebuild dashboard* on the cluster for the toggle *Keep converter ready* under *Cluster settings* and *Control cost* under *Operation mode*.
- **Unchanged:** a battery on its own, the split over the batteries, concentration, *Start after* of the cluster, the SoC balance, the SOC protection of the group, the quick modes, Price Control.

### v1.9.8 — Raise after per regime

**One change to the control.** It concerns how long a running discharge waits before it follows a rise, with and without net metering.

- **The cause:** with net metering a battery that follows a peak and exports while it comes down loses nothing; without it, that export is sold for far less than the import it replaced. 15 s suits the first, not the second.
- **Now:** Price Control writes `Raise after` of the battery or cluster it steers when *Net metering* is switched: 15 s with net metering, 60 s without, and once on the first start of v1.9.8. The value shows in `Raise after` and can be changed by hand until the next switch. The turn from charging to discharging at the floor waits as long. Without Price Control nothing changes.
- **Replayed** on all recordings: 60 s instead of 15 s gave about half the turns, the same relay closes and a lower cost in both regimes, most without net metering. A long rise is followed later, and the battery keeps that energy for later.
- **Measuring, no change to the control:** *Lost writes* gives the time until a report shows a write between two bounds (`echo_delay_low_s`, `echo_delay_high_s`), so it measures the device and not the poll; *Control cost* gives the grid share per regime (`grid_net_metering`, `grid_no_net_metering`).
- **Looked at and left out:** letting go of the floor after a while, and holding it at full; both replayed and left out, with the numbers in [Looked at and left out](#looked-at-and-left-out).
- **Unchanged:** the floor, *Keep converter ready*, the turn rule, starting and stopping, the cluster.

### v1.9.7 — A turn at the floor only when it pays

**One change to the control.** It concerns when a battery at the floor turns to the other direction.

- **The cause:** a short peak while charging at the floor, such as a kettle or an appliance pulse of 6 to 10 s, turned the battery to discharging after 3 s. Discharging goes up only after `Raise after`, so the peak was over before the battery delivered anything; it then turned back and started charging over from the floor, with export in between. And after a larger discharge the battery follows a lower limit only after 2 to 3 s: the export of those seconds turned it to charging, and often back again.
- **To discharging:** a turn waits `Raise after` (15 s by default, at least 3 s). After it discharging follows the demand at once, without a second wait.
- **To charging:** still after 3 s, but not within 6 s of an own step down of the discharge limit by 200 W or more.
- **Entering a smart mode** (after a restart, or from a quick, manual or standby mode): the first turn within 30 s keeps the 3 s.
- **Replayed** on all recordings, with and without a report delay: 57 % fewer turns on the earlier recordings and 85 % fewer on the newest, the same relay closes, no short runs, and practically the same cost. A demand from the charging floor that lasts is followed some 12 s later; a short peak no longer leaves export behind.
- **Unchanged:** starting from rest, stopping, the floor, *Keep converter ready*, the thresholds, the trim loop, the cluster. The values are fixed; `Raise after` stays the setting.

### v1.9.6 — A report that comes too soon keeps the own write

**One change to the control.** It concerns what the controller believes the battery is doing in the seconds after it wrote a limit.

- **The cause:** the device shows a new limit only after some 2 to 3 s, and a poll that was already on its way comes back with the value from before the write. Until v1.9.5 that report replaced the write: after a start the controller saw nothing running, began a new wait and left the trim loop off until the next poll, while the battery ran; after a turn at the floor it could write the same turn twice.
- **Now:** a report fetched before an own write, or less than 3 s after it, keeps the written limit and direction. The rest of the report is taken as reported, and from 3 s on the report is taken as it is, so a write the device did not keep is still seen. A change of direction waits for a report from after a start or a turn.
- **One extra report** 3 s after a start or a turn confirms it, instead of waiting a whole poll interval; trim steps do not ask for one. Some 25 to 30 extra reports a day.
- **Lost writes** compares a write with the first report fetched 3 s or more after it (2 s until v1.9.5), so a report that had not caught up no longer counts as lost. New attributes: `echo_delay_s` and `echo_delay_recent` (how long until a report showed a write) and `stale_reports`.
- **Replayed** with a report delay of 3 s on all recordings: no more limits written twice, fewer turns, the same relay closes and a slightly lower cost of the control; without a delay exactly v1.9.5.
- **Dashboard:** the tile *Keep converter ready* has a toggle, as the other tiles do (also delivered in v1.9.5).
- **Unchanged:** starting, stopping, the floor, *Raise after*, the thresholds and timers, the cluster.

### v1.9.5 — Keep converter ready

**One change to the control.** While a smart mode steers, the converter stays ready: the relay no longer opens when there is nothing to do.

- **The floor instead of a stop:** a running direction with nothing to do holds 30 W instead of ending. Measured on a 3000 W battery: with both limits at 0 W the relay opens, at 30 W it stays closed, for over 40 minutes in each direction.
- **A turn at the floor:** when the grid asks for the other direction past its start threshold for 3 s, the battery turns to it at 30 W in one request, with the relay closed. The new direction follows from there in 2 to 3 s instead of a cold start of 5 to 6 s after `Start after`.
- **From the floor:** charging goes up at once for a surplus; discharging goes up after `Raise after` (15 s), as before, so a kettle or the pulse of an oven gets no battery energy and leaves no export behind.
- **The stop rule** (`Stop discharging below`, `Stop charging below`, `Stop after`) applies with the switch off; with it on, a direction holds the floor instead.
- **A direction the battery has closed itself** (empty with a discharge limit, full with a charge limit) counts as rest when a smart mode begins: after `quick_discharge` to empty, charging starts at once.
- **New switch** per battery: *Keep converter ready*, on by default. Off is exactly v1.9.4. *Reset settings* takes it back; tick *Rebuild dashboard* for the new tile after *Stop after*. A battery cluster and a Virtual cluster steer as before.
- **Control cost:** a relay close and the loss outside the smart modes count as *out of reach*, no longer as a control error; an end after two cycles with nothing to do counts as a stop of its own for the returns; new `floor_drops`: the relay opening while the own limit still stands at the floor, which is the device switching itself off.
- **Price of it:** the converter is on more of the time, at a loss of some 20 to 45 W at the floor, and the trim loop writes a little more often (to RAM). Against it: far fewer relay switches and less grid exchange.
- **Replayed** on all recordings: 77 % fewer relay closes, no runs shorter than two minutes, and a lower cost of the control, with and without net metering; quiet nights unchanged.

### v1.9.4 — Control cost: what the control costs, per day

**No change to the control.** This version measures; it steers nothing.

- **Control cost** (new sensor per battery, a diagnostic): today, in money, what the control could have avoided: grid import the battery could still have covered, export it gave or could have taken, every relay close, and the conversion loss while the converter is on. The price is Price Control's of each moment, else the new setting *Cost price*; export counts at the import price. What no control could have changed (above the battery's power, empty or full, outside the smart modes) is kept apart as *out of reach*. Yesterday stays in the attributes.
- **The relay as the device reports it:** the attributes count closes, opens and flips of direction from the device's *AC state*, next to *Relay switches*, which counts what the integration ordered. A change of direction at a small limit keeps the relay closed.
- **What the next versions need:** how long after a stop of its own the demand comes back, by hour of the day, and how long a demand from standstill lasts, by size.
- **A one-second meter spike just after a stop** is counted, not filtered.
- **Two new settings** per battery: *Relay cost* (0.005 by default) and *Cost price* (0.25 per kWh by default). They change only the figure, never the control. *Reset settings* takes them back. Tick *Rebuild dashboard* for the new tiles.
- **Trace:** a new column `ac_status`. The log at debug level says when a *Start after* wait begins, at which demand and what runs.
- **Unchanged:** the control, all thresholds and timers, and the cluster.

### v1.9.3 — Soft start as two settings

**One change to the control.** It concerns the soft start of v1.9.2: its window and a minimum become settings, with defaults that keep the short runs of v1.9.2 away.

- **A demand without a jump starts after `Soft start after`:** a demand that stays at least `Soft start above` on every reading and has no jump in the window starts a battery at rest after `Soft start after` (10 s by default) instead of after `Start after`. In v1.9.2 the window was a fixed 3 s, without a minimum.
- **A jump still waits:** 500 W or more within `Soft start after`, the way a kettle, a coffee machine or an oven begins, waits `Start after` as before, and is counted under *Skipped peaks* when it is over in time.
- **A small surplus waits again:** a demand that dips under `Soft start above` (100 W by default) during the wait, like the surplus of a cloudy afternoon, waits `Start after`; in v1.9.2 it started after 3 s, and on a cloudy afternoon such a run often stopped again within a minute or two.
- **Two new settings,** per battery and on a battery cluster and a Virtual cluster, after *Raise after*: `Soft start after` (s, 0 to 30, default 10, 0 = off, never longer than `Start after`) and `Soft start above` (W, 0 to 500, default 100). They take effect at once, without a restart; *Reset settings* takes them back to their defaults. Tick *Rebuild dashboard* for the two new tiles.
- **The status after a stop of its own** names both times: *starts again above 70 W for 30 s, 10 s from 100 W without a jump*.
- **Back to v1.9.2:** `Soft start after` 3 and `Soft start above` 0. **Back to v1.9.1:** `Soft start after` 0.
- **Unchanged:** a change from a direction that still runs waits `Start after`; the start when a smart mode begins; `Start after` itself, which also stays the upper limit; the stop rule, the thresholds, `Raise after`, the trim loop and the cluster.
- **Replayed** on all recordings: as many starts and short runs as v1.9.1 and fewer than v1.9.2, with a little less from the grid and to it than v1.9.1; the wait from standstill 10 s instead of 30 s for a demand without a jump.

### v1.9.2 — Only a jump waits Start after

**One change to the control.** It concerns a start from standstill in the smart modes.

- **A demand without a jump starts after 3 seconds:** a demand that stays under 500 W in its first 3 seconds starts a battery at rest after those 3 seconds instead of after `Start after`. Sunset, a cloud, a fridge or a base load that grows is no peak, and until v1.9.1 it came from the grid for the whole of `Start after`.
- **A jump still waits:** 500 W or more within the first 3 seconds, the way a kettle, a coffee machine or an oven begins, waits `Start after` as before, and is counted under *Skipped peaks* when it is over in time.
- **Unchanged:** a change from a direction that still runs waits `Start after`; the start when a smart mode begins; `Start after` itself, which also stays the upper limit; the stop rule, the thresholds, `Raise after`, the trim loop and the cluster.
- **Replayed** on all recordings: less from the grid and less to it, and the wait from standstill a few seconds instead of 30 s for a demand without a jump; in return some more starts and short runs, on days when the house hovers around its threshold.

### v1.9.1 — No wait when a smart mode begins

**One change to the control.** It concerns the first start after entering a smart mode.

- **A demand that stands when a smart mode begins starts the battery at once:** after a restart or a reload of Home Assistant, and when the Operation mode changes from standby, a quick mode, manual or follow, or from one smart mode to another. Until v1.9.0 the battery waited `Start after` here as for a peak that has just begun, although the demand was there already: a planner that switched to a smart mode got the battery moving 30 s later.
- **Unchanged:** a demand that begins later in the mode waits `Start after`; a direction still running at the switch ends first, and the other one then waits as any change of direction does; `Start after` itself stays as it is set.
- **Replayed** on six switches into a smart mode in recorded traces: the first start at once instead of after 30 s, with less from or to the grid in the first minute; over all recordings the starts and short runs stay as in v1.9.0.

### v1.9.0 — Start after on every reading, and no small limit left standing

**One change to the control.** It concerns what the battery does at low demand in the smart modes.

- **A running direction ends before the other starts:** a battery that still runs a small limit, under the deadband of 60 W, is balanced like any running direction, with its stop rule and the trim loop, until it ends the usual way. Until v1.8.9 it gave way as soon as the grid asked 5 W the other way, and the small limit stood unbalanced while the start logic waited for the start threshold: up to 12 minutes discharging 48 W into an exporting grid, or 7 minutes charging 31 to 48 W from an importing one.
- **`Start after` counts on every meter reading, whatever runs:** one reading that does not ask for a direction starts its time again, and the start comes on the reading the time is over: 30 s is 30 s, not 30 to 40 s as at the next poll; with `Start after` at 0 the first reading past the threshold starts the battery. Until v1.8.9 it counted once per poll and only while nothing ran: the start time of a peak met while charging could stand for minutes, and one reading past the threshold then started or reversed the battery at once.
- **Skipped peaks:** also a peak asking for the other direction while one runs, and always with its real length; until v1.8.9 a stale start time could file a peak of several minutes. A wait counts only when the demand reached 500 W, the floor *Followed peaks* already has, and stood on two readings at least a second apart: a grid hovering around the start threshold is no peak, and neither is the one reading in which the meter lags behind the battery after a peak. The end of a direction is always written, also with a *Mode threshold* above the run floor of 30 W.
- **What changes when:** a change from a quiet direction to the other waits `Start after`, as a start from standstill does; with `Start after` at 0 a quiet direction gives way at the start threshold, not at 5 W; with `Start after` under about 20 s such a change can take a little longer than before, since the old direction ends first.
- **Replayed** on a recorded day of measured house load (about 7 hours of smart matching, with sun, a boiling-water tap, a coffee machine and a sunset) on the controller itself: starts or changes of direction without `Start after` of continuous demand 18 → 0, changes of direction 25 → 0, a small limit standing longer than `Stop after` 4 → 0, export while discharging after a load drops 228 → 17 s, short runs 10 → 3, a start 30 s after the demand began instead of 30 to 40 s; 32 Wh less to the grid, kept in the battery instead. The same with `Start after` at 10 s and at 0 s.

### v1.8.10 — A notification you can ignore, and clearer displays

**Nothing in the control changes.** A notification that can be ignored on a second Home Assistant, and clearer displays: *Plan* without a day plan, the state of charge of a cluster, and the power axis on the cluster's *History*.

- **The notification *… keeps a limit in standby* can be ignored:** it explains where the limit comes from, and its button now only hides it instead of stopping the battery. To stop the battery, choose standby again or another *Operation mode*. On a second Home Assistant next to your own, the notification stays away while that one stays in standby; nothing is written to the battery. Leaving standby ends the ignore, so a limit left behind later is reported again.
- ***Plan* without a day plan:** with Price bands, Fixed tariff, or a day plan that cannot plan, *Plan* now shows `none` (*No day plan*) with the reason as attribute `reason`, instead of becoming unavailable. *Expected margin* stays unavailable without a plan.
- **State of charge of a cluster in whole percent:** the battery cluster and the Virtual cluster show 5 %, as a battery does, instead of 5.0 %.
- **Charts:** the power axis on *History* of a battery cluster and a Virtual cluster moves in the same steps as the chart of today and tomorrow (500 W per battery or copy), instead of a scale of its own. Press *Rebuild dashboard*.
- **Docs:** tested setups for the SolarFlow 1600 AC+ and for the 2400 AC+ with a Tasmota reader.
- **Tests:** the repair explains on one screen and its button only hides it, writes nothing and holds only in standby; *Plan* without a plan and its reasons; the precision of the cluster's state of charge; the power axis of every *History* chart of a cluster.

### v1.8.9 — Guides and a fuller introduction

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

### v1.8.8 — The controller in parts

**Nothing in the control changes.** The code that steers a single battery is split into parts, so the next changes to it are smaller and easier to check.

- **The controller in four files:** `controller.py` keeps the mode loop, the modes, the readings, the writes and the status; `trim.py` holds the trim loop and what it learns from the meter; `protection.py` SOC protection and the device's bounds; `lowdemand.py` stopping, starting and raising at low demand. The methods are unchanged, line for line, and run on the same object as before.
- **Cluster status while the primary winds down:** after a switch from a quick to a smart mode the primary still holds the limit of the quick mode until its own loop takes it down. The reason now reads *… is primary, charge, winding down* instead of looking as if the cluster wants to charge.
- **Copies keep their point across a restart:** a copy's state of charge is kept to two decimals and shown rounded half up; a copy at 4.52 % that showed 5 % no longer comes back at 4 %, one point under a floor of 5 %.
- **History tab without misleading trends:** the four efficiencies, *Usable capacity* and *Standby draw* show their value without a trend. A tile's trend scales to its own lowest and highest point, so an efficiency between 95.1 and 95.2 % looked like a deep dip and a standby draw between 4 and 5 W like a jump. The counters, *Response time*, *Grid tracking error*, *Realized margin* and the profiles keep their trend. Only after *Rebuild dashboard*.
- **Tests:** the reason while winding down, and while a direction is still asked; a new installation writes nothing to the battery, built as the integration builds it and run over many polls with a limit of the app, a limit from flash, an empty and a full battery; a copy restored at a half point.

### v1.8.7 — Measured profiles, a History tab for the cluster, sturdier releases

**One change in the control: at its lower bound a battery stops a small charge the integration wrote itself.** Besides that, the battery measures more of its own use, the cluster gets its history, a limit left behind in standby gets a repair, and the documentation is split up.

- **A small charge of its own does not linger at the lower bound:** a battery held at 0 at its lower bound left a charge limit of up to 50 W standing, as the device's own protection (since v1.7.5). A limit of that size the integration wrote itself — a battery of a cluster that was given 50 W to charge and then 0 — now goes to 0 as well, within one poll; before, it kept charging at that limit until the cluster gave it something else. A limit the device set itself is still left alone. Seen on the copies of a Virtual cluster at 4 % with a floor of 5 %. Replay of that case: before, the battery charged on for all 11 minutes; now it stops at the next poll; the cluster nights of the replay are unchanged.
- **Efficiency per power:** *Measured charge efficiency* and *Measured discharge efficiency* carry the efficiency per band of AC power (`curve`), only from stable stretches; a fit of the loss as a + b·P + c·P² (`loss_fit`); and the curve corrected by the measured round trip (`round_trip_factor`, `stages`). A fit only from bands that differ in power, stages only within the bands measured. See [Measured diagnostics](#measured-diagnostics).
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

### v1.8.6 — SOC protection leaves the device's own drop alone

**An empty battery no longer charges from the grid just because the device reports one point under its lower bound at rest.**

- **SOC protection starts 2 points under *minSoc*** (was: under *minSoc*), for `direct` and `price_control`, on a battery and on a cluster. The device closes discharging at *minSoc* and then reports one point lower within the hour, and stays there; protection charged from there at full power, often in the expensive evening, only to discharge it again.
- **`price_control` charges at once 3 points under *minSoc*** (was 2); between 2 and 3 points under it waits for the cheapest quarter or the sun, as before.
- The target stays *minSoc* + 5; `off` and standby are unchanged. With a planner of your own that charges the battery itself, `off` is the setting to use.

See [SOC protection: when and at what price](#soc-protection-when-and-at-what-price).

### v1.8.5 — SoC balance: the battery with the most energy works

**In a battery cluster or a Virtual cluster the SoC now decides which battery works; how many work at once stays as it was.** Nothing changes for a single battery.

- **SoC balance** (new, on the battery cluster and the Virtual cluster, after *Concentrate below*, 0–50 points, default 15): when a direction starts, the battery with the most energy for it becomes primary — discharging the fullest, charging the emptiest — if its SoC leads the current primary by more than this. A primary that runs is not replaced for its SoC. 0 gives the choice of v1.8.4.
- **Secondaries by energy:** above *Concentrate below* the secondaries share the same total as before, by the energy each has for the direction.
- **Efficiency first:** a low load is not spread over more inverters to even out faster; the batteries even out over days. Replay of a night of house load on the cluster's own distribution: the same energy lost, the same number of starts, the spread falling instead of rising; on a sunny day the surplus goes to the emptiest first.
- **Status:** `soc_spread` and `primary_changes_today` on the cluster status; a change of primary names both SoCs.
- *Reset settings* of a Virtual cluster takes *SoC balance* back to 15. Tick *Rebuild dashboard* on the cluster for its tile.

See [SoC balance](./docs/cluster.md#how-it-regulates).

### v1.8.4 — A noisy meter, a dashboard per battery

**A meter that jumps by a hundred watts from one reading to the next no longer makes the battery chase its noise.** Nothing changes on a quiet meter.

- **Trim threshold follows the noise:** the trim loop keeps the median step of the meter over its last 300 readings and ignores a correction smaller than twice that; `Trim threshold` stays the floor. On a noisy meter far fewer writes, with as much or slightly less import and export; on a quiet meter the same as v1.8.3. The controller status shows `meter_noise_w` and `trim_threshold_w`. See [the threshold](#one-rule-never-order-the-same-watts-twice).
- **A dashboard per battery:** with more than one battery, every battery gets a dashboard of its own at `/zendure-restapi-<last four of the serial>`, titled with its name and the last four, for example *Zendure SolarFlow 3000 Mix AC+ (…a1b2)*, as a cluster names its members. One battery keeps the dashboard Zendure RestAPI at `/zendure-restapi`. Adding a battery moves nothing: a dashboard keeps its address, and its title follows the number of batteries at the next start; a title you chose yourself is left alone. See [Dashboard](#dashboard).
- **SOC protection that waits says so in the status:** with *SOC protection* `price_control`, the wait for the cheapest quarter or, under the fixed tariff, for the sun is now part of the status text, not only of the attribute `soc_protection_waits`.
- **Buffers, thresholds and waiting times in one table:** under [Buffers and thresholds](#buffers-and-thresholds), with what each holds back; `docs/low_demand.md` adds *Raise after*, *Direction change delay* and the buffers to its table.
- **Spot price excl. VAT by default:** a new Price Control expects a price sensor with the spot price excl. VAT, as the recommended EPEX Spot *Market price* gives it. An existing Price Control keeps its choice.
- **Tests on GitHub:** the workflow *Validate* runs the repository tests as well.

### v1.8.3 — Raise after: no more chasing short peaks on a running battery

**A battery that already discharges no longer follows a short peak, and exports it again, a few seconds later.** On by default, at 15 s; 0 gives the behaviour of v1.8.2.

- **Raise after** (new, per battery and on a battery cluster and a Virtual cluster, after *Start after*): a running discharge goes up for a demand more than a margin above its running limit (a fifth of the limit, at least 100 W) only once that demand has lasted this many seconds. Lower and small rises go at once; charging is not held. A held rise that falls back in time counts under *Skipped peaks* as *while running*. See [Raise after](#raise-after).
- **Followed peaks** (new measured diagnostic, on *History* after *Skipped peaks*): rises of at least 500 W of a running discharge that came back within 60 s, with the energy the grid gave and took meanwhile and the longest of the day. Both counters take a rise as a peak from 500 W; the hold itself keeps its margin.
- **Cluster totals:** the status of a battery cluster and of a Virtual cluster carries `skipped_peaks`, `skipped_peaks_today`, `followed_peaks` and `followed_peaks_today`, added up over its batteries. A battery cluster and a Virtual cluster have a *Raise after* of their own (0 to 120 s, 15 by default, on the *Cluster* tab after *Start after*), which every battery taking part follows, the copies included, as with *Start after*; outside a cluster a battery uses its own. *Reset settings* of a Virtual cluster takes it back to 15 s.
- **Reset settings** on a battery takes *Raise after* back to 15 s as well. Tick *Rebuild dashboard* on the battery for the two new tiles, and on a cluster for its *Raise after*.

### v1.8.2 — A fixed tariff by the sun, Price bands, and a shorter README

**Price Control gets a third way to decide, for a fixed-price contract; *Fixed prices* is now called *Price bands*.**

- **Fixed tariff:** a new *Decision* `fixed_tariff`, without a price sensor: *Fixed import price* and *Fixed export price*, *Sunrise mode* and *Sunset mode*, *Sunrise offset* and *Sunset offset*. By day (sunrise + 60 min to sunset − 30 min by default) `smart_charge_only`, by night `smart_matching`; both `standby` with *Net metering* on. Status `sun_up` or `sun_down`, with the window of the day and an advice for *Stop charging below*. See [Fixed tariff](#fixed-tariff).
- **Price bands:** the decision called *Fixed prices* (`fixed_prices`) is now *Price bands* (`price_bands`); it works as before, and a stored `fixed_prices` is taken over by itself. An automation that selects `fixed_prices` must select `price_bands` now.
- **Price sensor optional:** adding Price Control no longer needs a price sensor; the fixed tariff works without one.
- **Dashboard:** the *Price Control* tab shows what the chosen decision uses; what a decision does not use is hidden. The *Day plan* section is gone: the *Price Control* section is the full width, with on one row the switch, *Status*, *Decision*, *Net metering*, *Plan* and *Expected margin*; no badges of the plan in a heading any more. *Net metering* is always shown, as it applies to all three. *Day plan*: the plan, the expected margin and the plan text, the modes per band, *Minimum margin* and *Expected house load*. *Price bands*: the two prices and the modes per band. *Fixed tariff*: its own section with the two prices and both offsets as sliders, the modes by day and by night, in its heading the times of the day, and *Fixed export price* only with *Net metering* off; the factors and surcharges of the formulas and the *Electricity price* are hidden. Tick *Rebuild dashboard* on the battery and on the cluster.

- **A shorter README:** the price setup in steps moved to [Setting up spot prices for the day plan](#setting-up-spot-prices-for-the-day-plan); the README keeps what you need and the Dutch tariff in one paragraph. The app screenshots (*Add to HEMS*, *Safe power setting*) are now also under *Get started*. The flash memory point in *Why this integration* is one plain sentence.
- **SOC protection in short:** a summary above [SOC protection: when and at what price](#soc-protection-when-and-at-what-price).
- **[Peaks, negative prices and the sun](#peaks-negative-prices-and-the-sun):** what the day plan and the smart modes do with a capacity tariff, a negative price and solar surplus.
- **Guides:** an index of the guides in `docs/` ([docs/README.md](./docs/README.md)).
- **Virtual cluster: the copies keep their state across a restart.** In every Operation mode but *Follow source*, a restart of Home Assistant or a reload picks up the copies' state of charge and stop memory where they were, instead of centring them on your battery again. Kept in the options of the Virtual cluster, like its settings; no file of its own, no entity, no history. *Follow source* and *Reset* centre as before. See [docs/virtual_cluster.md](./docs/virtual_cluster.md).
- **SOC protection under the fixed tariff waits for the sun:** with *SOC protection* `price_control` and Price Control on the *Fixed tariff*, a battery or cluster under *minSoc* charges from solar surplus by day and from the grid only at the end of the day or after 6 hours; at night it waits for the day if that comes within 6 hours. Before, it charged from the grid at once, as there was no price list. The option is now called just *Price Control*: it follows the chosen decision. See [SOC protection: when and at what price](#soc-protection-when-and-at-what-price).
- **Charts start at zero:** the power axis of every chart (*History*, *Price Control*, the cluster) no longer reaches a full charge below zero when nothing is charged or exported; the zero line stays in view and the axis goes below it only as far as the data does. Tick *Rebuild dashboard*.
- **Dashboard template in its own folder:** the dashboard template moved to `custom_components/zendure_restapi/templates/`; `scripts/build_dashboard_yaml.py` reads it there to generate the sample dashboards.

### v1.8.1 — SOC protection of a cluster at the cheapest price, and faults on the Cluster tab

**A cluster whose batteries are all empty can wait for the cheapest period, and the Cluster tab flags a battery with a fault.** Nothing to set: `direct` stays the default.

- **SOC protection `price_control` on a cluster:** the *SOC protection* select of a battery cluster and a Virtual cluster offers `price_control` too. With every battery under its *minSoc* the cluster waits for the cheapest period within 6 hours from the price list of its own Price control, and charges directly without one, after 6 hours, or with a battery 2 points or more under its *minSoc*. Once it charges, each battery carries on to its *minSoc* + 5. See [SOC protection: when and at what price](#soc-protection-when-and-at-what-price).
- **Faults on the Cluster tab:** a red badge in the heading of the *Cluster* tab when a battery of the group reports *Error* or *Second controller*, named after the battery, and only while it is on. Tick *Rebuild dashboard*.

### v1.8.0 — Price control for a cluster

**Price control can steer a battery cluster or a Virtual cluster: one day plan for all its batteries together.** Nothing changes for a battery that has its own Price control.

- **Price control for a cluster:** when you add Price control you can choose a battery cluster or a Virtual cluster as well as a battery. The day plan adds up the usable and stored energy of the batteries taking part and the power the cluster may ask of each, and Price control writes the cluster's Operation mode; the cluster divides it over its batteries. On a Virtual cluster this gives a day plan for batteries you do not own; it leaves *Follow source* the moment Price control writes a mode. See [For a battery cluster or a Virtual cluster](#for-a-battery-cluster-or-a-virtual-cluster).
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

### v1.7.6 — SOC protection at the cheapest price, a cluster that protects, and a gap at the start

**SOC protection can wait for the cheapest price, a battery cluster charges its batteries when all of them are empty, and a battery starts a little above where it stops.** Nothing to set: the defaults keep the behaviour of v1.7.5, apart from the gap at the start and the cluster that protects.

- **SOC protection is a select:** on a battery `off`, `direct` (default) or `price_control`, in place of the switch: a switch that was on reads as `direct`, one that was off as `off`. `price_control` charges from under *minSoc* in the cheapest period within 6 hours, from the price list of the battery's Price control, and directly without one, after 6 hours, or 2 points or more under *minSoc*. The entity is now `select.…_soc_protection`; `switch.…_soc_protection` is removed, so an automation that switched it needs `select.select_option`. See [SOC protection: when and at what price](#soc-protection-when-and-at-what-price).
- **SOC protection on a battery cluster:** a *SOC protection* select on the cluster and on a Virtual cluster, `off` or `direct` (default). With every battery under its *minSoc* the cluster charges them all from the grid, each to its *minSoc* + 5, and its status reads `protecting`. With one battery still holding charge nothing changes. Until now all batteries empty stayed empty until the sun or `quick_charge`. Direct only; at the cheapest price with Price control for a cluster.
- **Dashboard:** *Skip flash write* moves to the top row, shown without a toggle: the integration sets it itself. In *Device control* *Meter source* moves up next to *Converter mode*, and *SOC protection* follows as a selector as wide as *Converter mode*, next to the SOC limits. Tick *Rebuild dashboard*.
- **The Charge power limit is not raised from Home Assistant:** like the Inverter power limit since v1.6.10, its slider goes up to the value the battery reports, a higher value is refused with a pointer to the Zendure app (*Safe power setting*), and nothing is written before the battery has reported it. The app allows per battery type how high it may go; a new battery has both limits at 800 W. Until now its slider ran to 5000 W. See [The Safe power setting is the ceiling](#before-you-start).
- **A meter restart is logged as a meter:** a Zendure P1 meter that restarts is logged as *restarted (messageId, unreachable for 4 s)*, without the control state of a battery; until now the warning listed acMode, inputLimit, outputLimit and smartMode as None, as if they had been lost.
- **A gap at the start:** with a stop limit set, a direction starts only a fifth above it, at least 20 W: 50 W stops, 70 W starts; 80 W stops, 100 W starts. A load hovering just above the stop limit no longer starts and stops the battery again and again. With the stop limits at 0 nothing changes. See [Stopping at low demand](#stopping-at-low-demand).
- **Defaults and docs, republished:** the tariff defaults follow a Dutch dynamic contract exactly: *Import surcharge* 0.1308481 (0.02 supplier fee + 0.1108481 energy tax 2026, both incl. VAT) and *Export factor* 1.00 (from 2027 export = spot + 0.02, no VAT; contract bonuses stay out of the plan); both surcharges take seven decimals; *Discharge efficiency* 95 % by default, like charging; *Stop charging below* 50 W by default, like discharging (was 80 W). A value you set yourself stays. Docs: EPEX Spot *Market price* as the recommended price sensor, Nord Pool set up bare (no VAT, 7 decimals), the purchase cost per Dutch supplier, other countries, and fixed-price contracts; `dashboard/zendure_restapi.yaml` matches what *Rebuild dashboard* builds.

### v1.7.5 — A trace of the cluster, distance from the SOC bounds, and any dynamic contract

**A battery cluster and a Virtual cluster can now be recorded decision by decision, a battery keeps away from its SOC bounds, and a running battery no longer drops out after a short peak.** Nothing to set: the defaults apply.

- **A running battery no longer drops to 0 after a short peak:** right after a short peak the grid shows the export of a battery still ramping down while its measured power lags a sample, and grid + battery − buffer came out below zero: the limit went to 0, the direction ended, and the base load needed a new start after *Start after* — in about one peak out of four on a Virtual cluster. A running direction is now ended only by two mode cycles in a row with nothing to do, or by the stop rule; the first such cycle keeps 30 W running. The trim loop no longer takes a running limit to 0 either. A real change to the other direction comes one mode cycle (10 s) later. See [After a short peak](#after-a-short-peak).

- **Distance from the SOC bounds (issue #8):** SOC protection charges to the lower bound + 5 points instead of just back to the bound; once the device reports empty, the smart modes discharge again only from the lower bound + 5, and once full charge again only from the upper bound − 5. On two SolarFlow 800 Plus at a lower bound of 10 % the battery swung between 10 and 11 % every few seconds. In a cluster a battery held empty or full counts as such. See [Keeping distance from the SOC bounds](#keeping-distance-from-the-soc-bounds).
- **The device's own charge at its lower bound is left alone:** a battery held at 0 no longer writes 0 over the small charge limit the device sets itself at its lower bound, and such a 0 no longer counts as a lost write. Seen on a SolarFlow 800 Plus, where writes were counted as lost against the device's own protection.
- **Counters of the copies:** a copy of a Virtual cluster carries *Skipped peaks* and *Relay switches* on its *Controller status* (`skipped_peaks`, `skipped_peaks_today`, `relay_switches`, `relay_switches_today`, `short_runs_today`); it still has no entities of its own for them.
- **Trace recording shows its row count while it runs:** the switch's `rows` follows every 30 rows; until now it read 0 until the file was closed. The row count is left out of the history.
- **Trace recording for a cluster.** A battery cluster and a Virtual cluster have a *Trace recording* switch: one CSV row per decision, every 2 s, with each battery's role, direction, limits, power, state of charge and status, and on a Virtual cluster the house load and both meters. See [The cluster trace](#the-cluster-trace). A battery's trace file now carries the last four characters of its serial number (`trace_1234_…`), and its rows `role` and `cluster_limit_w` in a cluster. The switch sits under *Operation mode* on the Cluster tab; *Rebuild dashboard* adds it.
- **Price sources: EPEX Spot recommended, fewer named lists.** The day-ahead price is one price per country, from EPEX Spot and Nord Pool alike, so any dynamic contract works with either of them plus your supplier's surcharge. [Other price sources](#other-price-sources-epex-spot-zonneplan-and-more) now says so, puts EPEX Spot first and lists suppliers in the Netherlands and Germany as examples. Named in `price_format` are EPEX Spot, Nord Pool, Zonneplan, Frank Energie and ENTSO-e; Tibber and Energi Data Service are no longer named. Their lists are still read, so a plan does not change; the status shows `price_format: other` instead. For Tibber, choose EPEX Spot or Nord Pool and set Tibber's surcharge in [Your tariff](#your-tariff).
- **A cherry picker, not a whole-house battery:** a new section under [Price control](#a-cherry-picker-not-a-whole-house-battery) on what the day plan uses the battery for, what comes from the grid on purpose and why, what that costs, and what *Expected house load* stands for. No change in behaviour.

### v1.7.4 — Stopping at low demand

**A single battery now stops at low demand by default.** It stops discharging and charging when the demand stays under 50 W for 30 s and starts only after 30 s past the start threshold; a value you set yourself stays. Set both limits and `Start after` to 0 to decide exactly as in v1.7.3.

- **Stop charging below, Stop discharging below and Stop after** (new, per battery, on a battery cluster and on a Virtual cluster): a running direction whose demand stays under its limit for that many seconds stops and rests; it starts again only once the demand has stayed above the larger of the start threshold and the limit for as long. See [Stopping at low demand](#stopping-at-low-demand). 50 W charging and discharging, 30 s by default, on a battery and on a cluster.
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

### v1.7.3 — A dashboard per kind of cluster, clearer names, and a guarded Inverter power limit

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

### v1.7.2 — Several batteries on one phase, and copies in step with your battery

A single battery decides exactly as in v1.7.1. After updating, restart Home Assistant.

- **No false restart warning.** About once a day the battery starts its `messageId` again while it keeps running: reachable, with the same mode, limits and state. That was logged as *restarted (messageId)*; it is now an INFO line and an entry under `message_id_resets` in the diagnostics. A real restart still shows: a gap in the reports, a changed state, or a `smartMode` that drops by itself. A P1 meter keeps the old rule.
- **Battery cluster: several batteries on one phase, up to four.** The phase was a label already — the cluster regulates the total of the connection — but setting up refused two batteries on one phase, which left out houses with a single-phase connection. Any phase may now be chosen for any battery; a cluster takes at most four, and *Add battery* says so when it has four. The load per phase or group is not watched: that is up to the installation (#8).
- **Virtual cluster: copies centred on your battery.** At the start and at *Reset* the copies average your battery's state of charge: each gets your SoC plus its own offset minus the mean offset. When that leaves a copy outside 5–100 %, the whole set shifts, so the differences between the copies stay the offsets you set; before, an offset could vanish against the 5 % floor. The cluster status shows `start_soc_real`, `start_centre` and `start_shift`; each copy's state of charge `start_offset_vs_real`.
- **Virtual cluster: copies in step with your battery.** The model takes the energy per percent your battery was measured to need: the usable capacity over the range it was measured on when discharging, divided by the cells' round trip efficiency when charging. Before, a copy ran 8 % fast charging and 4 % fast discharging. From standstill a copy now reaches full power about 2 s after the first power, as measured, instead of 15 s; a running copy still changes at 200 W/s.
- **Virtual cluster: Max share per copy.** *Max share clone 1, 2, 3*, as on a battery under a real cluster: the most a copy gives or takes in the group, 0 = its own maximum; it applies at once. With a low Max share on the primary and *Concentrate below* at 0 all three copies run at a low load too. Copy 1 gets a *SoC offset* and a *Response offset* too, at 0 by default, so it stays the twin of your battery until you change them.
- **Cluster dashboard in the layout of the battery dashboard.** Tiles under the title, one status text, gauges, the group's settings as sliders, and a chart of today and tomorrow like the day plan chart, with one grid line per 500 W per battery; a Virtual cluster shows the real battery and its day plan in it. The Distribution table gets a *Power* column, and the primary's row reads *own loop* with the direction it runs. Each copy of a Virtual cluster has its settings on its own tab as sliders. Price Control and the device stay on the battery dashboard. Press *Rebuild dashboard* to get it.
- **Status of a secondary:** *held at 0 W by the cluster* and *… as given by the cluster*, for a battery cluster and a Virtual cluster alike; the attribute `coordinated_by` still names the cluster.

### v1.7.1 — A Virtual cluster, and a cluster dashboard

A single battery decides exactly as in v1.7.0. After updating, restart Home Assistant.

- **Virtual cluster (test).** A new entry under *Add integration → Zendure RestAPI*: up to three copies of one battery under a cluster of their own, to see how a cluster regulates in your house before buying one. The copies run this integration's controller on a model of the device — write in the device after 1.8 s, first power ~8 s after a write from standstill, 200 W/s up, a stop in ~3 s, 95 % conversion, 29 or 5 W at rest — with the real battery's maxima, SOC limits and tuning. They steer on a **virtual P1**: house load (real grid plus the real battery's power) times *Load factor* (1–3), minus what the copies deliver. Nothing is written to the real battery, the grid is not claimed, and the copies have no energy counters.
- **Virtual P1 meter.** A device of its own under the Virtual cluster, with Power (the virtual P1), House load, Real grid and Load factor, so the meter can be read and charted like a real one.
- **Settings on the Virtual cluster:** Clones (1–3), Load factor, SoC offset of clones 2 and 3 against the first, which starts on the real battery's state of charge, Response offset of clones 2 and 3 (0–10 s on top of the measured 1.8 s), Operation mode with `follow_source` (the real battery's mode, and so its planner), the group settings of the cluster, and **Reset**: every copy back to the start. Guide: [docs/virtual_cluster.md](./docs/virtual_cluster.md).
- **Cluster dashboard.** *Cluster* (`/zendure-cluster`) for a cluster, *Virtual Cluster* for the Virtual cluster: a *Cluster* tab with mode, status, primary, *Grid at last distribution*, the role, direction and limit of every battery, power and state of charge per battery, a 24-hour chart of the grid against the group and each battery, and the settings; then a tab per battery by name, like the first page of the battery dashboard. The Virtual cluster gets a tab per copy, headed *Virtual Mix n (simulated)* with its offsets, the offsets in the settings named after their copy, and no tab for the real battery. Tabs show their names, not icons. Made once; after a change in the group a notification offers **Rebuild dashboard**, a new button on the cluster and on the Virtual cluster. Deleting the last cluster or Virtual cluster removes the dashboard and its notification, so Home Assistant is as it was before.
- **Ready for Home Assistant 2027.8.** The Virtual cluster looks up and links its devices with the calls Home Assistant 2026.8 introduced, and with the old ones before that version.
- **Next to a battery steered elsewhere.** When this integration only monitors the battery (`standby`, limits set by an automation of your own or a HEMS), give the Virtual cluster a mode of its own: the copies regulate on the virtual P1, the integration writes nothing to the battery, and deleting the Virtual cluster leaves Home Assistant as it was before (tested in a simulation).

### v1.7.0 — A battery cluster: up to three batteries, one per phase

A single battery decides exactly as in v1.6.10. Home Assistant 2025.3 or newer is now required (the cluster's batteries are sub-entries). After updating, restart Home Assistant. Existing entities and automations of a single battery keep working. Tested on a simulator, not yet with real batteries: testers with two or more Zendure batteries are welcome in the [Discussions](https://github.com/windsurf/hassio-zendure-restapi/discussions).

- **Licence: Apache 2.0** instead of MIT, with a NOTICE file. The v1.6 line and earlier stay under MIT.
- **Battery cluster.** A new entry under *Add integration → Zendure RestAPI*: up to three batteries, one per phase, hold the total of the connection at zero together. One battery is primary and runs the single-battery loop, unchanged, on the cluster's meter, buffers and start thresholds; the others are secondary and hold a fixed limit, set at most every 30 s (*Redistribute every*) or sooner when the primary sits at its maximum or at nothing. Below *Concentrate below* (300 W) the primary works alone, which saves the fixed loss of a second inverter. When the load drops away the secondaries are lowered at once rather than the whole group stopping; a real direction change waits until the secondaries have stopped. In the group the cluster, not the single battery's SOC protection, decides about a battery below its floor: it does not discharge and is not charged from the grid against the others. Guide: [docs/cluster.md](./docs/cluster.md).
- **Batteries as sub-entries.** *Add battery*, *Reconfigure* (phase, Priority, Max share) and *Delete* under the cluster. Priority decides who is primary; among equals the battery with the fastest measured response.
- **On a battery in the group** the Operation mode shows `coordinated`, the controller status `secondary` on a secondary, and a new switch **Take part** takes it out for a while. Its own meter, buffers and thresholds are kept but not used. A Price Control entry of such a battery writes nothing and shows `paused`.
- **A cluster that steers nothing blocks nothing.** With no battery taking part, or the group in standby or a quick mode, a battery outside it steers on its own as before.
- **Fixed: standby stops a battery that had just started.** The stop on entering standby was skipped when the last poll did not yet report a limit written moments before, and the battery kept running. When the controller set the limit itself, the stop is now always sent.
- **Not yet:** control per phase, several batteries on one phase, other brands, and a dashboard tab for the cluster (a card to paste is in the guide). The cluster has no grid sensor of its own, as the battery since v1.6.6; its figures are written only when they move, as the energy counters since v1.6.7.
- **Roles:** the batteries of a cluster are *primary* and *secondary*, in every language; the *Controller status* of a secondary reads `secondary`, and the cluster status names its `primary`.

### v1.6.10 — The Inverter power limit is not raised from Home Assistant; standby leaves the battery alone at startup

After updating, restart Home Assistant.

- **Standby writes nothing at startup.** In standby, the integration used to stop the battery after every start of Home Assistant and every reload of the entry (both limits to 0, `smartMode` 0), because standby is the default mode. Now, when standby is already the chosen mode at startup, nothing is written: a battery that is only watched, or whose limits were set by hand, keeps them. Switching into standby from another mode, or choosing it again, stops the battery as before. If this integration wrote a limit earlier in the same Home Assistant session and has not stopped it yet, the stop is still sent once. See [Standby stops the battery, once](#standby-stops-the-battery-once). Thanks to the Home Assistant review.
- **The stop is not skipped when the report lags.** When you switch to standby right after the integration wrote a limit, the last report can still read 0, and the stop was skipped as a no-op: the battery kept running at the limit while the status read *passive*. Now, when this integration wrote a limit, the stop is always sent in full. At startup nothing is owned yet, so standby that is already chosen still writes nothing.

- **The Inverter power limit is lowered here, never raised.** `inverseMaxPower` is the battery's ceiling for feeding into the grid, set by the grid code and the registration with your grid operator. Its slider used to reach 5000 W, and any value was written. Now the slider reaches as far as the value the battery reports; a higher value, by hand or from an automation, is refused with a message and nothing is written. Without a reported value nothing is written either. Raise it in the Zendure app (*Safe power setting*). An automation that raises it gets an error from now on. See [The Safe power setting is the ceiling](#before-you-start).
- **The day plan across the change of clocks.** With Nord Pool as the price sensor, the night the clocks go back lost an hour of prices (02:00 summer time and 02:00 winter time read as the same quarter), and the night they go forward made one quarter 75 minutes long. Every price time is now read as a moment with its own UTC offset, so both nights give each quarter once, a quarter of an hour long. Prices given as text with an offset (EPEX Spot, Zonneplan and others) were already right. The control loop was not affected.
- **Docs: the time axis on the day the clocks change** is added to [Known limitations](#known-limitations): the labels of a chart that starts at midnight can be one hour off after the change; the data and the *now* line are right.
- **A Smart Meter 3CT that was added as a battery.** Before v1.6.7 the 3CT was added as a battery. Since v1.6.7 its entry turns into a meter entry by itself, but the battery entities it had (controller status, operation mode, the power and buffer settings) stayed behind as *unavailable*. They are now removed when the entry loads. The meter's own entities stay, and so do the ones that are disabled by default. A meter you add now is called *Zendure Meter*; it was *Zendure Zendure Meter*. Entries made earlier keep their names and entity ids.
- **Tests.** `tests/test_dst.py`: both nights, with Nord Pool and with prices as text. `tests/test_inverter_limit.py`: the slider, a raise refused, a lower value written, no reported value (with the message that says the battery has not reported it yet), and *Charge power limit* unchanged. `tests/test_leftovers.py`: the battery part of a former battery entry is removed, the meter stays. `tests/test_meter_probe.py`: the generic meter name has no brand in it. `tests/test_write_contract.py`: standby at startup writes nothing, a reload after an own limit stops it once, switching to standby still stops, a limit written moments ago is stopped even if the report reads 0, and a battery that rests is still left alone.

### v1.6.9 — Price Control holds the last prices

The control loop decides as before. After updating, restart Home Assistant; to get the version tile and the shorter status card, tick *Rebuild dashboard* under the battery's **Configure**.

- **Prices held through an outage.** When the price sensor becomes unavailable, loses its list or gives a shorter one, Price Control carries on with the last list it read until that list has run out, instead of falling back to the in-between mode while the prices of the rest of the day were already known. The current price comes from the held list too, so *Import price*, *Export price* and the realized margin keep a value. A new list that reaches at least as far ahead replaces the held one. The status keeps showing the band; the new attributes `prices_held` and `prices_held_until` show when it runs on a held list. Nothing is stored across a restart. See [When it writes](#when-it-writes).
- **The version that runs, on the dashboard.** *Controller status* carries the attribute `integration_version` (not recorded), and the first tab shows it as the tile *Integration*, next to *Error*. HACS shows the version it last downloaded, which differs after a manual install; see [Installation via HACS](#installation-via-hacs).
- **A shorter status card.** The text card under *Operation mode* names the controller entity once; it shows the same.
- **Docs: Tibber via EPEX Spot**, tested by a user; EPEX Spot *Market price* can be all-in; rebuilding the dashboard with *Rebuild dashboard*. See [Other price sources](#other-price-sources-epex-spot-zonneplan-and-more) and [Dashboard](#dashboard).
- **Tests.** `tests/test_pricecontrol.py`: an outage, a source that drops tomorrow again, a held list that runs out, and the new day at midnight. `tests/test_dashboard.py`: the version tile, the status card and the version attribute.

### v1.6.8 — What happens with a Zendure firmware upgrade

A firmware upgrade restarts the battery, and it comes back with the limits it kept in flash. The control loop decides as before; nothing in this version writes to the battery by itself.

- **Device restarts recognised.** A `messageId` that starts again, or a `smartMode` that drops to 0 without being written, is a restart; a report that is only late is not. `messageId` counts in 8 bits and turns from 255 to 0 about every 41 minutes; that alone is not a restart. The diagnostics download lists the last five under `restarts`, with the limits and status keys before and after. In the trace the limits that came back read `restart`, not `mode` or `foreign`.
- **A repair when standby comes back with a limit.** Choosing standby again sends the standby command again and the repair goes away. In other modes the controller writes its own limit anyway.
- **New keys in the report raise a repair**, with the moment each key was first seen in the diagnostics (`unknown_keys_first_seen`).
- **Remaining discharge time** reads unknown instead of 59940 min, the value the battery reports when no discharge time applies.
- **Loads on a clean Home Assistant.** The integration imported `async_timeout` without declaring it; recent Home Assistant releases no longer bring it along. It now uses Python's own `asyncio.timeout`.
- **Ready for Home Assistant 2027.10.** The meter picker read `DeviceEntry.config_entries`, which stops working there; it reads `config_entry_id`.
- **Tests in the repository.** `tests/` holds what the integration writes per mode and the restart case above, see [Tests](#tests).
- **Calmer charts.** The power charts on *History* and *Price Control* draw grid, charging, discharging and solar as areas with an even fill and a 1 px line. The state of charge is a thinner dashed line, and the grid lines are light and solid. *Last 30 minutes* and *Last 4 hours* average every series per 10 s, so a battery that switches shows a straight edge and short peaks stay visible. *Last 24 hours* and the day plan chart read the 5-minute statistics, placed in the middle of each block, with a gentle curve (ApexCharts Card 2.1 or later). To get them, tick *Rebuild dashboard* under the battery's **Configure**.
- **Docs:** a section [What happens with a Zendure firmware upgrade](#what-happens-with-a-zendure-firmware-upgrade).

### v1.6.7 — A smaller database

The control loop decides as before, and every reading it uses is still recorded at full resolution. What changes is how often figures derived from those readings are written.

- **Energy counters in steps.** The energy registers of an external meter (YouLess, HomeWizard) and the counters the integration integrates itself (battery, Zendure P1 meter) are written per 0.01 kWh or once a minute, instead of on every watt-hour. A register in steps of 0.001 kWh wrote a database row once a second or more. The statistics and the Energy dashboard take hourly totals and are unchanged; on a stop or reload the latest total is written first.
- **Telegram age is no longer a sensor.** It wrote a row with every telegram, a figure the timestamp of each power reading already holds. The age of the last telegram, in seconds, is in the diagnostics download (Device → Download diagnostics); the entity is removed on the first start.
- **Chart axes follow the data.** The power axis of every chart moves in steps of 500 W, with a label per 1000 W, and reaches at least a full charge below zero. A fixed axis cut off an export larger than a full discharge; a step of 1000 W added an empty band for a reading of 3003 W. In the 30-minute and 4-hour charts, charging and discharging are drawn as steps from the raw readings, so a start after a quiet spell shows as a straight edge. Recreate the dashboard to get it.
- **The database, documented.** A section on what the integration writes per day, and how to make it smaller yourself with the recorder's `exclude` or `recorder.purge_entities`. See [The database](#the-database).
- **The Zendure Smart Meter 3CT is recognised as a meter** instead of a generic SolarFlow (#7). It reports no `meterType`; a report with `total_power` and none of a battery's keys is a meter now. An entry made before this release becomes a meter entry by itself at the next start; it keeps the old entry's names, and adding the meter again gives the right ones.
- **Docs: a tested setup added.** SolarFlow 2400 AC+ with one pack and a Zendure Smart Meter 3CT, read out by a user (#7).
- **Docs: when the price source drops out.** What Price Control does without a price list, why a supplier's price service can be down for hours (as during the PHP2Shell emergency patches), and Nord Pool or EPEX Spot as a price source that keeps working.

### v1.6.6 — History charts and solar from outside the battery

The control loop decides as before; the dashboard, the battery's options and one entity change. After updating, restart Home Assistant, then tick *Rebuild dashboard* under the battery's **Configure** to get the new view. Your own changes to that dashboard are lost; a copy of it in another dashboard keeps them.

- **History.** The view *Measured* is now *History*: four charts on top — the last 30 minutes live, the last 4 hours, the last 24 hours and 30 days of daily totals — and the measured diagnostics under them. See [Dashboard](#dashboard). Its address is now `/zendure-restapi/history`.
- **Solar from outside the battery.** Under **Configure**, a power and an energy sensor of a micro inverter or second inverter. The PV series of the charts show it, instead of the battery's own PV while that has produced nothing, or beside it. Display only; control does not need it.
- **The grid reading in the dashboard is the meter's own sensor.** *Grid power (in control)* of v1.6.5 is gone again: it repeated a meter's reading under a new entity, without that meter's history. The grid gauge, the grid tile and the Grid line of the charts now name the sensor of the meter *Meter source* picks — the Zendure P1 meter or the external one — with its history. After switching meters, replace the dashboard to follow.
- **Pack names.** A pack entity that kept its old name *Battery N …* in the entity registry after the move to *Pack N …* gets the integration's name again. A name you chose yourself stays.
- **Price list on the price sensors.** *Import price* and *Export price* carry the price of every quarter of today and tomorrow as attribute `prices` (not recorded), for automations and your own dashboards.
- **History without the text block.** The explanation above the measured diagnostics is gone; it is in [Measured diagnostics](#measured-diagnostics).
- **Replace the dashboard.** A new option under **Configure** replaces the existing dashboard with a fresh one, instead of deleting it first.
- **Price Control tab.** The text block under *Decision* is gone (the choices are explained in [Price control](#price-control)). With solar from outside the battery, *Battery and grid* shows it next to the battery power. The day plan text and chart have a row of their own, full width; the chart shows today and tomorrow. Its state of charge axis reads 0, 25, 50, 75, 100 %; PV and state of charge there come from the 5-minute statistics, so their line no longer starts late when the value stood still.
- **Tibber.** Price Control names a Tibber price list (`price_format: tibber`), read from a template sensor filled by `tibber.get_prices`.

### v1.6.5 — The grid reading that steers; meters from Home Assistant; EPEX Spot and Zonneplan prices

The control loop decides as before. After updating, restart Home Assistant; to get the new dashboard, delete it and tick *Create the Zendure RestAPI dashboard* under **Configure**.

- **Grid power (in control).** A new sensor on the battery: the grid power the control loops act on, from whichever meter *Meter source* picks, with that meter as an attribute. With *Meter source* on `auto`, or after switching it, the gauge used to show the Zendure P1 meter while another meter was steering. The grid gauge, the grid tile under Price Control and the grid line in the day plan chart now show this sensor. Add it to the recorder if you filter it, or the chart line stays empty.
- **More price sources for the day plan.** Besides Nord Pool, the day plan now reads the price lists of **EPEX Spot** (HACS) and the **Zonneplan** integration, and those of ENTSO-e, Frank Energie and Energi Data Service. Nothing to set: choose the sensor in Price Control and set *The price sensor holds* ([table](#other-price-sources-epex-spot-zonneplan-and-more)). The status sensor shows the list it found in `price_format`. Replayed on one day of prices: EPEX Spot market price, EPEX Spot total price and Zonneplan gave the same plan, quarter for quarter.
- **A meter from a Home Assistant device.** The setup menu offers three meters next to the battery: the Zendure meter, an *External grid meter over IP* (HomeWizard, YouLess, EcoTracker, Shelly Pro 3EM) and an *External grid meter from Home Assistant*. The last one now takes a whole device — a Shelly, a DSMR reader, an inverter's grid meter — and recognises its power sensors: a net total, import minus export, or the sum of the phases, with profiles for Huawei, SMA, Enphase and SolarEdge and an option for meters that read export as positive. Choosing a YouLess, HomeWizard or Shelly Pro 3EM device offers it over IP instead, which is faster. Sensors chosen by hand still work as before. Every external meter now reports its `update_interval`, and one slower than 2 s raises a repair: through Home Assistant a YouLess updates every 10 s, too slow to steer. See [A meter from Home Assistant](#a-meter-from-home-assistant).
- **Which price sensor.** The *Price Control* tab of the dashboard shows the price sensor in use and the price list found in it, or that there is none.
- **Leftovers removed.** The *Net metering mode* select of v1.6.0, replaced by the in-between mode in v1.6.1, stayed in Home Assistant as "no longer provided". It is removed when Price Control starts; nothing used it.
- **Pack, not battery.** Pack entities are now named *Pack N …* instead of *Battery N …*, in all eleven languages, and the dashboard sections *Pack 1*, *Pack 2* …: *battery* is the SolarFlow itself, a *pack* one battery pack in it. **Their entity IDs change too**, from `…_battery_N_…` to `…_pack_N_…`, once, on the first start of v1.6.5; the history moves along. An entity you renamed yourself keeps its ID. A dashboard, automation or script that names an old ID has to be updated: recreate the *Zendure RestAPI* dashboard, and in your own replace `_battery_1_` with `_pack_1_` (and so on per pack). *Battery module count* reads *Pack count*, ID `…_pack_count`; *Pack N Pack type* reads *Pack N Type*, ID `…_pack_N_type`.
- **Day plan chart:** one set of colours, matching the gauges — grid blue, discharging green, charging red, PV amber (the battery's own PV inputs, where it has them), plan grey — and the state of charge as a violet line on a right axis from 0 to 100 %. Above zero is power into the house. The power axis is fixed, −3000 to 4000 W for a 3000 W battery and scaled to the device otherwise, so days compare at a glance. Recreate the dashboard to get it.
- **Docs:** the check in getting started says what a good answer looks like: a result in JSON format, not the word *JSON*; getting started reduced to *Add to HEMS* off; *Before you start* lists *Add to HEMS* off first, Custom Mode second. The Price Control view is pictured in the README.

### v1.6.4 — A direction change in one write, lost writes, and how fast the device follows

The control loop decides as before; it writes a direction change in one request instead of up to four. After updating, restart Home Assistant.

- **A direction change in one write.** Starting, reversing or stopping the battery set the flash flag, the other limit, `acMode` and the limit in up to four requests in a row, a few milliseconds apart; a stop wrote both limits in two. They now go in one request, the way Zendure's own integration drives every SolarFlow. A device that drops a command following the previous one within ~1.3 s can no longer lose the limit of a direction change that way. Should a device refuse several properties in one request, the integration writes them one at a time from then on, as before, and says so in the log. Trim steps were always one property and stay so.
- **Lost writes.** A new measured diagnostic checks every limit write against the device's next report and counts the ones it did not keep, by the time since the command before it (under 1.3 s, 1.3 to 2 s, 2 s or more). Zendure's own integration measured that a SolarFlow drops a command that follows the previous one within ~1.3 s; this tells whether that holds for your model and how often the trim loop runs into it. In the dashboard under *Measured → Control*.
- **Documented:** how fast the device follows a limit write, measured on the grid meter: power starts after about 8 s from standstill and stops after about 3 s, in line with the figures of Zendure's own integration (8.4 s and 2.3 s). See [How fast the device follows](#how-fast-the-device-follows).
- **Clearer setup menu.** The first option read *Zendure device (battery or P1 meter)*, and a user with a Shelly took the second one, *External P1 meter*, and never added the battery. It now reads *Zendure battery — start here (also a Zendure P1 meter)*, and the second one *External grid meter (HomeWizard, YouLess, EcoTracker, Shelly)*, in all eleven languages. The device keeps its name *External P1 meter* and its entity IDs.
- **Tile and gauge names without the device name.** The dashboard's tiles and gauges now carry `name: type: entity`, so they read *Battery 1 State of charge* instead of *Zendure SolarFlow 2400 AC Battery 1 State of charge*, cut off after a few words. The label still comes from the integration, in your language. Needs Home Assistant 2025.11 or later; on an older release the automatic dashboard leaves the names as they were. An existing dashboard is not changed: delete it and tick *Create the Zendure RestAPI dashboard* under **Configure** to get the new one.
- **A section per battery pack.** The dashboard had one section, *Battery 1*, which is all the 3000 Mix AC+ has. A device with more packs, like a 2400 AC with two, now gets *Battery 2* and further sections, and a *Battery n Power* tile next to *Battery 1 Power*, for every pack with entities. An existing dashboard is not changed: delete it and tick *Create the Zendure RestAPI dashboard* under **Configure**.
- **The dashboard fits other models better.** Tested on a 2400 AC: the automatic dashboard now leaves out entities that are disabled (such as the pack firmware), finds the external meter under its real entity ids (another language or a renamed device gives other ids than `sensor.external_p1_meter_*`), and hides the charge and discharge efficiency gauges until they hold a number instead of showing *not numeric*.
- **2400 AC: Legacy mode.** The 2400 AC reports `OldMode` where the 3000 Mix AC+ reports `oldMode`, so *Legacy mode* stayed empty on it. Both spellings now fill the same sensor.
- **Diagnostics name the pack model.** The download lists per pack the first and fourth character of the serial, `packType`, and the model and capacity read from them. The serial itself stays redacted; those two characters name a product line, not a unit.

### v1.6.3 — Measured diagnostics

No change to the control loop. After updating, restart Home Assistant.

- **Ten measured diagnostics.** The battery now measures what its settings assume: charge and discharge efficiency per block, round trip efficiency AC and DC per cycle, usable capacity, full cycles, standby draw, response time and grid tracking error. Price control adds the realized margin per day, next to the expected margin. They keep across restarts, appear in the dashboard in a view of their own, *Measured*, and come with their basis in the diagnostics download. See [Measured diagnostics](#measured-diagnostics).
- **Dashboard:** the measured diagnostics have a view of their own, *Measured*, each with its trend; the text under *Operation mode* adds the meter in use, foreign writes and trim writes.
- **The dashboard is made by default.** Adding a battery creates the dashboard *Zendure RestAPI* unless you untick the option; an installation updated to v1.6.3 gets it once at the next start. An existing dashboard is left alone, and one you deleted is not made again unless you ask for it under **Configure**.
- **Standby draw warning.** A repair appears when the battery draws more than 15 W at rest over at least an hour; usually Backup mode is not set to `closed`.
- **New entities keep the device's entity id prefix.** Recent Home Assistant releases put the area name in front of the entity id of a new entity, so a battery in an area got `sensor.<area>_zendure_…` for its new entities next to `sensor.zendure_…` for the rest, and the dashboard left them out. New entities now take the prefix of the device's existing ones. The entities v1.6.2 and v1.6.3 added with an area prefix are renamed once.
- **First measurements** on the reference installation: a cycle returned 86.2 % AC, where the two block efficiencies multiplied give 90.4 %. Price control's efficiencies at about 93 % each make the day plan count the real cycle.
- **Docs: a second model and meter tested.** A user report confirms the SolarFlow 2400 AC (read-out complete, `smart_matching` follows limit writes within about two seconds) and the Shelly Pro 3EM as grid meter for the control loop. *Before you start* now also covers the two ways to keep Zendure's own control out (Custom Mode without its default rule, or *Add to HEMS* off), the app's Safe power setting, the ceiling for both directions, and why *Max discharge power* and *Max charge power* start at 800 W.

### v1.6.2 — Price control after a reload or a slow restart, a second-controller warning, and the reference in reading order

No change to the control loop. After updating, restart Home Assistant.

- **Price control keeps working after a reload or a slow restart.** Updating from v1.6.0 to v1.6.1 could leave Price Control switched on but no longer writing the Operation mode, when it was set up after Home Assistant counted as started: on a reload of the integration, or on a restart that waits for a slow integration or a backup first: its *Status* stayed `off`, and the battery kept the last mode it had. Switching Price Control off and on again cleared it. Fixed: the one-time carry-over from v1.6.0 and the presets no longer depend on a second pass that a reload does not make.
- **Second controller warning.** When something else moves the battery limits while the integration steers — the Zendure app still on an energy plan of its own, or an automation of your own — the new binary sensor *Second controller* turns on and a repair appears under *Settings → Repairs*, saying what to do: choose **Custom Mode** under **Energy plan** in the app, or stop the other writer. Threshold five foreign writes in a quarter of an hour (the app's own control moves the limit about every 20 seconds, some 45 times); not in `standby`, where something else steering is your choice; a direction the device closes itself at its SOC bound does not count. Clears after an hour without. *Foreign writes* in the controller status now count always, not only while the trace records.
- **Documented:** the device tapers the last percent of a charge (2.8 → 1.8 → 1.2 kW, then stop at 100 %); seen three times, so now under [Device support](#device-support).
- **Dashboard:** the battery serial number is no longer on it, so a screenshot shared on a forum does not show it (the sensor stays, under diagnostics). With *Net metering* on, the export factor and surcharge tiles are hidden, as they are not used then. *Export price* has its own icon.
- **Cell voltages with two decimals** (3.51 V instead of 4 V), pack and DC bus voltage with one.
- **Documented:** *Battery state* `Discharging` at 0 W, and what *Fault level* is ([Supported entities](#supported-entities)).
- **This reference** opens with a list of contents, and its chapters follow the order you read them in: install, use, how it works, energy and measurements, reference. Every heading and link stays the same.

### v1.6.1 — One set of modes for fixed prices and the day plan

No change to the control loop. After updating, restart Home Assistant.

- **One set of modes for both ways of deciding.** The cheap price mode, the expensive price mode and the in-between mode now drive the day plan too, and the day plan plans with them: `smart_charge_only` plans no charging from the grid, `smart_discharge_only` plans covering the house only. In v1.6.0 the day plan always charged and discharged at full power. The *Net metering mode* select is gone; the in-between mode does its job.
- **Presets that follow your choice.** Switching *Decision* or *Net metering* fills the three modes in once: fixed prices `quick_charge` / `smart_discharge_only`, the day plan `quick_charge` / `quick_discharge`, and in between `smart_matching`, except the day plan with net metering: `standby`. Replayed on 30 days (the simpler modes replay in [Price control](#price-control); not comparable with the € 1.58 of v1.6.0): with net metering the day plan earns € 1.73 a day resting in between against € 1.67 holding the grid at zero; without, € 0.67 against € 1.02. See [Price control](#price-control).
- **Updating from v1.6.0 changes nothing in what the battery does**: the modes are set once to what v1.6.0 did (with the day plan: `quick_charge` and `quick_discharge`; with net metering on: the former net metering mode as in-between mode). The *Net metering mode* entity is left behind as unavailable; remove it under *Settings → Entities*.
- Various presentation, documentation and consistency updates. One of them can touch an automation: *SOC calibration status* now reads `normal` or `calibrating` (it showed *uncalibrated* and *calibrated*, which was wrong).

### v1.6.0 — Dynamic tariffs with a day plan, eleven languages and a dashboard

No change to the control loop. Builds on v1.5.6: the day plan, the history of prices, and more of the dashboard.

**Price control with a day plan**

- **Price Control**, a device of its own: **Add integration → Zendure RestAPI → Price control**, choose the battery and a price sensor, switch it on. Off by default. See [Price control](#price-control).
- Two ways to decide, chosen with *Decision*: **fixed prices** (a cheap and an expensive price, with a mode per band), and the **day plan**: over the Nord Pool prices of today and tomorrow (HACS integration) it works out per quarter of an hour whether to charge, discharge or neither, by dynamic programming over the energy in the cells.
- **The day plan trades**: it charges with `quick_charge` and discharges with `quick_discharge` at the battery's full power; the mode selects per band are for fixed prices (changed in v1.6.1: the modes drive the day plan too). The **expected house load** values the part of a discharge that covers the house at the import price.
- **Separate import and export prices**, each spot × factor + surcharge, with a *Net metering (export = import price)* switch for as long as a kWh sent to the grid is worth the import price, and a *Net metering mode* that takes the place of the in-between mode while it is on: `standby` by default, since moving energy through the battery then only costs losses and wear (changed in v1.6.1: the Net metering mode select is gone, and that reasoning was too short — see v1.6.1).
- **Conversion losses** on both sides, **wear** and a **minimum margin** per kWh, all entities. The margin is an amount per kWh, not a percentage.
- Sensors *Electricity price*, *Import price*, *Export price*, *Plan* (the charge and discharge blocks ahead, each with the power its mode runs at) and *Expected margin*, and a *Status*.
- *What the price sensor holds* — spot price incl. VAT, spot price, or the whole import price — asked when adding Price Control and under **Configure**. Prices in cents or per MWh are converted; *Electricity price* is always in Home Assistant's currency per kWh.
- Replayed on 30 days of a real installation: € 1.58 a day while net metering lasts, the same as a full home-energy planner on those days, against € 0.21 for the fixed prices.
- A step-by-step [Nord Pool setup](#setting-up-nord-pool-for-the-day-plan), with both prerequisites (Nord Pool and ApexCharts Card from HACS) and the tariff settings for other contracts and countries.

**The dashboard, created for you**

- Tick *Create the Zendure RestAPI dashboard* when adding the battery, or later under **Configure**. The dashboard **Zendure RestAPI** gets the entity IDs, gauge ranges and sections of your own devices; an existing one is never overwritten, and a section whose entities are all missing is left out with its text. See [Dashboard](#dashboard).
- Two views: *Zendure RestAPI* and *Price Control*. The *Price Control* view shows the day plan with its blocks and every setting as a tile with a slider, a select or a toggle.
- **Day plan chart**, at the bottom of the *Day plan* section: today's plan as a step line — charging below zero, discharging above — with the measured grid and battery power up to now. It uses [apexcharts-card](https://github.com/RomRider/apexcharts-card) from HACS and is added only when that card is installed.
- The *Zendure P1 Meter* section shows the energy counters; the *External P1 Meter* section shows power, status and energy.
- The dashboard file is now `dashboard/zendure_restapi.yaml`; `dashboard/zendure.yaml` is gone.

**Eleven languages**

- **Entity names are translated** — in the same eleven languages as the setup screens: `Laadtoestand`, `Ladezustand`, `État de charge`. Battery packs read as `Accu 1 temperatuur`, `Batterie 1 Temperatur`. The operation modes keep their technical names.
- **Entity IDs stay English**, whatever the language: built from the English name, so dashboards, documentation and automations match everywhere. Existing IDs are untouched. See [Languages](#languages). English names are exactly those of v1.5.5.

**Other**

- *Tested setups* moved from the short READMEs to [Supported products](#-supported-products).
- The options screen of a battery is titled *Options* now that it holds more than the polling interval.

### v1.5.0–v1.5.6 — An external meter, several meters, eleven languages and the SOC bounds

- **An external P1 meter as the grid reading (v1.5.0).** A second meter for both loops: YouLess LS120 first, read directly and counted per telegram rather than per request. A `Meter source` select — `zendure`, `external`, or `auto` with the Zendure meter as fallback after 5 s without a telegram (default `auto` since v1.5.1, which without an external meter is the old `zendure`). Controller status `meter_source` and `meter_active`; trace columns `meter_source` and `external_w`. The README split in two: the short `README.md` and this reference.
- **More meters and models (v1.5.1).** HomeWizard P1 (local API v1), EcoTracker, Shelly Pro 3EM, and the Zendure P1 meter or Smart Meter 3CT read directly, so a Zendure P1 meter is no longer needed for the smart modes. Model names for the SolarFlow 800 Pro 2, 4000 Mix AC+ and 4000 Mix Pro; power entries up to 5,000 W; pack model and capacity from the serial number and `packType`.
- **A stale meter does not steer (v1.5.1).** An external meter counts as live only once its telegram time moves: a YouLess with its P1 cable out for 52 days kept answering with the same time and −7 W, and its first telegram after a restart was accepted. `external_w` stays empty without a current telegram.
- **One battery steers at a time (v1.5.1).** A second battery in a smart mode stands aside with status `blocked` instead of correcting the same deviation again; the first keeps steering until it leaves the smart modes.
- **The external meter as a device of its own (v1.5.2)**, added under *Add integration*, with power, status (`live`, `stale`, `unreachable`), telegram age and, for HomeWizard and YouLess, the energy registers; a reader set on the battery in v1.5.0 or v1.5.1 moves into its own entry on the first start. HomeWizard P1 meters are discovered, the address is tried before saving. Translations of the setup screens in eleven languages; minimum Home Assistant 2025.2.0; validation with HACS and hassfest on every push.
- **Several external meters (v1.5.3)**, each battery choosing one with its *External meter* select, and any Home Assistant sensor as an external meter, with an optional separate export sensor (Zonneplan, DSMR, the Home Assistant YouLess integration).
- **The SOC bounds in the control loop (v1.5.4)**, the last change to the loop in the 1.5 series. At `upper_limit` charging is not opened, at `lower_limit` discharging is not; the other direction stays open and the trim loop leaves a closed direction alone. Replayed over an hour with the device refusing one side: limit writes 309 → 130 and 177 → 0 when full, 437 → 76 and 366 → 0 when empty, with the same grid, since the device refused that energy anyway. The status names it: `charging blocked: battery full (upper limit)`.
- **Documentation (v1.5.5):** [zenSDK and this integration](#zensdk-and-this-integration), both P1 meters measured side by side (the YouLess sees a load step 0.9 s earlier; the Zendure meter repeats its previous value in 28 % of the seconds, see [Why](#why)), and [keeping the status in the history](#keeping-the-status-in-the-history).
- **Names in eleven languages, a dashboard on request, and Price Control (v1.5.6, released as part of v1.6.0):** 133 entity names translated, entity IDs kept English; the dashboard made for your own devices on request and never overwritten; Price Control as a device of its own with a cheap and an expensive price and a mode per band, writing the Operation mode only when the band changes.

### v1.4.0–v1.4.3 — A rest state, no settling hold, and settings from measurement

- **No settling hold.** `holding` follows `Direction change delay` (default 0) instead of a constant of its own that was armed on every start: it followed `starting` in 28 of 28 observations, 17 of them from standstill, some 280 seconds of doing nothing on a busy evening. Measured in `manual` first: a reversal costs no more dead time than an ordinary step (1–5 s against 1–6 s), and 2000 W charge to 2000 W discharge in one command took 1 second.
- **A rest state.** With both of its own limits at zero over two consecutive polls, the controller hands `smartMode` back so the inverter can drop to its low-power state: 30 W from the cells with the flag set, 5 W with it clear (Backup mode `closed`). Waking costs nothing measurable; every limit write sets the flag first. The first version could never enter (it gated on a flag that goes false on every wind-down); found on trace and fixed in v1.4.1. A `Rest delay` setting from a first attempt did nothing measurable and was removed.
- **Defaults from measurement (v1.4.2).** `Start discharging at import` 5 W instead of 30 (median error 3 W over a night, 89% of the time within 10 W); `Mode threshold` and `Trim threshold` up to 200 W; `Max charge power`, `Max discharge power` and `Manual power` in steps of 100 W.
- **Trace.** Files roll over at about 5,000 rows (an hour at a one-second meter, some 150 kB) instead of 100,000, at a point drawn per file; one recording keeps one timestamp with a sequence number per file. `soc_limit` was added as a twenty-first column (v1.4.3): read the CSV by name, not by position.
- **Findings documented (v1.4.3).** Conversion loss on discharge `P_DC = 1.027 × P_AC + 32.9`, a fixed 33 W and 97.4% at the margin; 143 to 146 W of loss when charging at 3000 W; usable capacity 93.2 Wh at the AC port and 88.3 Wh at the cells per percentage point; 5 W idle at a SOC limit, 29 W only in the seconds before the rest state takes over; when `SOC limit status` changes against what the device accepts. Known limitation: at a SOC limit the controller keeps ordering, so the rest state does not engage there.

### v1.3.0–v1.3.5 — Two write thresholds you can set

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

### v1.2.0–v1.2.2 — Standby lets the device sleep

- **Standby now hands the flash flag back.** The smart modes force `smartMode` to 1 so their frequent limit writes stay out of flash, and nothing put it back, so the device stayed awake at its full idle draw. Standby writes `smartMode` 0 once on entry and nothing after. Measured on a SolarFlow 3000 Mix AC+, cell draw with nothing running:

  | Backup mode | `smartMode` | Cell draw |
  |---|---|---|
  | economic | 1 | 36 W |
  | economic | 0 | 35 W |
  | closed | 1 | 29 W |
  | closed | 0 | **5 W** |

  Necessary but not sufficient: **Backup mode must be set to `closed` by hand**. That is a standing choice about the backup outlet — closing it gives up the sub-10 ms changeover — and not something to toggle on every standby, so the controller leaves it alone. With both applied, idle drops by roughly 0.75 kWh a day.
- An owned limit is still cleared first, on the cycle before, so the cleanup command does not land in flash. Standby continues to touch no limit at all, which is what keeps the `writer` column in the trace meaningful.

### v1.1.0–v1.1.3 — The trim loop and the sample trace

- **The controller became two loops.** The mode loop runs on the battery poll and owns mode, direction and safety; a trim loop subscribed to the meter adjusts the limit within the running direction once per sample. It cannot start, reverse or end a direction, so every expensive decision stays with the loop that has fresh battery data. Added `Trim strength` (30–100%, default 80): how much of the *remaining* error to correct per sample — remaining, because the loop subtracts what it has already ordered and not yet seen.
- **A fault now stops the battery.** `Meter max age` is enforced at last, and a missing, stale, non-numeric or implausible reading writes both limits to zero rather than steering on a guess.
- **Added a per-sample CSV trace** in `config/zendure_restapi/`, started and stopped by the **Trace recording** switch. One row per meter sample, recording what was measured and what was commanded, and scoring nothing: band, error in watt-hours and recovery time are all defined afterwards, on the file. The `writer` column names whoever moved a limit, including `foreign` for a setpoint this integration did not write — so a device managing itself can be recorded under the same conditions and measured against the same yardstick as the loops here. Telling the two apart needs a short history of this controller's own writes rather than only the latest, because the device's report lags a write by a sample or two.
- **Fixed the mode loop dropping reductions from its bookkeeping.** It booked what a new limit asks for beyond what the device delivers, clamped at zero, so increases were recorded and decreases were not. On a falling load or a mode change the trim loop then saw the whole deviation as fresh, ordered a second reduction on top of the one in flight, and drove the limit to zero — after which the battery stopped and the mode loop needed a start plus a settling hold, some thirty seconds of doing nothing. Measured three times with an identical signature. The difference is now taken signed.
- **Fixed `pack_dc_w` reading an AC-side field instead of the cells.** Derived from `packInputPower` and `outputPackPower`, which sit on the AC side like the rest, it duplicated `battery_ac_w` in every row and the converter loss it exists to expose stayed invisible. It now sums `packN.power` across the packs, signed by each pack's state.
- **Fixed a race in the idle test.** A payload that may predate the most recent trim write is no longer treated as idle, so a reversal cannot be written into a running inverter.
- Fixed `Battery power` being permanently unavailable since v1.0.3, and a status message that reported `within thresholds` for a direction the mode had ruled out.
- The trim loop now runs during the settling hold and on the starting cycle; it used to be disabled in both, which left short load events handled entirely at ten-second granularity.
- Every setting in watts shares one step of 5 W, and the six that express a distance from zero on the grid — the two buffers, the two start thresholds and the two minimum powers — share one range of 0 to 200 W.

### v1.0.0–v1.0.4 — First stable release

The point at which every defect found against live hardware had been fixed and the remaining unknowns were documented rather than suspected.

- **v1.0.0** adds `Direction change delay`, a pause between opposite directions. The smart modes already wound a direction down before starting the other, but the quick and manual modes wrote their target immediately, so a mode switch could reverse several kilowatts within one cycle. Also adds a `LICENSE` file and `DEBUG` logging of every controller decision.
- **v1.0.1** fixed a deadlock between two sources of truth: the wind-down branches trusted the controller's memory while the step function derived direction from the device. Observed as *waiting for idle before discharge* while the battery charged at 3 kW. Direction is now reconciled against the device every cycle.
- **v1.0.2** fixed two pieces of logic undoing each other — reaching the deadband cleared the remembered direction while reconciliation restored it, 98 times in 100 minutes on hardware.
- **v1.0.3** added `Battery power`, one signed figure, positive while discharging.
- **v1.0.4** characterised the P1 meter against an independent reader through a splitter, about 1,300 paired samples: accurate and phase-consistent, but 0.4 to 1.1 seconds behind, with no cumulative counters.

### v0.8.0–v0.9.9 — Meter, energy and thresholds

- **Fixed a permanent offset**: battery power was read on the DC side, larger than the AC side by the converter's own consumption, so the loop settled exporting by roughly that loss instead of importing by the buffer.
- **Fixed the sign of `Charge buffer`.** The two buffers carried opposite meanings under one name; both now mean watts of grid import.
- **Fixed a mode running a direction it forbids** — `smart_charge_only` discharging at 200 W because the device happened to be discharging when the mode was selected.
- **Removed `Invert meter sign`**, verified against a second meter on the same connection: 2088 W on the Zendure against 2059 W on the reference reader, both positive while importing.
- **Fixed a diagnostics leak**: the battery serial travelled in `flat_data` as `pack1.sn`, which exact-match redaction did not cover.
- Both start thresholds renamed and made positive, so which side of zero they sit on is carried in the name rather than in the sign.
- `Min charge power` and `Min discharge power` became floors that raise the target, rather than gates that decline to act. They apply in every smart mode.
- Energy counters integrate AC-side fields rather than the DC pack reading, matching the side the meter is on. Added `PV energy`, `Charge efficiency` and `Discharge efficiency`.
- `chargeMaxLimit` became writable as `Charge power limit`; brand images added; minimum Home Assistant version raised to 2024.10.0.

### v0.7.0–v0.7.1 — Energy dashboard

- v0.7.1: fixed the options flow resetting every controller setting, because it replaces the entire options dict rather than merging into it.
- v0.7.0: energy counters integrated trapezoidally from power, restoring across a restart. Gaps beyond five minutes are skipped and implausible readings ignored.

### v0.4.0–v0.6.0 — Operation-mode controller

- v0.6.0: version aligned across the integration, release script, dashboard and session reports.
- v0.5.3: settling period measured in seconds rather than polling cycles.
- v0.5.2: removed the `passive` mode; with `standby` no longer writing, the difference favoured `standby`.
- v0.5.1: smart modes deadlocked after any restart. Direction is now read from the device rather than from the controller's memory.
- v0.5.0: `standby` writes nothing at all. It previously forced both limits to zero on every poll, which on a device running its own energy manager produced a square wave at the polling period.
- v0.4.2: fixed stale readings outside the smart modes, and made the power ceiling the lower of setting and device.
- v0.4.1: discharging never started, because the idle test compared measured pack power against a 30 W band while the inverter's own draw is around 41 W.
- v0.4.0: seven operation modes executed once per poll. Corrected `gridReverse`.

### v0.1.0–v0.3.0 — Foundation

- v0.3.0: clearer entity names throughout.
- v0.2.1: corrected the `minSoc` range from the documented 0-50 to 0-100.
- v0.2.0: P1 meter support; corrected `socSet`, `minSoc` and `totalVol` scaling and the `oldMode` key.
- v0.1.0: local HTTP client, mDNS discovery, dynamic entity creation driven by the keys the device actually reports.

---

<a id="inspiration--acknowledgements"></a>

## 🙏 Inspiration & Acknowledgements

| Resource | Used for |
|---|---|
| [Zendure/zenSDK](https://github.com/Zendure/zenSDK) | Local HTTP API and SolarFlow property reference |
| Zendure SolarFlow FAQ | The grid-monitoring explanation for standby draw (VDE-AR-N 4105, UL 1741), since shown to be incomplete |
| Community zenSDK automation | Control-loop structure: undershot first step, idle gating, direction hold |
| [Zendure/Zendure-HA](https://github.com/Zendure/Zendure-HA) (MIT, Copyright (c) 2024 peteS-UK) | The battery pack table: serial prefix and packType to model and capacity (see [NOTICE](NOTICE)) |

---

<a id="disclaimer"></a>

## ℹ️ Disclaimer

This integration is provided "as is", without warranty of any kind and without liability, as set out in sections 7 and 8 of the Apache License 2.0. Use it at your own risk.

- It writes to your battery over the local network: charge and discharge limits, the operation mode and the state of charge limits. A wrong setting can make the battery charge from or discharge to the grid when you did not mean it to, and that can cost money.
- A limit that was written keeps running when Home Assistant stops: the battery has no watchdog of its own. Keep the ceilings at values you accept unattended.
- You are responsible for a safe installation and for settings within what the manufacturer allows. The integration uses only what the device's local API offers and does not change its firmware.

This project is not affiliated with or endorsed by Zendure. The Zendure name and product names are trademarks of Zendure.

---

<a id="licence"></a>

## 📜 Licence

[Apache License 2.0](LICENSE) since v1.7.0, with a [NOTICE](NOTICE) file that has to go along with any copy or derived work. Versions v1.6.x and earlier were released under the MIT License and stay available under it; the NOTICE file keeps that notice, and names the parts of other projects used here.
