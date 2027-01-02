# Zendure RestAPI – Technical reference

*The short version with installation in three steps is in [README.md](README.md) — 🇳🇱 [Nederlands](README.nl.md) · 🇩🇪 [Deutsch](README.de.md). This page is the full reference: what was measured, every entity, the meters and the diagnostics. Since v1.9.11 [Price control](docs/price_control.md), [How the controller works](docs/controller.md), the [FAQ & Troubleshooting](docs/faq.md) and the [changelog](CHANGELOG.md) have pages of their own; every heading that moved keeps its link here. Questions and experiences: the [forum topic](https://community.home-assistant.io/t/zendure-restapi-local-zero-export-control-for-solarflow-batteries/1029076).*

[![Zero export](https://img.shields.io/badge/zero-export-2ea44f.svg)](README.md#why-this-integration) [![HACS Default](https://img.shields.io/badge/HACS-Default-41BDF5.svg)](https://hacs.xyz) [![GitHub Release](https://img.shields.io/github/release/windsurf/hassio-zendure-restapi.svg)](https://github.com/windsurf/hassio-zendure-restapi/releases) [![100% local](https://img.shields.io/badge/100%25-local-brightgreen.svg)](README.md#why-this-integration) [![Works with HomeWizard](https://img.shields.io/badge/works%20with-HomeWizard%20P1-1e90ff.svg)](README.md#supported-meters) [![Dynamic tariffs](https://img.shields.io/badge/dynamic-tariffs-f5a623.svg)](docs/price_control.md) [![Day plan: dynamic programming](https://img.shields.io/badge/day%20plan-dynamic%20programming-8a2be2.svg)](docs/price_control.md#why-dynamic-programming)

> **Disclaimer:** This software is not affiliated with or endorsed by Zendure in any way. It is provided "as-is" without warranty or support, for the educational use of developers and enthusiasts. Use at your own risk.

Local monitoring and control of Zendure SolarFlow batteries over the zenSDK HTTP API, with the Zendure P1 meter, a HomeWizard P1 meter, a YouLess, an EcoTracker, a Shelly Pro 3EM, or any power sensor already in Home Assistant as grid reading. No cloud account, no MQTT broker, no Bluetooth pairing — the device runs a plain JSON REST server on your LAN and this integration talks to it directly.

Beyond reading the device, the integration runs its own **controller**: seven operation modes, from hands-off standby to tracking the meter towards zero grid exchange in both directions, set by hand, by your own automation or by the built-in **Price Control**, which plans the day on dynamic prices, price bands or a fixed tariff, with or without net metering. Around the modes sits what makes it work in a real house: a trim loop on every meter reading, waits that keep a kettle or a boiling-water tap from starting or chasing the battery, SOC protection at the lower bound, and a battery that learns its own efficiency per power, usable capacity and house load. Several batteries run as one **cluster** that shares the load by state of charge, and a **Virtual cluster** of simulated copies lets you try that with a single battery. Every decision can be recorded second by second in a trace, and the integration builds its own dashboards.

> **Actively tested with:** Zendure SolarFlow 3000 Mix AC+ (`solarFlow3000MixAC+`) and the Zendure P1 meter (three-phase, meterType 3)

![\<image of the dashboard\>](images/dashboard.png)

*The example dashboard: `smart_matching` puts the solar surplus into the battery, charging at 902 W while the controller keeps the grid within 10 W of zero on the external meter. The dashboard has seven tabs, see [Dashboard](#dashboard).*

---

<a id="contents"></a>

## 📑 Contents

- **Install:** [Supported products](#supported-products) · [Before you start](#before-you-start) · [Installation via the Marketplace or HACS](#installation-via-hacs) · [Manual Installation](#manual-installation) · [Setup](#setup)
- **Use:** [Dashboard](#dashboard) · [Price control](docs/price_control.md) · [Guides: choosing a mode, an own planner, large loads](docs/guides.md) · [An external P1 meter](#an-external-p1-meter) · [What happens with a Zendure firmware upgrade](#what-happens-with-a-zendure-firmware-upgrade) · [Several batteries](#several-batteries)
- **How it works:** [How the controller works](docs/controller.md) · [What the P1 meter does and does not give you](#what-the-p1-meter-does-and-does-not-give-you) · [zenSDK and this integration](#zensdk-and-this-integration) · [Notes on correctness](#notes-on-correctness)
- **Energy and measurements:** [The Energy dashboard](#the-energy-dashboard) · [Measured diagnostics](#measured-diagnostics)
- **Reference:** [Supported Entities](#supported-entities) · [The database](#the-database) · [Debug logging](#debug-logging) · [Tests](tests/README.md) · [Reporting an unsupported property](#reporting-an-unsupported-property) · [Brand images](#brand-images) · [Known limitations](#known-limitations)
- **History:** [Changelog](CHANGELOG.md) · [Inspiration & Acknowledgements](#inspiration--acknowledgements) · [Disclaimer](#disclaimer) · [Licence](#licence)

---

<a id="supported-products"></a>

## 📌 Supported products

Every SolarFlow on the local zenSDK API speaks the same protocol, so every model below can be installed and read out. What differs is how much of the control loop has been proven on it. Only the 3000 Mix AC+ has been run by the author; everything else rests on the shared protocol, Zendure's property documentation and Zendure's own Home Assistant integration, which drives these models over the same local API. Models without DC solar inputs are AC-coupled: their panels sit behind an external inverter. Models with MPPT inputs can also take panels directly; that is the part of the control loop that has not been proven yet, hence *experimental*.

| Model | DC solar inputs (MPPT) | Confidence | Basis |
|---|---|---|---|
| SolarFlow 3000 Mix AC+ | none (AC-coupled) | **reference** | developed and measured on it, with an external inverter and AC-coupled PV |
| SolarFlow 4000 Mix AC+ | none (AC-coupled) | **tested** | user reports: `smart_matching` with a meter from Home Assistant and with a Zendure meter (local API 4), read-out complete (local API 3); same platform and internal 8 kWh pack (`packType` 70) as the 3000 Mix AC+ |
| SolarFlow 2400 AC | none (AC-coupled) | **tested** | user report: read-out complete, `smart_matching` with a Shelly Pro 3EM, follows limit writes within ~2 s |
| SolarFlow 2400 AC+ | none (AC-coupled) | **tested** | user reports, read-out complete:<br>with a Smart Meter 3CT (one pack)<br>with a Zendure P1 meter (one pack, four extra packs)<br>with a Tasmota reader from Home Assistant |
| SolarFlow 1600 AC+ | none (AC-coupled) | **tested** | user report: two packs, firmware 2.0.5, meter from Home Assistant |
| SolarFlow 800 Plus | 2 (750 W each) | **experimental** | user report: two devices run as a cluster, AC-coupled, with no panels on their own inputs; the control loop has not run with panels connected to the device |
| SolarFlow 800, 800 Pro, 800 Pro 2 | yes | **experimental** | user report: an 800 Pro 2 with four panels on its own inputs in `smart_matching`, without a trace; the other models have not been reported with panels — see [Device support](#device-support) |
| SolarFlow 2400 Pro | 4 (3 kW DC) | **experimental** | user reports: panels on the device, firmware 2.0.4 and 2.0.5, Shelly Pro 3EM; read-out complete; since v1.9.14 solar reaches the house at the SOC limits — see [Solar at the SOC bounds](docs/controller.md#solar-at-the-soc-bounds) |
| SolarFlow 4000 Mix Pro | 2 (4 kW each) | **experimental** | user report: read-out with panels on both inputs, firmware 2.2.0, the solar values match the Zendure app; the control loop has not run on it yet |
| Zendure P1 meter | – | **reference** | the grid meter this integration was built on |
| YouLess LS120 (external grid meter) | – | **high** | measured against the Zendure meter, 0.4–1.1 s faster |
| HomeWizard P1 meter, API v1 (external grid meter) | – | **tested** | user report: grid meter for the control loop in `smart_matching` for a week; documented local API, read every second |
| Shelly Pro 3EM (external grid meter) | – | **tested** | user report: grid meter for the control loop, 11,350 readings, 3 failures |
| EcoTracker (external grid meter) | – | **experimental** | documented local API |
| Smart Meter 3CT | – | **experimental** | reports no `meterType`; recognised as a meter by its fields since v1.6.7, user report (issue #7): read-out confirmed. Same `/properties/report` and `total_power` as the P1 meter; can also be read as external meter type *Zendure*. The control steers on `total_power`, the sum of the three clamps as they are installed: a clamp on a solar feed-in, or one mounted reversed on an EV charger circuit, keeps that circuit out of the demand the battery covers |
| Hyper 2000, Hub 1200/2000, AIO 2400, Ace 1500 | – | **not possible** | no local HTTP API; MQTT or Bluetooth only |

**Own one of these?** Every model above the line *not possible* is worth trying — install it, and open a [New model report](https://github.com/windsurf/hassio-zendure-restapi/issues/new?template=new_model.yml) with the diagnostics download attached, whether it works or not. One report is enough to move a model up a level. Details on what differs per model are under [Device support](#device-support).

<a id="wanted"></a>

**Wanted** (v1.10.3). A report helps most for these, and what it brings:

| Model | What a report brings |
|---|---|
| SolarFlow 4000 Mix AC+ | moves from user-reported to validated |
| SolarFlow 800, 800 Plus, 800 Pro, 800 Pro 2 | moves the smart modes from experimental to tested with solar on the device |
| SolarFlow 2400 Pro, 4000 Mix Pro | as the 800 series |
| Smart Meter 3CT | moves from experimental to tested as the meter of the control |
| EcoTracker | moves from experimental to tested as an external meter |

The most useful report: let the battery run 15 minutes in `smart_matching` with a few changing loads (a kettle, a microwave), then download the diagnostics. Since v1.10.3 the download holds those 15 minutes of the control, so no trace file is needed.

### ✅ Tested setups

Three levels: **Validated** — measured with a trace on the device itself; **Family-supported** — the same platform as a validated model, not measured here; **User-reported** — a user ran it and reported back, with the issue or discussion.

| Device | Level | Firmware (local API) | Meter | Home Assistant | Reported by |
|---|---|---|---|---|---|
| SolarFlow 3000 Mix AC+ | **Validated** | 3, pack 4142 | Zendure P1 meter, YouLess LS120 | 2026.10 | maintainer, daily |
| SolarFlow 4000 Mix AC+, one pack | **User-reported** | 4, pack 4144 | meter from Home Assistant, updated every second | 2026.11 | user report (issue #30): runs in `smart_matching` |
| SolarFlow 4000 Mix AC+, one pack | **User-reported** | 3, pack 4144 | meter from Home Assistant | 2026.5 | user report (issue #34): read-out complete, `smart_charge_only`; panels on the device's PV-IN AC port, an Enphase inverter as solar from outside the battery |
| SolarFlow 3000 Mix AC+, one pack | **User-reported** | – | HomeWizard P1 meter (local API v1) | – | user report (issue #28): runs a week in `smart_matching` with SOC protection `direct` |
| SolarFlow 2400 AC, two packs | **User-reported** | 2.0.3 (local API 3), pack 4109 | Shelly Pro 3EM; solar from an external micro inverter, measured by a smart plug | 2026.10 | user report (issue #4, discussions #2 and #5): `smart_matching` with the grid within ±25 W 66 % of the time |
| SolarFlow 2400 AC+, one pack | **User-reported** | 2.0.2, pack 4355 | Zendure Smart Meter 3CT (V1.0.1) | 2026.10 | user report (issue #7) |
| SolarFlow 2400 AC+, one pack | **User-reported** | 2.0.4 | Zendure P1 meter | – | user report (issue #15): runs daily over Wi-Fi at −85 dBm, at the edge of the range; about one battery poll in ten slow, see [the FAQ](docs/faq.md#everything-goes-unavailable-for-a-moment) |
| SolarFlow 2400 AC+, four extra packs | **User-reported** | – | – | – | user report (issue #18), runs with dynamic prices |
| SolarFlow 1600 AC+, two packs | **User-reported** | 2.0.5 | meter from Home Assistant | – | user report (issue #21) |
| SolarFlow 2400 AC+ | **User-reported** | 4 | Tasmota reader (E220) from Home Assistant, power published every 2 s | – | user report (issues #20, #22): the reader's default 10 s is too slow, a Tasmota script publishes the power every 2 s |
| SolarFlow 800 Plus, two devices, AC-coupled, one phase | **User-reported** | – | Zendure P1 meter (the smart meter behind it updates every 10 s) | – | user report (issue #8): runs as a battery cluster, each on a group of its own; primary and secondary as designed |
| SolarFlow 3000 Mix AC+ | **User-reported** | – | – | – | user report (discussion #11): Wi-Fi with an access point next to the battery, Enphase micro-inverters; in `smart_matching` 0.2 kWh imported and 0.2 kWh exported over 6 hours, 58 lost writes on 4,130 trim writes once a second integration no longer polled the battery |
| SolarFlow 2400 Pro, panels on the device | **User-reported** | 2.0.4 | Shelly Pro 3EM | – | two user reports (issues #17, #9), **experimental**: solar at the SOC limits since v1.9.14, field-tested by two users |
| SolarFlow 2400 Pro, one pack, panels on the device | **User-reported** | 2.0.5 | Shelly Pro 3EM | – | user report (issue #27): read-out complete; the control loop has not run on it yet |
| SolarFlow 4000 Mix AC+, one pack | **User-reported** | 2.2.0 (local API 4), pack 4147 | Zendure meter | 2026.12 | user report (discussion #54): over 8.8 hours in a smart mode within 5 W of the target half of the time and within 24 W 90 % of the time; charging at 93.9 % and discharging at 89.3 %; *Standby draw* 16–19 W since firmware 2.2.0, see [Known limitations](#known-limitations) |
| SolarFlow 4000 Mix Pro, one pack, panels on both inputs | **User-reported** | 2.2.0 (local API 4), pack 4147 | none chosen | 2026.12 | user report (issue #56), **experimental**: read-out only, the solar values match the Zendure app, *Standby draw* 7 W; controlled by the user's own automations, the smart modes have not run on it yet |
| SolarFlow 800 Pro 2, one pack, four 500 W panels on the device | **User-reported** | 2.0.6 (local API 4) | Shelly Pro 3EM | – | user report (issue #45), **experimental**: `smart_matching`, `manual` and `standby` used, the charts show solar going to the house and the battery, no trace; the state of charge fell to 0 % twice |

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

The polling interval is configurable from 1 to 60 seconds under **Configure**. The default is 10 seconds for a battery and 1 second for a Zendure P1 meter or Smart Meter 3CT. A meter added before v1.10.0 keeps the 10 seconds it was added with: set it to 1. On the battery it is also the interval of the mode loop; the trim loop follows every meter reading. Keep the battery at 10, because with a shorter interval its power can start to swing. See [the FAQ](docs/faq.md#the-battery-power-swings-with-a-fast-meter).

<a id="languages"></a>

### Languages

The setup and options screens, error messages, entity names and the states of selects and status sensors are translated into English, Dutch, German, French, Italian, Spanish, Portuguese, Polish, Czech, Swedish and Danish. Screens follow the language of your user profile; entity names follow the language of the system (*Settings → System → General*). On the dashboards, what the integration adds stays in English: the headings, the text cards and the names it gives tiles.

**Entity IDs stay English in every language.** For most languages Home Assistant would build a new entity ID from the translated name — `sensor.…_laadtoestand` on a Dutch system, `…_ladezustand` on a German one — and the dashboard, the documentation and every shared automation would stop matching. This integration builds the ID from the English name instead, so `sensor.…_state_of_charge` is the same everywhere. Existing entity IDs never change: Home Assistant keeps them in its registry. The operation modes keep their technical names (`smart_matching`, …) in every language, because automations and documentation refer to them by those names. Translations other than English and Dutch were made without a native speaker: corrections are very welcome as an issue or pull request against `custom_components/zendure_restapi/translations/`.

<a id="device-support"></a>

### Device support

Entity creation is driven by the properties the device actually reports, not by a hard-coded model list. Every SolarFlow device on the local zenSDK API shares one property set, so an unlisted or brand-new model still gets full entity coverage; it is simply labelled `SolarFlow (generic)` until its name is added to `registry.py`. Power ceilings come from the device itself (`chargeMaxLimit`, `inverseMaxPower`), the power settings of the controller run to 5,000 W, and the limits of the device to the value it reports.

Model naming prefers the `product` field in the report payload, which is authoritative. The mDNS service name is only a fallback.

The confidence per model is listed under [Supported products](#supported-products) at the top of this page.

**Why PV on the device is experimental.** The loop reads the battery's contribution as `outputHomePower − gridInputPower`. On an AC-coupled device that is the battery and nothing else. With panels on the device's own inputs it includes their output, so what the loop treats as battery power is battery plus PV. That may well be the right quantity for holding the grid at zero, but it has run on few devices: two users run a SolarFlow 2400 Pro with panels and one an 800 Pro 2, and traces from more of them would settle it. A user observation on a SolarFlow 2400 Pro (not measured here): with a full battery and export blocked, a model with panels on the device throttles its MPPTs down to the output limit, so a lower output limit also caps the harvest. Since v1.9.14 the output stays open at the SOC bounds while the device reports solar, see [Solar at the SOC bounds](docs/controller.md#solar-at-the-soc-bounds).

**One battery steers at a time, unless a battery cluster steers them.** Two batteries in a smart mode would each see the whole grid deviation and correct it twice between them, so the second battery to enter a smart mode is stopped with status `blocked` and a reason naming the first. Manual, quick and standby are unaffected. One Home Assistant instance is assumed to be one grid connection. Since v1.7.0 several batteries can steer together under a **battery cluster** — up to six since v1.7.3, on any phase — see [Several batteries](#several-batteries).

**The device tapers the last percent when charging, not when discharging.** Charging at 3 kW, the 3000 Mix AC+ holds full power to about 98–99 %, then steps down by itself — roughly 2.8, 1.8 and 1.2 kW, each held for about a minute — and stops at 100 %, the charge limit still at 3000 W. Seen three times in the same pattern. Discharging runs at full power down to the lower limit and stops there; no taper. The last percent of a charge therefore takes three to four minutes instead of under two; nothing in the integration causes or needs to correct it.

**Battery packs** get a `Model` sensor derived from the serial number and `packType`, with the nominal capacity as an attribute. The table follows Zendure's own integration; on this installation only the Mix series' internal pack (`I8000`) has been confirmed.

**Have a model that is not marked reference?** Open a *New model report* issue and attach the diagnostics download (device page → three dots → Download diagnostics). Serial numbers and addresses are redacted, and the file lists every property this version has no entity for.

### The P1 meter

The meter reports a flat payload with a `deviceId` and **no serial number at all**. Identity therefore falls back to `deviceId`, and no writable entities are created because writes require a serial. It is read-only by nature.

---

<a id="dashboard"></a>

## 📊 Dashboard

With one battery the dashboard is **Zendure RestAPI** at `/zendure-restapi`. With more than one, every battery has a dashboard of its own at `/zendure-restapi-<last four characters of the serial number>`, titled with its name and the last four — for example **Zendure SolarFlow 3000 Mix AC+ (…a1b2)** at `/zendure-restapi-a1b2` — as a cluster names its members (v1.8.4). A dashboard keeps the address it was made at: when a second battery is added, the first one's dashboard stays at `/zendure-restapi` and only its title changes, at the next start; back to one battery, the title is **Zendure RestAPI** again. A title you gave a dashboard yourself is left alone. *Rebuild dashboard* on a battery rebuilds that battery's own. `dashboard/zendure_restapi.yaml` is the dashboard **Zendure RestAPI** in seven tabs (since v1.10.0; three views before), built from standard Home Assistant cards only:

| Tab | Content |
|---|---|
| Battery | the battery with its badges, *Operation mode* (what the controller does and why, the mode select, *Controller status* and *Trace recording* (since v1.10.3 also here), *Manual power* in `manual`), gauges, *Battery and grid* (state of charge, battery power, solar from outside the battery, grid, SOC limit, controller status), *Power flow*, *Energy* |
| Price Control | the Price Control device, see below |
| History | four charts, see below |
| Economics | *Control and prices*: *Relay cost*, *Cost price* and *Control cost* with a week's trend (*Realized margin* is on the *Price Control* tab since v1.10.3); since v1.10.3 three tables, each for today, yesterday and since the start: *Result* (the battery benefit and its four parts; since v1.10.4 *Grid cost* and *Without the battery*), *Energy flows* (the four flows and the stock in the books) and *Per kWh* (stored cost, average import price today, break-even price, discharge value, efficiency); under them, as on *Profiling*, tiles with a week's trend in three groups: *Margins* (*Expected margin*, *Realized margin*, *Round trip margin* since v1.10.4, *Battery benefit*), *Overall* (efficiency, discharge value, stored cost, round trip; *Since start* until v1.10.3) and *Energy overall* (the four flows), see [Economics](docs/economics.md) |
| Profiling | *Reference values*, *Efficiency per power*, *Measured efficiency*, *Battery health*, *Control quality*, *Usage profiles* (the [measured diagnostics](#measured-diagnostics)) |
| Settings | *Controller settings* (from Max charge power to Trim threshold, with *Keep converter ready*), *Battery settings* (*Meter source*, *SOC protection*, *Trim strength*, *Direction change delay*, *Trace recording*) |
| Device | *Device control* (converter mode, SoC limits, charge and discharge limit, manual power), *Configuration*, *Advanced settings*, *Pack 1* and further packs, *Device data*, *System status*, *Diagnostics*, *Zendure P1 Meter* with *External P1 Meter* below it |

A tab without any section for this device is left out. The tab **Price Control** holds the Price Control device: the switch, its status and decision, the day plan with its charge and discharge periods and the expected margin, a chart of the plan for today and tomorrow (with apexcharts-card), the cheap and the expensive price and the three modes per band (used by both Price bands and the day plan), the fixed tariff when it is chosen, the tariff, losses and margin — every setting a tile with a slider, a select or a toggle (see [Price control](docs/price_control.md)) — and, until v1.10.0, the battery and grid now. The tab **History** holds four charts (with [apexcharts-card](https://github.com/RomRider/apexcharts-card) installed); until v1.10.0 the [measured diagnostics](#measured-diagnostics) followed under them, now on **Profiling**. Counters and values that move carry their trend; the efficiencies, the usable capacity and the standby draw show their value only (v1.8.8), as a trend that scales to its own range drew a change of 0.1 point as a deep dip. Until v1.10.0 the first view, **Zendure RestAPI**, had fifteen sections:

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
| Zendure P1 Meter | grid power, the three phases, energy imported and exported, message id, report timestamp, meter and protocol type; below it, in the same section, *External P1 Meter*: the External meter select, power, status and, for HomeWizard and YouLess, the energy registers, shown only when an external meter is configured (one section since v1.10.1) |

**The History view.** Four charts, each in the same colours: grid, discharging, charging, PV and state of charge.

![\<image of the History tab\>](images/dashboard_history.png)

*The History view: charging at 3 kW in the cheap hours around noon, with solar from a second inverter, then following the solar surplus; the last 24 hours with several cycles, and the last 30 days, shown per hour since v1.10.0 (daily totals in this picture).*

| Chart | Shows |
|---|---|
| Last 30 minutes | live, every 10 s |
| Last 4 hours | per minute (since v1.7.4; every 10 s before) |
| Last 24 hours | the past day, from the 5-minute statistics |
| Last 30 days | the same series per hour (since v1.10.0; energy charged, discharged and from PV per day before) |

Every power axis, the day plan chart on *Price Control* included, follows the data in steps of 500 W (200 W for a battery under 1 kW), with the zero line always in view; below zero it goes only as far as charging or export reaches (since v1.8.2; before, it always reached a full charge below zero). Without apexcharts-card a note takes the place of the charts. The charts read the recorder: if you filter it, include the grid power of the meter that steers, *Home output power*, *Grid input power*, *PV input power*, *State of charge*, *Energy charged*, *Energy discharged* and *PV energy*, or their lines stay empty.

**Created for you.** The dashboard **Zendure RestAPI** appears in the sidebar by itself once the battery is added, unless you untick *Create the Zendure RestAPI dashboard* while adding it (since v1.6.3; an installation updated to v1.6.3 gets it once at the next start). Later, under the battery's **Configure**, *Rebuild dashboard* makes it again if it is gone. It is an ordinary dashboard, editable like any other. Before saving it, the integration fits the view to this installation: the entity IDs of your battery and Zendure P1 meter, power gauges up to the battery's own AC limit, and no cards for entities your model does not report; a section whose entities are all missing goes with its text. Without a Zendure P1 meter the grid gauge reads the external meter and the P1 section is left out. An existing dashboard at `/zendure-restapi` is left as it is. To rebuild it, tick *Rebuild dashboard* under the battery's **Configure** (since v1.6.6; one tick since v1.7.4, until then together with *Create the Zendure RestAPI dashboard*): it gets a fresh configuration, and your own changes to it are lost. A notification says what happened.

**Solar from outside the battery** (since v1.6.6). A micro inverter on a smart plug, or a second inverter, is not seen by the battery. Control does not need it: your grid meter already sees that power. To see it in the charts, choose its power sensor (W) and, for the daily totals, its energy sensor (kWh) under the battery's **Configure**, and tick *Rebuild dashboard*. The PV series of every chart then show it: instead of the battery's own PV while that has produced nothing, or beside it as *PV external* when the battery has panels of its own. *Battery and grid* on the Price Control tab gets a tile for it, next to the battery power. The charts of a battery cluster or a Virtual cluster take the PV from the same source (v1.8.0). Panels on the PV-IN AC port of the device itself are reported by the device as *Backup output power 2* (negative while they produce), not as *PV input power*; choose their inverter's sensors here to show them as PV.

Home Assistant has no public call for an integration to add a dashboard. The integration uses the same route the frontend uses when you create one; should that route ever be missing, the notification gives the manual route instead and nothing else changes.

**By hand.** The power gauges in the file run to 3000 W, the AC limit of the 3000 Mix AC+; for another model change `max:` to its limit, as the comment at the top of the file explains. Create a dashboard, open **Edit dashboard → three-dot menu → Raw configuration editor** and replace its content with the file below its comment block.

Cards carry no `name:` override on purpose, so every label comes from the integration. Renaming an entity in Home Assistant changes the dashboard along with it and the two cannot drift apart.

Entity IDs in the file were derived from the device name *Zendure SolarFlow 3000 Mix AC+*. Home Assistant deviates on a name clash — appending `_2` — or after the device is renamed, so verify under **Developer tools → States** filtered on `zendure` if cards come up empty.

**Missing cards or *Entity not found*.** The dashboard expects every entity of the battery to start its entity ID the same way as *Controller status*. Since Home Assistant 2026.8 a new entity ID can start with the name of the area the device is in, and on a fresh installation not every entity of the battery may get it: for example `sensor.living_room_zendure_solarflow_800_pro_2_controller_status` next to `binary_sensor.zendure_solarflow_800_pro_2_data_ready`. The cards whose entities start differently are then left out. To check, open the battery's device page and compare the entity ID of *Controller status* with that of *Data ready*. If they start differently, rename the entities that differ so that all start the same way, in their settings (gear icon → *Entity ID*). Then open the battery's **Configure**, tick *Rebuild dashboard* and save. Automations of your own that use the old entity IDs have to follow. If cards are still missing, open an issue with the diagnostics download attached.

---

<a id="price-control"></a>

## 💶 Price control

Price Control plans the battery's day on dynamic prices, price bands or a fixed tariff, with or without net metering, and writes the Operation mode for each part of the day. The day plan, the modes per band, the tariff, the price sources, clusters and the replays are on their own page. Full documentation: [docs/price_control.md](docs/price_control.md).

<a id="a-cherry-picker-not-a-whole-house-battery"></a><a id="fixed-tariff"></a><a id="for-a-battery-cluster-or-a-virtual-cluster"></a><a id="how-the-day-plan-decides"></a><a id="import-surcharge-per-supplier-netherlands"></a><a id="modes-per-band"></a><a id="net-metering-and-the-export-price"></a><a id="nord-pool-instead-of-epex-spot"></a><a id="on-a-fixed-price-contract"></a><a id="other-countries"></a><a id="other-price-sources-epex-spot-zonneplan-and-more"></a><a id="peaks-negative-prices-and-the-sun"></a><a id="presets-the-modes-follow-your-choice"></a><a id="replays"></a><a id="setting-it-up"></a><a id="setting-up-nord-pool-for-the-day-plan"></a><a id="setting-up-spot-prices-for-the-day-plan"></a><a id="when-it-writes"></a><a id="when-the-day-plan-does-not-plan"></a><a id="why-dynamic-programming"></a><a id="why-not-fill-the-battery-with-free-solar-in-between"></a><a id="your-tariff"></a>


<a id="an-external-p1-meter"></a>

## 🔌 An external P1 meter

The control loops can take their grid reading from a P1 reader other than the Zendure meter. The structure is generic — one adapter per reader, an endpoint and a parser — so readers are added without touching the loops. **A Zendure P1 meter is not required**: with an external reader configured and the meter source on `auto` (the default), the smart modes run on that reader alone.

| Reader | Endpoint | Field | Telegram time | Poll interval | Status |
|---|---|---|---|---|---|
| HomeWizard P1 meter, local API v1 | `/api/v1/data` | `active_power_w` | no | 1 s | documented local API; user report |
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

<a id="a-meter-from-home-assistant"></a>

### A meter from Home Assistant

**Add integration → Zendure RestAPI → External grid meter from Home Assistant** turns a meter that is already in Home Assistant into an external meter, in one of two ways:

- **A device** (since v1.6.5). Choose the device that measures the grid connection — a Shelly, a DSMR reader, an inverter's grid meter — and its power sensors are recognised: a net total, or import minus export, or the sum of the phases when there is no total; an average, such as the Zonneplan Connect's *Elektriciteitsgemiddelde*, only when there is nothing else. kW is converted to W. The next page shows which sensors make the total and the reading of that moment, so the sign can be checked: with sun on the panels and little use in the house it should read export. Tick *The meter reads export as positive* if import and export come out the wrong way round. A few integrations are recognised by name: Huawei (sign inverted), SMA, Enphase and SolarEdge. Phase readings are kept as attributes of the meter's *Power* sensor.
- **Sensors chosen by hand**, as before v1.6.5: one power sensor, import positive, and where import and export are separate sensors, both positive, the export sensor too.

A meter from Home Assistant is only as fast as its integration updates it. With *Meter source* `auto` the control loops accept a reading for at most 5 s and then turn to the Zendure meter, or, without one, hold the floor for up to 30 s and then stop the battery; with `external` a reading counts for up to 60 s before the battery stops. A sensor that updates every 2 s works with either; one that updates every 10 s is too slow for `auto`, and with `external` the battery follows the house less closely. Many meter readers can publish more often than their default; see the documentation of your reader. Choose the reader over IP where this integration has one:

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

**Telegram time matters for the interval.** A reader that reports when each telegram arrived — the YouLess with `tm` — can be polled faster than the telegram without counting the same measurement twice; only a moved `tm` is a sample. A reader without it cannot tell a new telegram from the same one fetched again, so every poll is a reading and the integration holds it to one poll a second whatever the interval setting says. HomeWizard's API v2 does report the telegram time, and offers a websocket that pushes each new one; it needs a token and HTTPS, and this integration does not use it.

Not affiliated with HomeWizard, YouLess, everHome or Shelly; these are compatibility notes.

<a id="why"></a>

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
| `external` | The external reader only. When it goes quiet, its last reading counts for up to 60 s; then the battery stops at once, without holding 30 W first. Use this for a meter too slow for `auto`, and for comparison runs, where a silent fallback would mix two meters in one block. |
| `auto` | **Default.** The external reader while it delivers telegrams; the Zendure meter as soon as it has been silent for 5 s; back again on the next telegram. Without an external reader configured this is exactly `zendure`. |

The controller status carries `meter_source` (the setting) and `meter_active` (the meter in use at this moment). The dashboard's grid gauge, the grid tile under Price Control and the Grid line of the charts read the meter that *Meter source* picks — the Zendure P1 meter's *Grid power total*, or the external meter's *Power* (with `auto`, the external one) — so what you see is what steers, with that meter's own history. After switching *Meter source* or *External meter*, tick *Rebuild dashboard* under **Configure** to follow. The meter section on *Device* keeps showing each meter on its own, the Zendure P1 meter above the external one, for comparison. Both meters stay subscribed whatever the setting, and the choice is made per sample, so a fallback takes effect on the next Zendure sample rather than after a resubscription. On every change of meter the trim loop's previous reading is dropped: the step between two meters is their offset and their lag, not movement of the grid.

Both meters pass the same checks: a reading older than 60 s, missing, non-numeric, not a number or infinite (since v1.9.13) or beyond the connection's 17.25 kW counts as no reading. For the Zendure P1 meter the age limit is two of its polls plus a second since v1.9.12: 3 s at one poll a second, so a read that hangs does not steer on a value seconds old. **Without any reading** the control first writes nothing for 2 s more (v1.9.12, status *meter quiet for x s: limits kept*); then (v1.9.10) a running direction holds 30 W with the relay closed, for up to 30 s, with the status *no valid meter reading for x of 30 s*; a meter back within that time is followed on its first reading, and the relay never opened. After 30 s, with nothing running, or with *Keep converter ready* off, both limits go to 0, as before v1.9.10. *Meter source* `external` has no such steps: its reading already counts for up to 60 s, and then the battery stops at once. A Zendure P1 meter that restarts can be gone for a few seconds; until v1.9.9 that stopped the battery at once, the relay opened some 10 s later and the next demand waited for a cold start. *Control cost* counts these times (`meter_holds`, `meter_out_s`).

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
| Unreachable | about 4½ minutes without a report; Home Assistant shows the entities as unavailable after the first minute (since v1.9.13 the entities keep their last values for at least a minute, see [When a device does not answer](docs/controller.md#when-a-device-does-not-answer)) |
| Back | `messageId` starts again from a low number after the time unreachable, `smartMode` is 0 |
| Limits | the ones it last stored in flash, not the ones it had a minute before: `acMode` 1, `inputLimit` 3000 W, while standby had set both limits to 0 |
| First report | `socLimit` 2 (lower limit) at 94 %, 10 s later 0 again |
| Then | it charges at 3000 W, from the grid, until 100 % |
| Status keys | `socStatus` stays 0 (no calibration); `faultLevel` went to 2 at 100 %; `remainOutTime` reads 59940 |

**Why the limits come back.** A limit written while `smartMode` is 1 stays in RAM, written while it is 0 it goes to flash as well. Standby writes its zeros while the smart modes still have the flag at 1, and sets it to 0 last; the first write after a standby, with the flag still at 0, is the one that ends up in flash. After a restart the battery runs that. Whether the flag counts as it stands when a request arrives or in the order of the request has not been measured; either way the standby zeros are not in flash.

**What the integration does** (since v1.6.8):

- **Nothing to the battery, with one exception** (v1.7.4). It cannot tell from the report whether an upgrade or a calibration is still running, so it writes nothing because of a restart. The exception: in standby, when the limits the battery came back with are ones this integration wrote itself since Home Assistant started (among its last six writes of that limit), it writes its own last setting back once — in standby the standby command, both limits 0 and `smartMode` 0. It waits one poll after the restart, and longer while the battery reports an update running (`OTAState` not 0); the status reads *restored after a restart: charge 0 W, discharge 0 W*, and no repair comes. Limits it did not write — a battery only watched, limits set by hand — and every case after a restart of Home Assistant, when it remembers nothing, get the repair below as before. Measured: the battery charged from the grid for 12½ minutes until the planner chose standby again at the next quarter; with this it stops about 20 s after it is back.
- **It recognises the restart:** a `messageId` lower than last time after a poll that failed, or, while the integration steers, a `smartMode` 1 of its own that drops to 0 without being written (both since v1.9.14). `messageId` has no fixed meaning: it steps with every request, also those of other clients, and turns from 255 to 0 every so often while the battery keeps running; without a failed poll a lower number is that turn, or the battery starting its count again, and not a restart. A turn that fits the time since the previous report passes silently; any other drop without a failed poll goes to `message_id_resets` in the diagnostics and to the log at DEBUG. Since v1.9.12 it reads `smartMode` as the device reported it: a report fetched within 3 s of an own start carries the own 1 for the loops, and a device that takes the start later then shows its real 0 in the next report, which is no restart. In standby the integration writes no `smartMode` 1, so a 1 that drops there belongs to whatever else steers the battery (an energy manager on the device or in the app) and is not a restart either; nor is a drop while it steers when its own last `smartMode` was 0. A report that is only late is not a restart. A P1 meter is treated the same way: the Zendure P1 meter starts its `messageId` again every 15 to 19 hours while it keeps reporting every second, at no fixed count (it has been seen past 65 535 without turning over); a meter that really restarts misses polls.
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

**Compare *Standby draw* before and after.** Write the value down before you upgrade. It is a median over 24 hours, so compare it with the value of a day or more after the upgrade; see [Known limitations](#known-limitations).

---

<a id="several-batteries"></a>

## 🔋 Several batteries

*Since v1.7.0.* A **battery cluster** lets up to six batteries (v1.7.3; v1.7.2 four; until v1.7.1 three, one per phase) hold the grid of the whole connection at zero together. Several may share a phase: the cluster regulates the total the meter measures, and the phase is a label. The load per phase or group is not watched — four 800 W batteries on one phase put 3.2 kW on it; whether that fits is up to the installation. One battery is primary and runs the loop described below, unchanged; the others are secondary and hold a fixed limit that the cluster sets at most every 30 seconds. Below 300 W of demand the primary works alone. Add it under *Add integration → Zendure RestAPI → Battery cluster*; the batteries become its sub-entries.

Everything about it — setting up, how it regulates, its entities, its status and its limits — is in its own guide: **[docs/cluster.md](./docs/cluster.md)**.

*v1.7.1.* A **Virtual cluster** shows what a cluster would do in your house without a second battery: up to three copies of one of your batteries under a cluster of their own, steering on a virtual P1 meter — a device of its own: the house load times a *Load factor*, minus what the copies deliver. Each copy runs this integration's own controller on a model of the device, with the real battery's tuning. Nothing is written to the real battery and it is never `blocked`; the test costs only computing power. Add it under *Add integration → Zendure RestAPI → Virtual cluster (simulated)*. Guide: **[docs/virtual_cluster.md](./docs/virtual_cluster.md)**.

The cluster gets the dashboard **Zendure Cluster** (`/zendure-cluster/zendure-cluster`; named *Cluster* until v1.8.9, a *Rebuild dashboard* gives it the new name, a name you chose yourself stays): a *Cluster* tab in the layout of the battery dashboard (v1.7.2) — tiles, one status text, gauges, the distribution over primary and secondaries and the group's settings as sliders — then *Price Control* when the cluster has its own, *History* with the group over 30 minutes to 30 days (v1.8.7), *Settings* (v1.10.0: the group's settings, from the first tab), and a tab per battery with its *Battery*, *Settings* and *Device* sections (v1.10.0; the first page of the battery dashboard before). Since v1.10.0 *Battery and grid* is on the first tab. The Virtual cluster gets a dashboard of its own, **Virtual Cluster** (`/virtual-cluster/virtual-cluster`, v1.7.3), with a tab per copy (*Virtual copy 1, 2, 3*) and none for the real battery, which keeps its own. The tabs carry an icon, numbered for the batteries and copies. Each is made once; after a change in the group a notification offers *Rebuild dashboard*, which touches only that kind's dashboard. Two sample files show both dashboards as the integration builds them, with the default entity ids and each with its *Price Control* tab. The chart of today and tomorrow is on the *Price Control* tab; a cluster without one has it on top of *History* (v1.8.7): `dashboard/battery_cluster.yaml` for a battery cluster of one SolarFlow 3000 Mix AC+ (since v1.8.0) and `dashboard/virtual_cluster.yaml` (since v1.7.4) for three copies. A reference of the layout, or to paste into the raw configuration editor by hand; `scripts/build_dashboard_yaml.py` generates them with the integration's own code.

<a id="how-the-controller-works"></a>

## 🧠 How the controller works

The controller tracks the meter towards zero grid exchange with two loops, a mode loop on the battery poll and a trim loop on every meter reading, and keeps the converter ready between two demands. What it aims at, the buffers and thresholds, Keep converter ready, the turn rule, stopping and starting, the safeguards, solar at the SOC bounds, and what was looked at and left out, are on their own page. Full documentation: [docs/controller.md](docs/controller.md).

<a id="after-a-short-peak"></a><a id="buffers-and-thresholds"></a><a id="does-the-trim-loop-earn-its-place"></a><a id="faults-stop-the-battery"></a><a id="keep-converter-ready"></a><a id="keeping-distance-from-the-soc-bounds"></a><a id="looked-at-and-left-out"></a><a id="minimum-power"></a><a id="one-rule-never-order-the-same-watts-twice"></a><a id="raise-after"></a><a id="reversing-direction"></a><a id="safety"></a><a id="soc-protection-when-and-at-what-price"></a><a id="standby-stops-the-battery-once"></a><a id="stopping-at-low-demand"></a><a id="the-smart-control-loop"></a><a id="two-loops-because-the-two-decisions-have-different-tempos"></a><a id="what-the-controller-aims-at"></a><a id="when-the-connection-drops"></a><a id="why-the-device-is-not-modelled"></a>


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

<a id="the-delay"></a>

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

<a id="conversion-efficiency"></a>

### Conversion efficiency

Two diagnostic sensors surface that loss. `Charge efficiency` is DC over AC, `Discharge efficiency` is AC over DC. Only packs in the matching state contribute.

The figure drops sharply at low power, because the converter's own consumption is nearly constant. How large that fixed part is depends on Backup mode — see [Standby draw](#known-limitations). On a 3000 Mix AC+ with `Backup mode = closed` it is around 33 W (a loss of 36–40 W at 30–190 W); with `economic` it is around 41 W.

Measured over eight uninterrupted hours at a stable discharge, 29,239 samples with `closed`:

| Band | AC delivered | DC from cells | Efficiency | Loss |
|---|---|---|---|---|
| 100–150 W | 596.3 Wh | 738.7 Wh | **80.7%** | 32 W |
| 150–200 W | 569.4 Wh | 681.0 Wh | **83.6%** | 31 W |

The loss is flat across that range, so the proportional term cannot be read from it. Round-trip over the lifetime counters was 80.8%.

<a id="separating-the-fixed-and-proportional-parts"></a>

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

<a id="the-charge-side-has-its-own-characteristic"></a>

#### The charge side has its own characteristic

Three `quick_charge` windows at a fixed 3000 W limit, on two different days and across a state of charge from 26% to 99%:

| Duration | AC in | DC in | Loss | Efficiency |
|---|---|---|---|---|
| 24.6 min | 2999 W | 2856 W | 144 W | 95.2% |
| 14.3 min | 2999 W | 2853 W | 146 W | 95.1% |
| 18.6 min | 2980 W | 2837 W | 143 W | 95.2% |

The discharge fit above predicts about 100 W at this power; measured is 143 to 146 W, three times, with a spread of 3 W. **The discharge curve does not describe the charge side** — either the proportional term is larger there, or the fixed term is. Three points at one power level cannot separate the two.

<a id="usable-capacity"></a>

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

---

<a id="measured-diagnostics"></a>

## 📏 Measured diagnostics

The settings of price control are figures you type in once: a charge and a discharge efficiency, a wear cost. Since v1.6.3 the integration measures what the battery actually does while it runs, so those figures can be checked against the battery itself. Nothing here steers: compare, and adjust the settings yourself.

The sensors sit on the battery device as diagnostics; *Realized margin* sits on the Price Control device. The dashboard shows them on the *Profiling* tab (since v1.10.0; under the charts of *History* before); the counters, response time, tracking error and margin with their trend, the efficiencies, usable capacity and standby draw as a value only (v1.8.8). They survive a restart, and the diagnostics download carries them with the blocks and cycles they rest on.

| Sensor | What it measures | Counts | Use it for |
|---|---|---|---|
| Measured charge efficiency | DC into the cells against AC from the grid, weighted by energy over the last five blocks | a block of charging of at least 1 kWh AC | *Charge efficiency* |
| Measured discharge efficiency | AC to the house against DC from the cells, the same way | a block of discharging of at least 1 kWh AC | *Discharge efficiency* |
| Round trip efficiency AC | AC out against AC in over a whole cycle; since v1.10.4 with what it is made of: `cycle_count`, `ac_in_kwh`, `ac_out_kwh`, `round_trip_dc`, the converter alone each way and together (`inverter_charge`, `inverter_discharge`, `inverter_round_trip`) and the power bands those were measured in (`charge_bands_w`, `discharge_bands_w`); on a battery cluster and a Virtual cluster the same over the cycles of its batteries or copies (v1.10.4) | from a SOC bound back to the same bound (full to full, or empty to empty) with at least 2 kWh each way, within 72 hours; empty until the first such cycle | what a cycle really returns; one entity id for a planner to read; see [Which efficiency is which?](docs/faq.md#which-efficiency-is-which) |
| Round trip efficiency DC | DC out against DC in over the same cycles | the same | the cells and the battery management; the gap to the AC figure is the converter |
| Usable capacity | DC out from the upper to the lower SOC limit in one discharge | a full discharge with at most 10 % charging in between | against nominal capacity × SOC range |
| Full cycles | DC discharged divided by the nominal capacity of the packs, counted from v1.6.3 | always | the wear cost |
| Standby draw | median DC draw at rest (both limits zero, AC below 10 W, after 30 s), last 24 hours, by time | at rest | Backup mode: a repair appears above 15 W over at least an hour of rest |
| Response time | from a limit write of 200 W or more until the grid has moved 90 % of that step, median of the last 20; start and stop separately as attributes | every step; without a meter on the battery poll, which is only as fine as the poll interval | *Direction change delay*, buffers |
| Grid tracking error | median distance between the grid and the buffer while a smart mode balances, last 24 hours, by time | only while the battery can still follow: not at its ceiling, not with the limit at zero | *Trim strength*, thresholds |
| Lost writes | limits the integration sent that the device did not keep, with the checked and lost counts grouped by the time since the previous command: under 1.3 s, 1.3 to 2 s, 2 s or more; `echo_delay_s`: the median time until a status report showed a sent limit, halfway between the last report that did not show it yet (`echo_delay_low_s`) and the first that did (`echo_delay_high_s`), with the last 20 as pairs in `echo_delay_recent` (v1.9.8; before that the first report alone, which measured the poll); `stale_reports`: outdated status reports, fetched too soon after the integration sent a limit, in which the sent value was kept (v1.9.6) | every limit the integration sends, against the first report fetched 3 s or more after it (2 s up to v1.9.5); charging or discharging that the device closes at its SOC bound does not count, nor a 0 over the small charge limit the device sets itself at its lower bound (v1.7.5) | how fast the controller may send limits (see below) |
| Skipped peaks | starts that *Start after* held back and that never came, because the demand fell back in time; today per direction, the energy the grid gave meanwhile and the longest, and the total (v1.7.4); since v1.8.3 also the rises *Raise after* held back on a running discharge, as *while running*; since v1.9.0 also a peak asking for the other direction while one runs, with its real length, and only a wait in which the demand reached 500 W on two readings at least a second apart | a smart mode with *Start after* or *Raise after* above 0 | *Start after*, *Raise after* |
| Followed peaks | rises of at least 500 W of a running discharge that came back within 60 s: today the count, the energy the grid gave and took meanwhile and the longest, and the total (v1.8.3) | a smart mode | *Raise after* |
| Relay switches | starts from standstill and changes of direction the integration ordered, in every mode; today per kind, and *short*: runs that stopped or turned again within 2 minutes, the trace of hunting (v1.7.4). Counted from what the integration writes, not heard: whether a relay clicks each time is not reported by the device and differs per model, and what the device switches by itself is not counted, so the count is an upper limit and the figure to compare between settings | every direction write | comparing settings |
| Control cost | since the start (v1.10.3; today's in the attribute `today`), in the currency of Home Assistant: what the control could have avoided. Grid import the battery could still have covered and export it gave or could have taken, at Price Control's price of each moment (else *Cost price*, 0.25 by default), export at the import price; plus *Relay cost* (0.005 by default) for every relay close; plus the conversion loss above the draw at rest while the converter is on. The attributes split it (grid, relay, loss) and keep *out of reach* apart: the rest of the grid exchange, above the battery's power, with the battery empty or full, or outside the smart modes. They also hold the relay as the device reports it (*AC state*: closes, opens, and flips of direction with the relay closed), the share of the running time within 20 W of the buffer, how long after a stop of its own the demand came back (by hour of the day), how long a demand from standstill lasted (by size), one-second meter spikes just after a stop, and yesterday (v1.9.4); since v1.9.5 a relay close and the loss outside the smart modes count as out of reach, and `floor_drops` counts the relay opening while the own limit stands at the floor; since v1.9.8 `grid_net_metering` and `grid_no_net_metering` give the grid share per regime: with net metering only the avoidable import, without it also the avoidable export at the import price less what an export earns (from Price Control, else nothing); since v1.9.9 a relay close and the loss of a secondary count as control while its cluster steers in a smart mode, and the cluster has a *Control cost* of its own: its batteries added up; since v1.9.10 `meter_holds` and `meter_out_s`: how often and how many seconds the loops had no valid meter reading past the quiet time; since v1.9.12 `meter_quiet`: how often the meter was back within it, with nothing written; since v1.9.14, on firmware that no longer reports *AC state*, the relay closes, opens, flips and relay cost are unknown instead of 0 (`relay_note`), and the loss and the time the converter is on come from the battery's AC and DC power | every meter sample and every battery poll | comparing settings and versions on one figure; the count of relay closes as the device reports it, against *Relay switches* |
| Realized margin | since the start, the days added up (v1.10.3; today's in the attribute `today`): what discharging brought in minus what charging cost, at the prices of each moment, plus the change in stored energy at the day's average import price after discharge loss | with a Price Control entry of a battery that has a price, whoever steers the battery; on a Price Control of a battery cluster or a Virtual cluster (since v1.10.3) its batteries or copies added up, each at the cluster's prices | against *Expected margin* |
| Expected margin, what it is made of (v1.10.4) | attributes of *Expected margin* with the names of *Realized margin*: `revenue`, `cost`, `wear`, `stock_change_kwh`, `stock_value`, `charged_from_grid_kwh`, `charged_from_surplus_kwh`, `discharged_to_house_kwh`, `discharged_to_grid_kwh`, `full_cycles`, `stock` (`valued_at`, `kwh_now`), `plan_until`; revenue − cost − wear + stock value is the margin | with a day plan | plan and measurement side by side, attribute by attribute |
| Payback (v1.10.4) | with *Investment* set: the years until the battery has earned it, from *Battery benefit* since the start per day × 365; `earned`, `earned_share`, `benefit_per_year`, `wear_cost_advice`, also as the sensor *Wear cost advice* (advice only: Investment ÷ (usable capacity × rated cycles × 0.85); *Rated cycles* per model to 70 % of the capacity: 10,000 for the 3000 Mix AC+, 4000 Mix AC+ and 4000 Mix Pro, 6,000 for the other models and the add-on batteries; a setting of its own overrides it, see [the FAQ](docs/faq.md#what-is-the-wear-cost-advice-based-on)) | from a full day of books or the first whole round trip (`settled` after 30 days); a battery, a battery cluster and a Virtual cluster each their own | whether and when the battery pays for itself; see [the FAQ](docs/faq.md#how-long-until-the-battery-has-paid-for-itself) |
| Round trip margin (v1.10.4) | on the Price Control device, per kWh out of the battery: the spread of the next round trip in the day plan minus its break-even (buy × (1 ÷ (charge × discharge efficiency) − 1) + wear ÷ discharge efficiency); without one in the plan, that of the best spread ahead; attributes `with_settings` (`round_trip`, `break_even`, `hurdle`, `margin`), `measured` (the same with the round trip measured over whole cycles, before one the converter alone), `next_round_trip` (with the sun also a charge followed by following the meter), `best_spread_home`, `best_spread_grid`, `ahead` | with a price list; with the settings of Price Control, whether or not it steers | why the plan does or does not cycle; *Status* says it in one sentence (`explanation`); see [What does Round trip margin tell me?](docs/faq.md#what-does-round-trip-margin-say) |
| Efficiency per power (attributes of Measured charge and discharge efficiency, v1.8.7) | `curve`: the spot efficiency per band of AC power (from 50 W up to 3000 W and above, a power counting at the nearest band edge), only from stretches where the AC power held within 5 % (or 20 W) for 15 s; `loss_fit`: the loss as a + b·P + c·P² over the bands, weighted by energy; `round_trip_factor`: the square root of the measured round trip against the product of the spot figures, applied to both sides; `stages`: power and corrected efficiency from 250 W, only within the bands measured, the format a planner that takes stages per power reads | a band from 0.2 kWh AC; the fit from two bands of which the highest power is at least twice the lowest (linear), or three bands and four times (quadratic); bands closer together give no fit and no stages; the correction once there is a round trip | which power is worth charging and discharging at; the efficiency settings of Price Control |
| House load profile (v1.8.7) | the house load (grid plus the batteries plus solar from outside them, since v1.10.0; grid plus battery before) per quarter of the day, workdays and weekends apart: the average and the low quartile within the quarter (base load); per day the house energy, the energy above *Stop discharging below* in stretches that lasted *Start after* or longer (coverable), and what the battery gave to the house (covered); state: what the profile expects for this quarter, else for this quarter of the other kind of day, else the last quarter filled in the two hours before; `expected_from` says which (`profile`, `other_days`, `earlier_quarter`) | every meter reading with a battery reading less than a minute old; a quarter from ten minutes of readings | the expected house load of Price Control; how much of the house a battery can cover at all |
| Usage profile (v1.8.7) | AC charged and discharged per hour of the day, as a share; state: discharged today | every battery poll | when the battery works; on a cluster the status carries the group's hours |

The three profiles of v1.8.7 learn while the battery runs and let older days count less: every sum fades with a half-life of 30 days, the quarters and hours of the profiles take a new day in at one seventh. On the *Profiling* tab of the battery dashboard, *Reference values* shows the reference figures of the model next to this battery's own, and *Efficiency per power* the efficiency per band of power as a table.

**Blocks and cycles.** A block is a stretch of charging or discharging; a pause of up to two minutes does not end it. A SOC bound counts when the device flags it (*SOC limit status*) or when the battery stands still at its lower or upper SOC limit. The day plan stops at the lower limit itself, so the device never flags it there.

**Realized margin**, in detail. Charging costs the import price for the part the grid supplied and the export price for the part that was surplus. Discharging earns the import price for the part the house used and the export price for the part that went to the grid. The change in stored energy is valued, so a day that ends fuller is not counted as a loss. Wear is not deducted: it is an attribute, as are the energy flows and yesterday's result. The sensor runs since the start (v1.10.3); today's result is in the attribute `today`. It measures the battery whatever steers it, so another planner can be judged on the same yardstick.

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

<a id="how-fast-the-device-follows"></a>

### How fast the device follows

Measured on the grid meter (1 s), not on the battery report: that one is polled every ten seconds and measures the poll.

| From a limit write | 3000 Mix AC+, zenSDK, this integration | SolarFlow fleet, Zendure's own integration (2400, 1600, 800) |
|---|---|---|
| Power starts from standstill | 7–9 s, median **8 s** | 6–15 s, median **8.4 s** |
| A stop lands | 2–5 s, median **3 s** | **2.3 s** |
| Setpoint in the device | — | 1.8 s (1.1–2.4) |
| Ramp | — | ~200 W/s |

Two independent measurements on different models that agree. Zendure's own integration also reports that a device takes one command per ~1.3 s and drops one that follows sooner: 25 % lost at one command a second, none at one every two seconds. The trim loop here can send a limit once a second, so **Lost writes** checks this on your installation: every limit the integration sends is compared with the device's next report and counted by the time since the previous request. A limit the controller has to send again with the same value counts as lost too, because it only repeats a limit when a report showed something else. Run a smart mode, in which the trim loop sends the most limits, for a few hours, and the *under 1.3 s* counts answer the question for your model.

**An outdated status report (v1.9.6).** The device shows a new limit in its report only after about 2 to 3 s, and a poll that was already under way when the controller sent a limit returns the value from before. Up to v1.9.5 such a report replaced the limit the controller had just sent: a start was read as nothing running, a new wait began and the trim loop stood still until the next poll, while the battery was running. Now the sent value stays until a report fetched 3 s or later after the limit was sent; the rest of the report (state of charge, power, AC state) is used as reported, and a direction change also waits for such a report. A start and a direction change get one extra report 3 s later, so the controller sees whether the battery follows without waiting a whole poll interval; trim steps do not. *Lost writes* also compares from 3 s on, so a report that simply had not caught up no longer counts as a lost write.

Until v1.6.3 a direction change went out as up to four requests a few milliseconds apart, so its limit always followed another command within 1.3 s. Since v1.6.4 it is one request. Measured against a simulated device that drops such a follower: four lost limits in one charge and one discharge with v1.6.3's writes, none with one request.

---

<a id="supported-entities"></a>

## 📋 Supported Entities

**Terms.** *Battery* is the SolarFlow itself: the home battery as one device, a cabinet with the inverter, the BMS and a battery pack, possibly with expansion packs next to it. A *pack* is one battery pack in or next to it — one entry of `packData` in the zenSDK report, numbered 1 to N. In Zendure's words a *Pack* is a battery or expansion battery (AB2000, AB3000L); the *Battery* is the device Zendure calls the SolarFlow. Not to be confused with Zendure's *SolarFlow Hub* (an inverter hub for balcony panels) or the *PowerHub* (a cabinet that connects several home batteries, solar and an EV). A *battery cluster* is several Batteries as one system; a *copy* is a simulated Battery in a Virtual cluster. In the Dutch and German texts: *batterij*/*Batterie* is the device, *accu*/*Akku* the cell side, and packs keep *Pack N*. Pack entities are named *Pack 1 …*, *Pack 2 …*, with entity IDs to match, for example `sensor.zendure_solarflow_2400_ac_pack_2_state_of_charge` for *Pack 2 State of charge*.

| Group | Count | Entities |
|---|---|---|
| **Sensor** | 50 | AC coupling status, AC state, Backup output power, Backup output power 2, Battery charge power, Battery discharge power, Pack count, Battery state, DC bus voltage, DC state, Enclosure temperature, Fan level, Fan speed step, Fault level, Battery power, Grid input power, Home output power, PV input power, PV state, PV string 1–6, Remaining discharge time, SOC calibration status, SOC limit status, Signal strength, State of charge · *disabled by default:* Activation voltage, Bind state, Device timestamp, Factory mode state, Grid HD status, HV battery voltage (raw), IoT connection state, LCN state, Legacy mode, Message id, OTA state, Off-grid state, Phase switch, Powerhub status, Report timestamp, Slave address, Timezone, Timezone offset, Voltage wake-up, Write response |
| **Per pack** (on the device *Zendure … Pack N* since v1.10.1; named *Pack N …* before) | 12 + 1 | Model, Current, Max cell voltage, Min cell voltage, Power, State, State of charge, Temperature, Voltage · *disabled by default:* Firmware version, Type, Serial number · binary sensor: Heating |
| **Energy** | 5 | Energy charged, Energy discharged, PV energy, Energy imported, Energy exported |
| **Efficiency** | 2 | Charge efficiency, Discharge efficiency |
| **Measured** | 15 | Measured charge efficiency, Measured discharge efficiency, Round trip efficiency AC, Round trip efficiency DC, Usable capacity, Full cycles, Standby draw, Response time, Grid tracking error, Lost writes, Skipped peaks, Followed peaks, Relay switches, House load profile, Usage profile |
| **Binary sensor** | 13 | Data ready, Dry contact, Error, Fan, Grid connected, Heating, Lamp, Pass-through, Reverse flow, Second controller · *disabled by default:* HV battery control, PV-AC coupling, SOC compensation |
| **Number** | 7 | Charge limit (AC), Charge power limit, Discharge limit, Inverter power limit, Lower SOC limit, Upper SOC limit · *disabled by default:* Calibration interval |
| **Select** | 5 | Backup mode, Converter mode, PV export · *disabled by default:* Fan speed mode, Grid standard |
| **Switch** | 2 | Skip flash write · *disabled by default:* Fan forced on |
| **Controller** | 29 | Operation mode, Meter source, External meter, Controller status, Manual power, Direction change delay, Max charge power, Max discharge power, Min charge power, Min discharge power, Start discharging at import, Start charging at export, Stop charging below, Stop discharging below, Stop after, Start after, Raise after, Soft start after, Soft start above, Relay cost, Cost price, Keep converter ready, Charge buffer, Discharge buffer, Trim strength, SOC protection (select: off, direct, price_control), Trace recording, Mode threshold, Trim threshold |
| **Battery cluster entry** | 25 | Operation mode, Meter source, SOC protection (select: off, direct, price_control), Keep converter ready (v1.9.9), Controller status (*Status* until v1.10.2), Battery power, State of charge, Batteries taking part, Control cost (v1.9.9), Relay cost, Cost price (v1.10.3), Charge buffer, Discharge buffer, Start discharging at import, Start charging at export, Stop charging below, Stop discharging below, Stop after, Start after, Raise after, Soft start after, Soft start above, Concentrate below, SoC balance, Redistribute every — see [docs/cluster.md](./docs/cluster.md#entities). On each battery in the group: *Take part* (switch). |
| **Price Control entry** | 26 | Price Control (switch), Net metering (export = import price), Decision, Status, Plan, Expected margin, Realized margin, Round trip margin (v1.10.4), Electricity price, Import price, Export price, Cheap price, Expensive price, Cheap price mode, Expensive price mode, In-between mode, Import factor, Import surcharge, Export factor, Export surcharge, Wear cost, Minimum margin, Expected house load, Charge efficiency, Discharge efficiency, Solar forecast (v1.10.0) |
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

The smart modes act on it themselves; see [Safety](docs/controller.md#safety).

**Treat `unavailable` separately from `none`.** The sensor spent ten seconds unavailable once in those three days. Anything keying off this entity should distinguish "no limit active" from "no value", or a brief gap will read as the limit having cleared. Since v1.9.13 a single missed poll no longer makes it unavailable: the entities keep their last values for at least a minute.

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

**Diagnostics first** (v1.10.3). *Download diagnostics* on the device page holds the last 15 minutes of the control as `recent_trace` (the columns of a trace file, one CSV line per row), whether or not *Trace recording* is on, with the controller status and the Price Control that steers the device. Download it within 15 minutes of a problem. Debug logging and *Trace recording* are for problems that need longer.

<a id="keeping-the-status-in-the-history"></a>

### Keeping the status in the history

Many setups keep the recorder small by excluding sensors with a glob. A wide one such as `sensor.zendure_*` also drops the controller status — the one sensor that says *why* the battery did what it did — and the sensors the charts and the statistics need, such as *State of charge* and the energy counters. Exclude only what is on no chart:

```yaml
# configuration.yaml
recorder:
  exclude:
    entity_globs:
      - sensor.zendure_*_message_id
      - sensor.zendure_*_report_timestamp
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

<a id="the-cluster-trace"></a>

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

The test suite runs without a device. How to run it and what each group of tests covers is in the tests folder. Full documentation: [tests/README.md](tests/README.md).




<a id="reporting-an-unsupported-property"></a>

## 📨 Reporting an unsupported property

The integration logs every reported key it has no entity for, once each, at `INFO` level. For a complete picture, download diagnostics from the device page: the file contains the device report plus the full list of unrecognised keys.

**When a key first appeared** (v1.6.8). The diagnostics list each unrecognised key with the moment it was first reported (`unknown_keys_first_seen`), kept across restarts of Home Assistant. A key that appears later, usually after a firmware upgrade, raises one repair naming it. The first time v1.6.8 runs, the keys the battery already reports are written down without a repair.

**Fields of newer firmware** (v1.9.14). `offGridSurplus`, `acReverse`, `chargeAvailPower`, `dischargeAvailPower`, `derateFlag` and `reset` have no documented meaning and no entity in this version, but they are known: no log line, no repair, not under the unrecognised keys. They stay in the device report in the diagnostics.

**Many new names after firmware 2.2.0.** Users of a SolarFlow 4000 Mix AC+ and a 4000 Mix Pro saw *… reports new properties* with 43 names at once. They are fields of the battery pack, such as cycles, capacity, efficiency and temperature limits. The controller does not use them and you can ignore the repair. Zendure has not described them, and on two batteries some of them contradict each other, so do not read them as a measurement of your battery.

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

**Firmware 2.2.0 can show a higher standby draw.** One user of a SolarFlow 4000 Mix AC+ saw *Standby draw* go from 4–5 W to 16–19 W after the upgrade, with *Backup mode* on `closed` and no other setting changed. A SolarFlow 4000 Mix Pro with the same firmware shows 7 W. Whether the battery uses more or only reports more is not known. According to that user, Zendure support calls a draw below 40 W normal, sees no fault in firmware 2.2.0 and cannot put the earlier firmware back; the draw can also go up while the PV-IN AC input or the backup outlet is in use. Above 40 W, report it to Zendure.

**The flag is only worth those 25 W at a zero limit.** Once the converter is actually converting it is awake regardless: measured at 500 W of charging, the cells gave 453 W with the flag set and 453 W with it clear. The 47 W of loss there is close to what the discharge fit gives (`32.9 + 0.027 × 500` ≈ 46 W), though the charge side has its own characteristic. The flag governs where limit writes are stored, not the power state.

**At a state-of-charge limit the device drops to 5 W on its own, flag or no flag.** Over 58.9 hours of trace, 116,534 samples with the battery delivering nothing:

| State | Samples | Cell draw |
|---|---|---|
| Limits zero, flag clear (resting) | 37,671 | 5 W |
| Limit set but device refusing — full or empty | 78,762 | **5 W** |
| Limits zero, flag still set | 101 | 30 W |

The 29 W figure from the table above is real but short-lived: it exists only in the window between the controller releasing a direction and the rest state taking effect, which is ten seconds. Within a zero-limit stretch the cell draw reads 0 W for the first ten seconds, 31 W for the next ten, and 5 W from twenty seconds on. **Idle cost is therefore 5 W in almost every idle situation**, not 29, and a standing-loss estimate that multiplies 29 W by all awake time overstates it by a wide margin.

**And the device does not clear the flag by itself.** In `manual` with both limits at zero it stayed clear for as long as nothing wrote to it. What sets it back is this controller: at the start of every smart cycle, and again before any limit write in any mode — so a limit and a set flag cannot be separated from Home Assistant. Reports elsewhere of the device reverting the flag on its own were not reproducible here; what looked like that turned out to be the device's own energy manager still running alongside.

**At a state-of-charge limit `quick_*` and `manual` keep their order.** The device refuses it — not a taper, a flat zero — and the status adds `refused by device: battery full (upper limit)` or `… empty (lower limit)`. The smart modes no longer order into a closed direction (see [Safety](docs/controller.md#safety)). Before v1.5.4 they did: 630 samples in `quick_charge` at 100% with an ordered 3000 W and `battery_ac_w` exactly 0, and 4380 samples in `smart_discharge_only` at 9% with an ordered 58–178 W and the same flat zero.

Nothing breaks, but two things follow. In `quick_charge` at the top the discharge limit stays at zero, so the battery cannot cover a household peak while sitting full; at the bottom the mirror applies to solar surplus. And the rest state never engages, because the limit is not zero. Watch `SOC limit status` rather than the reported power if you need to know whether an order is landing.

**Charging can pause while the backup outlet is in use.** Users of a SolarFlow 2400 AC+ and a 2400 Pro report that, with *Add to HEMS* off, the battery accepts a charge command but does not charge while a load draws power from the backup outlet. According to one report, Zendure support calls this the current design. See [The battery does not charge while the backup outlet is in use](docs/faq.md#the-battery-does-not-charge-while-the-backup-outlet-is-in-use).

**`acCouplingState` bit 15 is undocumented.** It is set on every sample from a 3000 Mix AC+ and its meaning is unknown. Reported as-is.

**Efficiency is not constant.** The converter's overhead has a fixed part and a proportional one, and the fixed part dominates. Treating it as a constant, in either direction, gives wrong answers at the other end of the range. The fixed part also depends on Backup mode: around 33 W with `closed`, around 41 W with `economic`, so a curve measured under one does not describe the other. Discharging under `closed` it works out at `P_DC = 1.027 × P_AC + 32.9`; charging does not follow that line and needs its own figures — see [Conversion efficiency](#conversion-efficiency).

**Efficiency cannot be read off a trace with transients in it.** `battery_ac_w` and `pack_dc_w` are 5 to 10 seconds out of step, so on any edge the same division returns nonsense — in one otherwise clean night, 43% and 104% on bands with 70 and 130 samples. Only long stretches at a stable power level give a usable number, and the shape of the curve above 200 W is not established under `closed`. That needs a run holding several fixed power levels for long enough to average out the sampling offset between the AC and cell readings.

**Time axis on the day the clocks change.** On the two days a year when the clocks change (a day of 25 or of 23 hours), the time labels under a chart that starts at midnight, such as the day plan chart on *Price Control*, can be one hour off after the change. ApexCharts Card counts the labels from the start of the range in days of a fixed length. Only the labels are affected: the data, the *now* line and the tooltip, which is worked out per point, show the real time. The labels correct themselves as soon as the range no longer holds the change, for a chart of 48 hours from midnight at 00:00 the next day. At the change to summer time the labels are one hour early instead of late. Nothing in the integration is changed for this.

---

<a id="changelog"></a>

## 📝 Changelog

Every release, newest first, with what changed, what was replayed and what stayed the same. Full documentation: [CHANGELOG.md](CHANGELOG.md).

<a id="v010v030--foundation"></a><a id="v040v060--operation-mode-controller"></a><a id="v070v071--energy-dashboard"></a><a id="v080v099--meter-energy-and-thresholds"></a><a id="v100v104--first-stable-release"></a><a id="v110v113--the-trim-loop-and-the-sample-trace"></a><a id="v120v122--standby-lets-the-device-sleep"></a><a id="v130v135--two-write-thresholds-you-can-set"></a><a id="v140v143--a-rest-state-no-settling-hold-and-settings-from-measurement"></a><a id="v150v156--an-external-meter-several-meters-eleven-languages-and-the-soc-bounds"></a><a id="v160--dynamic-tariffs-with-a-day-plan-eleven-languages-and-a-dashboard"></a><a id="v161--one-set-of-modes-for-fixed-prices-and-the-day-plan"></a><a id="v1610--the-inverter-power-limit-is-not-raised-from-home-assistant-standby-leaves-the-battery-alone-at-startup"></a><a id="v162--price-control-after-a-reload-or-a-slow-restart-a-second-controller-warning-and-the-reference-in-reading-order"></a><a id="v163--measured-diagnostics"></a><a id="v164--a-direction-change-in-one-write-lost-writes-and-how-fast-the-device-follows"></a><a id="v165--the-grid-reading-that-steers-meters-from-home-assistant-epex-spot-and-zonneplan-prices"></a><a id="v166--history-charts-and-solar-from-outside-the-battery"></a><a id="v167--a-smaller-database"></a><a id="v168--what-happens-with-a-zendure-firmware-upgrade"></a><a id="v169--price-control-holds-the-last-prices"></a><a id="v170--a-battery-cluster-up-to-three-batteries-one-per-phase"></a><a id="v171--a-virtual-cluster-and-a-cluster-dashboard"></a><a id="v172--several-batteries-on-one-phase-and-copies-in-step-with-your-battery"></a><a id="v173--a-dashboard-per-kind-of-cluster-clearer-names-and-a-guarded-inverter-power-limit"></a><a id="v174--stopping-at-low-demand"></a><a id="v175--a-trace-of-the-cluster-distance-from-the-soc-bounds-and-any-dynamic-contract"></a><a id="v176--soc-protection-at-the-cheapest-price-a-cluster-that-protects-and-a-gap-at-the-start"></a><a id="v180--price-control-for-a-cluster"></a><a id="v181--soc-protection-of-a-cluster-at-the-cheapest-price-and-faults-on-the-cluster-tab"></a><a id="v1810--a-notification-you-can-ignore-and-clearer-displays"></a><a id="v182--a-fixed-tariff-by-the-sun-price-bands-and-a-shorter-readme"></a><a id="v183--raise-after-no-more-chasing-short-peaks-on-a-running-battery"></a><a id="v184--a-noisy-meter-a-dashboard-per-battery"></a><a id="v185--soc-balance-the-battery-with-the-most-energy-works"></a><a id="v186--soc-protection-leaves-the-devices-own-drop-alone"></a><a id="v187--measured-profiles-a-history-tab-for-the-cluster-sturdier-releases"></a><a id="v188--the-controller-in-parts"></a><a id="v189--guides-and-a-fuller-introduction"></a><a id="v190--start-after-on-every-reading-and-no-small-limit-left-standing"></a><a id="v191--no-wait-when-a-smart-mode-begins"></a><a id="v1910--without-a-meter-first-the-floor"></a><a id="v192--only-a-jump-waits-start-after"></a><a id="v193--soft-start-as-two-settings"></a><a id="v194--control-cost-what-the-control-costs-per-day"></a><a id="v195--keep-converter-ready"></a><a id="v196--a-report-that-comes-too-soon-keeps-the-own-write"></a><a id="v197--a-turn-at-the-floor-only-when-it-pays"></a><a id="v198--raise-after-per-regime"></a><a id="v199--the-floor-on-a-battery-cluster-and-a-virtual-cluster"></a>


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

---

> **Disclaimer:** Not affiliated with or endorsed by Zendure. Provided as-is, without warranty. Use at your own risk.

Licence: Apache 2.0 since v1.7.0; v1.6.x and earlier under MIT — see [LICENSE](LICENSE) and [NOTICE](NOTICE).
