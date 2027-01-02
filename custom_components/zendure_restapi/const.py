"""Constants for the Zendure RestAPI integration."""

DOMAIN = "zendure_restapi"
INTEGRATION_VERSION = "1.10.4"
MANUFACTURER = "Zendure"

# ── Config entry keys ────────────────────────────────────────────────────
CONF_HOST = "host"
CONF_PORT = "port"
CONF_SN = "sn"
CONF_MODEL = "model"
CONF_PRODUCT = "product"
CONF_DEVICE_TYPE = "device_type"
CONF_SCAN_INTERVAL = "scan_interval"

# An external P1 reader is an entry of its own since v1.5.2. CONF_EXTERNAL_HOST
# is the key v1.5.0 and v1.5.1 used in the battery options; it is read once,
# by the migration, and nowhere else.
CONF_EXTERNAL_TYPE = "external_meter_type"
CONF_EXTERNAL_HOST = "external_meter_host"
CONF_EXTERNAL_INTERVAL = "external_meter_interval_ms"
# A Home Assistant sensor as external meter (v1.5.3): the power entity, and
# optionally a second entity with export as a positive number, for
# integrations such as DSMR that report import and export separately.
CONF_SOURCE_ENTITY = "source_entity"
CONF_EXPORT_ENTITY = "export_entity"
# An external meter from a Home Assistant device (v1.6.5): the device, and the
# plan of its sensors (hadevice.MeterPlan.as_data). CONF_INVERT turns the sign
# of a meter that reads export as positive, also for one sensor.
CONF_SOURCE_DEVICE = "source_device"
CONF_METER_PLAN = "meter_plan"
CONF_INVERT = "export_positive"
# A Home Assistant sensor slower than this is reported: too slow to steer.
SLOW_METER_SECONDS = 2.0
# The device name chosen when the entry was created. Fixed per entry, so the
# entity IDs derived from it do not move when a second meter is added.
CONF_DEVICE_NAME = "device_name"

# ── Defaults ─────────────────────────────────────────────────────────────
DEFAULT_PORT = 80
DEFAULT_SCAN_INTERVAL = 10       # battery
DEFAULT_METER_SCAN_INTERVAL = 1  # Zendure P1 meter, Smart Meter 3CT: a new reading about once a second
MIN_SCAN_INTERVAL = 1
MAX_SCAN_INTERVAL = 60

DEFAULT_EXTERNAL_INTERVAL = 250  # ms; a DSMR 5 telegram arrives once a second
MIN_EXTERNAL_INTERVAL = 100
MAX_EXTERNAL_INTERVAL = 1000

# Upper bound for every power entry: device limits, controller ceilings and
# manual power. The device's own ceiling still applies where it reports one;
# this only stops the slider from ending below what the hardware can do. The
# 4000 Mix models take 4 kW and the 4000 Mix AC+ up to 5 kW on its AC input,
# which a bound of 3600 W cut off.
POWER_CEILING = 5000            # W

# ── Device types ─────────────────────────────────────────────────────────
# The meter reports a flat payload with meterType and no serial number; the
# battery reports a properties envelope with sn, product and packData.
DEVICE_TYPE_BATTERY = "battery"
DEVICE_TYPE_METER = "meter"
# An external P1 reader as its own config entry, since v1.5.2. Before that it
# was configured in the battery entry's options, and those are migrated.
DEVICE_TYPE_EXTERNAL = "external_meter"

# Name of the external meter's device. The same for every reader type, so
# its entity ids are too and the dashboards work whatever the meter is.
EXTERNAL_DEVICE_NAME = "External P1 meter"

# mDNS service of the HomeWizard P1 meter's local API v1. Only the P1 meter
# (product_type HWE-P1) is offered; HomeWizard sockets and kWh meters announce
# themselves on the same service.
ZEROCONF_HOMEWIZARD = "_hwenergy._tcp.local."
HOMEWIZARD_P1_PRODUCT = "HWE-P1"

# Sent whenever the set of external meters or a battery's choice changes, so
# the External meter selects refresh their options.
SIGNAL_EXTERNALS_CHANGED = "zendure_restapi_externals_changed"

# Status of an external meter, also a sensor.
EXTERNAL_STATUS_LIVE = "live"
EXTERNAL_STATUS_STALE = "stale"
EXTERNAL_STATUS_UNREACHABLE = "unreachable"

# Presence of this key identifies a meter payload.
METER_MARKER_KEY = "meterType"

# ── HTTP ─────────────────────────────────────────────────────────────────
# The local API caps its receive buffer at 512 bytes, so every write is sent
# as a single-property body. Never batch properties into one POST.
HTTP_TIMEOUT = 8
MAX_WRITE_BODY_BYTES = 512

PATH_REPORT = "/properties/report"
PATH_WRITE = "/properties/write"
PATH_RPC = "/rpc"

RPC_MQTT_STATUS = "HA.Mqtt.GetStatus"
RPC_MQTT_GET_CONFIG = "HA.Mqtt.GetConfig"
RPC_MQTT_SET_CONFIG = "HA.Mqtt.SetConfig"

# ── External P1 meters ───────────────────────────────────────────────────
# Supported readers. Each is one adapter class in p1meter.py: an endpoint and
# a parser, nothing else. Adding a reader means adding an adapter.
EXTERNAL_TYPE_HOMEWIZARD_V1 = "homewizard_v1"
EXTERNAL_TYPE_YOULESS = "youless"
EXTERNAL_TYPE_ECOTRACKER = "ecotracker"
EXTERNAL_TYPE_SHELLY_PRO_3EM = "shelly_pro_3em"
EXTERNAL_TYPE_ZENDURE = "zendure"
# Labels for the options form, in the order offered. HomeWizard first because
# it is the reader most Zendure owners in the Netherlands already have.
EXTERNAL_TYPE_LABELS = {
    EXTERNAL_TYPE_HOMEWIZARD_V1: "HomeWizard P1 meter (local API v1)",
    EXTERNAL_TYPE_YOULESS: "YouLess LS120",
    EXTERNAL_TYPE_ECOTRACKER: "EcoTracker (everHome)",
    EXTERNAL_TYPE_SHELLY_PRO_3EM: "Shelly Pro 3EM",
    EXTERNAL_TYPE_ZENDURE: "Zendure P1 meter or Smart Meter 3CT",
}
EXTERNAL_TYPES = tuple(EXTERNAL_TYPE_LABELS)
DEFAULT_EXTERNAL_TYPE = EXTERNAL_TYPE_HOMEWIZARD_V1

# Any power sensor already in Home Assistant. Not on the reader form: it has
# no address, and is added through its own menu entry.
EXTERNAL_TYPE_HA_SENSOR = "ha_sensor"
EXTERNAL_KIND_LABELS = {
    **EXTERNAL_TYPE_LABELS,
    EXTERNAL_TYPE_HA_SENSOR: "Home Assistant sensor",
}
# A state is read from memory, not over the network, so it can be looked at
# often; only a new last_reported counts as a reading.
HA_SENSOR_INTERVAL = 250        # ms

# A request normally takes tens of milliseconds, so the timeout is far below
# the Zendure one: a poll that hangs for seconds holds up every one behind it.
EXTERNAL_TIMEOUT = 2            # s
EXTERNAL_BACKOFF_AFTER = 8      # failed polls in a row, two seconds at 250 ms
EXTERNAL_BACKOFF_SECONDS = 5    # s between retries once backed off

# ── mDNS ─────────────────────────────────────────────────────────────────
ZEROCONF_TYPE = "_zendure._tcp.local."

# ── Data model ───────────────────────────────────────────────────────────
# Prefix used for flattened per-pack keys: pack1.socLevel, pack2.power, ...
PACK_PREFIX = "pack"

# Pack state as the device reports it, used to sign the cell power: a pack
# publishes a magnitude, not a direction.
PACK_STATE_CHARGING = 1
PACK_STATE_DISCHARGING = 2

# Kelvin offset used by Zendure for 0.1K temperature storage.
KELVIN_OFFSET_DECIKELVIN = 2731

# Envelope keys that carry identity rather than telemetry.
IDENTITY_KEYS = frozenset({"sn", "deviceId", "product", "version"})

# Fields newer firmware reports whose meaning is not documented. They are
# known, so they raise no "new properties" notification; this version has no
# entity for them.
REPORTED_NO_ENTITY_KEYS = frozenset({
    "offGridSurplus", "acReverse", "chargeAvailPower", "dischargeAvailPower", "derateFlag", "reset",
})


# ── Operation modes ──────────────────────────────────────────────────────
# The strategy layer. "Operation mode" decides *what* the battery should be
# doing; the controller decides *how*, by writing acMode and the limits.
MODE_STANDBY = "standby"
MODE_MANUAL = "manual"
MODE_SMART_MATCHING = "smart_matching"
MODE_SMART_DISCHARGE = "smart_discharge_only"
MODE_SMART_CHARGE = "smart_charge_only"
MODE_QUICK_CHARGE = "quick_charge"
MODE_QUICK_DISCHARGE = "quick_discharge"

OPERATION_MODES = (
    MODE_STANDBY,
    MODE_MANUAL,
    MODE_SMART_MATCHING,
    MODE_SMART_DISCHARGE,
    MODE_SMART_CHARGE,
    MODE_QUICK_CHARGE,
    MODE_QUICK_DISCHARGE,
)

# The mode that writes nothing at all. Anything that touches the device, even
# writing a zero, is a command, and a device with its own energy manager will
# fight it. Passive is the only genuinely read-only state.

# Modes in which the closed-loop controller tracks the meter.
SMART_MODES = frozenset({MODE_SMART_MATCHING, MODE_SMART_DISCHARGE, MODE_SMART_CHARGE})

# ── Meter source ─────────────────────────────────────────────────────────
# Which meter feeds both loops. The default is `auto` since v1.5.1. Without an
# external meter configured `auto` is exactly `zendure`, so an installation
# that never set up an external meter behaves as it always has; one that has
# set one up uses it — which is what someone with a HomeWizard and no Zendure
# meter needs to get the smart modes working at all. In v1.5.0 the default was
# `zendure`. `external` uses the external P1 reader only and blocks like any
# meter would when it goes quiet — the setting for a clean comparison run,
# where a silent switch to the other meter would contaminate the block. `auto`
# prefers the external reader and falls back to the Zendure meter while the
# external one has no fresh telegram.
METER_SOURCE_ZENDURE = "zendure"
METER_SOURCE_EXTERNAL = "external"
METER_SOURCE_AUTO = "auto"
METER_SOURCES = (METER_SOURCE_ZENDURE, METER_SOURCE_EXTERNAL, METER_SOURCE_AUTO)

# ── Device property values ───────────────────────────────────────────────
AC_MODE_CHARGE = 1
AC_MODE_DISCHARGE = 2

# ── Settings stored in config entry options ──────────────────────────────
OPT_OPERATION_MODE = "operation_mode"
OPT_MANUAL_POWER = "manual_power"
OPT_MAX_CHARGE_POWER = "max_charge_power"
OPT_MAX_DISCHARGE_POWER = "max_discharge_power"
OPT_START_DISCHARGE_AT = "start_discharge_at"
OPT_START_CHARGE_AT = "start_charge_at"
# Stop a running direction whose demand stays under a limit for a time (v1.7.4).
OPT_STOP_CHARGE_BELOW = "stop_charge_below"
OPT_STOP_DISCHARGE_BELOW = "stop_discharge_below"
OPT_STOP_AFTER = "stop_after"
# How long the demand stays past the start threshold before a direction starts (v1.7.4).
OPT_START_AFTER = "start_after"
# How long a higher demand lasts before a running discharge goes up for it (v1.8.3).
OPT_RAISE_AFTER = "raise_after"
# Soft start (v1.9.2, settings since v1.9.3): from standstill, a demand without
# a jump that stays at least Soft start above starts after Soft start after instead of Start after.
OPT_SOFT_START_AFTER = "soft_start_after"
OPT_SOFT_START_ABOVE = "soft_start_above"
# What the control costs (v1.9.4): a relay switch as a brake, and the price
# per kWh when Price Control has none.
OPT_RELAY_COST = "relay_cost"
OPT_COST_PRICE = "cost_price"
# What the battery and its installation cost (v1.10.4): for the payback only.
OPT_INVESTMENT = "investment"
# Full cycles the battery is rated for (v1.10.4); 0 = the figure of the model.
OPT_RATED_CYCLES = "rated_cycles"
# Keep converter ready (v1.9.5): a running direction with nothing to do holds
# RUN_FLOOR_W instead of ending, and turns to the other direction at the floor.
OPT_KEEP_READY = "keep_ready"
OPT_DIRECTION_DELAY = "direction_change_delay"
OPT_MODE_THRESHOLD = "mode_threshold"
OPT_TRIM_THRESHOLD = "trim_threshold"
OPT_MIN_CHARGE_POWER = "min_charge_power"
OPT_MIN_DISCHARGE_POWER = "min_discharge_power"
OPT_CHARGE_BUFFER = "charge_buffer"
OPT_DISCHARGE_BUFFER = "discharge_buffer"
# SOC protection (v1.7.6: a choice, until v1.7.5 a switch on or off):
# off; direct, at once; or price_control, in the cheapest period within
# SOC_PROTECT_WINDOW_H from the prices of the battery's Price Control entry,
# directly without them. A cluster offers the same three since v1.8.1, with
# the prices of the cluster's own Price Control (until v1.8.0 off and direct).
# A stored True or False of the switch reads as direct or off
# (soc_protection_choice).
OPT_SOC_PROTECTION = "soc_protection"
SOC_PROTECT_OFF = "off"
SOC_PROTECT_DIRECT = "direct"
SOC_PROTECT_PRICE = "price_control"
SOC_PROTECT_MODES = (SOC_PROTECT_OFF, SOC_PROTECT_DIRECT, SOC_PROTECT_PRICE)
CLUSTER_SOC_PROTECT_MODES = SOC_PROTECT_MODES


def soc_protection_choice(value: object) -> str:
    """The SOC protection choice of a stored value: the switch of v1.7.5 and
    earlier stored True or False; anything unknown is the default, direct."""
    if value is True:
        return SOC_PROTECT_DIRECT
    if value is False:
        return SOC_PROTECT_OFF
    return value if value in SOC_PROTECT_MODES else SOC_PROTECT_DIRECT
OPT_TRIM_FACTOR = "trim_factor"
OPT_METER_SOURCE = "meter_source"
# The entry_id of the external meter a battery uses, or EXTERNAL_NONE.
# Unset with one external meter configured means that one.
OPT_EXTERNAL_METER = "external_meter"
EXTERNAL_NONE = "none"
# A one-off request to create the Zendure RestAPI dashboard (v1.6.0). Set by
# the config flow or the options, cleared once the request has been handled.
OPT_CREATE_DASHBOARD = "create_dashboard"
# Set once the dashboard was created, found, or tried without being asked
# (v1.6.3): it is made by default, once, and never again after a user deleted it.
OPT_DASHBOARD_OFFERED = "dashboard_offered"
# The address this battery's dashboard was made or found at (v1.8.4): it keeps
# that address when a second battery is added, only its title changes.
OPT_DASHBOARD_URL = "dashboard_url"
# A one-off request to replace the existing dashboard with a fresh one (v1.6.6);
# the tick reads *Rebuild dashboard* on a battery as on a cluster since v1.7.4.
# The user's own edits to it are lost; the options say so.
OPT_REBUILD_DASHBOARD = "rebuild_dashboard"
# Reset the copies of a Virtual cluster from its options (v1.7.3); not stored.
OPT_RESET_COPIES = "reset_copies"
# Every setting of a Virtual cluster back to its default, from its options (v1.7.3);
# on a battery its controller settings (v1.7.4). Not stored.
OPT_RESET_SETTINGS = "reset_settings"
# Apply profile (v1.10.2): a tick under Configure, not stored; the profile
# applied is kept under OPT_PROFILE in the options, for the status attribute.
OPT_APPLY_PROFILE = "apply_profile"
# Reset economics under Configure (v1.10.3; a button until then).
OPT_RESET_ECONOMICS = "reset_economics"
OPT_PROFILE = "profile"
# Solar from outside the device, for the dashboard only (v1.6.6): a smart plug
# on a micro inverter, a second inverter. Control needs none of it, the grid
# meter already sees that power. The dashboard's PV series point at these.
OPT_SOLAR_POWER = "solar_power_entity"
OPT_SOLAR_ENERGY = "solar_energy_entity"
# The device's own PV counts as in use once its PV energy passed this; below it
# an external sensor replaces the device's PV series rather than joining them.
# A 3000 Mix AC has PV inputs that may never see a panel.
OWN_PV_MIN_KWH = 0.5

# ── Price control (v1.6.0) ───────────────────────────────────────────────
# The Operation mode of one battery set from the electricity price: an entry
# and a device of its own, added like an external meter. Off until switched
# on, so an automation or planner that already steers the Operation mode stays
# the only one that does.
DEVICE_TYPE_PRICE = "price_control"
CONF_BATTERY_ENTRY = "battery_entry"
# Set once a Price Control of a cluster has offered the rebuild of the cluster
# dashboard, so a restart does not offer it again (v1.8.0).
PRICE_DASHBOARD_NOTED = "cluster_dashboard_noted"
# Our own steering, not a Zendure product: no Zendure in the name.
PRICE_DEVICE_NAME = "Price Control"
PRICE_MODEL = "Dynamic tariffs"
OPT_PRICE_ENTITY = "price_entity"
OPT_PRICE_CONTROL = "price_control"
OPT_PRICE_CHEAP = "price_cheap"
OPT_PRICE_EXPENSIVE = "price_expensive"
OPT_PRICE_CHEAP_MODE = "price_cheap_mode"
OPT_PRICE_EXPENSIVE_MODE = "price_expensive_mode"
OPT_PRICE_BETWEEN_MODE = "price_between_mode"
# Fixed tariff (v1.8.2): no price sensor needed. A fixed import price and
# export price, and an Operation mode for the day and one for the night. The
# day runs from sunrise plus its offset to sunset plus its offset, from the
# sun of Home Assistant's own location; solar panels deliver little in the
# first hour after sunrise, the house wants cover before it is dark.
OPT_FIXED_IMPORT_PRICE = "fixed_import_price"
OPT_FIXED_EXPORT_PRICE = "fixed_export_price"
OPT_SUNRISE_MODE = "sunrise_mode"
OPT_SUNSET_MODE = "sunset_mode"
OPT_SUNRISE_OFFSET = "sunrise_offset"   # minutes after sunrise, negative before
OPT_SUNSET_OFFSET = "sunset_offset"     # minutes after sunset, negative before
SUN_MODE_OPTIONS = (MODE_SMART_CHARGE, MODE_SMART_MATCHING, MODE_SMART_DISCHARGE, MODE_STANDBY)
PRICE_MODE_OPTIONS = {
    OPT_PRICE_CHEAP_MODE: (MODE_QUICK_CHARGE, MODE_SMART_CHARGE),
    OPT_PRICE_EXPENSIVE_MODE: (MODE_SMART_DISCHARGE, MODE_QUICK_DISCHARGE),
    OPT_PRICE_BETWEEN_MODE: (MODE_SMART_MATCHING, MODE_STANDBY),
    OPT_SUNRISE_MODE: SUN_MODE_OPTIONS,
    OPT_SUNSET_MODE: SUN_MODE_OPTIONS,
}
PRICE_STATUS_OFF = "off"
PRICE_STATUS_NO_PRICE = "no_price"
PRICE_STATUS_CHEAP = "cheap"
PRICE_STATUS_BETWEEN = "between"
PRICE_STATUS_EXPENSIVE = "expensive"
PRICE_STATUS_NO_PLAN = "no_plan"
# The battery belongs to a battery cluster (v1.7.0): price control writes
# nothing, the group's Operation mode is set on the cluster.
PRICE_STATUS_PAUSED = "paused"
# Fixed tariff (v1.8.2): between sunrise and sunset, each with its offset, or not.
PRICE_STATUS_SUN_UP = "sun_up"
PRICE_STATUS_SUN_DOWN = "sun_down"
PRICE_STATUSES = (
    PRICE_STATUS_OFF, PRICE_STATUS_NO_PRICE, PRICE_STATUS_NO_PLAN, PRICE_STATUS_CHEAP,
    PRICE_STATUS_BETWEEN, PRICE_STATUS_EXPENSIVE, PRICE_STATUS_PAUSED,
    PRICE_STATUS_SUN_UP, PRICE_STATUS_SUN_DOWN,
)
SIGNAL_PRICE_CHANGED = f"{DOMAIN}_price_changed_{{}}"

# Entities an earlier version made and this one no longer does (v1.6.5).
# Home Assistant keeps them in the entity registry as "no longer provided"
# until removed by hand; the integration removes them when their entry is set
# up. Listed by platform and the unique id after the entry id, so only these
# go: an entity that still exists but is disabled stays.
# "Grid power (in control)" of v1.6.5 duplicated a meter's reading under a new
# entity without its history; the dashboard now names the meter's own sensor
# (v1.6.6).
# SOC protection was a switch until v1.7.5; since v1.7.6 a select with the
# same key (select.…_soc_protection).
RETIRED_BATTERY_ENTITIES: tuple[tuple[str, str], ...] = (
    ("sensor", "grid_power_in_control"),
    ("switch", "soc_protection"),
    # Reset economics was a button until v1.10.3; now under Configure, where a
    # step that cannot be undone is not one press away.
    ("button", "reset_economics"),
)
# "Telegram age" of an external meter wrote a row with every telegram, a figure
# the timestamp of each power reading already holds (v1.6.7). Still in the
# diagnostics download as telegram_age_s.
RETIRED_EXTERNAL_ENTITIES: tuple[tuple[str, str], ...] = (("sensor", "telegram_age"),)
RETIRED_PRICE_ENTITIES: tuple[tuple[str, str], ...] = (
    ("select", "net_metering_mode"),    # v1.6.0; replaced by In-between mode in v1.6.1
)
# The buttons of a battery cluster and a Virtual cluster until v1.10.3: Reset,
# Rebuild dashboard and Reset economics are under Configure now.
RETIRED_GROUP_BUTTONS: tuple[tuple[str, str], ...] = (
    ("button", "reset"),
    ("button", "rebuild_dashboard"),
    ("button", "reset_economics"),
)
# What a Price Control of a cluster no longer has (nothing at present).
RETIRED_GROUP_PRICE_ENTITIES: tuple[tuple[str, str], ...] = ()

# ── Battery cluster (v1.7.0) ─────────────────────────────────────────
# Up to six batteries, on any phase, holding the grid of the whole
# connection at zero together (v1.7.2: the phase is a label, several batteries
# may share one; the group regulates the total, not a phase): one is primary with the loop of a single battery,
# the others are secondary with fixed limits. An entry of its own with a subentry per
# battery; the logic lives in cluster/, the Zendure side in member.py.
DEVICE_TYPE_CLUSTER = "cluster"
CLUSTER_DEVICE_NAME = "Battery cluster"
CLUSTER_MODEL = "Battery cluster"
CLUSTER_UNIQUE_ID = "battery_cluster"
SUBENTRY_BATTERY = "battery"
CONF_PHASE = "phase"
CONF_PRIORITY = "priority"
CONF_MAX_SHARE = "max_share"
# Option values are lower case (a translation key); shown as L1, L2, L3.
# A label only: no decision uses it, and several batteries may share one.
PHASES = ("l1", "l2", "l3")
# The most batteries one cluster takes (v1.7.2: four; v1.7.3: six). Until
# v1.7.1 one per phase, so three; the distribution itself works for any number.
# Six at 3 kW is 18 kW, more than a 3 x 25 A connection carries: the load per
# phase and group is the installation's to keep, not the cluster's.
MAX_MEMBERS = 6
DEFAULT_PRIORITY = 5
OPT_CONCENTRATE_BELOW = "concentrate_below"
OPT_REDISTRIBUTE = "redistribute_every"
# SoC balance (v1.8.5), percentage points: at the start of a direction the
# battery with the most energy for it becomes primary when it leads by more.
OPT_SOC_BALANCE = "soc_balance"
# On a battery: off takes it out of the group for a while, without deleting
# its subentry. Only while the battery belongs to a cluster.
OPT_TAKE_PART = "take_part"
# Modes the group offers: the battery's own, less manual.
CLUSTER_MODES = (
    MODE_STANDBY,
    MODE_SMART_MATCHING,
    MODE_SMART_DISCHARGE,
    MODE_SMART_CHARGE,
    MODE_QUICK_CHARGE,
    MODE_QUICK_DISCHARGE,
)
# What a secondary battery runs: hold the limit the cluster gives it.
# Internal, never offered on a select.
MODE_FOLLOW = "follow"
# Shown on a battery's Operation mode while the cluster steers it.
MODE_COORDINATED = "coordinated"
CLUSTER_STATUSES = (
    "standby", "idle", "regulating", "concentrated", "reversing", "quick", "meter_stale",
    "protecting", "holding",
)
SIGNAL_CLUSTER = f"{DOMAIN}_cluster_update"
# Where the cluster entry sits in hass.data[DOMAIN] while it is set up.
CLUSTER_KEY = "_cluster"
# Settings of a member that come from the cluster while it takes part.
COORDINATED_KEYS = frozenset({
    "charge_buffer", "discharge_buffer", "start_charge_at", "start_discharge_at",
    "stop_charge_below", "stop_discharge_below", "stop_after", "start_after",
    # v1.8.3: Raise after, as Start after, from the cluster while a battery takes part.
    "raise_after",
    # v1.9.3: the soft start, as Start after, from the cluster.
    "soft_start_after", "soft_start_above",
    # v1.9.9: Keep converter ready, as Raise after, from the cluster.
    "keep_ready",
    "meter_source", "external_meter",
    # v1.10.3: what the control cost and the books count with, from the
    # cluster while a battery takes part: one price for the group's books.
    "relay_cost", "cost_price",
})

# ── Virtual cluster (v1.7.1) ───────────────────────────────────────────────
# A copy of an existing battery, up to three times, under a cluster of
# its own with a virtual P1: house load x Load factor - what the clones
# deliver. Writes nothing to the real battery and does not claim the grid.
# The model lives in virtual/ (virtual/ until v1.7.4).
DEVICE_TYPE_VIRTUAL = "virtual_cluster"
VIRTUAL_DEVICE_NAME = "Virtual cluster"
VIRTUAL_MODEL = "Virtual cluster (simulated)"
VIRTUAL_UNIQUE_ID = "virtual_cluster"
CONF_SOURCE_BATTERY = "source_battery"
OPT_CLONES = "clones"
# The copies' state across a restart (v1.8.2): SoC and stop memory, kept in the options like every setting.
OPT_VIRTUAL_STATE = "virtual_state"
OPT_LOAD_FACTOR = "load_factor"
# Copy 1 has them too since v1.7.2, at 0 by default: it is the twin of the real
# battery until they are changed.
OPT_SOC_OFFSET_1 = "soc_offset_1"
OPT_SOC_OFFSET_2 = "soc_offset_2"
OPT_SOC_OFFSET_3 = "soc_offset_3"
# Extra response time of the clones, on top of the measured 1.8 s (v1.7.1).
OPT_RESPONSE_OFFSET_1 = "response_offset_1"
OPT_RESPONSE_OFFSET_2 = "response_offset_2"
OPT_RESPONSE_OFFSET_3 = "response_offset_3"
# Max share per clone, as a battery under a real cluster has it: the most it
# gives or takes in the group, 0 = its own maximum (v1.7.2).
OPT_MAX_SHARE_CLONES = ("max_share_clone_1", "max_share_clone_2", "max_share_clone_3")
MAX_SHARE_LIMIT = 5000
# Follow the Operation mode of the real battery, and so its planner.
MODE_FOLLOW_SOURCE = "follow_source"
VIRTUAL_MODES = (*CLUSTER_MODES, MODE_FOLLOW_SOURCE)
VIRTUAL_DEFAULTS = {
    OPT_CLONES: 3,
    OPT_LOAD_FACTOR: 1.0,
    OPT_SOC_OFFSET_1: 0,
    OPT_RESPONSE_OFFSET_1: 0.0,
    OPT_SOC_OFFSET_2: -20,
    OPT_SOC_OFFSET_3: 15,
    OPT_RESPONSE_OFFSET_2: 1.0,
    OPT_RESPONSE_OFFSET_3: 3.0,
    **{key: 0 for key in OPT_MAX_SHARE_CLONES},
}
MAX_CLONES = 3

# ── Price control: the day plan (v1.6.0) ─────────────────────────────────
# A second way to decide, next to a cheap and an expensive price: a plan over
# the prices of today and tomorrow (Nord Pool, EPEX Spot and others), with
# separate import and export formulas, conversion losses and a margin per kWh.
# See dayplan.py. The first was called "fixed_prices" until v1.8.1 and is
# "price_bands" (Price bands) since v1.8.2; "fixed_tariff" (v1.8.2) is a
# fixed-price contract, steered by the sun.
OPT_PRICE_DECISION = "price_decision"
DECISION_BANDS = "price_bands"
DECISION_PLAN = "day_plan"
DECISION_TARIFF = "fixed_tariff"
DECISION_BANDS_OLD = "fixed_prices"
# The day plan with the solar forecast (v1.10.0): the plan counts the expected
# sun per period and chooses in between from standby and smart_matching.
# Without a forecast it plans as the day plan.
DECISION_PLAN_SOLAR = "day_plan_solar"
PRICE_DECISIONS = (DECISION_BANDS, DECISION_PLAN, DECISION_PLAN_SOLAR, DECISION_TARIFF)
PLAN_DECISIONS = (DECISION_PLAN, DECISION_PLAN_SOLAR)


def is_plan(decision: object) -> bool:
    """Whether a Decision plans over the prices ahead: Day plan, with or without solar."""
    return decision in PLAN_DECISIONS


def decision_choice(value: object) -> str:
    """The Decision of a stored value: "fixed_prices" of v1.8.1 and earlier is
    Price bands; anything unknown is the default."""
    if value == DECISION_BANDS_OLD:
        return DECISION_BANDS
    return value if value in PRICE_DECISIONS else DECISION_BANDS
# What the price sensor holds; the formulas need the bare spot price.
OPT_PRICE_CONTAINS = "price_contains"
# What a new Price Control expects of its price sensor (v1.8.4): the spot price
# excl. VAT, as the recommended EPEX Spot *Market price* gives it. DEFAULTS
# keeps spot_vat for an entry that never stored a choice.
NEW_PRICE_CONTAINS = "spot"
PRICE_CONTAINS_OPTIONS = ("spot_vat", "spot", "import_price")
OPT_NET_METERING = "net_metering"
OPT_IMPORT_FACTOR = "import_factor"
OPT_IMPORT_SURCHARGE = "import_surcharge"
OPT_EXPORT_FACTOR = "export_factor"
OPT_EXPORT_SURCHARGE = "export_surcharge"
OPT_WEAR_COST = "wear_cost"
OPT_MIN_MARGIN = "minimum_margin"
OPT_HOUSE_LOAD = "expected_house_load"
OPT_CHARGE_EFFICIENCY = "charge_efficiency"
OPT_DISCHARGE_EFFICIENCY = "discharge_efficiency"
# "none" (v1.8.10): no day plan, with the reason as attribute.
PLAN_NONE = "none"
PLAN_ACTIONS = ("charge", "discharge", "idle", "follow", PLAN_NONE)
# Where Day plan with solar reads the expected sun (v1.10.0): the forecast of
# Home Assistant's Energy dashboard, the Solcast integration directly when it
# is installed, or none.
OPT_SOLAR_FORECAST = "solar_forecast"
SOLAR_FORECAST_ENERGY = "energy_dashboard"
SOLAR_FORECAST_SOLCAST = "solcast"
SOLAR_FORECAST_NONE = "none"
SOLAR_FORECAST_OPTIONS = (SOLAR_FORECAST_ENERGY, SOLAR_FORECAST_SOLCAST, SOLAR_FORECAST_NONE)
SOLCAST_DOMAIN = "solcast_solar"

# The three modes per band, filled in once whenever Decision or Net metering
# is switched (v1.6.1); they can be changed freely until the next switch.
# Fixed prices cover the house and hold the grid at zero in between; the day
# plan trades at full power. With the day plan and net metering the battery
# rests in between: the plan already moves the energy where the spread is,
# and holding the grid at zero would spend what it set aside. Replayed on 30
# consecutive days, EUR per day, net metering / 2027 rules:
#   fixed, in between smart_matching   0.22 / 0.45
#   fixed, in between standby          0.04 / 0.05
#   plan,  in between smart_matching   1.67 / 1.02
#   plan,  in between standby          1.73 / 0.67
# Fixed tariff: under net metering a kWh sent to the grid earns the import
# price, so storing solar earns nothing and the battery rests; without it the
# day soaks up the surplus and the night covers the house with it.
def price_presets(decision: str, net_metering: bool) -> dict[str, str]:
    """The modes a decision starts with: per band, or by day and night."""
    if decision == DECISION_TARIFF:
        return {
            OPT_SUNRISE_MODE: MODE_STANDBY if net_metering else MODE_SMART_CHARGE,
            OPT_SUNSET_MODE: MODE_STANDBY if net_metering else MODE_SMART_MATCHING,
        }
    plan = is_plan(decision)
    return {
        OPT_PRICE_CHEAP_MODE: MODE_QUICK_CHARGE,
        OPT_PRICE_EXPENSIVE_MODE: MODE_QUICK_DISCHARGE if plan else MODE_SMART_DISCHARGE,
        OPT_PRICE_BETWEEN_MODE: MODE_STANDBY if plan and net_metering else MODE_SMART_MATCHING,
    }

DEFAULTS = {
    OPT_OPERATION_MODE: MODE_STANDBY,   # hands off until a mode is chosen
    OPT_MANUAL_POWER: 0,
    OPT_MAX_CHARGE_POWER: 800,
    OPT_MAX_DISCHARGE_POWER: 800,
    OPT_START_DISCHARGE_AT: 5,          # W of import before discharging starts
    OPT_START_CHARGE_AT: 5,             # W of export before charging starts
    # Stop a running direction whose demand stays under the limit for Stop after
    # seconds, and start it only once the demand has stayed past the start
    # threshold for Start after seconds; after a stop of its own past the larger
    # of the start threshold and the limit (v1.7.4). Measured on a SolarFlow 3000
    # Mix AC+: 5 W at rest against a fixed ~33 W of conversion loss while running,
    # so under 50 W less than two thirds of what leaves the pack reaches the
    # house. 50 W lies under the base load of nearly every house: it stops only
    # those moments, and a day plan that covers the base load is not in the way.
    # Charging has a larger fixed part (~44 W): at 50 W AC about 8 % reaches
    # the cells, at 80 W about 41 %. Charging stops below 50 W as well: on a
    # fixed-price contract with feed-in costs even 8 % beats exporting. On a
    # dynamic contract from 2027 exporting beats storing below about 80 W;
    # the docs advise 80 W for charging there.
    # Start after 30 s lets the short peaks of a kettle tap or a compressor
    # (about 10 s) pass to the grid with room to spare; the battery needs 6-15 s
    # to wake anyway. A cluster has the same defaults: below Concentrate below
    # only its primary works, and that is one battery.
    OPT_STOP_CHARGE_BELOW: 50,          # W, 0 = off
    OPT_STOP_DISCHARGE_BELOW: 50,       # W, 0 = off
    OPT_STOP_AFTER: 30,                 # s under the stop limit before stopping
    OPT_START_AFTER: 30,                # s past the start threshold before starting, 0 = at once
    # A running discharge follows a higher demand only once it has lasted this
    # long (v1.8.3): a kettle or tap of about 10 s passes to the grid instead of
    # being followed 4-5 s late and exported as the battery comes back down.
    OPT_RAISE_AFTER: 15,                # s, 0 = at once (as until v1.8.2)
    # Soft start (v1.9.3): from standstill, a demand that stays at least Soft
    # start above, without a jump of RISE_MIN_W, starts after Soft start after
    # instead of Start after. Sunset or a base load that grows is no peak; a
    # small surplus of a cloudy afternoon that lasts 20 to 40 s is kept out by
    # the minimum. 0 s turns it off (every start waits Start after).
    OPT_SOFT_START_AFTER: 10,           # s, 0 = off; never longer than Start after
    OPT_SOFT_START_ABOVE: 100,          # W of demand during the whole wait
    # Control cost (v1.9.4): only measured, never steers.
    OPT_RELAY_COST: 0.005,              # per relay close, in the currency
    OPT_COST_PRICE: 0.25,               # per kWh, without a price from Price Control
    OPT_INVESTMENT: 0.0,                # in the currency; 0 = not set, no payback (v1.10.4)
    OPT_RATED_CYCLES: 0,                # 0 = the figure of the model (v1.10.4)
    # Keep converter ready (v1.9.5): the relay stays closed while a smart mode
    # steers; off is the behaviour until v1.9.4 (stop rule, relay opens).
    OPT_KEEP_READY: True,
    OPT_DIRECTION_DELAY: 10,            # s to pause between directions, 0 = off
    # Smallest adjustment worth writing, per loop. Both keep the values the
    # constants used to hold, so the behaviour is unchanged until they are
    # raised on purpose.
    #
    # Measured over four hours of trace across three operation modes, 1818
    # writes, scoring each one by the grid error four seconds later against the
    # three seconds before it:
    #
    #     as shipped, 10 and 40 W      1818 writes   +13.8 Wh
    #     mode 125, trim 350            318 writes   +81.6 Wh
    #
    # The optimum is flat — anywhere from 250 to 450 W costs the trim loop
    # under 5% — and it moves with how restless the house is, which is why
    # these are settings rather than constants. Both loops came out well above
    # what they shipped with, the trim loop by an order of magnitude, because
    # it samples every second and therefore sees every excursion that would
    # have passed on its own.
    OPT_MODE_THRESHOLD: 10,             # W, adjustments only
    OPT_TRIM_THRESHOLD: 40,             # W, adjustments only
    OPT_MIN_CHARGE_POWER: 0,            # floor in every smart mode, 0 = off
    OPT_MIN_DISCHARGE_POWER: 0,         # floor in every smart mode, 0 = off
    OPT_CHARGE_BUFFER: 5,               # W of import to aim for while charging
    OPT_DISCHARGE_BUFFER: 5,            # W of import to aim for while discharging
    OPT_SOC_PROTECTION: SOC_PROTECT_DIRECT,
    OPT_TRIM_FACTOR: 80,                # % of the remaining error per sample
    OPT_METER_SOURCE: METER_SOURCE_AUTO,
    OPT_EXTERNAL_METER: "",
    OPT_PRICE_ENTITY: "",
    OPT_PRICE_CONTROL: False,
    OPT_PRICE_CHEAP: 0.15,              # per kWh, at or below: charge
    OPT_PRICE_EXPENSIVE: 0.35,          # per kWh, at or above: discharge
    OPT_PRICE_CHEAP_MODE: MODE_QUICK_CHARGE,
    OPT_PRICE_EXPENSIVE_MODE: MODE_SMART_DISCHARGE,
    OPT_PRICE_BETWEEN_MODE: MODE_SMART_MATCHING,
    # Day plan. The tariff defaults are a Dutch dynamic contract in 2026:
    # import = spot x 1.21 + supplier surcharge and energy tax incl. VAT,
    # export = spot + 0.02 (no VAT) once net metering has ended; contract
    # bonuses are left out of the plan.
    OPT_PRICE_DECISION: DECISION_BANDS,
    OPT_SOLAR_FORECAST: SOLAR_FORECAST_ENERGY,
    OPT_PRICE_CONTAINS: "spot_vat",     # the Nord Pool sensor's own default
    OPT_NET_METERING: False,
    OPT_IMPORT_FACTOR: 1.21,
    OPT_IMPORT_SURCHARGE: 0.1308481,    # per kWh: 0.02 supplier + 0.1108481 energy tax 2026
    OPT_EXPORT_FACTOR: 1.00,
    OPT_EXPORT_SURCHARGE: 0.02,         # per kWh
    OPT_WEAR_COST: 0.02,                # per kWh through the battery
    OPT_MIN_MARGIN: 0.02,               # per kWh, below this no cycle
    OPT_HOUSE_LOAD: 400,                # W the battery covers while discharging
    OPT_CHARGE_EFFICIENCY: 95,          # %, grid to cells
    OPT_DISCHARGE_EFFICIENCY: 95,       # %, cells to house
    # Fixed tariff (v1.8.2): a Dutch fixed contract after net metering, with
    # feed-in costs that leave a cent or so per kWh exported.
    OPT_FIXED_IMPORT_PRICE: 0.25,       # per kWh
    OPT_FIXED_EXPORT_PRICE: 0.01,       # per kWh: feed-in compensation minus feed-in costs
    OPT_SUNRISE_MODE: MODE_SMART_CHARGE,
    OPT_SUNSET_MODE: MODE_SMART_MATCHING,
    OPT_SUNRISE_OFFSET: 60,             # min
    OPT_SUNSET_OFFSET: -30,             # min
    # Battery cluster (v1.7.0)
    OPT_CONCENTRATE_BELOW: 300,         # W, below this one battery works alone
    OPT_REDISTRIBUTE: 30,               # s between two splits over the secondaries
    OPT_SOC_BALANCE: 15,                # points of SoC; 0 = the choice of v1.8.4
    OPT_TAKE_PART: True,
    # Standby notification ignored on this battery (v1.8.10, OPT_STALE_IGNORED)
    "stale_limit_ignored": False,
    # Virtual cluster (v1.7.1)
    **VIRTUAL_DEFAULTS,
}

# The controller settings *Reset settings* takes back to their defaults on a
# battery (v1.7.4): a key removed from the options falls back to its default.
# The Operation mode (a planner's), Max charge and Max discharge power (sized to
# the installation), SOC protection, the meter and Price Control stay.
BATTERY_RESET_KEYS = (
    OPT_CHARGE_BUFFER, OPT_DISCHARGE_BUFFER, OPT_START_CHARGE_AT, OPT_START_DISCHARGE_AT,
    OPT_STOP_CHARGE_BELOW, OPT_STOP_DISCHARGE_BELOW, OPT_STOP_AFTER, OPT_START_AFTER,
    OPT_RAISE_AFTER, OPT_SOFT_START_AFTER, OPT_SOFT_START_ABOVE,
    OPT_MIN_CHARGE_POWER, OPT_MIN_DISCHARGE_POWER, OPT_MODE_THRESHOLD, OPT_TRIM_THRESHOLD,
    OPT_TRIM_FACTOR, OPT_DIRECTION_DELAY, OPT_RELAY_COST, OPT_COST_PRICE, OPT_KEEP_READY,
)

# Defaults of a battery cluster and a Virtual cluster that differ from a
# battery's. None since v1.7.4: a cluster at low demand is its primary
# alone, so it stops as a battery does. Kept for a setting that needs its own.
CLUSTER_DEFAULTS: dict = {}

# ── Controller tuning ────────────────────────────────────────────────────
# The first step is deliberately undershot: the device's actual response is
# not yet known, so committing the full correction invites overshoot. Once a
# direction is established the mode loop applies the whole correction. It runs
# at the battery interval, where the meter's own 0.4-1.1 s delay is a tenth of
# a period and the absolute formula re-measures the result every cycle. Damping
# there would only make it converge over two cycles instead of one.
CONTROL_FACTOR_START = 0.75
CONTROL_FACTOR_BALANCE = 1.00



# Only start a new direction while the battery is genuinely idle. The measured
# power is the weaker of the two tests: an inverter draws its own standby power
# continuously, so the pack never reads zero. A 3000 Mix AC+ idles at roughly
# 41 W of discharge, which a 30 W band reads as "still running" forever.
# The primary test is therefore whether the controller is commanding anything.
CONTROL_DEADBAND = 60           # W
# Distance kept from the SOC bounds (v1.7.5), in percentage points. After
# the device reports empty, a smart mode discharges again only from minSoc +
# this; after full, it charges again only from socSet − this. SOC protection
# charges a single battery to minSoc + this. Without it a battery at minSoc
# swings between 10 and 11 %: discharging opens at 11, closes at 10.
SOC_REARM_POINTS = 5
# A charge limit the device sets itself at its lower bound (its own SOC
# protection, ~27 W measured on a SolarFlow 800 Plus) is left alone up to this.
DEVICE_SELF_CHARGE_W = 50
# Lowest limit a running direction is brought to in one step (v1.7.5).
# After a short peak the grid shows a large export while the measured battery
# power still lags the device by a sample; net + battery − buffer then comes
# out below zero and the limit went to 0, ending the direction and costing a
# new start. Now the first such cycle leaves this much running; only a second
# cycle in a row with nothing to do ends it (or the stop rule does).
RUN_FLOOR_W = 30
# A report fetched sooner than this after an own write may still show the old
# value; the own value stays (v1.9.6). A start or a turn is confirmed by one
# extra report this long after it.
REPORT_SETTLE_S = 3
CONFIRM_AFTER_S = 3
# The turn rule (v1.9.7). A battery that lowers its discharge limit by this much
# or more keeps delivering for a few seconds while it ramps down; the export of
# those seconds is its own, not a demand to charge. No turn to charging starts
# counting within RAMP_WAIT_S of such a step.
RAMP_STEP_W = 200
RAMP_WAIT_S = 6
# Entering a smart mode is no peak: a first turn within this many seconds of
# the entry waits TURN_AFTER_S, not Raise after (v1.9.7).
ENTRY_TURN_S = 30
# Raise after per regime (v1.9.8). With net metering an exported kWh is worth
# an imported one and following a peak costs nothing; without it, battery
# energy that reaches the grid after a peak is sold cheap, so a discharge
# waits longer before it follows a rise. Price Control writes the value into
# Raise after when Net metering is switched, and once on the first start.
RAISE_AFTER_NET_METERING_S = 15
RAISE_AFTER_EXPORT_S = 60
RAISE_AFTER_SET = "raise_after_regime_set"
# Keep converter ready (v1.9.5): a direction at the floor turns to the other
# one once the grid has asked for that one past its start threshold this long.
# Measured on a 3000 W battery: a turn at the floor keeps the relay closed
# and lands in 2 to 3 s, against 5 to 6 s for a cold start.
TURN_AFTER_S = 3

# SOC protection with Price Control (v1.7.6): wait at most this long for
# the cheapest quarter, and never while the battery sits this many points
# under its floor: then it charges at once.
SOC_PROTECT_WINDOW_H = 6
SOC_PROTECT_HARD_POINTS = 3
# SOC protection starts (v1.8.6) only this many points under the floor. The
# device closes discharging at its floor and then reports one point lower at
# rest, and stays there: measured five times on a 3000 Mix AC+, twelve hours
# at floor - 1 without falling further. A charge at floor - 1 bought energy
# from the grid only to discharge it again.
SOC_PROTECT_START_POINTS = 2

# Hysteresis at a start (v1.7.6): with a stop limit set, a direction starts
# only past the stop limit plus this share of it, at least START_GAP_MIN_W.
# Starting just past the stop limit left a load that hovers there to start
# and stop again after Stop after.
START_GAP_SHARE = 0.20
START_GAP_MIN_W = 20

# Ignore adjustments smaller than this, to avoid pointless writes. The value
# lives in DEFAULTS[OPT_MODE_THRESHOLD]; this is the floor used before the
# settings are available.
CONTROL_MIN_STEP = 10           # W


# Settling time after a direction change, before the controller acts again.
# Expressed in seconds rather than cycles: the reading that matters is how long
# the device has had to respond, which does not change when the polling
# interval does. Counting cycles instead made the wait 10 s at a 5 s interval
# and 20 s at a 10 s interval, for no reason related to the hardware.

# ── The trim loop ────────────────────────────────────────────────────────
# Every sample is a fresh *measurement*, but not a fresh *error*: part of what
# it shows has already been ordered and is still on its way. The loop keeps
# that amount and corrects only the remainder, so it can never ask twice for
# the same watt however long the device takes to answer.
#
# That one piece of bookkeeping is what makes the loop device-independent, and
# it is why there is no dead time, response fraction, timeout or noise
# estimate anywhere in this file. Simulated across sixty devices — dead time
# nought to three samples, 400 to instant watts per sample, meter one to three
# samples behind — it settles within 54 W on every one of them, where a loop
# treating each sample as a fresh error rings at 2519 W on some and needs four
# times the writes.
#
# Measured on the hardware in manual mode, where no controller is in the loop,
# the device gave no consistent rate at all: 750, 820, 1083 and 1500 W per
# second across six steps, with dead time of nought to one sample. Four
# separate attempts to pin that down to a number were wrong. The loop must
# therefore not contain one.
#
# The only threshold left: do not write a correction smaller than the house
# wanders by on its own, or the loop chases the household into a limit cycle.
# Observed at a load of about 200 W: 19 writes a minute and a grid swinging
# between -106 and +122 W. The wander is roughly -30 to +20 W.
CONTROL_MIN_STEP_FAST = 40      # W

# The gain lives in DEFAULTS[OPT_TRIM_FACTOR], as a percentage of the
# remaining error per sample. Below 100 for the same reason any feedback loop
# is: the bookkeeping removes double-counting, not the meter's own delay.

# A reading beyond this is not a measurement but a fault, and faults stop the
# battery rather than steer it.
#
# The bound is the grid connection, not the battery: this meter reads the whole
# house. A 3600 W ceiling would be the inverter's maximum and quite wrong here
# — the installation's own measurements record an evening peak of 4384 W from
# an oven and a dryer together, and a boiling-water tap alone draws 2330 W.
#
# 3x25 A at 230 V is 17.25 kW, and no reading past that can be real. The check
# earns its place because scale and sign errors are a live risk on this API:
# six of them were found in the zenSDK documentation for this device alone.
METER_SANE_LIMIT = 17250        # W, three phases of 25 A at 230 V

# Meter data older than this is not trusted for closed-loop control. Until
# v1.1.0 this constant was declared and never read: the controller ran on the
# battery poll and had no timestamp to compare against. The trim loop runs on
# the meter itself, so the age is now both knowable and load-bearing.
METER_MAX_AGE = 60              # seconds

# How long `auto` keeps trusting the external meter without a new telegram
# before it moves to the Zendure meter. Far tighter than METER_MAX_AGE on purpose: that
# limit decides when to stop the battery, this one only when to listen to the
# other meter, and with a second meter at hand there is no reason to steer on a
# reading five telegrams old. A forced `external` source keeps METER_MAX_AGE,
# exactly like the Zendure meter always has.
METER_FALLBACK_AGE = 5          # seconds, five missed telegrams

# Without any valid meter reading a running direction holds the run floor this
# long before both limits go to 0 (v1.9.10). With both limits at 0 the relay of
# a 3000 W battery opens some 10 s later and the next demand waits for a cold
# start; a meter that is back within seconds then costs a relay close for
# nothing. At the floor the battery is blind for at most 30 W. Only with Keep
# converter ready on: off, the battery stops at once, as before.
METER_HOLD_S = 30

# A quiet Zendure meter (v1.9.12). A reading older than two of the meter's own
# polls plus a second is no reading for the loops: 3 s at one poll a second,
# 21 s at one every 10 s. Until v1.9.11 any reading up to METER_MAX_AGE counted,
# so a read that hung up to the request timeout (8 s) let the mode loop steer on
# a value seconds old. A meter that keeps sending its last value is not caught.
METER_QUIET_POLLS = 2
METER_QUIET_MARGIN_S = 1.0
# Without a valid reading the loops first write nothing for this long past that
# limit, counted from the last valid reading: a gap of a few seconds, a read
# that hangs or a meter that restarts passes without a write. Then the floor
# until METER_HOLD_S, then the stop, all counted from that same reading.
METER_QUIET_EXTRA_S = 2.0

# ── A device that does not answer (v1.9.13) ──────────────────────────────
# Three stages for every source: quiet (nothing is written, the last values
# stand), hold (the meter holds the floor, see METER_HOLD_S above; the
# entities keep showing their last values; a cluster member keeps its role),
# and give up (the stop, unavailable, out of the distribution).
#
# The entities of a battery and of a Zendure meter show their last values
# after a failed poll until this long after the last successful one, and
# only then unavailable: one minute, or two polls and a second when the
# poll is slower than that, so a single missed poll never shows.
HOLD_LAST_VALUES_S = 60
HOLD_LAST_VALUES_POLLS = 2
HOLD_LAST_VALUES_MARGIN_S = 1.0
# A battery cluster keeps a member that missed a poll in the distribution,
# with its role and limit and without a new write, until this many of its
# own polls plus the margin after its last answer; then it leaves the
# distribution as before.
MEMBER_QUIET_POLLS = 2
MEMBER_QUIET_MARGIN_S = 3.0

# ── Trace recording ──────────────────────────────────────────────────────
# One CSV row per meter sample, started and stopped by the Trace recording
# switch. It exists to make two control regimes comparable on one yardstick:
# this controller in a smart mode, and the device's own energy manager while
# the operation mode sits in standby, which writes nothing at all.
#
# The switch is the only control. Hanging it on the debug log level needed no
# new entity but had no off: the level cannot be lowered again without a
# restart, so a recording ran until the next one and its file was never closed.
#
# The recorder scores nothing. Band, error in watt-hours and recovery time are
# all computed afterwards from the file, because those definitions are still
# moving and a definition in code costs a release to change.
TRACE_DIR = DOMAIN              # under the Home Assistant config directory

# Rows buffered before a write leaves the event loop. At one sample a second
# that is one file operation every half minute; the cost of a crash is the
# unflushed remainder, which is a measurement and not a decision.
TRACE_FLUSH_ROWS = 30

# The last minutes are kept in memory whether or not a recording runs, and go
# into the diagnostics download (v1.10.3): a question about what the battery
# did a moment ago needs no recording switched on beforehand. One CSV line per
# row, some 150 bytes: about 135 kB at one sample a second. The row cap guards
# against a meter that samples faster than expected.
TRACE_RING_S = 900
TRACE_RING_MAX_ROWS = 1800

# Roll over to a new file here. A day at one sample a second is 86400 rows.
# Roughly an hour at a one-second meter, some 150 kB, which keeps a file small
# enough to copy off a running system and to recover after a crash. The old
# limit was more than a day and some fifteen megabytes, which is exactly the
# file you cannot get off the machine when you need it.
#
# Not exact: the rollover point is drawn per file within a spread of the
# nominal size. Files that all break on the same minute and second look like a
# pattern in the data when read back, and a load that happens to be periodic
# with the file length would otherwise fall in the same place in every file.
# ── Rest state ───────────────────────────────────────────────────────────
# With both of its own limits at zero, this controller hands the flash-write
# flag back so the inverter can drop to its low-power state. Measured on a
# 3000 Mix AC+ with Backup mode closed: the cells give 30 W with the flag
# set and 5 W with it clear. While actually converting the flag changes nothing
# — 453 W from the cells at 500 W of charging either way — so the saving exists
# only at a zero limit. Waking costs nothing measurable: the same 500 W order
# responded in 6 s from rest and 6 s from awake.
#
# There is no delay setting, because the poll rate already is one. Entering
# requires two consecutive polls that both see zero, so a limit passing through
# zero during a direction change never triggers it: that lasts a sample, not a
# poll. An earlier version offered a delay in seconds and was measured to be
# meaningless — at a ten second poll nothing under about eleven seconds could
# ever fire, so every value from 0 to 10 behaved identically.
#
# The floor below exists because the poll interval is configurable and the
# comparison runs in this project set the battery to one second. Two polls
# would then be two seconds and the natural hysteresis would vanish exactly
# when someone is measuring.
CONTROL_REST_MIN_SECONDS = 10   # floor under the poll-derived hysteresis

TRACE_MAX_ROWS = 5000
TRACE_ROWS_JITTER = 400     # plus or minus, drawn per file



# Charging at low power (v1.8.2, for the advice of the fixed tariff): the cells
# get about CHARGE_FACTOR x AC - CHARGE_FIXED_W, and later about
# DISCHARGE_SHARE of that comes back to the house; the measured figures of a
# SolarFlow 3000 Mix AC+ (docs/low_demand.md). Storing beats exporting where
# that share times the import price is above the export price.
CHARGE_FIXED_W = 44.0
CHARGE_FACTOR = 0.967
DISCHARGE_SHARE = 0.8


def stop_charge_advice(import_price: float, export_price: float) -> int | None:
    """The lowest charging power, in W, at which storing beats exporting,
    rounded up to 10 W and at least 50 W; None when storing never pays."""
    if import_price <= 0:
        return None
    room = CHARGE_FACTOR - max(0.0, export_price) / import_price / DISCHARGE_SHARE
    if room <= 0.05:
        return None
    watts = CHARGE_FIXED_W / room
    return max(50, int(-(-watts // 10) * 10))

# Raise after (v1.8.3): a rise of the demand counts once it is more than
# RAISE_MARGIN_W or RAISE_MARGIN_SHARE of the running limit above it, the larger;
# under that margin a running discharge follows the house as before, so the base
# load stays covered.
RAISE_MARGIN_W = 100
RAISE_MARGIN_SHARE = 0.2
# Followed peaks (v1.8.3): a raise of a running direction that is back within
# this many seconds was a short peak followed, not a lasting load.
FOLLOWED_PEAK_S = 60
# A rise counts as a peak in the diagnostics (Skipped peaks while running,
# Followed peaks) only from this many watts: the margin above keeps the base
# load followed, but a meter that jumps 100-200 W between samples, or a fridge
# starting on a low base load, is not a peak worth counting. A kettle or
# boiling-water tap is 1.5-2.5 kW. Holding a rise is not affected.
RISE_MIN_W = 500


# Adaptive trim threshold (v1.8.4): the trim loop ignores a step smaller than
# NOISE_FACTOR times the median step of the meter per sample, taken over the
# last NOISE_WINDOW samples and only once NOISE_MIN_SAMPLES are in; Trim
# threshold stays the floor. A quiet meter (a step of a few watts) keeps the
# setting; a noisy one stops the battery from chasing its noise.
NOISE_FACTOR = 2.0
NOISE_WINDOW = 300
NOISE_MIN_SAMPLES = 60
# Mode threshold advice (v1.8.7): the upper quartile of the meter's step per
# sample, rounded up to MODE_ADVICE_STEP watts, never under the default. Shown
# in the controller status, never set.
MODE_ADVICE_SHARE = 0.75
MODE_ADVICE_STEP = 5
# A limit left behind in standby (v1.8.7): above zero, not written by this
# integration and still there after this many seconds; a repair offers to stop
# the battery once. Standby itself still writes nothing.
STALE_LIMIT_S = 300
# The repair above ignored on this battery (v1.8.10): on a second Home Assistant
# next to another one the foreign limit is expected. Kept until the battery
# leaves standby.
OPT_STALE_IGNORED = "stale_limit_ignored"

# Solar at the SOC bounds. A battery with its own PV inputs reaches the house
# only through its output. At the lower bound that output opens once the
# device reports PV_PASS_MIN_W of solar and lets go only under PV_PASS_STOP_W,
# so solar that hovers around one value does not switch the output - and the
# device's relay - on every cloud.
PV_PASS_MIN_W = 50
PV_PASS_STOP_W = 20
# A pack that keeps discharging above PV_PASS_DRAIN_W for PV_PASS_DRAIN_FOR_S
# means this firmware does not keep the pack out: the pass-through stands down
# for PV_PASS_DRAIN_HOLD_S. Right after the output opens the device settles,
# so the pack is not judged for PV_PASS_SETTLE_S.
PV_PASS_DRAIN_W = 20
PV_PASS_DRAIN_FOR_S = 20
PV_PASS_DRAIN_HOLD_S = 300
PV_PASS_SETTLE_S = 45
# A running pass-through rides out a gap this long: the device may report no
# solar and close its output by itself for a few seconds, and resume on its own.
PV_PASS_GAP_S = 30
# Between the lower bound and the point where discharging opens again the
# device serves a demand from the pack, so there the output stays this far
# under the reported solar: enough for the device's own conversion loss.
PV_PASS_BAND_MARGIN_W = 30
# How long a device counts as having solar after it last reported some. At the
# upper bound a closed output also closes the reading this waits for.
PV_PASS_SEEN_S = 600
