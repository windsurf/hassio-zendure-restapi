"""Apply profile (v1.10.2): a few settings that follow from the contract.

Pure Python, no Home Assistant imports, so it is tested on its own. A profile
follows from three things: the country (it fills in the rest), how imported
energy is paid and what exported energy earns. From the import price and the
export value comes r = export / import, and from r the power below which
charging from solar no longer pays (*Stop charging below*). The profile sets
that, *SOC protection* and *Cost price*, and nothing else: the waits,
thresholds and buffers were measured and do not depend on the contract, and
the operation mode, the maximum powers, the meter and Price Control are the
user's own choice.

The amounts per country are typical values with the date they were checked
(PROFILE_DATA_AS_OF): household price incl. taxes for 2,500-5,000 kWh a year,
and the usual compensation for exported solar in that year. They only fill in
the form; the user enters his own.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from .const import (
    OPT_COST_PRICE,
    OPT_SOC_PROTECTION,
    OPT_STOP_CHARGE_BELOW,
    SOC_PROTECT_DIRECT,
    SOC_PROTECT_PRICE,
    stop_charge_advice,
)

PROFILE_DATA_AS_OF = "2026-11"

IMPORT_DYNAMIC = "dynamic"
IMPORT_TIME_OF_USE = "time_of_use"
IMPORT_FIXED = "fixed"
IMPORTS = (IMPORT_DYNAMIC, IMPORT_TIME_OF_USE, IMPORT_FIXED)

EXPORT_NET_METERING = "net_metering"
EXPORT_SPOT = "spot"
EXPORT_FIXED_FEED_IN = "fixed_feed_in"
EXPORT_NONE = "none"
EXPORTS = (EXPORT_NET_METERING, EXPORT_SPOT, EXPORT_FIXED_FEED_IN, EXPORT_NONE)

IMPORT_LABELS = {
    IMPORT_DYNAMIC: "Dynamic: a price per hour or quarter",
    IMPORT_TIME_OF_USE: "Time of use: fixed periods (day/night, peak/off-peak)",
    IMPORT_FIXED: "Fixed: one price per kWh",
}
EXPORT_LABELS = {
    EXPORT_NET_METERING: "Net metering: export counts against import",
    EXPORT_SPOT: "Spot: a market price, or part of it",
    EXPORT_FIXED_FEED_IN: "Fixed feed-in: one price per kWh",
    EXPORT_NONE: "None: export earns nothing",
}

# Never above this: a higher stop limit would leave much solar unstored.
STOP_CHARGE_CAP_W = 100
STOP_CHARGE_DEFAULT_W = 50


@dataclass(frozen=True)
class Country:
    """What is most common in a country; every combination stays selectable."""

    label: str
    imports: str
    exports: str
    import_price: float | None   # EUR/kWh incl. taxes
    export_price: float | None   # EUR/kWh
    share: float | None          # export value as a share of the import price
    note: str = ""


COUNTRY_OTHER = "other"
COUNTRIES: dict[str, Country] = {
    "nl_2026": Country("Netherlands, 2026 (net metering)", IMPORT_DYNAMIC, EXPORT_NET_METERING, 0.244, None, 1.0,
                       "net metering until 31 December 2026"),
    "nl_2027": Country("Netherlands, from 2027", IMPORT_DYNAMIC, EXPORT_SPOT, 0.244, 0.07, 0.29,
                       "at least half the bare supply price until 2030, per supplier"),
    "de": Country("Germany", IMPORT_FIXED, EXPORT_FIXED_FEED_IN, 0.362, 0.077, 0.21,
                  "EEG surplus up to 10 kW; none for an unregistered balcony system"),
    "be": Country("Belgium", IMPORT_FIXED, EXPORT_SPOT, 0.358, 0.04, 0.11,
                  "injection per supplier: about 0.08 with a dynamic contract"),
    "at": Country("Austria", IMPORT_FIXED, EXPORT_SPOT, 0.326, 0.085, 0.26, "OeMAG market price or supplier"),
    "fr": Country("France", IMPORT_FIXED, EXPORT_FIXED_FEED_IN, 0.249, 0.011, 0.04, "obligation d'achat, surplus"),
    "ch": Country("Switzerland", IMPORT_FIXED, EXPORT_SPOT, 0.324, 0.07, 0.22, "per grid operator"),
    "it": Country("Italy", IMPORT_TIME_OF_USE, EXPORT_SPOT, 0.314, 0.10, 0.32, "ritiro dedicato at the zonal price"),
    "es": Country("Spain", IMPORT_DYNAMIC, EXPORT_SPOT, 0.251, 0.07, 0.28,
                  "compensation per quarter, up to the energy cost"),
    "pl": Country("Poland", IMPORT_FIXED, EXPORT_SPOT, 0.300, 0.045, 0.15, "net billing at the hourly price"),
    "cz": Country("Czechia", IMPORT_FIXED, EXPORT_SPOT, 0.288, 0.04, 0.14, "surplus bought per supplier"),
    "dk": Country("Denmark", IMPORT_DYNAMIC, EXPORT_SPOT, 0.238, 0.04, 0.15),
    "se": Country("Sweden", IMPORT_DYNAMIC, EXPORT_SPOT, 0.306, 0.04, 0.15, "no tax reduction on export since 2026"),
    "fi": Country("Finland", IMPORT_DYNAMIC, EXPORT_SPOT, 0.269, 0.04, 0.15),
    "no": Country("Norway", IMPORT_DYNAMIC, EXPORT_SPOT, 0.199, 0.04, 0.15),
    "uk": Country("United Kingdom", IMPORT_DYNAMIC, EXPORT_NONE, None, None, 0.0,
                  "the Smart Export Guarantee needs MCS; a plug-in system earns nothing"),
    COUNTRY_OTHER: Country("Other", IMPORT_FIXED, EXPORT_SPOT, None, None, None),
}

# Models: the defaults and the stop limit were measured on the 3000 Mix AC+.
# A model that is not measured links to the report form (v1.10.3).
MODEL_REPORT_URL = "https://github.com/windsurf/hassio-zendure-restapi/issues/new?template=new_model.yml"
MODEL_MEASURED = "measured"
MODEL_SAME_PLATFORM = "same platform"
MODEL_UNMEASURED = "unmeasured"
MODEL_EXPERIMENTAL = "experimental"
MODELS: dict[str, str] = {
    "SolarFlow 3000 Mix AC+": MODEL_MEASURED,
    "SolarFlow 4000 Mix AC+": MODEL_SAME_PLATFORM,
    "SolarFlow 2400 AC": MODEL_UNMEASURED,
    "SolarFlow 2400 AC+": MODEL_UNMEASURED,
    "SolarFlow 1600 AC+": MODEL_UNMEASURED,
    "SolarFlow 2400 Pro": MODEL_EXPERIMENTAL,
    "SolarFlow 4000 Mix Pro": MODEL_EXPERIMENTAL,
}
MODEL_NOTES = {
    MODEL_MEASURED: "Measured on this model.",
    MODEL_SAME_PLATFORM: "Same platform as the measured 3000 Mix AC+.",
    MODEL_UNMEASURED: "Unmeasured: the stop limit uses the values of the 3000 Mix AC+. A model report with "
                      "diagnostics helps: " + MODEL_REPORT_URL,
    MODEL_EXPERIMENTAL: "Experimental: the control is not proven on a model with solar on the device. "
                        "A model report with diagnostics helps: " + MODEL_REPORT_URL,
}


# Full cycles until 70 % of the capacity is left, as the maker states them per
# model (v1.10.4): for the wear advice of Payback only. A model not listed
# counts with DEFAULT_CYCLES, the figure of the add-on batteries.
CYCLES_EOL_SOH = 0.70
DEFAULT_CYCLES = 6000
MODEL_CYCLES = {
    "SolarFlow 3000 Mix AC+": 10000,
    "SolarFlow 4000 Mix AC+": 10000,
    "SolarFlow 4000 Mix Pro": 10000,
}


def rated_cycles(model: str | None) -> tuple[int, str]:
    """The rated full cycles of a model, and where the figure comes from."""
    if model in MODEL_CYCLES:
        return MODEL_CYCLES[model], "model"
    return DEFAULT_CYCLES, "default"


def model_status(model: str | None) -> str:
    """The status of a model; the 800 series counts as experimental, an unknown one as unmeasured."""
    if not model:
        return MODEL_UNMEASURED
    for name, status in MODELS.items():
        if name.lower() in model.lower() or model.lower() in name.lower():
            return status
    if "800" in model:
        return MODEL_EXPERIMENTAL
    return MODEL_UNMEASURED


def share(exports: str, import_price: float | None, export_price: float | None,
          export_share: float | None) -> float | None:
    """r = export value / import price: from the export kind, the two prices, or the share given."""
    if exports == EXPORT_NET_METERING:
        return 1.0
    if exports == EXPORT_NONE:
        return 0.0
    if import_price and import_price > 0 and export_price is not None:
        return max(0.0, export_price) / import_price
    return export_share


def stop_charge_limit(r: float | None) -> int:
    """Stop charging below, in W: the advice for r, capped; 50 W when storing never pays or r is unknown."""
    if r is None:
        return STOP_CHARGE_DEFAULT_W
    advice = stop_charge_advice(1.0, r)
    if advice is None:
        return STOP_CHARGE_DEFAULT_W
    return min(STOP_CHARGE_CAP_W, advice)


@dataclass(frozen=True)
class Profile:
    """One profile as entered: what it sets follows from it."""

    country: str
    imports: str
    exports: str
    import_price: float | None = None
    export_price: float | None = None
    export_share: float | None = None
    price_sensor: str | None = None

    @property
    def r(self) -> float | None:
        return share(self.exports, self.import_price, self.export_price, self.export_share)

    def settings(self, *, cost_price: bool = True) -> dict[str, Any]:
        """The settings this profile sets: stop limit, SOC protection and, with a fixed price, Cost price."""
        priced = self.imports == IMPORT_DYNAMIC or (self.imports == IMPORT_TIME_OF_USE and bool(self.price_sensor))
        values: dict[str, Any] = {
            OPT_STOP_CHARGE_BELOW: stop_charge_limit(self.r),
            OPT_SOC_PROTECTION: SOC_PROTECT_PRICE if priced else SOC_PROTECT_DIRECT,
        }
        if cost_price and self.imports in (IMPORT_FIXED, IMPORT_TIME_OF_USE) and self.import_price:
            values[OPT_COST_PRICE] = round(float(self.import_price), 4)
        return values

    def record(self, date: str, *, applied: bool = True) -> dict[str, Any]:
        """What is stored under `profile` and shown as an attribute."""
        r = self.r
        return {
            "country": self.country,
            "import": self.imports,
            "export": self.exports,
            "import_price": self.import_price,
            "export_price": self.export_price,
            "r": None if r is None else round(r, 2),
            "date": date,
            "applied": applied,
        }


def advice(imports: str, exports: str, price_sensor: str | None = None) -> str:
    """What to choose for the Operation mode and Price Control; text only, nothing is set."""
    if imports == IMPORT_DYNAMIC:
        if exports == EXPORT_NET_METERING:
            return "Price Control with Day plan, standby between the blocks."
        return "Price Control with Day plan (Day plan with solar with a solar forecast)."
    if imports == IMPORT_TIME_OF_USE:
        if price_sensor:
            return "Price Control with Price bands on the price sensor."
        return "Operation mode smart_matching and a schedule of your own for the periods."
    if exports == EXPORT_NET_METERING:
        return "Operation mode standby, or Price Control with Fixed tariff and standby."
    return "Price Control with Fixed tariff: smart_charge_only by day, smart_matching at night."


def overview(current: dict[str, Any], new: dict[str, Any]) -> str:
    """Setting: now -> after, one line each; only what changes."""
    lines = [
        f"- {_LABELS.get(key, key)}: {_show(current.get(key))} -> {_show(value)}"
        for key, value in new.items()
        if current.get(key) != value
    ]
    return "\n".join(lines) if lines else "- nothing changes"


_LABELS = {
    OPT_STOP_CHARGE_BELOW: "Stop charging below (W)",
    OPT_SOC_PROTECTION: "SOC protection",
    OPT_COST_PRICE: "Cost price (per kWh)",
}


def _show(value: Any) -> str:
    return "-" if value is None else str(value)


def log_line(name: str, profile: Profile, current: dict[str, Any], new: dict[str, Any]) -> str:
    """The logbook line: country, contract, r and what changed."""
    r = profile.r
    changes = ", ".join(
        f"{_LABELS.get(k, k)} {_show(current.get(k))} -> {_show(v)}" for k, v in new.items() if current.get(k) != v
    ) or "nothing changed"
    country = COUNTRIES.get(profile.country, COUNTRIES[COUNTRY_OTHER]).label
    rate = "" if r is None else f" (r {r:.2f})"
    return f"{name}: profile applied: {country}, {profile.imports}, {profile.exports}{rate}: {changes}"
