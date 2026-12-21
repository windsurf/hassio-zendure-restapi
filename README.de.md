# Zendure RestAPI – Home-Assistant-Integration

[![Zero export](https://img.shields.io/badge/zero-export-2ea44f.svg)](#warum-diese-integration) [![HACS Default](https://img.shields.io/badge/HACS-Default-41BDF5.svg)](https://hacs.xyz) [![GitHub Release](https://img.shields.io/github/release/windsurf/hassio-zendure-restapi.svg)](https://github.com/windsurf/hassio-zendure-restapi/releases) [![100% lokal](https://img.shields.io/badge/100%25-lokal-brightgreen.svg)](#warum-diese-integration) [![Works with HomeWizard](https://img.shields.io/badge/works%20with-HomeWizard%20P1-1e90ff.svg)](#-unterstützte-zähler) [![Dynamische Tarife](https://img.shields.io/badge/dynamische-Tarife-f5a623.svg)](#-preissteuerung) [![Day plan: dynamic programming](https://img.shields.io/badge/day%20plan-dynamic%20programming-8a2be2.svg)](README2.md#why-dynamic-programming)

🇬🇧 [English version](README.md) · 🇳🇱 [Nederlandse versie](README.nl.md)

**Deine Zendure-SolarFlow-Batterie in Home Assistant, 100 % lokal, in drei Schritten.** Kein Cloud-Konto, kein MQTT-Broker, keine YAML-Pakete zum Kopieren. Über HACS installieren, Batterie hinzufügen, Modus wählen: das ist alles.

**🎯 Worauf diese Integration zielt.** Zwei Ziele, gegeneinander abgewogen. Die niedrigste Rechnung: das Netz auf null halten, damit nichts ins Netz geht, was die Batterie hätte speichern können, und nichts aus dem Netz kommt, was die Batterie hätte liefern können. Die niedrigsten Kosten pro gelieferter kWh: eine Batterie ist eine Investition, die mit jeder Relaisschaltung, jedem Richtungswechsel und jedem Watt Umwandlungsverlust verschleißt, also soll dieselbe Hardware über ihre Lebensdauer so viele kWh liefern, wie sie kann.

**⚖️ Nulleinspeisung? Jede Sekunde.** Die Batterie hält deinen Netzanschluss auf null. Eine schnelle Schleife liest deinen Zähler jede Sekunde und korrigiert gleichmäßig auf beiden Seiten von null: Was deine Solarmodule ins Netz geben würden, geht in die Batterie, und was das Haus aus dem Netz holen würde, kommt aus ihr, ohne hin und her zu pendeln. Warum es sich lohnt: Eine eingespeiste kWh bringt weniger, als eine bezogene kWh kostet. Jede kWh, die im Haus bleibt, ist den vollen Bezugspreis wert.

**☀️ Festpreisvertrag mit Solarmodulen? Unterstützt.** Kein Preissensor, keine Price Control: `smart_matching` nimmt deinen Solarüberschuss auf und gibt ihn abends ans Haus zurück. Wo die Einspeisung weniger bringt, als der Strom kostet, ist jede gespeicherte statt eingespeiste kWh fast den vollen Bezugspreis wert. [Mehr](./README2.md#on-a-fixed-price-contract) (Englisch)

**💶 Dynamischer Tarif? Eingebaut.** Tibber, Ostrom, E.ON oder jeder andere Anbieter: Price Control plant Laden und Entladen je Viertelstunde über die Preise von heute und morgen, mit Umwandlungsverlusten und Verschleiß eingerechnet. Einschalten – keine Automation zu schreiben.

**🔌 Works with HomeWizard, and others.** Du hast schon einen HomeWizard-P1-Zähler? Mehr brauchst du nicht – ein Zendure-Zähler ist nicht nötig. YouLess, EcoTracker, Shelly Pro 3EM, die Zendure-Zähler und andere funktionieren ebenfalls.

![\<Bild des Dashboards\>](images/dashboard.png)

*`smart_matching` lädt den Solarüberschuss in die Batterie: Sie lädt mit 902 W, und die Regelung hält das Netz auf 10 W genau bei null, mit dem externen Zähler als Regelzähler. Die Integration legt dieses Dashboard für dich an, mit zwei weiteren Ansichten: Price Control und History.*

**Schnellstart unten** · alle Details in der [technischen Referenz](#-technische-referenz) (Englisch)

---

## 📌 Unterstützte Geräte

| Gerät | Status |
|---|---|
| **SolarFlow 3000 Mix AC+** | ✅ Täglich vom Autor getestet |
| **SolarFlow 4000 Mix AC+** | ✅ Unterstützt – gleiche Plattform und Batterie wie der 3000 Mix |
| **SolarFlow 2400 AC** | ✅ Von einem Nutzer getestet – Auslesen und `smart_matching` bestätigt |
| **SolarFlow 2400 AC+** | ✅ Von einem Nutzer getestet – Auslesen mit einem Zendure Smart Meter 3CT |
| **SolarFlow 1600 AC+** | ✅ Unterstützt – gleicher AC-gekoppelter Aufbau wie der 2400 AC |
| **SolarFlow 800 · 800 Plus · 800 Pro · 800 Pro 2 · 2400 Pro** | 🧪 Funktioniert, Smart-Modi experimentell (Solarmodule am Gerät) |
| **SolarFlow 4000 Mix Pro** | 🧪 Funktioniert, Smart-Modi experimentell (Solarmodule am Gerät) |
| Hyper 2000 · Hub 1200/2000 · AIO 2400 · Ace 1500 | ❌ Keine lokale API bei diesen Modellen |

**🙋 Du hast ein Modell mit ✅ oder 🧪? Dann bist du genau die Person, die dieses Projekt braucht.** Installiere es, und wenn etwas nicht stimmt – oder wenn einfach alles funktioniert – eröffne einen [New model report](https://github.com/windsurf/hassio-zendure-restapi/issues/new?template=new_model.yml) mit dem Diagnose-Download im Anhang. Ein Bericht genügt, um ein Modell von 🧪 auf ✅ zu bringen. Deutsch ist willkommen.

---

## 🔌 Unterstützte Zähler

Die Batterie muss wissen, was dein Haus aus dem Netz bezieht oder einspeist. Nutze den Zähler, den du schon hast.

| Zähler | Status |
|---|---|
| **HomeWizard-P1-Zähler** (lokale API v1) | ✅ **Works with HomeWizard** – wird im Netzwerk automatisch gefunden; dokumentierte lokale API, jede Sekunde gelesen |
| **YouLess LS120** | ✅ Vom Autor gemessen – sieht jeden Lastsprung bis zu einer Sekunde früher als der Zendure-Zähler |
| **Zendure-P1-Zähler** | ✅ Täglich vom Autor getestet |
| **Zendure Smart Meter 3CT** | 🧪 Gleiche API wie der Zendure-P1-Zähler |
| **EcoTracker** (everHome) | 🧪 Dokumentierte lokale API, ein Messwert pro Sekunde |
| **Shelly Pro 3EM** (Klemmen am Netzanschluss) | ✅ Von einem Nutzer als Netzzähler für die Regelung getestet, ein Messwert pro Sekunde |
| **Jeder Zähler in Home Assistant** (Shelly, DSMR, SMA, Huawei, …) | 🧪 Gerät wählen, die Sensoren werden erkannt (v1.6.5); regelt nur, wenn er jede oder jede zweite Sekunde aktualisiert |

In einem Rutsch eingerichtet: **Integration hinzufügen → Zendure RestAPI → Externer Netzzähler über IP**, Zähler wählen, IP-Adresse eingeben. Ein HomeWizard-P1-Zähler erscheint von selbst unter *Entdeckt*. Er wird ein eigenes Gerät mit Sensoren für Leistung, Status und Energie, und da der Select **Meter source** auf `auto` steht, nutzt die Batterie ihn sofort. HomeWizard: Zuerst in der HomeWizard-Energy-App *Lokale API* einschalten.

*Keine Verbindung zu HomeWizard, YouLess, everHome oder Shelly; dies sind Kompatibilitätshinweise.*

---

<a id="warum-diese-integration"></a>

## 💡 Warum diese Integration

- **100 % lokal.** Spricht direkt mit dem eigenen HTTP-Server der Batterie in deinem Netzwerk. Funktioniert weiter, wenn Internet oder Zendure-Cloud ausfallen.
- **Nulleinspeisung, einmal pro Sekunde.** Eine schnelle Schleife folgt deinem Zähler jede Sekunde; eine langsamere regelt Richtung und Sicherheit. Gebaut und abgestimmt auf Messungen, nicht auf Annahmen.
- **Sieben Betriebsmodi** – vom passiven `standby` bis `smart_matching`, nur laden, nur entladen, schnell laden/entladen und manuell. Steuerbar von Hand, über Price Control oder über deine eigene Automation.
- **Dynamische Tarife, eingebaut.** Price Control steuert die Batterie über einen günstigen und einen teuren Preis, über einen Tagesplan auf den Preisen von heute und morgen oder über einen Festtarif nach Tag und Nacht – siehe [Preissteuerung](#-preissteuerung).
- **Auch für Festpreisverträge.** Mit Solarmodulen und einem festen Preis speichert `smart_matching` allein den Überschuss für den Abend; Preise sind nicht nötig. Der *Festtarif* der Price Control wechselt nach der Sonne zwischen einem Tag- und einem Nachtmodus.
- **Läuft weiter, wenn das Web ausfällt.** Die Steuerung läuft lokal in deinem Netzwerk, ohne Cloud. Preise können von EPEX Spot oder Nord Pool kommen, die weiterliefen, während Webdienste für die Notfall-Patches von PHP2Shell offline gingen, und Price Control hält bei einem Ausfall die letzten Preise fest (v1.6.9).
- **Einstellungen sind Entitäten.** Jede Einstellung übersteht einen Neustart und lässt sich live im Dashboard oder per Automation ändern. Updates über HACS lassen deine eigene Konfiguration in Ruhe.
- **Dein eigener Zähler.** HomeWizard, YouLess, EcoTracker, Shelly Pro 3EM oder Zendure – im Netzwerk gefunden oder per IP hinzugefügt, direkt gelesen, einmal pro Sekunde, nicht über einen langsameren Home-Assistant-Sensor. Oder jeder Leistungssensor, den Home Assistant schon hat.
- **Sicher konstruiert.** Kein gültiger Zählerwert, keine Bewegung: Die Batterie stoppt. Zwei Batterien streiten nie um denselben Zähler; jede hat ihren eigenen Regler, ihre Zählerwahl und ihre Preissteuerung.
- **Geringer Standby-Verbrauch, gemessen.** Gibt die Batterie in ihren Sparzustand zurück, wenn nichts zu tun ist: etwa 5 W statt 29–36 W (Backup mode `closed`), für jede Stunde Stillstand.
- **Schont die Hardware.** Häufige Anpassungen landen nicht im festen Speicher der Batterie und nutzen sie daher nicht ab ([wie](./README2.md#safety), Englisch).
- **Lässt eine volle Batterie in Ruhe.** An den eigenen SOC-Grenzen des Geräts wird nichts in die gesperrte Richtung bestellt: Eine ganze Nacht bei 100 % kostete zwei Grenzwertänderungen, und der Status sagt, warum.
- **Alles sichtbar.** Fertiges Dashboard, ein Controller-Status, der sagt *warum*, Lade- und Entladewirkungsgrad als Sensoren und ein optionaler CSV-Trace pro Sekunde für Genaue.
- **Jede Änderung vor dem Release gemessen.** Änderungen an der Regelschleife werden zuerst an aufgezeichneten Messreihen pro Sekunde nachgespielt; die Messungen und die Korrekturen an Zendures Dokumentation stehen öffentlich in der technischen Referenz.
- **Spricht deine Sprache.** Einrichtungsdialoge, Entitätsnamen und Zustände auf Deutsch, Englisch, Niederländisch, Französisch, Italienisch, Spanisch, Portugiesisch, Polnisch, Tschechisch, Schwedisch und Dänisch.

---

## 🚀 Loslegen

**1. Lokale API einschalten und Zendures eigene Steuerung aus** – unter EN 18031 ist die API standardmäßig aus. In der Zendure-App:
- **HEMS** hinzufügen – das schaltet die lokale API ein;
- auf der Geräteseite **Add to HEMS** ausschalten – dann hält sich Zendures eigene Steuerung heraus. Andere Wege und die Leistungseinstellungen der App: [Before you start](./README2.md#-before-you-start).

Die App danach schließen. Im Browser prüfen: `http://<IP-der-Batterie>/properties/report` muss ein Ergebnis im JSON-Format zeigen: Text in geschweiften Klammern `{ … }` mit `"properties"` darin.

<img src="images/app_add_to_hems.png" width="300" alt="&lt;Bild des Schalters Add to HEMS&gt;"> <img src="images/app_safe_power_setting.png" width="300" alt="&lt;Bild der Safe power setting&gt;">

*Links: **Add to HEMS** auf der Geräteseite aus. Rechts: die **Safe power setting** (Sechseck oben rechts auf der HEMS-Seite → Home settings), die Obergrenze für Laden und Entladen, die Home Assistant nicht anhebt.*

**2. Installieren**

[![In HACS öffnen](https://my.home-assistant.io/badges/hacs_repository.svg)](https://my.home-assistant.io/redirect/hacs_repository/?owner=windsurf&repository=hassio-zendure-restapi&category=integration)

Oder von Hand: ab Home Assistant 2026.11 **Einstellungen → Marketplace**, nach **Zendure RestAPI** suchen und installieren. In früheren Versionen **HACS**, nach **Zendure RestAPI** suchen, herunterladen und Home Assistant neu starten.

[![Integration hinzufügen](https://my.home-assistant.io/badges/config_flow_start.svg)](https://my.home-assistant.io/redirect/config_flow_start/?domain=zendure_restapi)

**3. Geräte hinzufügen** Home Assistant findet Batterie und P1-Zähler meist selbst, unter **Einstellungen → Geräte & Dienste**. Sonst **Zendure RestAPI** hinzufügen, **Zendure-Batterie** (die erste Option) wählen und die IP-Adresse eingeben. Das Dashboard **Zendure RestAPI** erscheint von selbst in der Seitenleiste; ein vorhandenes bleibt unberührt. **Operation mode** auf `smart_matching` stellen und zusehen, wie das Netz auf null geht.

**Nur ein Regler.** Schalte ab, was die Batterie sonst noch steuert: Zendures eigene Steuerung in der App (ZENKI – *Add to HEMS* aus, oder *Custom Mode* ohne Regeln), eine andere Integration oder eine Home-Assistant-Automation, die Modus oder Limits der Batterie setzt. Zwei Regler an einer Batterie heben sich gegenseitig auf; die Integration warnt mit dem Sensor *Zweiter Regler*. Siehe [Before you start](./README2.md#-before-you-start) (Englisch).

**Dein Zähler:** Ein HomeWizard-P1-Zähler steht unter *Entdeckt* bereit; auf **Hinzufügen** klicken. Andere Zähler: **Integration hinzufügen → Zendure RestAPI → Externer Netzzähler über IP**, YouLess, EcoTracker, Shelly oder Zendure wählen und die IP-Adresse eingeben. Ein Zähler, der schon in Home Assistant ist: mit **Integration hinzufügen → Zendure RestAPI → Externer Netzzähler aus Home Assistant** hinzufügen; danach übernimmt ihn `auto`. Ein Zendure-P1-Zähler wird als eigenes Gerät gefunden und braucht nichts weiter.

---

<a id="betriebsmodi"></a>

## 🎛️ Betriebsmodi

Die Namen der Modi bleiben in jeder Sprache gleich, damit Automationen und Dokumentation darauf verweisen können.

| Modus | Was die Batterie tut |
|---|---|
| `standby` | Nichts – stoppt einmal und lässt das Gerät danach in Ruhe |
| `smart_matching` | Lädt bei Überschuss und entlädt bei Bedarf, hält das Netz auf null |
| `smart_charge_only` | Nimmt nur Überschuss auf, entlädt nie |
| `smart_discharge_only` | Deckt nur den Bedarf, lädt nie |
| `quick_charge` / `quick_discharge` | Volle Leistung, unabhängig vom Zähler |
| `manual` | Folgt einem festen Sollwert |

**Festpreisvertrag mit Solarmodulen:** `smart_matching` wählen und Price Control aus lassen; *Laden stoppen unter* und *Entladen stoppen unter* bleiben auf ihrem Standard von 50 W, sodass auch kleine Überschüsse und kleiner Bedarf aufgefangen werden. Oder Price Control nach der Sonne wechseln lassen: **Entscheidung** auf **Festtarif**, am Tag `smart_charge_only` und nachts `smart_matching` ([Fixed tariff](./README2.md#fixed-tariff), Englisch). Wann sich Speichern lohnt: [On a fixed-price contract](./README2.md#on-a-fixed-price-contract) (Englisch).

---

## 💶 Preissteuerung

![\<Bild der Price-Control-Ansicht\>](images/dashboard_price.png)

*Die Ansicht Price Control: der Tagesplan für heute und morgen, gemessen bis jetzt und geplant danach, welche Viertelstunden laden und welche entladen, und die erwartete Marge. Mit Saldierung folgt der Einspeisepreis dem Bezugspreis.*

Drei Wege, die Batterie zu steuern, in einem eigenen Gerät:

- **Preisbänder** (bis v1.8.1 *Feste Preise*) – bei oder unter einem **günstigen Preis** lädt die Batterie (aus dem Netz oder nur aus Solarüberschuss), bei oder über einem **teuren Preis** entlädt sie, dazwischen hält sie das Netz auf null (die Modi je Band wählst du selbst). Jeder Preissensor geht: EPEX Spot, Nord Pool, Zonneplan, Frank Energie oder dein eigener.
- **Tagesplan** (neu in v1.6.0) – über die Preise von heute und morgen von [EPEX Spot](https://github.com/mampfes/ha_epex_spot) oder Nord Pool bestimmt er je Viertelstunde, ob die Batterie lädt, entlädt oder keines von beiden, mit getrennten Bezugs- und Einspeisepreisen, Umwandlungsverlusten, Verschleiß und einer Mindestmarge pro kWh. Standardmäßig handelt er: Laden und Entladen mit der vollen Leistung der Batterie; über die Modi je Band deckt er auf Wunsch nur das Haus oder lädt nur aus Solarüberschuss. Bereit für das Ende der niederländischen Saldierung 2027: *Net metering* ausschalten, und der Einspeisepreis folgt seiner eigenen Formel.
- **Festtarif** (neu in v1.8.2) – für einen Festpreisvertrag, ohne Preissensor: ein fester Bezugs- und Einspeisepreis, ein Modus am Tag und einer in der Nacht, der Tag von Sonnenaufgang plus Versatz bis Sonnenuntergang plus Versatz. Standardmäßig am Tag `smart_charge_only` und nachts `smart_matching`, sodass sich die Batterie mit Solarüberschuss füllt und den Abend deckt; beide `standby`, solange die Saldierung an ist. Der Status empfiehlt aus den beiden Preisen einen Wert für *Laden stoppen unter*.

Auf 30 Tagen einer echten Anlage nachgespielt brachte der Tagesplan **€ 1,58 pro Tag** – so viel wie ein vollständiger Energieplaner an denselben Tagen.

**In vier Schritten eingerichtet:** EPEX Spot (oder Nord Pool) und ApexCharts Card aus HACS, Preissteuerung mit dem Sensor *Market price* auf **Spotpreis ohne MwSt.**, **Entscheidung** auf **Tagesplan**, und dein eigener Tarif – Anleitung in [Setting up spot prices](./README2.md#setting-up-spot-prices-for-the-day-plan) (Englisch). Der Day-Ahead-Preis ist ein Preis je Preisgebiet, darum funktioniert jeder dynamische Tarif, etwa Tibber, Ostrom oder E.ON: *Bezugsfaktor* 1,19 in Deutschland, 1,20 in Österreich; *Bezugsaufschlag* = alle Kosten je kWh deiner Rechnung inkl. MwSt. ([andere Länder](./README2.md#other-countries), Englisch). Ohne ApexCharts Card läuft der Tagesplan normal; das Dashboard zeigt dann einen Hinweis statt der Grafik.

**Hinzufügen:** **Integration hinzufügen → Zendure RestAPI → Preissteuerung**, Batterie und Preissensor wählen (beim Festtarif keinen). Das Gerät **Price Control** erscheint neben deiner Batterie; schalte es dort ein. Jede Einstellung lässt sich live ändern, auf diesem Gerät oder im Tab *Price Control* des Dashboards.

Standardmäßig aus, und sie schreibt den Betriebsmodus nur, wenn sich ihre Entscheidung ändert; ein von Hand gesetzter Modus bleibt also stehen. Steuert schon eine eigene Automation oder ein Planer den Betriebsmodus, lass sie aus. Details in der [technischen Referenz](./README2.md#-price-control) (Englisch).

---

## 📏 Gemessen am Referenzgerät

SolarFlow 3000 Mix AC+, ein internes Batteriepack. Methode und Rohdaten in der technischen Referenz (Englisch).

| | Gemessen |
|---|---|
| [Ladewirkungsgrad](./README2.md#conversion-efficiency) bei 3 kW, AC → Zellen | **95,2 %** (drei Fenster, 95,1–95,2 %) |
| [Entladeverluste](./README2.md#conversion-efficiency) | fest ~33 W plus 97,4 % Wandlung – 95 %+ bei hoher Leistung, 81–84 % bei 100–200 W |
| [Nutzbare Kapazität](./README2.md#usable-capacity) | **8,8 kWh** an den Zellen; 9,3 kWh am AC-Anschluss für 0 → 100 % |
| [Ruheverbrauch](./README2.md#-known-limitations) | 29–36 W im Wachzustand; etwa 5 W, sobald `standby` das Gerät schlafen lässt (Backup mode `closed`) |
| [Verzögerung Zendure P1-Zähler](./README2.md#the-delay) | 0,4–1,1 s hinter einem YouLess am selben Port; wiederholt in 28 % der Sekunden seinen vorherigen Wert |

---

## 📖 Technische Referenz

Alles, was auf dieser Seite fehlt, steht in **[README2.md – Technical reference](./README2.md)** (Englisch):

- [Supported products](./README2.md#-supported-products) – Verlässlichkeit pro Modell und worauf sie beruht
- [Device support](./README2.md#device-support) – was sich zwischen den Modellen unterscheidet und warum Solarmodule am Gerät experimentell sind
- [How the controller works](./README2.md#-how-the-controller-works) – die zwei Schleifen, die Buchführung, die Schutzmechanismen
- [External meters](./README2.md#-an-external-p1-meter) – HomeWizard, YouLess, EcoTracker, Shelly Pro 3EM, Zendure 3CT
- [Languages](./README2.md#languages) – elf Sprachen, Korrekturen willkommen
- [Supported entities](./README2.md#-supported-entities) und [The Energy dashboard](./README2.md#-the-energy-dashboard)
- [Debug-Logging und der Beispiel-Trace](./README2.md#-debug-logging)
- [zenSDK and this integration](./README2.md#-zensdk-and-this-integration) – was Zendures SDK aufführt und was diese Integration ergänzt und korrigiert
- [Batterie-Cluster](./docs/cluster.md) — bis zu sechs Batterien, an beliebiger Phase, als ein System (Englisch)
- [Guides](./docs/guides.md) — einen Modus zum Vertrag wählen, aus einem eigenen Planer steuern, große Verbraucher (Englisch)
- [Changelog](./README2.md#-changelog)

---

**Die 1.9-Reihe** handelt von der **Regelung** selbst: wann die Batterie startet, stoppt und zwischen Laden und Entladen wechselt — sie startet bei anhaltendem Bedarf, hält ihren Wandler bereit, statt das Relais zu schalten, wechselt nur, wenn es sich lohnt, und regelt nur auf frische Messwerte —, und *Control cost* zeigt jeden Tag in Geld, was die Regelung noch hätte vermeiden können. Sie baut auf dem Tagesplan und der Spitzenbehandlung der 1.8-Reihe auf und lässt sie, wie sie sind. Jede Regel wird an zwei Zielen gemessen: nichts ins oder aus dem Netz, was die Batterie hätte abfangen können, und weniger Relaisschaltungen, weniger Richtungswechsel und weniger Umwandlungsverlust. Jede Version ändert eine Regel und wird vorher an aufgezeichneten Tagen nachgespielt. Das [Changelog](./README2.md#-changelog) nennt, was sich geändert hat und was gleich geblieben ist, und führt die früheren Versionen auf.

**Neueste Version – v1.9.10:** ohne Zähler zuerst der Boden. Hat der Zähler kurz keinen gültigen Wert, etwa wenn ein Zendure-P1-Zähler neu startet, hält ein laufender Akku bis zu 30 s lang 30 W mit geschlossenem Relais, statt sofort zu stoppen, und folgt dem Zähler bei der ersten Messung wieder. Erst nach 30 s, oder mit *Keep converter ready* aus, stoppt er wie bisher. **v1.9.9:** der Boden auf einem Battery Cluster und einem Virtual Cluster. Die Primary hält den Wechselrichter bereit wie ein einzelner Akku: ohne Arbeit hält sie 30 W, statt zu stoppen, und wechselt bei diesen 30 W mit geschlossenem Relais, zum Entladen erst, wenn ein Bedarf anhält. Die anderen Akkus gehen ohne Auftrag auf 0 W, sodass die Gruppe den Boden einmal bezahlt. Ein neuer Schalter am Cluster, *Keep converter ready*, standardmäßig an, schaltet es aus. Eine Kopie in einem Virtual Cluster behält ihren eigenen Schreibbefehl gegen einen Bericht, der zu früh kommt, und der Cluster bekommt eine eigene *Control cost*: seine Akkus zusammengezählt. **v1.9.8:** `Raise after` je nach Regime. Mit Price Control setzt das Umschalten von *Net metering*, wie lange eine laufende Entladung wartet, bevor sie einem Anstieg folgt: 15 s mit Saldierung, 60 s ohne, wo die Einspeisung nach einer Spitze billig verkauft würde. An aufgezeichneten Tagen nachgespielt: etwa halb so viele Richtungswechsel, gleich viele Relaisschließungen und geringere Kosten. Zwei Ideen für den Boden wurden untersucht und weggelassen, mit den Zahlen in der technischen Referenz. **v1.9.7:** ein Richtungswechsel am Boden nur, wenn er sich lohnt. Beim Laden lässt eine kurze Spitze den Akku nicht mehr zum Entladen wechseln: ein Wechsel wartet *Raise after* (15 s), so lange, wie das Entladen ohnehin wartet, bevor es steigt, und das Entladen folgt dem Bedarf dann sofort. Nachdem der Akku sein Entladelimit um 200 W oder mehr senkt, ist die Einspeisung der nächsten 6 s sein eigenes Herunterfahren, kein Überschuss, und er wechselt dafür nicht zum Laden. Der erste Wechsel nach dem Beginn eines smarten Modus behält die kurze Wartezeit von 3 s. An aufgezeichneten Tagen nachgespielt: 57 % weniger Richtungswechsel auf den früheren Aufnahmen und 85 % weniger auf den neuesten, bei gleich vielen Relaisschließungen und gleichen Kosten. **v1.9.6:** ein Bericht, der zu früh kommt, macht einen eigenen Schreibbefehl nicht mehr rückgängig: 3 s nach einem Limit behält die Regelung, was sie geschrieben hat, und ein Start oder Wechsel bekommt 3 s später einen zusätzlichen Bericht, sodass ein startender Akku nicht mehr als stehend gelesen wird und *Lost writes* nur echte Verluste zählt. **v1.9.5:** der Wechselrichter bleibt bereit, solange ein smarter Modus regelt: ein Akku ohne Arbeit hält 30 W, statt zu stoppen, und wechselt zwischen Laden und Entladen bei diesen 30 W mit geschlossenem Relais, sodass der nächste Bedarf nach 2 bis 3 s bedient wird statt nach einer Wartezeit und einem Kaltstart. Entladen wartet bei einer Spitze weiterhin *Raise after*; Laden folgt einem Überschuss sofort. Der neue Schalter *Keep converter ready* schaltet es aus. **v1.9.4:** eine neue Diagnose, *Control cost*, zeigt pro Tag in Geld, was die Regelung hätte vermeiden können: Netzaustausch, den der Akku hätte decken können, Relaisschaltungen und Wandlungsverluste; die Regelung selbst ist unverändert. **v1.9.3:** ein ruhender Akku startet nach 10 s bei einem Bedarf ohne Sprung von mindestens 100 W, etwa bei Sonnenuntergang oder einer steigenden Grundlast; ein Sprung von 500 W oder mehr, etwa ein Wasserkocher, und ein kleiner Überschuss warten weiterhin *Start after*. Beide Werte sind Einstellungen: *Soft start after* und *Soft start above*. **v1.9.2:** ein ruhender Akku startet nach 3 s bei einem Bedarf ohne Sprung, etwa bei Sonnenuntergang oder einer steigenden Grundlast; ein Sprung von 500 W oder mehr, etwa ein Wasserkocher, wartet weiterhin *Start after*. **v1.9.1:** wenn ein smarter Modus beginnt, nach einem Neustart oder einem Wechsel des *Operation mode*, startet ein Bedarf, der schon da ist, den Akku sofort statt nach *Start after*. **v1.9.0:** ein Akku, der noch ein kleines Limit laufen hat, wird nachgeregelt, bis er stoppt, statt ungeregelt stehen zu bleiben, während er auf den Start in die andere Richtung wartet; *Start after* zählt bei jeder Messung, sodass die Startzeit einer früheren Spitze den Akku nicht mehr bei einer einzigen Messung starten oder wechseln lässt, und ein Start kommt nach 30 s statt nach 30 bis 40 s.

<a id="mehr"></a>

## 🔗 Mehr

- 🐞 [Issues](https://github.com/windsurf/hassio-zendure-restapi/issues) – Fehler, Fragen und [Modellberichte](https://github.com/windsurf/hassio-zendure-restapi/issues/new?template=new_model.yml). Deutsch ist willkommen.
- 💬 [Forenthema](https://community.home-assistant.io/t/zendure-restapi-local-zero-export-control-for-solarflow-batteries/1029076) – Fragen, Setups und Erfahrungen.
- ⭐ Nützlich? Ein Stern für dieses Repository hilft anderen, es zu finden.

---

> **Haftungsausschluss:** Keine Verbindung zu Zendure, nicht von Zendure unterstützt. Bereitgestellt wie besehen, ohne Gewährleistung. Nutzung auf eigene Gefahr.

Lizenz: Apache 2.0 seit v1.7.0; v1.6.x und früher unter MIT – siehe [LICENSE](LICENSE) und [NOTICE](NOTICE).
