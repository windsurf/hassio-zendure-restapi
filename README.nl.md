# Zendure RestAPI – Home Assistant-integratie

[![Zero export](https://img.shields.io/badge/zero-export-2ea44f.svg)](#waarom-deze-integratie) [![HACS Default](https://img.shields.io/badge/HACS-Default-41BDF5.svg)](https://hacs.xyz) [![GitHub Release](https://img.shields.io/github/release/windsurf/hassio-zendure-restapi.svg)](https://github.com/windsurf/hassio-zendure-restapi/releases) [![100% lokaal](https://img.shields.io/badge/100%25-lokaal-brightgreen.svg)](#waarom-deze-integratie) [![Works with HomeWizard](https://img.shields.io/badge/works%20with-HomeWizard%20P1-1e90ff.svg)](#ondersteunde-meters) [![Dynamische tarieven](https://img.shields.io/badge/dynamische-tarieven-f5a623.svg)](#prijssturing) [![Day plan: dynamic programming](https://img.shields.io/badge/day%20plan-dynamic%20programming-8a2be2.svg)](docs/price_control.md#why-dynamic-programming)

🇬🇧 [English version](README.md) · 🇩🇪 [Deutsche Version](README.de.md)

**Je Zendure SolarFlow-thuisbatterij in Home Assistant, 100% lokaal, in drie stappen.** Geen cloudaccount, geen MQTT-broker, geen YAML-packages om te kopiëren. Installeer via HACS, voeg je batterij toe, kies een modus: dat is het.

**🎯 Waar deze integratie naar streeft.** Twee doelen, tegen elkaar afgewogen. De laagste rekening: het net op nul houden, zodat er niets naar het net gaat wat de batterij had kunnen opslaan en niets uit het net komt wat de batterij had kunnen leveren. De laagste kosten per geleverde kWh: een batterij is een investering die slijt bij elke relaisschakeling, elke wissel en elke watt omzetverlies, dus dezelfde hardware moet over zijn leven zoveel kWh leveren als hij kan.

**⚖️ Nul op de meter? Elke seconde.** De batterij houdt je netaansluiting op nul. Een snelle lus leest je meter elke seconde en corrigeert gelijkmatig aan beide kanten van nul: wat je zonnepanelen aan het net zouden geven gaat de batterij in, en wat het huis uit het net zou halen komt eruit, zonder heen en weer te slingeren. Waarom het loont: een kWh die je teruglevert brengt minder op dan een kWh die je afneemt kost — en zodra salderen stopt, kan terugleveren je zelfs geld kosten. Elke kWh die thuis blijft is de volle inkoopprijs waard.

**☀️ Vast contract met zonnepanelen? Ondersteund.** Geen prijssensor, geen Price Control: `smart_matching` slurpt je zonne-overschot op en geeft het 's avonds terug aan het huis. Als salderen stopt (Nederland, 2027) en je leverancier terugleverkosten rekent, is elke kWh die je opslaat in plaats van teruglevert bijna de volle inkoopprijs waard. [Meer](docs/price_control.md#on-a-fixed-price-contract) (Engels)

**💶 Dynamisch tarief? Ingebouwd.** Zonneplan, Tibber, Frank Energie, Vattenfall, Essent of elke andere leverancier: Price Control plant laden en ontladen per kwartier over de prijzen van vandaag en morgen, met omzetverlies en slijtage meegerekend. Salderen zit erin zolang het geldt. Zet het aan — geen automation te schrijven.

**🔌 Works with HomeWizard, and others.** Heb je al een HomeWizard P1-meter? Meer heb je niet nodig — een Zendure-meter is niet vereist. YouLess, EcoTracker, Shelly Pro 3EM, de Zendure-meters en andere werken ook.

![\<afbeelding van het dashboard\>](images/dashboard.png)

*`smart_matching` zet het zonne-overschot in de batterij: die laadt met 902 W en de regeling houdt het net binnen 10 W van nul, met de externe meter als stuurmeter. De integratie maakt dit dashboard voor je aan, met nog twee tabbladen: Price Control en History.*

**Snel aan de slag hieronder** · alle details in de [Technische referentie](#technische-referentie) (Engels)

---

## 📌 Ondersteunde apparaten

| Apparaat | Status |
|---|---|
| **SolarFlow 3000 Mix AC+** | ✅ Dagelijks getest door de maker |
| **SolarFlow 4000 Mix AC+** | ✅ Ondersteund — zelfde platform en pack als de 3000 Mix |
| **SolarFlow 2400 AC** | ✅ Getest door een gebruiker — uitlezen en `smart_matching` bevestigd |
| **SolarFlow 2400 AC+** | ✅ Getest door een gebruiker — uitlezen met een Zendure Smart Meter 3CT |
| **SolarFlow 1600 AC+** | ✅ Ondersteund — zelfde AC-gekoppelde opbouw als de 2400 AC |
| **SolarFlow 800 · 800 Plus · 800 Pro · 800 Pro 2 · 2400 Pro** | 🧪 Werkt, slimme modi experimenteel (zonnepanelen op het apparaat) |
| **SolarFlow 4000 Mix Pro** | 🧪 Werkt, slimme modi experimenteel (zonnepanelen op het apparaat) |
| Hyper 2000 · Hub 1200/2000 · AIO 2400 · Ace 1500 | ❌ Geen lokale API op deze modellen |

**🙋 Heb je een model met ✅ of 🧪? Dan ben jij precies wie dit project nodig heeft.** Installeer het, en als er iets niet klopt — of als alles gewoon werkt — open een [New model report](https://github.com/windsurf/hassio-zendure-restapi/issues/new?template=new_model.yml) met de diagnostics-download als bijlage. Eén melding is genoeg om een model van 🧪 naar ✅ te brengen.

---

<a id="ondersteunde-meters"></a>

## 🔌 Ondersteunde meters

De batterij moet weten wat je huis van het net haalt of terug levert. Gebruik de meter die je al hebt.

| Meter | Status |
|---|---|
| **HomeWizard P1-meter** (lokale API v1) | ✅ **Works with HomeWizard** — wordt automatisch gevonden op je netwerk; gedocumenteerde lokale API, elke seconde gelezen |
| **YouLess LS120** | ✅ Gemeten door de maker — ziet elke lastsprong tot een seconde eerder dan de Zendure-meter |
| **Zendure P1-meter** | ✅ Dagelijks getest door de maker |
| **Zendure Smart Meter 3CT** | 🧪 Zelfde API als de Zendure P1-meter |
| **EcoTracker** (everHome) | 🧪 Gedocumenteerde lokale API, één meting per seconde |
| **Shelly Pro 3EM** (klemmen op de netaansluiting) | ✅ Getest door een gebruiker als netmeter voor de regeling, één meting per seconde |
| **Elke meter in Home Assistant** (Shelly, DSMR, SMA, Huawei, Zonneplan, …) | 🧪 Kies het apparaat, de sensoren worden herkend (v1.6.5); regelt alleen als hij elke seconde of twee ververst |

In één keer ingesteld: **Integratie toevoegen → Zendure RestAPI → Externe netmeter via IP**, kies je meter en vul het IP-adres in. Een HomeWizard P1-meter verschijnt vanzelf onder *Ontdekt*. Hij wordt een eigen apparaat met sensoren voor vermogen, status en energie, en omdat de select **Meter source** op `auto` staat, gebruikt de batterij hem meteen. HomeWizard: zet eerst *Lokale API* aan in de HomeWizard Energy-app.

*Niet gelieerd aan HomeWizard, YouLess, everHome of Shelly; dit zijn compatibiliteitsnotities.*

---

<a id="waarom-deze-integratie"></a>

## 💡 Waarom deze integratie

- **100% lokaal.** Praat rechtstreeks met de eigen HTTP-server van de batterij op je netwerk. Blijft werken als internet of de Zendure-cloud dat niet doet.
- **Nul-teruglevering, elke seconde.** Een snelle lus volgt je meter elke seconde; een tragere regelt de richting en de veiligheid. Gebouwd en afgesteld op metingen, niet op aannames.
- **Zeven werkmodi** — van rustig `standby` tot `smart_matching`, alleen laden, alleen ontladen, snel laden/ontladen en handmatig. Stuur ze met de hand, met Price Control of met je eigen automation.
- **Dynamische tarieven, ingebouwd.** Price Control stuurt de batterij op een goedkope en een dure prijs, op een dagplan over de prijzen van vandaag en morgen, of op een vast tarief per dag en nacht — zie [Prijssturing](#prijssturing).
- **Ook voor vaste contracten.** Met zonnepanelen en een vaste prijs slaat `smart_matching` alleen al het overschot op voor de avond; prijzen zijn niet nodig. Het *Vaste tarief* van Price Control wisselt op de zon tussen een dag- en een nachtmodus.
- **Blijft werken als het web het laat afweten.** De sturing draait lokaal in je netwerk, zonder cloud. Prijzen kunnen uit EPEX Spot of Nord Pool komen, die doorwerkten terwijl webdiensten offline gingen voor de noodpatches van PHP2Shell, en Price Control houdt bij een storing de laatste prijzen vast (v1.6.9).
- **Instellingen zijn entiteiten.** Elke instelling overleeft een herstart en is live aan te passen vanaf het dashboard of vanuit een automation. Updates via HACS laten je eigen configuratie met rust.
- **Je eigen meter.** HomeWizard, YouLess, EcoTracker, Shelly Pro 3EM of Zendure — gevonden op je netwerk of toegevoegd op IP-adres, rechtstreeks gelezen, elke seconde, niet via een tragere Home Assistant-sensor. Of elke vermogenssensor die Home Assistant al heeft.
- **Veilig ontworpen.** Geen geldige meterwaarde, geen beweging: de batterij stopt. Twee batterijen vechten nooit om dezelfde meter; elke batterij heeft haar eigen regelaar, meterkeuze en prijssturing.
- **Laag sluimerverbruik, gemeten.** Geeft de batterij terug aan haar zuinige stand als er niets te doen is: ongeveer 5 W in plaats van 29–36 W (Backup mode `closed`), elk uur dat ze stilstaat.
- **Spaart de hardware.** Frequente aanpassingen komen niet in het vaste geheugen van de batterij, dus ze slijten het niet ([hoe](docs/controller.md#safety), Engels).
- **Laat een volle batterij met rust.** Op de eigen SOC-grenzen van het apparaat wordt niets in de dichte richting besteld: een hele nacht op 100% kostte twee limietwijzigingen, en de status zegt waarom.
- **Alles zichtbaar.** Kant-en-klaar dashboard, een controllerstatus die zegt *waarom*, laad- en ontlaadrendement als sensoren, en een optionele CSV-trace per seconde voor wie het precies wil weten.
- **Elke wijziging gemeten vóór de release.** Wijzigingen aan de regellus worden eerst nagespeeld op opgenomen meetreeksen per seconde; de metingen en de correcties op Zendures documentatie staan openbaar in de technische referentie.
- **Spreekt je taal.** Instelschermen, entiteitsnamen en statussen in het Nederlands, Engels, Duits, Frans, Italiaans, Spaans, Portugees, Pools, Tsjechisch, Zweeds en Deens.

---

## 🚀 Aan de slag

**1. Zet de lokale API aan en de eigen sturing van Zendure uit** — onder EN 18031 staat de API standaard uit. In de Zendure-app:
- voeg **HEMS** toe — dat zet de lokale API aan;
- zet op de apparaatpagina **Add to HEMS** uit — dan blijft de eigen sturing van Zendure buiten spel. Andere manieren en de vermogensinstellingen van de app: [Before you start](./README2.md#before-you-start).

Sluit de app daarna af. Controleer het vanuit een browser: `http://<ip-batterij>/properties/report` moet een resultaat in JSON-formaat tonen: tekst tussen accolades `{ … }` met `"properties"` erin.

<img src="images/app_add_to_hems.png" width="300" alt="&lt;afbeelding van de schakelaar Add to HEMS&gt;"> <img src="images/app_safe_power_setting.png" width="300" alt="&lt;afbeelding van de Safe power setting&gt;">

*Links: **Add to HEMS** uit op de apparaatpagina. Rechts: de **Safe power setting** (zeshoekje rechtsboven op de HEMS-pagina → Home settings), het plafond voor laden en ontladen dat Home Assistant niet verhoogt.*

**2. Installeer**

[![Open in HACS](https://my.home-assistant.io/badges/hacs_repository.svg)](https://my.home-assistant.io/redirect/hacs_repository/?owner=windsurf&repository=hassio-zendure-restapi&category=integration)

Of met de hand: vanaf Home Assistant 2026.11 **Instellingen → Marketplace**, zoek **Zendure RestAPI** en installeer. Op eerdere versies **HACS**, zoek **Zendure RestAPI**, download en herstart Home Assistant.

[![Integratie toevoegen](https://my.home-assistant.io/badges/config_flow_start.svg)](https://my.home-assistant.io/redirect/config_flow_start/?domain=zendure_restapi)

**3. Voeg je apparaten toe** Home Assistant vindt de batterij en de P1-meter meestal zelf, onder **Instellingen → Apparaten & diensten**. Anders: voeg **Zendure RestAPI** toe, kies **Zendure-batterij** (de eerste optie) en vul het IP-adres in. Het dashboard **Zendure RestAPI** verschijnt vanzelf in je zijbalk; een bestaand dashboard blijft ongemoeid. Zet **Operation mode** op `smart_matching` en zie het net naar nul gaan.

**Eén regelaar.** Zet uit wat de batterij verder nog stuurt: de eigen sturing van Zendure in de app (ZENKI — *Add to HEMS* uit, of *Custom Mode* zonder regels), een andere integratie, of een Home Assistant-automation die de modus of de limieten van de batterij zet. Twee regelaars op één batterij maken elkaars werk ongedaan; de integratie waarschuwt met de sensor *Tweede regelaar*. Zie [Before you start](./README2.md#before-you-start) (Engels).

**Je meter:** een HomeWizard P1-meter staat klaar onder *Ontdekt*; klik **Toevoegen**. Andere meters: **Integratie toevoegen → Zendure RestAPI → Externe netmeter via IP**, kies YouLess, EcoTracker, Shelly of Zendure en vul het IP-adres in. Een meter die al in Home Assistant zit: voeg hem toe met **Integratie toevoegen → Zendure RestAPI → Externe netmeter uit Home Assistant**; daarna pakt `auto` hem op. Een Zendure P1-meter wordt gevonden als eigen apparaat en vraagt verder niets.

---

<a id="werkmodi"></a>

## 🧭 Wat je ermee kunt

| Jouw situatie | Begin met | Meer lezen |
|---|---|---|
| Vast contract, zonnepanelen | *Operation mode* `smart_matching`: de batterij slaat je overschot op en dekt het huis | [Fixed tariff](./docs/price_control.md#fixed-tariff) |
| Dynamisch contract | *Price Control* met het dagplan: laden in de goedkoopste kwartieren, ontladen in de duurste | [Price control](./docs/price_control.md) |
| Een andere P1-meter dan die van Zendure | een externe P1-meter: YouLess, HomeWizard, EcoTracker, Shelly Pro 3EM of een sensor uit Home Assistant | [An external P1 meter](./README2.md#an-external-p1-meter) |
| Meer dan één batterij | een battery cluster: één primary stuurt, de andere volgen | [Battery cluster](./docs/cluster.md) |
| Een eigen planner of automatisering | *Operation mode* vanuit je automatisering; de integratie doet het balanceren | [Guides](./docs/guides.md) |
| Iets klopt niet | de FAQ begint bij wat je ziet | [FAQ & Troubleshooting](./docs/faq.md) |

## 🎛️ Werkmodi

De namen van de modi blijven in elke taal gelijk, zodat automations en documentatie ernaar kunnen verwijzen.

| Modus | Wat de batterij doet |
|---|---|
| `standby` | Niets — stopt één keer en laat het apparaat daarna met rust |
| `smart_matching` | Laadt bij overschot en ontlaadt bij vraag, en houdt het net op nul |
| `smart_charge_only` | Neemt alleen overschot op, ontlaadt nooit |
| `smart_discharge_only` | Dekt alleen vraag, laadt nooit |
| `quick_charge` / `quick_discharge` | Vol vermogen, los van de meter |
| `manual` | Volgt een vast instelpunt |

**Vast contract met zonnepanelen:** kies `smart_matching` en laat Price Control uit; *Laden stoppen onder* en *Ontladen stoppen onder* blijven op hun standaard van 50 W, zodat ook kleine overschotten en kleine vraag worden opgevangen. Of laat Price Control op de zon wisselen: **Beslissing** op **Vast tarief**, overdag `smart_charge_only` en 's nachts `smart_matching` ([Fixed tariff](docs/price_control.md#fixed-tariff), Engels). Wanneer opslaan loont: [On a fixed-price contract](docs/price_control.md#on-a-fixed-price-contract) (Engels).

---

<a id="prijssturing"></a>

## 💶 Prijssturing

![\<afbeelding van het tabblad Price Control\>](images/dashboard_price.png)

*Het tabblad Price Control: het dagplan voor vandaag en morgen, gemeten tot nu en gepland daarna, welke kwartieren laden en welke ontladen, en de verwachte marge. Met salderen aan volgt de terugleverprijs de afnameprijs.*

Drie manieren om de batterij te sturen, in een eigen apparaat:

- **Prijsbanden** (tot v1.8.1 *Vaste prijzen*) — op of onder een **goedkope prijs** laadt de batterij (uit het net, of alleen van zon), op of boven een **dure prijs** ontlaadt ze, daartussen houdt ze het net op nul (de modi per band kies je zelf). Elke prijssensor werkt: EPEX Spot, Nord Pool, Zonneplan, Frank Energie of je eigen.
- **Dagplan** (nieuw in v1.6.0) — over de prijzen van vandaag en morgen van [EPEX Spot](https://github.com/mampfes/ha_epex_spot), Nord Pool of de eigen integratie van je leverancier bepaalt het per kwartier of de batterij laadt, ontlaadt of geen van beide, met aparte import- en exportprijzen, omzetverlies, slijtage en een minimale marge per kWh. Standaard handelt het: laden en ontladen op het volle vermogen van de batterij; met de modi per band dekt het desgewenst alleen het huis of laadt het alleen van zon. Klaar voor het einde van de saldering in 2027: zet *Net metering* uit en de exportprijs volgt zijn eigen formule.
- **Vast tarief** (nieuw in v1.8.2) — voor een vast contract, zonder prijssensor: een vaste import- en exportprijs, één modus overdag en één 's nachts, de dag van zonsopkomst plus een verschuiving tot zonsondergang plus een verschuiving. Standaard overdag `smart_charge_only` en 's nachts `smart_matching`, zodat de batterij zich vult met zonne-overschot en de avond dekt; beide `standby` zolang salderen aan staat. De status geeft een advies voor *Laden stoppen onder* uit de twee prijzen.

Teruggespeeld op 30 dagen van een echte installatie leverde het dagplan **€ 1,58 per dag** op — evenveel als een volledige energieplanner op dezelfde dagen.

**In vier stappen ingesteld:** EPEX Spot (of Nord Pool) en ApexCharts Card uit HACS, Prijssturing met de sensor *Market price* op **Spotprijs excl. btw**, **Beslissing** op **Dagplan**, en je eigen tarief — uitleg in [Setting up spot prices](docs/price_control.md#setting-up-spot-prices-for-the-day-plan) (Engels). De day-aheadprijs is één prijs per land, dus elk dynamisch contract werkt, welke leverancier het ook is. In 2026: *Importfactor* 1,21, *Importopslag* 0,1108481 (energiebelasting incl. btw) + de inkoopkosten per kWh van je leverancier ([tabel](docs/price_control.md#import-surcharge-per-supplier-netherlands), Engels), en **Salderen** aan tot 1 januari 2027. Vanaf 2027 is de energiebelasting 0,10648 incl. btw; die vul je zelf in, en **Salderen** gaat uit. Zonder ApexCharts Card werkt het dagplan gewoon; het dashboard toont dan een melding in plaats van de grafiek.

**Toevoegen:** **Integratie toevoegen → Zendure RestAPI → Prijssturing**, kies de batterij en je prijssensor (geen bij het vaste tarief). Het apparaat **Price Control** verschijnt naast je batterij; zet het daar aan. Elke instelling is live aan te passen, op dat apparaat of op het tabblad *Price Control* van het dashboard.

Standaard uit, en hij schrijft de werkmodus alleen als de beslissing verandert, dus een modus die je met de hand zet blijft staan. Stuurt een eigen automation of planner de werkmodus al, laat hem dan uit. Details in de [technische referentie](docs/price_control.md) (Engels).

---

## 📏 Gemeten op het referentieapparaat

SolarFlow 3000 Mix AC+, één intern pack. Methode en ruwe cijfers in de technische referentie (Engels).

| | Gemeten |
|---|---|
| [Laadrendement](./README2.md#conversion-efficiency) bij 3 kW, AC → cellen | **95,2%** (drie vensters, 95,1–95,2%) |
| [Ontlaadverlies](./README2.md#conversion-efficiency) | vast ~33 W plus 97,4% omzetting — 95%+ bij hoog vermogen, 81–84% bij 100–200 W |
| [Bruikbare capaciteit](./README2.md#usable-capacity) | **8,8 kWh** aan de cellen; 9,3 kWh aan de AC-aansluiting voor 0 → 100% |
| [Sluimerverbruik](./README2.md#known-limitations) | 29–36 W zolang hij wakker is; ongeveer 5 W zodra `standby` hem laat slapen (Backup mode `closed`) |
| [Vertraging Zendure P1-meter](./README2.md#the-delay) | 0,4–1,1 s achter een YouLess op dezelfde poort; herhaalt in 28% van de seconden zijn vorige waarde |

---

<a id="technische-referentie"></a>

## 📖 Technische referentie

Alles wat op deze pagina ontbreekt staat in **[README2.md – Technical reference](./README2.md)** (Engels):

- [FAQ & Troubleshooting](./docs/faq.md) — begin bij wat je ziet: een statustekst, een melding, een getal (Engels)
- [Supported products](./README2.md#supported-products) — zekerheid per model en waar die op rust
- [Device support](./README2.md#device-support) — wat er per model verschilt, en waarom zonnepanelen op het apparaat experimenteel zijn
- [How the controller works](docs/controller.md) — de twee lussen, de boekhouding, de beveiligingen, zon op de SOC-grenzen
- [Price control](./docs/price_control.md) — het dagplan, de modi per band, het tarief en de prijsbronnen
- [External meters](./README2.md#an-external-p1-meter) — HomeWizard, YouLess, EcoTracker, Shelly Pro 3EM, Zendure 3CT
- [Languages](./README2.md#languages) — elf talen, verbeteringen welkom
- [Supported entities](./README2.md#supported-entities) en [The Energy dashboard](./README2.md#the-energy-dashboard) — alle entiteiten per categorie, en hoe de kilowatturen worden geteld
- [Debug logging en de voorbeeldtrace](./README2.md#debug-logging) — wat de regeling logt, en hoe je een trace opneemt
- [zenSDK and this integration](./README2.md#zensdk-and-this-integration) — wat de SDK van Zendure noemt, en wat deze integratie toevoegt en corrigeert
- [Batterijcluster](./docs/cluster.md) — tot zes batterijen, op elke fase, als één systeem (Engels)
- [Guides](./docs/guides.md) — een modus kiezen bij je contract, sturen vanuit een eigen planner, grote verbruikers (Engels)
- [Changelog](CHANGELOG.md) — elke release: wat er veranderde en wat gelijk bleef

---

**De 1.9-reeks** gaat over **hoe de batterij wordt geregeld**: wanneer de batterij start, stopt en van richting wisselt tussen laden en ontladen. De batterij start bij aanhoudende vraag, houdt haar omvormer gereed in plaats van het relais uit en aan te schakelen, wisselt alleen van richting als dat loont, en regelt alleen op verse metingen. *Control cost* laat elke dag in geld zien wat de regeling nog had kunnen vermijden. De reeks bouwt voort op het dagplan en de piekafhandeling van de 1.8-reeks en laat die ongewijzigd. Elke regel wordt afgewogen tegen twee doelen: geen energie naar of uit het net die de batterij had kunnen opvangen, en minder relaisschakelingen, minder richtingswissels en minder omzettingsverlies. Elke versie verandert één regel en wordt vóór de release nagespeeld op opgenomen dagen.

**Laatste release – v1.9.14:** Zon op de SOC-grenzen. Een batterij met eigen PV-ingangen houdt haar uitgang open op haar onderste SOC-grens zolang het apparaat zon meldt, zodat de zonnestroom naar het huis gaat in plaats van in het pack. Een volle batterij met zonnestroom opent zonder op *Start after* te wachten.

- **v1.9.13:** Een apparaat dat niet antwoordt: eerst niets, dan vasthouden, dan opgeven. Een batterij of meter die een poll mist, houdt de laatste waarden van de entiteiten minstens een minuut vast, en een batterij in een cluster houdt intussen haar rol en haar limiet.
- **v1.9.12:** Een stille meter: eerst niets, dan de vloer; geen valse herstartmelding. Een meting die ouder is dan twee polls van de meter plus een seconde telt als geen meting: de regeling stuurt eerst niets, houdt dan de vloer van 30 W vast en stopt daarna.
- **v1.9.11:** Documentatie: een FAQ, twee eigen pagina's, de changelog apart. FAQ & Troubleshooting begint bij wat je ziet, Price control en de regeling hebben elk een eigen pagina, en de changelog staat in [CHANGELOG.md](CHANGELOG.md).
- **v1.9.10:** Zonder meter eerst de vloer. Heeft de meter even geen geldige meting, dan houdt een lopende batterij tot 30 s lang 30 W vast met het relais dicht in plaats van direct te stoppen, en volgt ze de eerste geldige meting.
- **v1.9.9:** De vloer op een battery cluster en een Virtual cluster. Is er niets te doen, dan houdt de primary de vloer van 30 W vast in plaats van te stoppen, en gaan de andere batterijen naar 0 W, zodat de groep het omvormerverlies van de vloer maar één keer betaalt.
- **v1.9.8:** Raise after volgens salderen. Met Price Control bepaalt het omzetten van *Net metering* hoe lang een lopende ontlading wacht voordat die verhoogt bij een stijgende vraag: 15 s met salderen, 60 s zonder.
- **v1.9.7:** Een richtingswissel op de vloer alleen als die loont. Laadt de batterij op de vloer van 30 W, dan zet een korte piek haar niet meer om naar ontladen: de richtingswissel wacht *Raise after* (15 s).
- **v1.9.6:** Een verouderd statusrapport overschrijft geen limiet meer die de integratie net stuurde. Tot 3 s nadat de integratie een limiet stuurt, houdt de regeling de gestuurde waarde aan, zodat een startende batterij niet meer als stilstaand wordt gelezen.
- **v1.9.5:** Keep converter ready. Is er in een smart-modus niets te doen, dan houdt de batterij de vloer van 30 W vast in plaats van te stoppen en wisselt ze van richting op de vloer met het relais dicht. De nieuwe schakelaar *Keep converter ready* zet dit uit.
- **v1.9.4:** Control cost: wat regelen per dag kost. Een nieuwe diagnose, *Control cost*, laat per dag in geld zien wat de regeling had kunnen vermijden: netimport en -export die de batterij had kunnen opvangen, relaisschakelingen en omzettingsverlies.
- **v1.9.3:** De zachte start wordt twee instellingen. Een stilstaande batterij start na *Soft start after* (10 s) bij een vraag van minstens *Soft start above* (100 W) zonder sprong; een sprong van 500 W of meer wacht nog steeds *Start after*.
- **v1.9.2:** Alleen een plotselinge sprong wacht op Start after. Een stilstaande batterij start na 3 s bij een vraag die in die seconden onder 500 W blijft; een sprong van 500 W of meer, zoals een waterkoker, wacht nog steeds *Start after*.
- **v1.9.1:** Geen wachttijd als een smart-modus begint. Vraag die er al is als een smart-modus begint, na een herstart of een wijziging van de Operation mode, start de batterij direct in plaats van na *Start after*.
- **v1.9.0:** Start after op elke meting, en geen kleine limiet die blijft staan. Een batterij die nog een kleine limiet draait, wordt bijgeregeld tot ze stopt, en *Start after* telt op elke meting, zodat een start na 30 s komt in plaats van na 30 tot 40 s.

**Nieuw in 1.10:** de 1.10-reeks gaat over **gebruik**: wat je ziet, instelt en begrijpt. Ze bouwt voort op hoe de batterij in de 1.9-reeks wordt geregeld en laat dat zoals het is: een versie die verandert hoe de batterij wordt geregeld, verandert één regel en wordt vóór de release nagespeeld op opgenomen dagen. Nieuw zijn een dashboard in tabbladen, in een vaste volgorde en met de iconen van zijn entiteiten; een dagplan dat de zon meetelt en een huislast die elke bron meetelt; een boekhouding voor een batterij, een battery cluster en een Virtual cluster, met het resultaat per dag, week en maand en plan en resultaat naast elkaar op het tabblad *Price Control*; elk pack als eigen apparaat; en beide meters in één blok op het tabblad *Device*.

<a id="meer"></a>

## 🔗 Meer

- 🐞 [Issues](https://github.com/windsurf/hassio-zendure-restapi/issues) — fouten, vragen en [modelmeldingen](https://github.com/windsurf/hassio-zendure-restapi/issues/new?template=new_model.yml). Nederlands mag.
- 💬 [Forumtopic](https://community.home-assistant.io/t/zendure-restapi-local-zero-export-control-for-solarflow-batteries/1029076) — vragen, opstellingen en ervaringen.
- ⭐ Nuttig? Een ster op deze repository helpt anderen hem te vinden.

---

> **Disclaimer:** Niet gelieerd aan of goedgekeurd door Zendure. Geleverd zoals het is, zonder garantie. Gebruik op eigen risico.

Licentie: Apache 2.0 sinds v1.7.0; v1.6.x en eerder onder MIT — zie [LICENSE](LICENSE) en [NOTICE](NOTICE).
