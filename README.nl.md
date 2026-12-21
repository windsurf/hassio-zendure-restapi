# Zendure RestAPI – Home Assistant-integratie

[![Zero export](https://img.shields.io/badge/zero-export-2ea44f.svg)](#waarom-deze-integratie) [![HACS Default](https://img.shields.io/badge/HACS-Default-41BDF5.svg)](https://hacs.xyz) [![GitHub Release](https://img.shields.io/github/release/windsurf/hassio-zendure-restapi.svg)](https://github.com/windsurf/hassio-zendure-restapi/releases) [![100% lokaal](https://img.shields.io/badge/100%25-lokaal-brightgreen.svg)](#waarom-deze-integratie) [![Works with HomeWizard](https://img.shields.io/badge/works%20with-HomeWizard%20P1-1e90ff.svg)](#-ondersteunde-meters) [![Dynamische tarieven](https://img.shields.io/badge/dynamische-tarieven-f5a623.svg)](#-prijssturing) [![Day plan: dynamic programming](https://img.shields.io/badge/day%20plan-dynamic%20programming-8a2be2.svg)](README2.md#why-dynamic-programming)

🇬🇧 [English version](README.md) · 🇩🇪 [Deutsche Version](README.de.md)

**Je Zendure SolarFlow-thuisbatterij in Home Assistant, 100% lokaal, in drie stappen.** Geen cloudaccount, geen MQTT-broker, geen YAML-packages om te kopiëren. Installeer via HACS, voeg je batterij toe, kies een modus: dat is het.

**🎯 Waar deze integratie naar streeft.** Twee doelen, tegen elkaar afgewogen. De laagste rekening: het net op nul houden, zodat er niets naar het net gaat wat de batterij had kunnen opslaan en niets uit het net komt wat de batterij had kunnen leveren. De laagste kosten per geleverde kWh: een batterij is een investering die slijt bij elke relaisschakeling, elke wissel en elke watt omzetverlies, dus dezelfde hardware moet over zijn leven zoveel kWh leveren als hij kan.

**⚖️ Nul op de meter? Elke seconde.** De batterij houdt je netaansluiting op nul. Een snelle lus leest je meter elke seconde en corrigeert gelijkmatig aan beide kanten van nul: wat je zonnepanelen aan het net zouden geven gaat de batterij in, en wat het huis uit het net zou halen komt eruit, zonder heen en weer te slingeren. Waarom het loont: een kWh die je teruglevert brengt minder op dan een kWh die je afneemt kost — en zodra salderen stopt, kan terugleveren je zelfs geld kosten. Elke kWh die thuis blijft is de volle inkoopprijs waard.

**☀️ Vast contract met zonnepanelen? Ondersteund.** Geen prijssensor, geen Price Control: `smart_matching` slurpt je zonne-overschot op en geeft het 's avonds terug aan het huis. Als salderen stopt (Nederland, 2027) en je leverancier terugleverkosten rekent, is elke kWh die je opslaat in plaats van teruglevert bijna de volle inkoopprijs waard. [Meer](./README2.md#on-a-fixed-price-contract) (Engels)

**💶 Dynamisch tarief? Ingebouwd.** Zonneplan, Tibber, Frank Energie, Vattenfall, Essent of elke andere leverancier: Price Control plant laden en ontladen per kwartier over de prijzen van vandaag en morgen, met omzetverlies en slijtage meegerekend. Salderen zit erin zolang het geldt. Zet het aan — geen automation te schrijven.

**🔌 Works with HomeWizard, and others.** Heb je al een HomeWizard P1-meter? Meer heb je niet nodig — een Zendure-meter is niet vereist. YouLess, EcoTracker, Shelly Pro 3EM, de Zendure-meters en andere werken ook.

![\<afbeelding van het dashboard\>](images/dashboard.png)

*`smart_matching` zet het zonne-overschot in de batterij: die laadt met 902 W en de regeling houdt het net binnen 10 W van nul, met de externe meter als stuurmeter. De integratie maakt dit dashboard voor je aan, met nog twee tabbladen: Price Control en History.*

**Snel aan de slag hieronder** · alle details in de [Technische referentie](#-technische-referentie) (Engels)

---

## 📌 Ondersteunde apparaten

| Apparaat | Status |
|---|---|
| **SolarFlow 3000 Mix AC+** | ✅ Dagelijks getest door de maker |
| **SolarFlow 4000 Mix AC+** | ✅ Ondersteund — zelfde platform en accupack als de 3000 Mix |
| **SolarFlow 2400 AC** | ✅ Getest door een gebruiker — uitlezen en `smart_matching` bevestigd |
| **SolarFlow 2400 AC+** | ✅ Getest door een gebruiker — uitlezen met een Zendure Smart Meter 3CT |
| **SolarFlow 1600 AC+** | ✅ Ondersteund — zelfde AC-gekoppelde opbouw als de 2400 AC |
| **SolarFlow 800 · 800 Plus · 800 Pro · 800 Pro 2 · 2400 Pro** | 🧪 Werkt, slimme modi experimenteel (zonnepanelen op het apparaat) |
| **SolarFlow 4000 Mix Pro** | 🧪 Werkt, slimme modi experimenteel (zonnepanelen op het apparaat) |
| Hyper 2000 · Hub 1200/2000 · AIO 2400 · Ace 1500 | ❌ Geen lokale API op deze modellen |

**🙋 Heb je een model met ✅ of 🧪? Dan ben jij precies wie dit project nodig heeft.** Installeer het, en als er iets niet klopt — of als alles gewoon werkt — open een [New model report](https://github.com/windsurf/hassio-zendure-restapi/issues/new?template=new_model.yml) met de diagnostics-download als bijlage. Eén melding is genoeg om een model van 🧪 naar ✅ te brengen.

---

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
- **Dynamische tarieven, ingebouwd.** Price Control stuurt de batterij op een goedkope en een dure prijs, op een dagplan over de prijzen van vandaag en morgen, of op een vast tarief per dag en nacht — zie [Prijssturing](#-prijssturing).
- **Ook voor vaste contracten.** Met zonnepanelen en een vaste prijs slaat `smart_matching` alleen al het overschot op voor de avond; prijzen zijn niet nodig. Het *Vaste tarief* van Price Control wisselt op de zon tussen een dag- en een nachtmodus.
- **Blijft werken als het web het laat afweten.** De sturing draait lokaal in je netwerk, zonder cloud. Prijzen kunnen uit EPEX Spot of Nord Pool komen, die doorwerkten terwijl webdiensten offline gingen voor de noodpatches van PHP2Shell, en Price Control houdt bij een storing de laatste prijzen vast (v1.6.9).
- **Instellingen zijn entiteiten.** Elke instelling overleeft een herstart en is live aan te passen vanaf het dashboard of vanuit een automation. Updates via HACS laten je eigen configuratie met rust.
- **Je eigen meter.** HomeWizard, YouLess, EcoTracker, Shelly Pro 3EM of Zendure — gevonden op je netwerk of toegevoegd op IP-adres, rechtstreeks gelezen, elke seconde, niet via een tragere Home Assistant-sensor. Of elke vermogenssensor die Home Assistant al heeft.
- **Veilig ontworpen.** Geen geldige meterwaarde, geen beweging: de batterij stopt. Twee batterijen vechten nooit om dezelfde meter; elke batterij heeft zijn eigen regelaar, meterkeuze en prijssturing.
- **Laag sluimerverbruik, gemeten.** Geeft de batterij terug aan zijn zuinige stand als er niets te doen is: ongeveer 5 W in plaats van 29–36 W (Backup mode `closed`), elk uur dat hij stilstaat.
- **Spaart de hardware.** Frequente aanpassingen komen niet in het vaste geheugen van de batterij, dus ze slijten het niet ([hoe](./README2.md#safety), Engels).
- **Laat een volle batterij met rust.** Op de eigen SOC-grenzen van het apparaat wordt niets in de dichte richting besteld: een hele nacht op 100% kostte twee limietwijzigingen, en de status zegt waarom.
- **Alles zichtbaar.** Kant-en-klaar dashboard, een controllerstatus die zegt *waarom*, laad- en ontlaadrendement als sensoren, en een optionele CSV-trace per seconde voor wie het precies wil weten.
- **Elke wijziging gemeten vóór de release.** Wijzigingen aan de regellus worden eerst nagespeeld op opgenomen meetreeksen per seconde; de metingen en de correcties op Zendures documentatie staan openbaar in de technische referentie.
- **Spreekt je taal.** Instelschermen, entiteitsnamen en statussen in het Nederlands, Engels, Duits, Frans, Italiaans, Spaans, Portugees, Pools, Tsjechisch, Zweeds en Deens.

---

## 🚀 Aan de slag

**1. Zet de lokale API aan en de eigen sturing van Zendure uit** — onder EN 18031 staat de API standaard uit. In de Zendure-app:
- voeg **HEMS** toe — dat zet de lokale API aan;
- zet op de apparaatpagina **Add to HEMS** uit — dan blijft de eigen sturing van Zendure buiten spel. Andere manieren en de vermogensinstellingen van de app: [Before you start](./README2.md#-before-you-start).

Sluit de app daarna af. Controleer het vanuit een browser: `http://<ip-batterij>/properties/report` moet een resultaat in JSON-formaat tonen: tekst tussen accolades `{ … }` met `"properties"` erin.

<img src="images/app_add_to_hems.png" width="300" alt="&lt;afbeelding van de schakelaar Add to HEMS&gt;"> <img src="images/app_safe_power_setting.png" width="300" alt="&lt;afbeelding van de Safe power setting&gt;">

*Links: **Add to HEMS** uit op de apparaatpagina. Rechts: de **Safe power setting** (zeshoekje rechtsboven op de HEMS-pagina → Home settings), het plafond voor laden en ontladen dat Home Assistant niet verhoogt.*

**2. Installeer**

[![Open in HACS](https://my.home-assistant.io/badges/hacs_repository.svg)](https://my.home-assistant.io/redirect/hacs_repository/?owner=windsurf&repository=hassio-zendure-restapi&category=integration)

Of met de hand: vanaf Home Assistant 2026.11 **Instellingen → Marketplace**, zoek **Zendure RestAPI** en installeer. Op eerdere versies **HACS**, zoek **Zendure RestAPI**, download en herstart Home Assistant.

[![Integratie toevoegen](https://my.home-assistant.io/badges/config_flow_start.svg)](https://my.home-assistant.io/redirect/config_flow_start/?domain=zendure_restapi)

**3. Voeg je apparaten toe** Home Assistant vindt de batterij en de P1-meter meestal zelf, onder **Instellingen → Apparaten & diensten**. Anders: voeg **Zendure RestAPI** toe, kies **Zendure-batterij** (de eerste optie) en vul het IP-adres in. Het dashboard **Zendure RestAPI** verschijnt vanzelf in je zijbalk; een bestaand dashboard blijft ongemoeid. Zet **Operation mode** op `smart_matching` en zie het net naar nul gaan.

**Eén regelaar.** Zet uit wat de batterij verder nog stuurt: de eigen sturing van Zendure in de app (ZENKI — *Add to HEMS* uit, of *Custom Mode* zonder regels), een andere integratie, of een Home Assistant-automation die de modus of de limieten van de batterij zet. Twee regelaars op één batterij maken elkaars werk ongedaan; de integratie waarschuwt met de sensor *Tweede regelaar*. Zie [Before you start](./README2.md#-before-you-start) (Engels).

**Je meter:** een HomeWizard P1-meter staat klaar onder *Ontdekt*; klik **Toevoegen**. Andere meters: **Integratie toevoegen → Zendure RestAPI → Externe netmeter via IP**, kies YouLess, EcoTracker, Shelly of Zendure en vul het IP-adres in. Een meter die al in Home Assistant zit: voeg hem toe met **Integratie toevoegen → Zendure RestAPI → Externe netmeter uit Home Assistant**; daarna pakt `auto` hem op. Een Zendure P1-meter wordt gevonden als eigen apparaat en vraagt verder niets.

---

<a id="werkmodi"></a>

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

**Vast contract met zonnepanelen:** kies `smart_matching` en laat Price Control uit; *Laden stoppen onder* en *Ontladen stoppen onder* blijven op hun standaard van 50 W, zodat ook kleine overschotten en kleine vraag worden opgevangen. Of laat Price Control op de zon wisselen: **Beslissing** op **Vast tarief**, overdag `smart_charge_only` en 's nachts `smart_matching` ([Fixed tariff](./README2.md#fixed-tariff), Engels). Wanneer opslaan loont: [On a fixed-price contract](./README2.md#on-a-fixed-price-contract) (Engels).

---

## 💶 Prijssturing

![\<afbeelding van het tabblad Price Control\>](images/dashboard_price.png)

*Het tabblad Price Control: het dagplan voor vandaag en morgen, gemeten tot nu en gepland daarna, welke kwartieren laden en welke ontladen, en de verwachte marge. Met salderen aan volgt de terugleverprijs de afnameprijs.*

Drie manieren om de batterij te sturen, in een eigen apparaat:

- **Prijsbanden** (tot v1.8.1 *Vaste prijzen*) — op of onder een **goedkope prijs** laadt de batterij (uit het net, of alleen van zon), op of boven een **dure prijs** ontlaadt hij, daartussen houdt hij het net op nul (de modi per band kies je zelf). Elke prijssensor werkt: EPEX Spot, Nord Pool, Zonneplan, Frank Energie of je eigen.
- **Dagplan** (nieuw in v1.6.0) — over de prijzen van vandaag en morgen van [EPEX Spot](https://github.com/mampfes/ha_epex_spot), Nord Pool of de eigen integratie van je leverancier bepaalt het per kwartier of de batterij laadt, ontlaadt of geen van beide, met aparte import- en exportprijzen, omzetverlies, slijtage en een minimale marge per kWh. Standaard handelt het: laden en ontladen op het volle vermogen van de batterij; met de modi per band dekt het desgewenst alleen het huis of laadt het alleen van zon. Klaar voor het einde van de saldering in 2027: zet *Net metering* uit en de exportprijs volgt zijn eigen formule.
- **Vast tarief** (nieuw in v1.8.2) — voor een vast contract, zonder prijssensor: een vaste import- en exportprijs, één modus overdag en één 's nachts, de dag van zonsopkomst plus een verschuiving tot zonsondergang plus een verschuiving. Standaard overdag `smart_charge_only` en 's nachts `smart_matching`, zodat de batterij zich vult met zonne-overschot en de avond dekt; beide `standby` zolang salderen aan staat. De status geeft een advies voor *Laden stoppen onder* uit de twee prijzen.

Teruggespeeld op 30 dagen van een echte installatie leverde het dagplan **€ 1,58 per dag** op — evenveel als een volledige energieplanner op dezelfde dagen.

**In vier stappen ingesteld:** EPEX Spot (of Nord Pool) en ApexCharts Card uit HACS, Prijssturing met de sensor *Market price* op **Spotprijs excl. btw**, **Beslissing** op **Dagplan**, en je eigen tarief — uitleg in [Setting up spot prices](./README2.md#setting-up-spot-prices-for-the-day-plan) (Engels). De day-aheadprijs is één prijs per land, dus elk dynamisch contract werkt, welke leverancier het ook is. In 2026: *Importfactor* 1,21, *Importopslag* 0,1108481 (energiebelasting incl. btw) + de inkoopkosten per kWh van je leverancier ([tabel](./README2.md#import-surcharge-per-supplier-netherlands), Engels), en **Salderen** aan tot 1 januari 2027. Vanaf 2027 is de energiebelasting 0,10648 incl. btw; die vul je zelf in, en **Salderen** gaat uit. Zonder ApexCharts Card werkt het dagplan gewoon; het dashboard toont dan een melding in plaats van de grafiek.

**Toevoegen:** **Integratie toevoegen → Zendure RestAPI → Prijssturing**, kies de batterij en je prijssensor (geen bij het vaste tarief). Het apparaat **Price Control** verschijnt naast je batterij; zet het daar aan. Elke instelling is live aan te passen, op dat apparaat of op het tabblad *Price Control* van het dashboard.

Standaard uit, en hij schrijft de werkmodus alleen als de beslissing verandert, dus een modus die je met de hand zet blijft staan. Stuurt een eigen automation of planner de werkmodus al, laat hem dan uit. Details in de [technische referentie](./README2.md#-price-control) (Engels).

---

## 📏 Gemeten op het referentieapparaat

SolarFlow 3000 Mix AC+, één intern accupakket. Methode en ruwe cijfers in de technische referentie (Engels).

| | Gemeten |
|---|---|
| [Laadrendement](./README2.md#conversion-efficiency) bij 3 kW, AC → cellen | **95,2%** (drie vensters, 95,1–95,2%) |
| [Ontlaadverlies](./README2.md#conversion-efficiency) | vast ~33 W plus 97,4% omzetting — 95%+ bij hoog vermogen, 81–84% bij 100–200 W |
| [Bruikbare capaciteit](./README2.md#usable-capacity) | **8,8 kWh** aan de cellen; 9,3 kWh aan de AC-aansluiting voor 0 → 100% |
| [Sluimerverbruik](./README2.md#-known-limitations) | 29–36 W zolang hij wakker is; ongeveer 5 W zodra `standby` hem laat slapen (Backup mode `closed`) |
| [Vertraging Zendure P1-meter](./README2.md#the-delay) | 0,4–1,1 s achter een YouLess op dezelfde poort; herhaalt in 28% van de seconden zijn vorige waarde |

---

## 📖 Technische referentie

Alles wat op deze pagina ontbreekt staat in **[README2.md – Technical reference](./README2.md)** (Engels):

- [Supported products](./README2.md#-supported-products) — zekerheid per model en waar die op rust
- [Device support](./README2.md#device-support) — wat er per model verschilt, en waarom zonnepanelen op het apparaat experimenteel zijn
- [How the controller works](./README2.md#-how-the-controller-works) — de twee lussen, de boekhouding, de beveiligingen
- [External meters](./README2.md#-an-external-p1-meter) — HomeWizard, YouLess, EcoTracker, Shelly Pro 3EM, Zendure 3CT
- [Languages](./README2.md#languages) — elf talen, verbeteringen welkom
- [Supported entities](./README2.md#-supported-entities) en [The Energy dashboard](./README2.md#-the-energy-dashboard)
- [Debug logging en de voorbeeldtrace](./README2.md#-debug-logging)
- [zenSDK and this integration](./README2.md#-zensdk-and-this-integration) — wat de SDK van Zendure noemt, en wat deze integratie toevoegt en corrigeert
- [Batterijcluster](./docs/cluster.md) — tot zes batterijen, op elke fase, als één systeem (Engels)
- [Guides](./docs/guides.md) — een modus kiezen bij je contract, sturen vanuit een eigen planner, grote verbruikers (Engels)
- [Changelog](./README2.md#-changelog)

---

**De 1.9-reeks** gaat over de **regeling** zelf: wanneer de batterij start, stopt en wisselt tussen laden en ontladen — starten op vraag die aanhoudt, de omvormer gereed houden in plaats van het relais te schakelen, alleen wisselen als dat loont en alleen sturen op verse metingen — met *Control cost*, dat elke dag in geld laat zien wat de regeling nog had kunnen vermijden. Ze bouwt voort op het dagplan en de piekafhandeling van de 1.8-reeks en laat die zoals ze zijn. Elke regel wordt gewogen op twee doelen: niets naar of uit het net wat de batterij had kunnen opvangen, en minder relaisschakelingen, minder wissels en minder omzetverlies. Elke versie verandert één regel en wordt vooraf nagespeeld op opgenomen dagen. De [changelog](./README2.md#-changelog) zegt wat er veranderde en wat gelijk bleef, en noemt de eerdere versies.

**Laatste release – v1.9.10:** zonder meter eerst de vloer. Heeft de meter even geen geldige waarde, zoals bij een Zendure P1-meter die herstart, dan houdt een lopende accu tot 30 s lang 30 W vast met het relais dicht in plaats van direct te stoppen, en volgt hij de meter weer bij de eerste meting. Pas na 30 s, of met *Keep converter ready* uit, stopt hij zoals voorheen. **v1.9.9:** de vloer op een battery cluster en een Virtual cluster. De primary houdt de omvormer gereed zoals een losse accu: zonder werk houdt hij 30 W vast in plaats van te stoppen, en wisselt op die 30 W met het relais dicht, naar ontladen pas als een vraag aanhoudt. De andere accu's gaan zonder opdracht naar 0 W, zodat de groep de vloer één keer betaalt. Een nieuwe schakelaar op het cluster, *Keep converter ready*, standaard aan, zet het uit. Een kopie in een Virtual cluster houdt haar eigen schrijfactie vast tegen een rapport dat te vroeg komt, en het cluster krijgt een eigen *Control cost*: zijn accu's opgeteld. **v1.9.8:** `Raise after` per regime. Met Price Control zet het omzetten van *Net metering* hoe lang een lopende ontlading wacht voordat hij een stijging volgt: 15 s met salderen, 60 s zonder, waar de export na een piek goedkoop verkocht zou worden. Nagespeeld op opgenomen dagen: ongeveer de helft minder wissels, evenveel relaissluitingen en lagere kosten. Twee ideeën voor de vloer zijn uitgezocht en weggelaten, met de cijfers in de technische referentie. **v1.9.7:** een wissel op de vloer alleen als hij iets oplevert. Tijdens het laden laat een korte piek de accu niet meer naar ontladen wisselen: een wissel wacht *Raise after* (15 s), even lang als ontladen toch al wacht om omhoog te gaan, en ontladen volgt de vraag daarna direct. Nadat de accu zijn ontlaadlimiet met 200 W of meer verlaagt, is de export van de volgende 6 s zijn eigen afbouw, geen overschot, en wisselt hij daarvoor niet naar laden. De eerste wissel nadat een slimme modus begint, houdt de korte wachttijd van 3 s. Nagespeeld op opgenomen dagen: 57 % minder wissels op de eerdere opnames en 85 % minder op de nieuwste, met evenveel relaissluitingen en dezelfde kosten. **v1.9.6:** een rapport dat te vroeg komt, draait een eigen schrijfactie niet meer terug: 3 s na een limiet houdt de regeling vast wat ze schreef, en een start of wissel krijgt 3 s later één extra rapport, zodat een accu die start niet meer als stilstaand wordt gelezen en *Lost writes* alleen echte verliezen telt. **v1.9.5:** de omvormer blijft gereed zolang een slimme modus stuurt: een accu zonder werk houdt 30 W vast in plaats van te stoppen, en wisselt tussen laden en ontladen op die 30 W met het relais dicht, zodat de volgende vraag na 2 tot 3 s wordt bediend in plaats van na een wachttijd en een koude start. Ontladen wacht bij een piek nog steeds *Raise after*; laden volgt een overschot direct. De nieuwe schakelaar *Keep converter ready* zet het uit. **v1.9.4:** een nieuwe diagnose, *Control cost*, toont per dag in geld wat de regeling had kunnen voorkomen: netuitwisseling die de accu had kunnen dekken, relaisschakelingen en omzettingsverlies; de regeling zelf is ongewijzigd. **v1.9.3:** een accu in rust start na 10 s bij een vraag zonder sprong van minstens 100 W, zoals zonsondergang of een basislast die oploopt; een sprong van 500 W of meer, zoals een waterkoker, en een klein overschot wachten nog steeds *Start after*. Beide waarden zijn instellingen: *Soft start after* en *Soft start above*. **v1.9.2:** een accu in rust start na 3 s bij een vraag zonder sprong, zoals zonsondergang of een basislast die oploopt; een sprong van 500 W of meer, zoals een waterkoker, wacht nog steeds *Start after*. **v1.9.1:** als een slimme modus begint, na een herstart of een wissel van *Operation mode*, start een vraag die er al is de accu direct in plaats van na *Start after*. **v1.9.0:** een accu die nog een kleine limiet heeft lopen wordt bijgestuurd tot hij stopt, in plaats van onbestuurd te blijven staan terwijl hij wacht om de andere kant op te starten; *Start after* telt bij elke meting, zodat de starttijd van een eerdere piek de accu niet meer op één meting laat starten of wisselen, en een start komt na 30 s in plaats van na 30 tot 40 s.

<a id="meer"></a>

## 🔗 Meer

- 🐞 [Issues](https://github.com/windsurf/hassio-zendure-restapi/issues) — fouten, vragen en [modelmeldingen](https://github.com/windsurf/hassio-zendure-restapi/issues/new?template=new_model.yml). Nederlands mag.
- 💬 [Forumtopic](https://community.home-assistant.io/t/zendure-restapi-local-zero-export-control-for-solarflow-batteries/1029076) — vragen, opstellingen en ervaringen.
- ⭐ Nuttig? Een ster op deze repository helpt anderen hem te vinden.

---

> **Disclaimer:** Niet gelieerd aan of goedgekeurd door Zendure. Geleverd zoals het is, zonder garantie. Gebruik op eigen risico.

Licentie: Apache 2.0 sinds v1.7.0; v1.6.x en eerder onder MIT — zie [LICENSE](LICENSE) en [NOTICE](NOTICE).
