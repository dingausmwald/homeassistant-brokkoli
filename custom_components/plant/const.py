"""Constants"""

from datetime import timedelta

from homeassistant.const import ATTR_ICON

DOMAIN = "plant"
DOMAIN_SENSOR = "sensor"
DOMAIN_PLANTBOOK = "seedfinder"
CYCLE_DOMAIN = "cycle"

REQUEST_TIMEOUT = 30

# ATTRs are used by machines
ATTR_BATTERY = "battery"
ATTR_BRIGHTNESS = "brightness"
ATTR_MOISTURE = "moisture"
ATTR_CONDUCTIVITY = "conductivity"
ATTR_ILLUMINANCE = "illuminance"
ATTR_HUMIDITY = "humidity"
ATTR_PPFD = "ppfd"
ATTR_MMOL = "mmol"
ATTR_MOL = "mol"
ATTR_DLI = "dli"
ATTR_WATER_CONSUMPTION = "water_consumption"
ATTR_FERTILIZER_CONSUMPTION = "fertilizer_consumption"
ATTR_POWER_CONSUMPTION = "power_consumption"
ATTR_PH = "ph"

# Device Classes
DEVICE_CLASS_PH = "ph"  # Eigene Device Class für pH

ATTR_TEMPERATURE = "temperature"
ATTR_PROBLEM = "problem"
ATTR_PROBLEMS = "problems"
ATTR_SENSORS = "sensors"
ATTR_SENSOR = "sensor"
ATTR_METERS = "meters"
ATTR_THRESHOLDS = "thresholds"
ATTR_ENTITY = "entity"
ATTR_SELECT = "select"
ATTR_OPTIONS = "options"
ATTR_PLANT = "plant"
ATTR_STRAIN = "strain"
ATTR_IMAGE = "image"
ATTR_SEARCH_FOR = "search_for"
ATTR_BREEDER = "breeder"
# The breeder term that actually resolved on seedfinder. Its URL slug is not
# the display name ("Skunk House" resolves, "Skunk House Genetics" 404s), and
# the response overwrites ATTR_BREEDER with the display name -- so keep the
# working term for later lookups.
ATTR_BREEDER_QUERY = "breeder_query"
ATTR_PID = "pid"

# Readings are used by humans
READING_BATTERY = "battery"
READING_TEMPERATURE = "temperature"
READING_MOISTURE = "soil moisture"
READING_CONDUCTIVITY = "conductivity"
READING_ILLUMINANCE = "illuminance"
READING_HUMIDITY = "air humidity"
READING_PPFD = "ppfd (mol)"
READING_MMOL = "mmol"
READING_MOL = "mol"
READING_DLI = "dli"
READING_MOISTURE_CONSUMPTION = "water consumption"
READING_FERTILIZER_CONSUMPTION = "fertilizer consumption"
READING_POWER_CONSUMPTION = "power consumption"
READING_PH = "soil pH"

ATTR_MAX_ILLUMINANCE_HISTORY = "max_illuminance"
ATTR_LIMITS = "limits"
ATTR_MIN = "min"
ATTR_MAX = "max"
ATTR_CURRENT = "current"

DEFAULT_MIN_BATTERY_LEVEL = 20
DEFAULT_MIN_TEMPERATURE = 10
DEFAULT_MAX_TEMPERATURE = 40
DEFAULT_MIN_MOISTURE = 20
DEFAULT_MAX_MOISTURE = 60
DEFAULT_MIN_CONDUCTIVITY = 500
DEFAULT_MAX_CONDUCTIVITY = 3000
DEFAULT_MIN_ILLUMINANCE = 0
DEFAULT_MAX_ILLUMINANCE = 100000
DEFAULT_MIN_HUMIDITY = 20
DEFAULT_MAX_HUMIDITY = 60
DEFAULT_MIN_MMOL = 2000
DEFAULT_MAX_MMOL = 20000
DEFAULT_MIN_MOL = 2
DEFAULT_MAX_MOL = 30
DEFAULT_MIN_DLI = 2
DEFAULT_MAX_DLI = 30

# Neue Konstanten für Water/Fertilizer Consumption
DEFAULT_MIN_WATER_CONSUMPTION = 0.1
DEFAULT_MAX_WATER_CONSUMPTION = 2.0
DEFAULT_MIN_FERTILIZER_CONSUMPTION = 0.1
DEFAULT_MAX_FERTILIZER_CONSUMPTION = 2.0
DEFAULT_MIN_POWER_CONSUMPTION = 0
DEFAULT_MAX_POWER_CONSUMPTION = 1000

# pH Defaults
DEFAULT_MIN_PH = 5.5
DEFAULT_MAX_PH = 7.5

DEFAULT_IMAGE_PATH = "/config/www/images/plants/"
DEFAULT_IMAGE_LOCAL_URL = "/local/images/plants/"

DATA_SOURCE = "data_source"
DATA_SOURCE_PLANTBOOK = "OpenPlantbook"
DATA_SOURCE_MANUAL = "Manual"
DATA_SOURCE_DEFAULT = "Default values"
DATA_UPDATED = "plant_data_updated"

UNIT_PPFD = "mol/s⋅m²"
UNIT_MICRO_PPFD = "μmol/s⋅m²"
UNIT_DLI = "mol/d⋅m²"
UNIT_MICRO_DLI = "μmol/d⋅m²"
UNIT_CONDUCTIVITY = "μS/cm"
# Fertilizer-Consumption (live + total) wird in mS/cm geführt, weil der
# akkumulierte Wert sonst schnell 5-6-stellige µS-Zahlen erreicht.
# 1 mS/cm = 1 EC. Live-Conductivity-Sensor bleibt in µS/cm.
UNIT_CONDUCTIVITY_MILLI = "mS/cm"
UNIT_VOLUME = "L"

FLOW_WRONG_PLANT = "wrong_plant"
FLOW_RIGHT_PLANT = "right_plant"
FLOW_ERROR_NOTFOUND = "opb_notfound"
FLOW_STRING_DESCRIPTION = "desc"

FLOW_PLANT_INFO = "plant_info"
FLOW_PLANT_SPECIES = "plant_species"
FLOW_PLANT_NAME = "plant_name"
FLOW_PLANT_IMAGE = "image_url"
FLOW_PLANT_LIMITS = "limits"

FLOW_SENSOR_TEMPERATURE = "temperature_sensor"
FLOW_SENSOR_MOISTURE = "moisture_sensor"
FLOW_SENSOR_CONDUCTIVITY = "conductivity_sensor"
FLOW_SENSOR_ILLUMINANCE = "illuminance_sensor"
FLOW_SENSOR_HUMIDITY = "humidity_sensor"
FLOW_SENSOR_POWER_CONSUMPTION = "power_consumption_sensor"
FLOW_SENSOR_PH = "ph_sensor"

# Readings taken by hand (pH strips, slurry tests) instead of by a probe. When
# set, the plant gets a number entity that is assigned as the source of the
# matching sensor, see number.PlantManualInput.
FLOW_MANUAL_PH = "manual_ph"
FLOW_MANUAL_CONDUCTIVITY = "manual_conductivity"

FLOW_TEMP_UNIT = "temperature_unit"
FLOW_ILLUMINANCE_TRIGGER = "illuminance_trigger"
FLOW_HUMIDITY_TRIGGER = "humidity_trigger"
FLOW_TEMPERATURE_TRIGGER = "temperature_trigger"
FLOW_DLI_TRIGGER = "dli_trigger"
FLOW_MOISTURE_TRIGGER = "moisture_trigger"
FLOW_CONDUCTIVITY_TRIGGER = "conductivity_trigger"
FLOW_WATER_CONSUMPTION_TRIGGER = "water_consumption_trigger"
FLOW_FERTILIZER_CONSUMPTION_TRIGGER = "fertilizer_consumption_trigger"
FLOW_POWER_CONSUMPTION_TRIGGER = "power_consumption_trigger"
FLOW_PH_TRIGGER = "ph_trigger"

FLOW_FORCE_SPECIES_UPDATE = "force_update"

ICON_CONDUCTIVITY = "mdi:spa-outline"
ICON_DLI = "mdi:counter"
ICON_HUMIDITY = "mdi:water-percent"
ICON_ILLUMINANCE = "mdi:brightness-6"
ICON_MOISTURE = "mdi:water"
ICON_PPFD = "mdi:white-balance-sunny"
ICON_TEMPERATURE = "mdi:thermometer"
ICON_WATER_CONSUMPTION = "mdi:water-pump"
ICON_FERTILIZER_CONSUMPTION = "mdi:chart-line-variant"
ICON_POWER_CONSUMPTION = "mdi:flash"
ICON_PH = "mdi:ph"

OPB_GET = "get"
OPB_SEARCH = "search"
OPB_SEARCH_RESULT = "search_result"
OPB_PID = "pid"
OPB_DISPLAY_PID = "display_pid"

# PPFD to DLI: /1000000 * 3600 to get from microseconds to hours
PPFD_DLI_FACTOR = 0.0036
# See https://www.apogeeinstruments.com/conversion-ppfd-to-lux/
# This equals normal sunlight
DEFAULT_LUX_TO_PPFD = 0.0185

# Pore water EC. The probe reads the EC of the pot as a whole -- water, coco and
# air -- and that reading falls as the pot dries although no salt leaves.
#
#     EC_pore = PORE_WATER_SCALE * EC_probe / (moisture/100) ** exponent
#
# Determined on the same probes:
# - Exponent: over 176 drying cycles the probe EC followed the moisture with an
#   ln-ln slope of 2.1 (nights 2.2, R2 per cycle 0.86-0.96). With it the pore
#   value stays flat through a cycle, unless the plant concentrates or depletes
#   the solution while drinking -- which is what the value is there to show.
# - Scale: after three days of flushing with 1640 uS/cm, three probes in
#   different pots agreed within 3 % at about 600 right after watering.
# - The moisture divided by is the normalised reading without the EC
#   correction: normalising leaves the wet/dry ratio alone, the correction
#   shifts it.
ATTR_CONDUCTIVITY_MODE = "conductivity_mode"
CONDUCTIVITY_MODE_BULK = "bulk"
CONDUCTIVITY_MODE_PORE_WATER = "pore_water"
DEFAULT_CONDUCTIVITY_MODE = CONDUCTIVITY_MODE_BULK
DEFAULT_PORE_EXPONENT = 2.0
PORE_WATER_SCALE = 2.7
# The published pore water value is a trailing median over this window.
# The water reaches the probe before the dissolved salts do: after a shot the
# moisture channel is up within three minutes while the EC channel sits still
# for another four and then jumps (one measured shot: moisture 44 -> 63.5 with
# the EC flat at 158, then 158 -> 306 in two minutes). Dividing one by the
# other in that window throws the estimate off by 15 % upwards and 2 % down,
# median over eight probes. A 30 min median leaves 3 % and 7 %, and costs
# nothing in the settled part of a cycle, where the variation stays at 2-3 %.
# Shifting the moisture back in time instead makes it worse, because the EC
# does not lag at the onset -- it overshoots at once and decays more slowly.
PORE_SMOOTH_WINDOW_MINUTES = 30

# Finding field capacity from the irrigation itself, rather than from a
# percentile over everything the window holds.
#
# Every shot that runs to drain leaves the same signature in the raw reading: a
# rise within a few minutes, a peak while the solution still flows past the
# probe, and a fall back as the excess drains. Measured on eight probes over
# 356 waterings, the peak sits 0.6 to 1.4 minutes from the valve closing, and
# the fall back from it is 5 to 11 raw points. The pot is at field capacity
# once that has settled, 80 to 120 minutes later.
#
# Taking the percentile over the settled readings of the last few waterings,
# instead of over the whole window, keeps the statistic as steady as before
# (standard deviation 0.7 to 9.0 raw points against 0.9 to 9.1) while following
# a step change four times faster: after a flush drops the reading by 10 raw
# points, it has taken over 80 to 100 % of that within 24 hours, where the
# window percentile needs 48. That matters because the published value reads
# low until the reference has followed, and an automatic irrigation driven by
# it then waters more, which keeps the pot full and the reading low.
#
# The reference comes from the last watering alone. Pooling several was measured
# as well and gained nothing: standard deviation 0.7 to 9.0 raw points against
# 0.6 to 8.8 for the single event, at the same speed. One watering leaves 13 to 37 readings
# in the settling window, which is enough for a percentile; the probes do not
# report every minute, so the count varies. The most recent watering whose
# settling window has passed and holds at least PEAK_MIN_SAMPLES readings is
# used -- the one just gone has not settled yet.
#
# There is no second path. Falling back to a percentile over everything would
# be invisible from the outside, could quietly become the only path if detection
# stopped working, and would answer with a different number than the one the
# plant is scaled by the rest of the time.
#
# Detection runs on the readings as they arrive, over PEAK_BUFFER_MINUTES held
# in memory -- long enough for a peak plus its settling window. Nothing is read
# back from the recorder: an existing plant restores its reference across a
# restart, and a plant that was just created has no past worth searching.
#
# The first reference is the highest reading of the plant's first
# PEAK_SEED_MINUTES, so there is a scale from the start. It is provisional and
# only as good as the pot's state at that moment -- potted moist, it reads 100 %
# at once -- and the first watering replaces it with a measured one.
PEAK_RISE = 3.0          # raw points, within PEAK_RISE_WINDOW, to call it a watering
PEAK_RISE_WINDOW = 15    # minutes
PEAK_FALL = 2.0          # raw points the reading drops back from the peak
PEAK_SETTLE_FROM = 80    # minutes after the peak, where field capacity is read
PEAK_SETTLE_TO = 120
PEAK_MIN_SAMPLES = 8     # below this no reference is taken from the event
PEAK_BUFFER_MINUTES = 150  # readings kept in memory: peak plus settling window
PEAK_SEED_MINUTES = 5    # first reference: the highest reading of these minutes

SERVICE_REPLACE_SENSOR = "replace_sensor"
SERVICE_REMOVE_PLANT = "remove_plant"
SERVICE_REMOVE_CYCLE = "remove_cycle"
SERVICE_MOVE_TO_AREA = "move_to_area"
SERVICE_EXPORT_PLANTS = "export_plants"
SERVICE_IMPORT_PLANTS = "import_plants"

STATE_LOW = "Low"
STATE_HIGH = "High"
STATE_DLI_LOW = "Previous DLI Low"
STATE_DLI_HIGH = "Previous DLI High"

# How long, after startup, restored entity values are held while the source
# sensor has not yet delivered a live reading. Bounds the restore window so a
# source that never recovers (e.g. a dead sensor) stops masking a stale value.
# Sized well above typical BLE broadcast gaps: gives ample margin while still
# failing over to the real (unavailable) state promptly for a genuinely dead
# sensor.
RESTORE_GRACE_PERIOD = timedelta(minutes=10)

# Hysteresis: fraction of the crossed threshold (min or max) that the value
# must clear by before a problem state is removed. Prevents flapping when a
# sensor value oscillates near a threshold. Relative to the threshold itself
# (not the max-min span) so wide-range sensors with a small minimum don't get
# an over-inflated low-side margin.
HYSTERESIS_FRACTION = 0.05

CONF_MIN_BATTERY_LEVEL = f"min_{ATTR_BATTERY}"
CONF_MIN_TEMPERATURE = f"min_{ATTR_TEMPERATURE}"
CONF_MAX_TEMPERATURE = f"max_{ATTR_TEMPERATURE}"
CONF_MIN_MOISTURE = f"min_{ATTR_MOISTURE}"
CONF_MAX_MOISTURE = f"max_{ATTR_MOISTURE}"
CONF_MIN_CONDUCTIVITY = f"min_{ATTR_CONDUCTIVITY}"
CONF_MAX_CONDUCTIVITY = f"max_{ATTR_CONDUCTIVITY}"
CONF_MIN_ILLUMINANCE = f"min_{ATTR_ILLUMINANCE}"
CONF_MAX_ILLUMINANCE = f"max_{ATTR_ILLUMINANCE}"
CONF_MIN_HUMIDITY = f"min_{ATTR_HUMIDITY}"
CONF_MAX_HUMIDITY = f"max_{ATTR_HUMIDITY}"
CONF_MIN_MMOL = f"min_{ATTR_MMOL}"
CONF_MAX_MMOL = f"max_{ATTR_MMOL}"
CONF_MIN_MOL = f"min_{ATTR_MOL}"
CONF_MAX_MOL = f"max_{ATTR_MOL}"
CONF_MIN_DLI = f"min_{ATTR_DLI}"
CONF_MAX_DLI = f"max_{ATTR_DLI}"

CONF_MIN_WATER_CONSUMPTION = f"min_{ATTR_WATER_CONSUMPTION}"
CONF_MAX_WATER_CONSUMPTION = f"max_{ATTR_WATER_CONSUMPTION}"
CONF_MIN_FERTILIZER_CONSUMPTION = f"min_{ATTR_FERTILIZER_CONSUMPTION}"
CONF_MAX_FERTILIZER_CONSUMPTION = f"max_{ATTR_FERTILIZER_CONSUMPTION}"
CONF_MIN_POWER_CONSUMPTION = f"min_{ATTR_POWER_CONSUMPTION}"
CONF_MAX_POWER_CONSUMPTION = f"max_{ATTR_POWER_CONSUMPTION}"
CONF_MIN_PH = f"min_{ATTR_PH}"
CONF_MAX_PH = f"max_{ATTR_PH}"

CONF_MIN_BRIGHTNESS = "min_brightness"  # DEPRECATED. Only used for config migration
CONF_MAX_BRIGHTNESS = "max_brightness"  # DEPRECATED. Only used for config migration

CONF_CHECK_DAYS = "check_days"
CONF_STRAIN = "strain"
CONF_IMAGE = "entity_picture"

CONF_PLANTBOOK = "openplantbook"
CONF_PLANTBOOK_MAPPING = {
    CONF_MIN_TEMPERATURE: "min_temp",
    CONF_MAX_TEMPERATURE: "max_temp",
    CONF_MIN_MOISTURE: "min_soil_moist",
    CONF_MAX_MOISTURE: "max_soil_moist",
    CONF_MIN_ILLUMINANCE: "min_light_lux",
    CONF_MAX_ILLUMINANCE: "max_light_lux",
    CONF_MIN_CONDUCTIVITY: "min_soil_ec",
    CONF_MAX_CONDUCTIVITY: "max_soil_ec",
    CONF_MIN_HUMIDITY: "min_env_humid",
    CONF_MAX_HUMIDITY: "max_env_humid",
    CONF_MIN_MMOL: "min_light_mmol",
    CONF_MAX_MMOL: "max_light_mmol",
    CONF_MIN_POWER_CONSUMPTION: "min_power_consumption",
    CONF_MAX_POWER_CONSUMPTION: "max_power_consumption",
    # Neue Mappings für Water/Fertilizer Consumption
    CONF_MIN_WATER_CONSUMPTION: "min_water_consumption",
    CONF_MAX_WATER_CONSUMPTION: "max_water_consumption",
    CONF_MIN_FERTILIZER_CONSUMPTION: "min_fertilizer_consumption",
    CONF_MAX_FERTILIZER_CONSUMPTION: "max_fertilizer_consumption",
}

# Growth phases
GROWTH_PHASE_SEEDS = "seeds"
GROWTH_PHASE_GERMINATION = "germination"
GROWTH_PHASE_ROOTING = "rooting"
GROWTH_PHASE_GROWING = "growing"
GROWTH_PHASE_FLOWERING = "flowering"
GROWTH_PHASE_HARVESTED = "harvested"
GROWTH_PHASE_REMOVED = "removed"
DEFAULT_GROWTH_PHASE = GROWTH_PHASE_ROOTING

GROWTH_PHASES = [
    GROWTH_PHASE_SEEDS,
    GROWTH_PHASE_GERMINATION,
    GROWTH_PHASE_ROOTING,
    GROWTH_PHASE_GROWING,
    GROWTH_PHASE_FLOWERING,
    GROWTH_PHASE_HARVESTED,
    GROWTH_PHASE_REMOVED,    # Ans Ende verschoben
]

ATTR_FLOWERING_DURATION = "flowering_duration"
ATTR_ORIGINAL_FLOWERING_DURATION = "original_flowering_duration"  # Neue Konstante für die Original-Blütezeit aus OpenPlantbook

# Neue Konstanten für zusätzliche Pflanzeneigenschaften
ATTR_WEBSITE = "website"
ATTR_INFOTEXT1 = "infotext1"
ATTR_INFOTEXT2 = "infotext2" 
ATTR_EFFECTS = "effects"
ATTR_SMELL = "smell"
ATTR_TASTE = "taste"
ATTR_LINEAGE = "lineage"
ATTR_TYPE = "type"  # Replaces "sorte" for consistency

# Benutzerdefinierte Pflanzenattribute
ATTR_PHENOTYPE = "phenotype"
ATTR_HUNGER = "hunger"
ATTR_GROWTH_STRETCH = "growth_stretch"
ATTR_FLOWER_STRETCH = "flower_stretch"
ATTR_MOLD_RESISTANCE = "mold_resistance"
ATTR_DIFFICULTY = "difficulty"
ATTR_YIELD = "yield"
ATTR_NOTES = "notes"
ATTR_IMAGES = "images"  # Neues Attribut für Bilderliste

# Neue Konstante für den Plant-Erstellungsstatus
ATTR_IS_NEW_PLANT = "is_new_plant"

SERVICE_CREATE_PLANT = "create_plant"

# Neue Konstanten für Device Types
DEVICE_TYPE_PLANT = "plant"
DEVICE_TYPE_CYCLE = "cycle"
DEVICE_TYPE_CONFIG = "config"  # Neuer Gerätetyp für Konfiguration
ATTR_DEVICE_TYPE = "device_type"

DEVICE_TYPES = [
    DEVICE_TYPE_PLANT,
    DEVICE_TYPE_CYCLE
]  # Config wird nicht in der Auswahl angezeigt

# Icons für Device Types
ICON_DEVICE_PLANT = "mdi:flower-outline"
ICON_DEVICE_CYCLE = "mdi:grass"
ICON_DEVICE_CONFIG = "mdi:cog"  # Icon für Konfiguration

SERVICE_MOVE_TO_CYCLE = "move_to_cycle"

SERVICE_CREATE_CYCLE = "create_cycle"

# Aggregation Methoden
AGGREGATION_MEDIAN = "median"
AGGREGATION_MEAN = "mean"
AGGREGATION_MIN = "min"
AGGREGATION_MAX = "max"
AGGREGATION_ORIGINAL = "original"  # Neue Methode für DLI/PPFD Berechnungen

AGGREGATION_METHODS = [
    AGGREGATION_MEDIAN,
    AGGREGATION_MEAN, 
    AGGREGATION_MIN,
    AGGREGATION_MAX
]

# Erweiterte Methoden für DLI/PPFD
AGGREGATION_METHODS_EXTENDED = [
    AGGREGATION_ORIGINAL,  # Original zuerst, da dies der Standardwert sein soll
    AGGREGATION_MEDIAN,
    AGGREGATION_MEAN, 
    AGGREGATION_MIN,
    AGGREGATION_MAX
]

# Default Aggregationen pro Sensor-Typ
DEFAULT_AGGREGATIONS = {
    'temperature': AGGREGATION_MEAN,
    'moisture': AGGREGATION_MEDIAN,
    'conductivity': AGGREGATION_MEDIAN,
    'illuminance': AGGREGATION_MEAN,
    'humidity': AGGREGATION_MEAN,
    'ppfd': AGGREGATION_ORIGINAL,
    'dli': AGGREGATION_ORIGINAL,
    'total_integral': AGGREGATION_ORIGINAL,
    'moisture_consumption': AGGREGATION_ORIGINAL,
    'fertilizer_consumption': AGGREGATION_ORIGINAL,
    'total_water_consumption': AGGREGATION_ORIGINAL,
    'total_fertilizer_consumption': AGGREGATION_ORIGINAL,
    'power_consumption': AGGREGATION_MEAN,
    'total_power_consumption': AGGREGATION_ORIGINAL,
    'health': AGGREGATION_MEAN,  # Hinzugefügt für Health Helper
    'ph': AGGREGATION_MEDIAN,  # Neue Default-Aggregation für pH
}

# Config Flow Keys
CONF_AGGREGATION = "aggregation"

# Neue Konstanten für Sensor-Normalisierung
ATTR_NORMALIZE_MOISTURE = "normalize_moisture"
ATTR_NORMALIZE_PERCENTILE = "normalize_percentile"
DEFAULT_NORMALIZE_PERCENTILE = 95

# Moisture smoothing. Not a setting: the smoothed reading is offered alongside
# the published one and only the consumption calculation uses it, so there is
# nothing to weigh up -- without it that calculation counts probe quantisation
# as water. Fifteen minutes removes the jitter of every probe measured so far
# while still tracking a dry-down of a few percent per hour.
SMOOTH_WINDOW_MINUTES = 15
MIN_SMOOTH_SAMPLES = 3  # darunter wird der Rohwert durchgereicht

# Füge die neue Service-Konstante hinzu
SERVICE_CLONE_PLANT = "clone_plant"

# Neue Konstante für Topfgröße
ATTR_POT_SIZE = "pot_size"
DEFAULT_POT_SIZE = 0.4  # 0,4 Liter als Standardwert

# Neue Konstante für Wasserkapazität
ATTR_WATER_CAPACITY = "water_capacity"
DEFAULT_WATER_CAPACITY = 50  # 50% als Standardwert

# Neue Konstanten für Default-Werte
CONF_DEFAULT_MAX_MOISTURE = "default_max_moisture"
CONF_DEFAULT_MIN_MOISTURE = "default_min_moisture"
CONF_DEFAULT_MAX_ILLUMINANCE = "default_max_illuminance"
CONF_DEFAULT_MIN_ILLUMINANCE = "default_min_illuminance"
CONF_DEFAULT_MAX_DLI = "default_max_dli"
CONF_DEFAULT_MIN_DLI = "default_min_dli"
CONF_DEFAULT_MAX_TEMPERATURE = "default_max_temperature"
CONF_DEFAULT_MIN_TEMPERATURE = "default_min_temperature"
CONF_DEFAULT_MAX_CONDUCTIVITY = "default_max_conductivity"
CONF_DEFAULT_MIN_CONDUCTIVITY = "default_min_conductivity"
CONF_DEFAULT_MAX_HUMIDITY = "default_max_humidity"
CONF_DEFAULT_MIN_HUMIDITY = "default_min_humidity"

# Neue Default-Konstanten für Water/Fertilizer Consumption
CONF_DEFAULT_MIN_WATER_CONSUMPTION = "default_min_water_consumption"
CONF_DEFAULT_MAX_WATER_CONSUMPTION = "default_max_water_consumption"
CONF_DEFAULT_MIN_FERTILIZER_CONSUMPTION = "default_min_fertilizer_consumption"
CONF_DEFAULT_MAX_FERTILIZER_CONSUMPTION = "default_max_fertilizer_consumption"
CONF_DEFAULT_MIN_POWER_CONSUMPTION = "default_min_power_consumption"
CONF_DEFAULT_MAX_POWER_CONSUMPTION = "default_max_power_consumption"
CONF_DEFAULT_MAX_PH = "default_max_ph"  # Neue Konstanten für pH
CONF_DEFAULT_MIN_PH = "default_min_ph"
CONF_DEFAULT_PORE_EXPONENT = "default_pore_exponent"
CONF_DEFAULT_LUX_TO_PPFD = "default_lux_to_ppfd"

# Defaults for the problem triggers, configurable on the configuration node
CONF_DEFAULT_ILLUMINANCE_TRIGGER = "default_illuminance_trigger"
CONF_DEFAULT_HUMIDITY_TRIGGER = "default_humidity_trigger"
CONF_DEFAULT_TEMPERATURE_TRIGGER = "default_temperature_trigger"
CONF_DEFAULT_DLI_TRIGGER = "default_dli_trigger"
CONF_DEFAULT_MOISTURE_TRIGGER = "default_moisture_trigger"
CONF_DEFAULT_CONDUCTIVITY_TRIGGER = "default_conductivity_trigger"
CONF_DEFAULT_WATER_CONSUMPTION_TRIGGER = "default_water_consumption_trigger"
CONF_DEFAULT_FERTILIZER_CONSUMPTION_TRIGGER = "default_fertilizer_consumption_trigger"
CONF_DEFAULT_POWER_CONSUMPTION_TRIGGER = "default_power_consumption_trigger"
CONF_DEFAULT_PH_TRIGGER = "default_ph_trigger"

ATTR_WATER_CONSUMPTION = "water_consumption"
ATTR_FERTILIZER_CONSUMPTION = "fertilizer_consumption"
ATTR_POWER_CONSUMPTION = "power_consumption"

DEFAULT_KWH_PRICE = 0.3684  # Default kWh Preis in Euro
ATTR_KWH_PRICE = "kwh_price"  # Attribut für den kWh Preis
READING_ENERGY_COST = "energy cost"  # Lesbarer Name für Energiekosten
ICON_ENERGY_COST = "mdi:currency-eur"  # Icon für Energiekosten

# Neue Konstanten für Bild-Download
SERVICE_ADD_IMAGE = "add_image"
FLOW_DOWNLOAD_PATH = "download_path"

# Treatment Options
TREATMENT_NONE = ""
TREATMENT_CUT = "cut"
TREATMENT_SUPER_CROPPING = "super cropping"
TREATMENT_TOPPING = "topping"
TREATMENT_LOLLIPOP = "lollipop"
TREATMENT_FIM = "fim"
TREATMENT_RIB = "rib"
TREATMENT_SPRAY_PEST = "spray pest"
TREATMENT_SPRAY_WATER = "spray water"

TREATMENT_OPTIONS = [
    TREATMENT_CUT,
    TREATMENT_SUPER_CROPPING,
    TREATMENT_TOPPING,
    TREATMENT_LOLLIPOP,
    TREATMENT_FIM,
    TREATMENT_RIB,
    TREATMENT_SPRAY_PEST,
    TREATMENT_SPRAY_WATER,
]

# Health Rating Constants
HEALTH_MIN_VALUE = 0
HEALTH_MAX_VALUE = 5
HEALTH_STEP = 0.5
HEALTH_DEFAULT = HEALTH_MAX_VALUE  # Volle Punktzahl als Standard
CONF_DEFAULT_HEALTH = "default_health"  # Für Config Node

# Neue Konstanten für die Positionierung von Pflanzen
ATTR_POSITION_X = "position_x"
ATTR_POSITION_Y = "position_y"
SERVICE_CHANGE_POSITION = "change_position"
ATTR_POSITION_HISTORY = "position_history"
