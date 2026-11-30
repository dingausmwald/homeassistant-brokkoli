"""Meter entities for the plant integration"""

from __future__ import annotations

from bisect import bisect_right
from dataclasses import dataclass
from datetime import datetime, timedelta
import inspect
import logging
import math
import random
from statistics import median, median_low, quantiles
from typing import Any

from homeassistant.components.integration.const import METHOD_TRAPEZOIDAL
from homeassistant.helpers.device_registry import DeviceInfo
from homeassistant.components.integration.sensor import IntegrationSensor
from homeassistant.components.sensor import (
    RestoreSensor,
    SensorDeviceClass,
    SensorEntity,
    SensorExtraStoredData,
    SensorStateClass,
)
from homeassistant.components.statistics.sensor import StatisticsSensor
from homeassistant.components.utility_meter.const import DAILY
from homeassistant.components.utility_meter.sensor import UtilityMeterSensor
from homeassistant.config_entries import ConfigEntry
from homeassistant.const import (
    ATTR_ICON,
    ATTR_NAME,
    ATTR_UNIT_OF_MEASUREMENT,
    LIGHT_LUX,
    PERCENTAGE,
    STATE_UNAVAILABLE,
    STATE_UNKNOWN,
    STATE_OK,
    STATE_PROBLEM,
    UnitOfConductivity,
    UnitOfTemperature,
    UnitOfTime,
    Platform,
)
from homeassistant.core import CALLBACK_TYPE, HomeAssistant, callback
from homeassistant.helpers.dispatcher import async_dispatcher_connect
from homeassistant.helpers.entity import (
    Entity,
    EntityCategory,
    async_generate_entity_id,
)
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from homeassistant.helpers.event import async_track_state_change_event, async_call_later
from homeassistant.util import dt as dt_util

from . import SETUP_DUMMY_SENSORS
from .const import (
    ATTR_CONDUCTIVITY,
    ATTR_DLI,
    ATTR_MOISTURE,
    ATTR_PLANT,
    ATTR_SENSORS,
    ATTR_PH,
    DATA_UPDATED,
    DEFAULT_LUX_TO_PPFD,
    ATTR_CONDUCTIVITY_MODE,
    CONDUCTIVITY_MODE_BULK,
    CONDUCTIVITY_MODE_PORE_WATER,
    DEFAULT_CONDUCTIVITY_MODE,
    DEFAULT_PORE_EXPONENT,
    PORE_WATER_SCALE,
    PORE_SMOOTH_WINDOW_MINUTES,
    DOMAIN,
    DOMAIN_SENSOR,
    FLOW_PLANT_INFO,
    FLOW_SENSOR_CONDUCTIVITY,
    FLOW_SENSOR_HUMIDITY,
    FLOW_SENSOR_ILLUMINANCE,
    FLOW_SENSOR_MOISTURE,
    FLOW_SENSOR_TEMPERATURE,
    FLOW_SENSOR_POWER_CONSUMPTION,
    FLOW_SENSOR_PH,
    ICON_CONDUCTIVITY,
    ICON_DLI,
    ICON_HUMIDITY,
    ICON_ILLUMINANCE,
    ICON_MOISTURE,
    ICON_PPFD,
    ICON_TEMPERATURE,
    ICON_POWER_CONSUMPTION,
    ICON_PH,
    READING_CONDUCTIVITY,
    READING_DLI,
    READING_HUMIDITY,
    READING_ILLUMINANCE,
    READING_MOISTURE,
    READING_PPFD,
    READING_TEMPERATURE,
    READING_POWER_CONSUMPTION,
    READING_PH,
    UNIT_CONDUCTIVITY,
    UNIT_CONDUCTIVITY_MILLI,
    UNIT_DLI,
    UNIT_PPFD,
    DEVICE_TYPE_CYCLE,
    DEFAULT_AGGREGATIONS,
    ATTR_IS_NEW_PLANT,
    ATTR_NORMALIZE_MOISTURE,
    ATTR_NORMALIZE_PERCENTILE,
    MIN_SMOOTH_SAMPLES,
    PEAK_RISE,
    PEAK_RISE_WINDOW,
    PEAK_FALL,
    PEAK_SETTLE_FROM,
    PEAK_SETTLE_TO,
    PEAK_MIN_SAMPLES,
    PEAK_BUFFER_MINUTES,
    PEAK_SEED_MINUTES,
    SMOOTH_WINDOW_MINUTES,
    DEFAULT_NORMALIZE_PERCENTILE,
    ICON_WATER_CONSUMPTION,
    UNIT_VOLUME,
    READING_MOISTURE_CONSUMPTION,
    READING_FERTILIZER_CONSUMPTION,
    ICON_FERTILIZER_CONSUMPTION,
    ATTR_KWH_PRICE,
    DEFAULT_KWH_PRICE,
    READING_ENERGY_COST,
    ICON_ENERGY_COST,
    DEVICE_CLASS_PH,  # Importiere unsere eigene Device Class
)

_LOGGER = logging.getLogger(__name__)


def _init_accepts_hass(cls: type) -> bool:
    """Nimmt cls.__init__ noch ein hass-Argument entgegen?

    HA 2026.8 (Core-PRs #177596/#177597/#177603, "Do not set a device on YAML
    integration / statistics / utility_meter entities") hat das führende
    hass-Argument aus IntegrationSensor/StatisticsSensor/UtilityMeterSensor
    entfernt. Wir übergeben hass deshalb nur noch auf HA < 2026.8; neuere Kerne
    bekommen ihr Gerät weiterhin über die device_info-Property der Subklasse.
    """
    return "hass" in inspect.signature(cls.__init__).parameters


_INTEGRATION_SENSOR_ACCEPTS_HASS = _init_accepts_hass(IntegrationSensor)
# HA 2026.11 made device_class a required keyword of IntegrationSensor. None is
# what the core passes when no device class is configured: the sensor then
# derives it from its source, as it did before.
_INTEGRATION_SENSOR_TAKES_DEVICE_CLASS = (
    "device_class" in inspect.signature(IntegrationSensor.__init__).parameters
)
_STATISTICS_SENSOR_ACCEPTS_HASS = _init_accepts_hass(StatisticsSensor)


@dataclass
class PlantHistoryExtraStoredData(SensorExtraStoredData):
    """Restore-Daten eines Sensors samt seinem 24-Stunden-Fenster.

    SensorExtraStoredData bringt native_value und Einheit mit; hier kommt die
    Messreihe dazu, die die Verbrauchs- und DLI-Sensoren zum Weiterrechnen nach
    einem Neustart brauchen.
    """

    history: list | None = None

    def as_dict(self) -> dict:
        daten = super().as_dict()
        daten["history"] = self.history or []
        return daten

    @classmethod
    def from_dict(cls, restored: dict) -> PlantHistoryExtraStoredData | None:
        basis = SensorExtraStoredData.from_dict(restored)
        if basis is None:
            return None
        return cls(
            basis.native_value,
            basis.native_unit_of_measurement,
            restored.get("history") or [],
        )


@dataclass
class MoistureReferenceExtraStoredData(SensorExtraStoredData):
    """Restore-Daten des Feuchtesensors samt seiner Feldkapazitaets-Referenz.

    Die Referenz wird nicht mehr aus der Historie nachgerechnet, sondern im
    Betrieb aus den Gießvorgaengen gewonnen. Ohne sie hier mitzunehmen stuende
    eine Pflanze nach jedem Neustart ohne Massstab da.
    """

    max_moisture_raw: float | None = None

    def as_dict(self) -> dict:
        daten = super().as_dict()
        daten["max_moisture_raw"] = self.max_moisture_raw
        return daten

    @classmethod
    def from_dict(cls, restored: dict) -> MoistureReferenceExtraStoredData | None:
        basis = SensorExtraStoredData.from_dict(restored)
        if basis is None:
            return None
        return cls(
            basis.native_value,
            basis.native_unit_of_measurement,
            restored.get("max_moisture_raw"),
        )
async def async_setup_entry(
    hass: HomeAssistant, entry: ConfigEntry, async_add_entities: AddEntitiesCallback
):
    """Set up Plant Sensors from a config entry."""
    plant = hass.data[DOMAIN][entry.entry_id][ATTR_PLANT]

    # Erstelle die Standard-Sensoren für Plants
    if plant.device_type != DEVICE_TYPE_CYCLE:
        # Standard Sensoren erstellen
        pcurb = PlantCurrentIlluminance(hass, entry, plant)
        pcurc = PlantCurrentConductivity(hass, entry, plant)
        pcurm = PlantCurrentMoisture(hass, entry, plant)
        pcurt = PlantCurrentTemperature(hass, entry, plant)
        pcurh = PlantCurrentHumidity(hass, entry, plant)
        pcurph = PlantCurrentPh(hass, entry, plant)  # Neuer pH Sensor
        
        plant_sensors = [pcurb, pcurc, pcurm, pcurt, pcurh, pcurph]  # pH Sensor hinzugefügt
        
        # Erst die Entities zu HA hinzufügen
        async_add_entities(plant_sensors)
        # Own list for hass.data: entity_platform keeps the list we hand it
        # (`entities = new_entities if type(new_entities) is list else
        # list(new_entities)`) and iterates it later, in a task that suspends
        # on every entity. Appending to that same list afterwards -- the total
        # power sensor further down does -- puts an already-added entity back
        # into the still-running batch, and HA raises "cannot be added a second
        # time to an entity platform".
        hass.data[DOMAIN][entry.entry_id][ATTR_SENSORS] = list(plant_sensors)
        
        # Dann die Sensoren der Plant hinzufügen
        plant.add_sensors(
            temperature=pcurt,
            moisture=pcurm,
            conductivity=pcurc,
            illuminance=pcurb,
            humidity=pcurh,
            power_consumption=None,  # Wird später gesetzt
            ph=pcurph,  # pH Sensor hinzugefügt
        )

        # Jetzt erst die externen Sensoren zuweisen
        if entry.data[FLOW_PLANT_INFO].get(FLOW_SENSOR_ILLUMINANCE):
            pcurb.replace_external_sensor(entry.data[FLOW_PLANT_INFO][FLOW_SENSOR_ILLUMINANCE])
        if entry.data[FLOW_PLANT_INFO].get(FLOW_SENSOR_CONDUCTIVITY):
            pcurc.replace_external_sensor(entry.data[FLOW_PLANT_INFO][FLOW_SENSOR_CONDUCTIVITY])
        if entry.data[FLOW_PLANT_INFO].get(FLOW_SENSOR_MOISTURE):
            pcurm.replace_external_sensor(entry.data[FLOW_PLANT_INFO][FLOW_SENSOR_MOISTURE])
        if entry.data[FLOW_PLANT_INFO].get(FLOW_SENSOR_TEMPERATURE):
            pcurt.replace_external_sensor(entry.data[FLOW_PLANT_INFO][FLOW_SENSOR_TEMPERATURE])
        if entry.data[FLOW_PLANT_INFO].get(FLOW_SENSOR_HUMIDITY):
            pcurh.replace_external_sensor(entry.data[FLOW_PLANT_INFO][FLOW_SENSOR_HUMIDITY])
        if entry.data[FLOW_PLANT_INFO].get(FLOW_SENSOR_PH):  # pH Sensor zuweisen
            pcurph.replace_external_sensor(entry.data[FLOW_PLANT_INFO][FLOW_SENSOR_PH])

        # PPFD und DLI für Plants
        pcurppfd = PlantCurrentPpfd(hass, entry, plant)
        async_add_entities([pcurppfd])

        pintegral = PlantTotalLightIntegral(hass, entry, pcurppfd, plant)
        async_add_entities([pintegral], update_before_add=True)

        # Consumption Sensoren erstellen
        moisture_consumption = None
        total_water_consumption = None  # Initialisiere Total Water
        fertilizer_consumption = None
        total_fertilizer_consumption = None  # Initialisiere Total Fertilizer

        if plant.sensor_moisture:
            moisture_consumption = PlantCurrentMoistureConsumption(
                hass,
                entry,
                plant,
            )
            async_add_entities([moisture_consumption])

            # Total Water Consumption hinzufügen
            total_water_consumption = PlantTotalWaterConsumption(
                hass,
                entry,
                plant,
            )
            async_add_entities([total_water_consumption])

        if plant.sensor_conductivity:
            fertilizer_consumption = PlantCurrentFertilizerConsumption(
                hass,
                entry,
                plant,
            )
            async_add_entities([fertilizer_consumption])

            # Total Fertilizer Consumption hinzufügen
            total_fertilizer_consumption = PlantTotalFertilizerConsumption(
                hass,
                entry,
                plant,
            )
            async_add_entities([total_fertilizer_consumption])

        # Jetzt können wir add_calculations aufrufen
        plant.add_calculations(pcurppfd, pintegral, moisture_consumption, fertilizer_consumption)
        # Füge die Total Consumption Sensoren hinzu
        plant.total_water_consumption = total_water_consumption
        plant.total_fertilizer_consumption = total_fertilizer_consumption

        pdli = PlantDailyLightIntegral(hass, entry, pintegral, plant)
        async_add_entities(new_entities=[pdli], update_before_add=True)

        plant.add_dli(dli=pdli)
        
        # Füge zuerst den Total Power Consumption Sensor hinzu
        if plant.device_type != DEVICE_TYPE_CYCLE:
            total_power_consumption = PlantTotalPowerConsumption(hass, entry, plant)
            async_add_entities([total_power_consumption])
            
            # Weise den externen Sensor zu
            if entry.data[FLOW_PLANT_INFO].get(FLOW_SENSOR_POWER_CONSUMPTION):
                total_power_consumption.replace_external_sensor(entry.data[FLOW_PLANT_INFO][FLOW_SENSOR_POWER_CONSUMPTION])
            
            # Dann erst den Current Power Consumption Sensor erstellen
            pcurp = PlantCurrentPowerConsumption(hass, entry, plant)
            async_add_entities([pcurp])
            
            # Jetzt können wir beide Sensoren der Plant hinzufügen
            plant.add_power_consumption_sensors(
                current=pcurp,
                total=total_power_consumption
            )

            # Der Total-Power-Sensor ist der einzige Verbrauchs-Meter mit einem
            # externen Quell-Sensor (PlantCurrentPowerConsumption rechnet nur
            # daraus ab). Er muss deshalb mit in ATTR_SENSORS, sonst findet ihn
            # der replace_sensor-Service nicht, lehnt ihn als "non-plant entity"
            # ab und jede Zuweisung einer Stromverbrauchs-Quelle schlägt still
            # fehl — nur bei diesem einen Sensortyp.
            hass.data[DOMAIN][entry.entry_id].setdefault(ATTR_SENSORS, []).append(
                total_power_consumption
            )

    # Erstelle die Median-Sensoren für Cycles
    if plant.device_type == DEVICE_TYPE_CYCLE:
        cycle_sensors = []
        
        # Erstelle die Basis-Sensoren
        for sensor_type in ["temperature", "moisture", "conductivity", "illuminance", "humidity", "ph"]:
            sensor = CycleMedianSensor(hass, entry, plant, sensor_type)
            cycle_sensors.append(sensor)
            
        # Erstelle die berechneten Sensoren
        for sensor_type in [
            "ppfd", 
            "dli", 
            "total_integral", 
            "moisture_consumption",
            "total_water_consumption",  # Füge Total Water hinzu
            "fertilizer_consumption",
            "total_fertilizer_consumption",  # Füge Total Fertilizer hinzu
            "power_consumption",
            "total_power_consumption"  # Füge Total Power hinzu
        ]:
            sensor = CycleMedianSensor(hass, entry, plant, sensor_type)
            cycle_sensors.append(sensor)
        
        # Füge alle Sensoren zu Home Assistant hinzu
        async_add_entities(cycle_sensors)
        
        # Füge die Sensoren der Plant hinzu
        plant.add_sensors(
            temperature=cycle_sensors[0],
            moisture=cycle_sensors[1],
            conductivity=cycle_sensors[2],
            illuminance=cycle_sensors[3],
            humidity=cycle_sensors[4],
            power_consumption=cycle_sensors[13],  # Aktualisiere Index für Power Consumption (eins mehr wegen pH)
            ph=cycle_sensors[5],  # pH-Sensor hinzugefügt
        )
        
        # Füge die berechneten Sensoren hinzu
        plant.add_calculations(
            ppfd=cycle_sensors[6],
            total_integral=cycle_sensors[8],
            moisture_consumption=cycle_sensors[9],
            fertilizer_consumption=cycle_sensors[11]
        )
        plant.add_dli(dli=cycle_sensors[7])
        
        # Füge auch für Cycles die Total Consumption Sensoren direkt hinzu
        plant.total_water_consumption = cycle_sensors[10]
        plant.total_fertilizer_consumption = cycle_sensors[12]
        
        # Korrigierte Verwendung der add_power_consumption_sensors Methode
        # Der aktuelle Sensor wurde bereits durch add_sensors hinzugefügt, hier nur total hinzufügen
        plant.add_power_consumption_sensors(
            current=plant.sensor_power_consumption,  # Bereits zugewiesen
            total=cycle_sensors[14]
        )

    # Füge Energiekosten-Sensor hinzu
    energy_cost = PlantEnergyCost(hass, entry, plant)
    plant.energy_cost = energy_cost  # Speichere Referenz in der Plant
    
    async_add_entities([energy_cost])

    return True


async def async_unload_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    """Unload a config entry."""
    return True


class PlantCurrentStatus(RestoreSensor):
    """Base device for plants"""

    _unsub_external_sensor: CALLBACK_TYPE | None = None

    def __init__(
        self, hass: HomeAssistant, config: ConfigEntry, plantdevice: Entity
    ) -> None:
        """Initialize the Plant component."""
        super().__init__()
        self._hass = hass
        self._config = config
        # Kein Messwert heisst "unbekannt", nicht 0. Mit 0 meldete jede Pflanze
        # direkt nach dem Start 0 % Bodenfeuchte bzw. 0 °C -- ein Wert, der als
        # echte Messung durchgeht: er loest den Problemzustand aus und landet in
        # der Statistik, bis der externe Sensor das erste Mal sendet.
        self._default_state = None
        self._plant = plantdevice
        if not self._attr_native_value or self._attr_native_value == STATE_UNKNOWN:
            self._attr_native_value = self._default_state

    @property
    def state_class(self):
        """Return the state class."""
        return self._attr_state_class if hasattr(self, '_attr_state_class') else SensorStateClass.MEASUREMENT

    @property
    def device_class(self):
        """Return the device class."""
        return self._attr_device_class if hasattr(self, '_attr_device_class') else None

    @property
    def device_info(self) -> DeviceInfo:
        """Device info for devices"""
        return DeviceInfo(identifiers={(DOMAIN, self._plant.unique_id)})

    @property
    def extra_state_attributes(self) -> dict:
        if self._external_sensor:
            attributes = {
                "external_sensor": self.external_sensor,
            }
            return attributes

    @property
    def external_sensor(self) -> str:
        """The external sensor we are tracking"""
        return self._external_sensor

    def replace_external_sensor(self, new_sensor: str | None) -> None:
        """Modify the external sensor"""
        _LOGGER.info("Setting %s external sensor to %s", self.entity_id, new_sensor)
        self._external_sensor = new_sensor
        # Den Listener der bisherigen Quelle abmelden. Ohne das lief er bis zum
        # naechsten Neustart weiter und schrieb bei jeder Meldung der alten
        # Quelle deren Wert in diese Entity -- die Pflanze wertete dann
        # abwechselnd alte und neue Quelle aus.
        if self._unsub_external_sensor is not None:
            self._unsub_external_sensor()
            self._unsub_external_sensor = None
        if self._external_sensor:
            self._unsub_external_sensor = async_track_state_change_event(
                self._hass,
                [self._external_sensor],
                self._state_changed_event,
            )

        # Beim Setup weist die Plattform den externen Sensor zu, bevor
        # async_add_entities die Entity fertig hinzugefuegt hat -- dann ist hass
        # noch None und async_write_ha_state wirft, was den kompletten
        # Plattform-Aufbau abbricht. Den Zustand schreibt HA ohnehin, sobald die
        # Entity hinzugefuegt ist.
        if self.hass is None:
            return

        # Den Messwert der bisherigen Quelle nicht stehen lassen: bis der neue
        # Sensor das erste Mal meldet, zeigte die Entity sonst weiter den Wert
        # der alten Zuweisung -- bei einem Sensor, der nur alle paar Minuten
        # sendet, minutenlang. state_changed uebernimmt den aktuellen Stand der
        # neuen Quelle (und setzt ohne Quelle auf unbekannt zurueck).
        self.state_changed(
            self._external_sensor,
            self._hass.states.get(self._external_sensor) if self._external_sensor else None,
        )

        self.async_write_ha_state()

    async def async_added_to_hass(self) -> None:
        """Handle entity which will be added."""
        await super().async_added_to_hass()
        state = await self.async_get_last_state()

        # We do not restore the state for these.
        # They are read from the external sensor anyway
        self._attr_native_value = None
        if state:
            if "external_sensor" in state.attributes:
                self.replace_external_sensor(state.attributes["external_sensor"])

        async_dispatcher_connect(
            self._hass, DATA_UPDATED, self._schedule_immediate_update
        )

    async def async_will_remove_from_hass(self) -> None:
        """Den Listener auf die externe Quelle mit der Entity abmelden."""
        await super().async_will_remove_from_hass()
        if self._unsub_external_sensor is not None:
            self._unsub_external_sensor()
            self._unsub_external_sensor = None

    @callback
    def _schedule_immediate_update(self):
        """Schedule an immediate update."""
        self.async_schedule_update_ha_state(True)

    @callback
    def _state_changed_event(self, event):
        """Sensor state change event.

        replace_external_sensor subscribes during platform setup, before
        async_add_entities has finished adding the entity, so an event can
        arrive while hass is still None -- reliably with the room temperature
        and humidity sensors, which several plants share and which report
        often. Dropping it costs nothing: async_added_to_hass reads the
        source's current state anyway.
        """
        if self.hass is None:
            return
        self.state_changed(event.data.get("entity_id"), event.data.get("new_state"))

    @callback
    def state_changed(self, entity_id, new_state):
        """Run on every update to allow for changes from the GUI and service call"""
        if not self.hass.states.get(self.entity_id):
            return
        if entity_id == self.entity_id:
            current_attrs = self.hass.states.get(self.entity_id).attributes
            if current_attrs.get("external_sensor") != self.external_sensor:
                self.replace_external_sensor(current_attrs.get("external_sensor"))

            if (
                ATTR_ICON in new_state.attributes
                and self.icon != new_state.attributes[ATTR_ICON]
            ):
                self._attr_icon = new_state.attributes[ATTR_ICON]

        if (
            self.external_sensor
            and new_state
            and new_state.state != STATE_UNKNOWN
            and new_state.state != STATE_UNAVAILABLE
        ):
            self._attr_native_value = new_state.state
            if ATTR_UNIT_OF_MEASUREMENT in new_state.attributes:
                self._attr_native_unit_of_measurement = new_state.attributes[
                    ATTR_UNIT_OF_MEASUREMENT
                ]
        else:
            self._attr_native_value = self._default_state

    async def async_update(self) -> None:
        """Set state and unit to the parent sensor state and unit"""
        if self.external_sensor:
            try:
                state = self._hass.states.get(self.external_sensor)
                if state:
                    self._attr_native_value = float(state.state)
                    if ATTR_UNIT_OF_MEASUREMENT in state.attributes:
                        self._attr_native_unit_of_measurement = state.attributes[ATTR_UNIT_OF_MEASUREMENT]
            except AttributeError:
                _LOGGER.debug(
                    "Unknown external sensor for %s: %s, setting to default: %s",
                    self.entity_id,
                    self.external_sensor,
                    self._default_state,
                )
                self._attr_native_value = self._default_state
            except ValueError:
                _LOGGER.debug(
                    "Unknown external value for %s: %s = %s, setting to default: %s",
                    self.entity_id,
                    self.external_sensor,
                    self._hass.states.get(self.external_sensor).state,
                    self._default_state,
                )
                self._attr_native_value = self._default_state
        else:
            _LOGGER.debug(
                "External sensor not set for %s, setting to default: %s",
                self.entity_id,
                self._default_state,
            )
            self._attr_native_value = self._default_state


class PlantCurrentIlluminance(PlantCurrentStatus):
    """Entity class for the current illuminance meter"""


    _attr_has_entity_name = True
    _attr_translation_key = "current_illuminance"
    def __init__(
        self, hass: HomeAssistant, config: ConfigEntry, plantdevice: Entity
    ) -> None:
        """Initialize the sensor"""
        self._attr_unique_id = f"{config.entry_id}-current-illuminance"
        self._attr_icon = ICON_ILLUMINANCE
        self._external_sensor = config.data[FLOW_PLANT_INFO].get(
            FLOW_SENSOR_ILLUMINANCE
        )
        self._attr_native_unit_of_measurement = LIGHT_LUX
        super().__init__(hass, config, plantdevice)

    @property
    def device_class(self) -> str:
        """Device class"""
        return SensorDeviceClass.ILLUMINANCE


class PlantCurrentConductivity(PlantCurrentStatus):
    """Entity class for the current conductivity meter"""


    _attr_has_entity_name = True
    _attr_translation_key = "current_conductivity"
    def __init__(
        self, hass: HomeAssistant, config: ConfigEntry, plantdevice: Entity
    ) -> None:
        """Initialize the sensor"""
        self._attr_unique_id = f"{config.entry_id}-current-conductivity"
        self._external_sensor = config.data[FLOW_PLANT_INFO].get(FLOW_SENSOR_CONDUCTIVITY)
        self._attr_icon = ICON_CONDUCTIVITY
        self._attr_native_unit_of_measurement = UnitOfConductivity.MICROSIEMENS_PER_CM
        self._raw_value = None

        self._mode = config.data[FLOW_PLANT_INFO].get(
            ATTR_CONDUCTIVITY_MODE, DEFAULT_CONDUCTIVITY_MODE
        )
        self._pore_buffer = []  # (timestamp, unsmoothed pore water value)
        self._last_pore_ts = None

        super().__init__(hass, config, plantdevice)

    @property
    def extra_state_attributes(self) -> dict:
        """Return additional sensor attributes."""
        attributes = super().extra_state_attributes or {}
        attributes.update({
            "conductivity_compensation": {
                "mode": self._mode,
                "raw_value": self._raw_value,
                "moisture_used": self._moisture_for_pore_ec(),
                "scale": PORE_WATER_SCALE,
                "exponent": self._pore_exponent(),
                "smoothing_minutes": PORE_SMOOTH_WINDOW_MINUTES,
                "samples": len(self._pore_buffer),
            }
        })
        return attributes

    async def async_added_to_hass(self) -> None:
        """When entity is added to hass."""
        await super().async_added_to_hass()
        # Erzwinge sofortige Aktualisierung der Attribute
        self.async_write_ha_state()

    def _pore_exponent(self) -> float:
        """Exponent des Wasserterms in der Porenwasser-Schaetzung."""
        entity = getattr(self._plant, "pore_exponent", None)
        value = getattr(entity, "native_value", None) if entity else None
        if value is None:
            return DEFAULT_PORE_EXPONENT
        try:
            return float(value)
        except (TypeError, ValueError):
            return DEFAULT_PORE_EXPONENT

    def _moisture_for_pore_ec(self):
        """The moisture the pore water estimate divides by, or None.

        The moisture sensor's normalised reading, see
        PlantCurrentMoisture.pore_water_moisture. Only a reading of zero or
        below is rejected, because there is nothing to divide by; a probe
        reporting that is unplugged or dead, not dry.

        There used to be a floor at 50 % below which nothing was published. It
        hid a real limitation instead of fixing it -- the exponent that keeps
        the estimate flat over a cycle depends on how far the pot dries, so a
        single exponent over-corrects at the dry end -- and it blanked the
        series for hours on the one pot that dries deepest. The estimate is
        noisier down there and the reading is published anyway.
        """
        sensor = getattr(self._plant, "sensor_moisture", None)
        moisture = getattr(sensor, "pore_water_moisture", None) if sensor else None
        if moisture is None:
            return None
        return moisture if moisture > 0 else None

    def _apply_mode(self, timestamp=None, add: bool = True) -> None:
        """Set the published value from the raw reading.

        The probe reads the pot as a whole, and its EC falls as the pot dries
        although no salt leaves. Dividing by the water term and scaling to the
        solution leaves the EC of the pore water; const.py records how scale
        and exponent were determined.

        Always computed from _raw_value, so calling it again cannot compound.

        Without a raw reading nothing is published: the source is unknown or
        unavailable, and the previous value would stand in for a measurement
        that no longer exists.

        In pore water mode a moisture of zero or below publishes nothing: the
        division has no divisor. Falling back to the bulk value is not an
        option either, as it is a different quantity and made the series jump
        by a factor of six between two readings.
        """
        if self._raw_value is None:
            self._attr_native_value = None
            return
        if self._mode != CONDUCTIVITY_MODE_PORE_WATER:
            self._pore_buffer = []
            self._last_pore_ts = None
            self._attr_native_value = self._raw_value
            return
        moisture = self._moisture_for_pore_ec()
        if moisture is None:
            self._attr_native_value = None
            return
        try:
            pore = (
                PORE_WATER_SCALE
                * float(self._raw_value)
                / (moisture / 100.0) ** self._pore_exponent()
            )
        except (ValueError, TypeError, ZeroDivisionError, OverflowError):
            self._attr_native_value = None
            return
        if add:
            self._add_pore_sample(pore, timestamp)
        self._attr_native_value = self._smoothed_pore(pore)

    def _add_pore_sample(self, value, timestamp=None) -> None:
        """Take one estimate into the smoothing window.

        Deduplicated on the source timestamp, as in the moisture sensor: the
        state is replayed on a reload and when the external sensor is replaced,
        and a duplicate would pull the median towards that value.
        """
        if timestamp is not None and timestamp == self._last_pore_ts:
            return
        self._last_pore_ts = timestamp
        self._pore_buffer.append((timestamp or dt_util.utcnow(), value))
        cutoff = dt_util.utcnow() - timedelta(minutes=PORE_SMOOTH_WINDOW_MINUTES)
        self._pore_buffer = [s for s in self._pore_buffer if s[0] >= cutoff]

    def _smoothed_pore(self, current):
        """The published value: median_low over the window, see const.py.

        median_low rather than median, so the value is one that was actually
        computed from a reading instead of the average of two.

        Pruned here as well as on insert: a probe that stops reporting would
        otherwise keep its last readings in the median indefinitely, because
        nothing adds to the window any more.
        """
        cutoff = dt_util.utcnow() - timedelta(minutes=PORE_SMOOTH_WINDOW_MINUTES)
        self._pore_buffer = [s for s in self._pore_buffer if s[0] >= cutoff]
        values = [v for _, v in self._pore_buffer]
        if len(values) < MIN_SMOOTH_SAMPLES:
            return round(current, 1)
        return round(median_low(values), 1)

    @callback
    def state_changed(self, entity_id, new_state):
        """Take over the reading of the external sensor.

        Without this override the base class published the raw value and only
        the next poll converted it. The moisture correction also reads
        _raw_value from here, so it has to be fresh with every reading.

        The published value is cleared before the base class runs, so whatever
        it leaves behind is the source's reading -- None for an unknown or
        unavailable source. Keeping the previous raw value in that case
        republished the last reading indefinitely, and the moisture correction
        went on using it.
        """
        self._attr_native_value = None
        super().state_changed(entity_id, new_state)
        self._raw_value = self._attr_native_value
        self._apply_mode(getattr(new_state, "last_updated", None))

    async def async_update(self) -> None:
        """Update the sensor."""
        # Cleared first, as in state_changed. The base class also leaves the
        # value untouched when the source entity does not exist, and would hand
        # our own pore water value back as the raw one.
        self._attr_native_value = None
        await super().async_update()
        self._raw_value = self._attr_native_value
        # Der Poll liefert keine neue Messung, nur eine Neuveroeffentlichung --
        # sonst landete derselbe Wert mehrfach im Median.
        self._apply_mode(add=False)

    async def async_rescale(self) -> None:
        """Recompute after a setting changed, without counting it as consumption.

        The mode and the pore water exponent change the scale of the published
        value, and the fertilizer consumption sums every step down of it. The
        smoothing window is dropped as well, because the readings in it were
        computed on the old scale.
        """
        before = self.native_value
        # Die Skala aendert sich, alte Werte im Median waeren auf der alten.
        self._pore_buffer = []
        self._last_pore_ts = None
        await self.async_update()
        consumption = getattr(self._plant, "fertilizer_consumption", None)
        if consumption is not None:
            consumption.rebase(before, self.native_value)
        if self.hass is not None:
            self.async_write_ha_state()

    @property
    def device_class(self) -> str:
        """Device class"""
        return ATTR_CONDUCTIVITY


class PlantCurrentMoisture(PlantCurrentStatus):
    """Entity class for the current moisture meter"""


    _attr_has_entity_name = True
    _attr_translation_key = "current_moisture"
    def __init__(
        self, hass: HomeAssistant, config: ConfigEntry, plantdevice: Entity
    ) -> None:
        """Initialize the sensor"""
        self._attr_unique_id = f"{config.entry_id}-current-moisture"
        self._external_sensor = config.data[FLOW_PLANT_INFO].get(FLOW_SENSOR_MOISTURE)
        self._attr_icon = ICON_MOISTURE
        self._attr_native_unit_of_measurement = PERCENTAGE

        self._raw_value = None  # Initialisiere _raw_value
        self._normalize_factor = None  # Initialisiere normalize_factor
        super().__init__(hass, config, plantdevice)

        self._normalize = config.data[FLOW_PLANT_INFO].get(ATTR_NORMALIZE_MOISTURE, False)
        self._normalize_percentile = config.data[FLOW_PLANT_INFO].get(
            ATTR_NORMALIZE_PERCENTILE, DEFAULT_NORMALIZE_PERCENTILE
        )
        self._max_moisture_raw = None  # the reference, see const.py
        self._max_moisture_samples = 0  # readings it was taken from
        self._peak_buffer = []  # (timestamp, raw reading), PEAK_BUFFER_MINUTES long
        self._seed_until = None  # end of the seeding window, see const.py

        self._smooth_buffer = []  # (timestamp, reading)
        self._smoothed_value = None
        self._last_sample_ts = None

    async def async_added_to_hass(self) -> None:
        """When entity is added to hass."""
        await super().async_added_to_hass()
        
        # The reference is not recomputed from history: it is restored, and
        # from then on the readings themselves keep it current.
        if self._normalize:
            extra = await self.async_get_last_extra_data()
            if extra is not None:
                stored = (extra.as_dict() or {}).get("max_moisture_raw")
                try:
                    value = float(stored)
                except (TypeError, ValueError):
                    value = None
                if value and value > 0:
                    self._max_moisture_raw = value
                    _LOGGER.debug("Restored moisture reference %s for %s",
                                  value, self.entity_id)

    def _note_reading(self, value, timestamp=None) -> None:
        """Take one reading into the peak buffer and refresh the reference."""
        if not self._normalize:
            return
        try:
            numeric = float(value)
        except (TypeError, ValueError):
            return
        when = timestamp or dt_util.utcnow()
        if self._peak_buffer and when <= self._peak_buffer[-1][0]:
            return                      # replay of a reading already held
        self._peak_buffer.append((when, numeric))
        cutoff = when - timedelta(minutes=PEAK_BUFFER_MINUTES)
        self._peak_buffer = [s for s in self._peak_buffer if s[0] >= cutoff]
        self._seed_reference(when)
        self._update_reference(when)

    def _seed_reference(self, when) -> None:
        """The first reference: the highest reading of the first minutes.

        A plant has to show something before it has ever been watered, and the
        pot it was potted into is the only thing there is to go by. Provisional,
        and replaced by a measured one at the first watering.
        """
        if self._max_moisture_raw:
            return
        if self._seed_until is None:
            self._seed_until = when + timedelta(minutes=PEAK_SEED_MINUTES)
            return
        if when < self._seed_until:
            return
        highest = max(v for _, v in self._peak_buffer)
        if highest > 0:
            self._max_moisture_raw = highest
            self._max_moisture_samples = len(self._peak_buffer)
            _LOGGER.debug("Seeded moisture reference %s for %s from %s readings",
                          highest, self.entity_id, len(self._peak_buffer))

    def _update_reference(self, when) -> None:
        """Take the reference from the last watering, once it has settled.

        From PEAK_SETTLE_FROM onwards, so the reference is there as soon as the
        pot has drained rather than when the collecting window happens to end.
        It is recomputed with every reading until PEAK_SETTLE_TO, which only
        sharpens the percentile; after that the pool no longer grows and the
        peak eventually ages out of the buffer, leaving the reference standing.

        Finding nothing leaves the reference that is already held: field
        capacity does not change because the probe was off the air, and
        dropping it would blank the reading until the next watering.
        """
        peaks = self._watering_peaks(self._peak_buffer)
        if not peaks:
            return
        tpk = peaks[-1]
        if when < tpk + timedelta(minutes=PEAK_SETTLE_FROM):
            return                      # still draining
        lo = tpk + timedelta(minutes=PEAK_SETTLE_FROM)
        hi = tpk + timedelta(minutes=PEAK_SETTLE_TO)
        pool = [v for t, v in self._peak_buffer if lo <= t <= hi]
        if len(pool) < PEAK_MIN_SAMPLES:
            return
        reference = self._percentile(pool)
        if not reference or reference <= 0:
            return
        if reference == self._max_moisture_raw:
            return
        self._max_moisture_raw = reference
        self._max_moisture_samples = len(pool)
        if self._max_moisture:
            self._normalize_factor = 100 / self._max_moisture
        _LOGGER.debug("Moisture reference %s for %s from %s readings after %s",
                      reference, self.entity_id, len(pool), tpk)

    @staticmethod
    def _watering_peaks(samples):
        """Timestamps of the waterings in the window, from the reading alone.

        A rise of PEAK_RISE within PEAK_RISE_WINDOW, then the highest reading
        of the following half hour, then a fall back of PEAK_FALL as the excess
        drains. const.py records how the thresholds were measured. Read strictly
        forwards, and the next event is only looked for well after the peak, so
        one watering cannot be counted twice.
        """
        peaks = []
        i = 0
        n = len(samples)
        while i < n:
            t0, v0 = samples[i]
            j = i
            top = i
            while j < n and samples[j][0] - t0 <= timedelta(minutes=PEAK_RISE_WINDOW):
                if samples[j][1] > samples[top][1]:
                    top = j
                j += 1
            if samples[top][1] - v0 < PEAK_RISE:
                i += 1
                continue
            k = top
            while k < n and samples[k][0] - samples[top][0] <= timedelta(minutes=30):
                if samples[k][1] > samples[top][1]:
                    top = k
                k += 1
            tpk, vpk = samples[top]
            after = [v for t, v in samples[top + 1:] if t - tpk <= timedelta(minutes=60)]
            if not after or vpk - min(after) < PEAK_FALL:
                i += 1
                continue
            peaks.append(tpk)
            while i < n and samples[i][0] - tpk <= timedelta(minutes=90):
                i += 1
        return peaks

    @property
    def extra_state_attributes(self) -> dict:
        """Return additional sensor attributes."""
        attributes = super().extra_state_attributes or {}
        
        if self._normalize:
            attributes.update({
                "moisture_normalization": {
                    "enabled": True,
                    "percentile": self._normalize_percentile,
                    "current_max": self._max_moisture,
                    "settled_samples": self._max_moisture_samples,
                    "raw_value": self._raw_value if hasattr(self, '_raw_value') else None,
                }
            })

        attributes.update({
            "moisture_smoothing": {
                "window_minutes": SMOOTH_WINDOW_MINUTES,
                "samples": len(self._smooth_buffer),
                "raw_value": self._raw_value,
                "smoothed_value": self.smoothed_value,
            }
        })

        return attributes

    def _percentile(self, values):
        """The configured percentile of the window, or None for an empty one."""
        if not values:
            return None
        ordered = sorted(values)
        index = min(len(ordered) - 1, int(len(ordered) * self._normalize_percentile / 100))
        return ordered[index]

    @property
    def _max_moisture(self):
        """The maximum the published value is divided by.

        The percentile of the raw readings in the window, nothing else.
        """
        return self._max_moisture_raw or None

    @property
    def pore_water_moisture(self):
        """The moisture the pore water EC divides by, or None.

        The same scale as the published value, but taken from the raw reading
        rather than from the published state: in pore water mode the published
        conductivity is computed from this, and reading the published moisture
        here would make the two depend on each other.
        """
        if self._raw_value is None:
            return None
        try:
            value = float(self._raw_value)
        except (TypeError, ValueError):
            return None
        if self._normalize:
            if not self._max_moisture_raw:
                return None
            value = value / self._max_moisture_raw * 100
        return min(100.0, max(0.0, value))

    def _prune_smooth_buffer(self) -> None:
        """Drop readings that have left the smoothing window."""
        cutoff = dt_util.utcnow() - timedelta(minutes=SMOOTH_WINDOW_MINUTES)
        self._smooth_buffer = [s for s in self._smooth_buffer if s[0] >= cutoff]

    def _add_sample(self, value, timestamp=None) -> None:
        """Take one reading of the external sensor into the smoothing window.

        Only readings that are actually new are kept. state_changed also runs
        for a state that is already in the buffer -- replace_external_sensor
        replays the current one, and the platform writes the state again on
        reload -- and a duplicate would pull the median towards that value.
        """
        if value is None:
            return
        try:
            numeric = float(value)
        except (TypeError, ValueError):
            return
        if timestamp is not None and timestamp == self._last_sample_ts:
            return
        self._last_sample_ts = timestamp
        self._smooth_buffer.append((timestamp or dt_util.utcnow(), numeric))
        self._prune_smooth_buffer()

    def _apply_smoothing(self) -> None:
        """Set the value the rest of the pipeline works on.

        The reading flips half a percent up and down between two samples a
        minute apart. That is the probe quantising, not water leaving the pot,
        but the consumption sensor sums every downward step and so counts it as
        consumption. A median removes it and leaves the watering edge sharp,
        which a moving average would smear across the following samples.

        median_low, not median: on an even number of readings median averages
        the two middle ones, inventing a value that was never measured. On a
        probe alternating between 70.0 and 70.5 that creates a third level at
        70.25, and the consumption sensor counts every step down to it -- the
        very jitter this is here to remove. median_low always returns a reading
        that actually occurred.

        The window is measured in time, not in a number of samples: the probes
        report anywhere between once a minute and once every two hours, so a
        fixed sample count would average over half the night whenever readings
        are sparse and lag the real dry-down by hours.

        Below MIN_SMOOTH_SAMPLES readings there is nothing to take a median of
        and the current reading is passed through unchanged.

        The result is deliberately not published: a median trails a watering by
        about half the window, which is fine where the movement gets summed up
        but wrong for a reading someone looks at. The entity keeps showing the
        raw value, and only the consumption sensor reads the smoothed one --
        the delay costs it nothing, because a delayed signal covers the same
        total distance.
        """
        if self._raw_value is None:
            self._smoothed_value = None
            return
        self._prune_smooth_buffer()
        values = [v for _, v in self._smooth_buffer]
        if len(values) < MIN_SMOOTH_SAMPLES:
            self._smoothed_value = self._raw_value
            return
        self._smoothed_value = median_low(values)

    def _apply_normalization(self) -> None:
        """Setzt den veroeffentlichten Wert aus dem Rohwert.

        Rechnet immer aus _raw_value, nie aus dem bereits gesetzten Wert -- so
        ist der Aufruf wiederholbar und kann nicht doppelt skalieren.

        Ohne bekanntes Maximum wird nichts veroeffentlicht: der Rohwert ist bei
        eingeschalteter Normalisierung keine Bodenfeuchte dieser Pflanze, und
        die Pflanze pruefte ihn gegen die Schwellen (58 gegen ein Minimum von
        60), was Problemmeldungen ohne jeden Messwertabfall ausloeste.
        """
        if self._raw_value is None:
            self._attr_native_value = None
            return
        if not self._normalize:
            # Nothing to compute: keep the reading exactly as the source sent it.
            self._attr_native_value = self._raw_value
            return
        if not self._max_moisture:
            self._attr_native_value = None
            return
        try:
            value = float(self._raw_value) / self._max_moisture * 100
        except (TypeError, ValueError):
            self._attr_native_value = None
            return
        self._attr_native_value = round(min(100.0, max(0.0, value)), 1)

    @property
    def extra_restore_state_data(self) -> MoistureReferenceExtraStoredData:
        """Keep the reference across a restart.

        It is not recomputed from history any more, so without this a plant
        would lose its scale on every restart and show nothing until the next
        watering had settled.
        """
        return MoistureReferenceExtraStoredData(
            self.native_value,
            self.native_unit_of_measurement,
            self._max_moisture_raw,
        )

    @property
    def smoothed_value(self):
        """Return the de-jittered reading, on the scale of the published state.

        This is what the consumption sensor sums. Normalisation is applied the
        same way it is for the published value, otherwise the two would live on
        different scales and the litres would come out wrong.

        Returns None until the window holds a reading, so callers fall back to
        the published state.
        """
        if self._smoothed_value is None:
            return None
        try:
            value = float(self._smoothed_value)
        except (TypeError, ValueError):
            return None
        if not self._normalize:
            return value
        if not self._max_moisture:
            return None
        value = value / self._max_moisture * 100
        return round(min(100.0, max(0.0, value)), 1)

    @callback
    def state_changed(self, entity_id, new_state):
        """Uebernimmt den Messwert des externen Sensors.

        Die Basisklasse schreibt den Rohwert. Normalisiert wurde bisher nur in
        async_update -- wer den Zustand vorher schrieb, zeigte den Rohwert an:
        61 % statt der skalierten 96 %, ohne dass irgendetwas gegossen wurde.
        Das zuletzt berechnete Maximum liegt zwischengespeichert vor, es wird
        alle fuenf Minuten in async_update aufgefrischt.
        """
        # Cleared first, so what the base class leaves behind is the source's
        # reading: None for an unknown or unavailable source, which must not
        # keep the last reading on display.
        self._attr_native_value = None
        super().state_changed(entity_id, new_state)
        self._raw_value = self._attr_native_value
        if self._raw_value is not None:
            stamp = new_state.last_updated if new_state is not None else None
            self._add_sample(self._raw_value, stamp)
            self._note_reading(self._raw_value, stamp)
        self._apply_smoothing()
        self._apply_normalization()

    async def async_update(self) -> None:
        """Update the sensor."""
        # Cleared first, as in state_changed. The base class also leaves the
        # value untouched when the source entity does not exist, and would hand
        # the normalised value back as the raw one.
        self._attr_native_value = None
        await super().async_update()
        self._raw_value = self._attr_native_value

        # Kein neuer Messwert fuer die Glaettung an dieser Stelle: async_update
        # liest den Zustand, den state_changed bereits gezaehlt hat. Das Fenster
        # wird deshalb nur neu bewertet, nie befuellt -- sonst zoege jeder
        # Aufruf den Median auf den aktuellen Wert.
        self._apply_smoothing()

        # Der Peak-Puffer dagegen muss auch hier gefuellt werden. state_changed
        # laeuft nur, wenn sich der Zustand der Quelle aendert; meldet eine
        # Sonde denselben Wert erneut, kommt die Messung nur hier an. Doppelte
        # schliesst der Zeitstempel der Quelle aus.
        if self._raw_value is not None:
            quelle = (self._hass.states.get(self.external_sensor)
                      if self.external_sensor else None)
            self._note_reading(self._raw_value, getattr(quelle, "last_updated", None))

        self._apply_normalization()

    @property
    def device_class(self) -> str:
        """Device class"""
        return ATTR_MOISTURE


class PlantCurrentTemperature(PlantCurrentStatus):
    """Entity class for the current temperature meter"""


    _attr_has_entity_name = True
    _attr_translation_key = "current_temperature"
    def __init__(
        self, hass: HomeAssistant, config: ConfigEntry, plantdevice: Entity
    ) -> None:
        """Initialize the sensor"""
        self._attr_unique_id = f"{config.entry_id}-current-temperature"
        self._external_sensor = config.data[FLOW_PLANT_INFO].get(
            FLOW_SENSOR_TEMPERATURE
        )
        self._attr_icon = ICON_TEMPERATURE
        self._attr_native_unit_of_measurement = UnitOfTemperature.CELSIUS
        super().__init__(hass, config, plantdevice)

    @property
    def device_class(self) -> str:
        """Device class"""
        return SensorDeviceClass.TEMPERATURE


class PlantCurrentHumidity(PlantCurrentStatus):
    """Entity class for the current humidity meter"""


    _attr_has_entity_name = True
    _attr_translation_key = "current_humidity"
    def __init__(
        self, hass: HomeAssistant, config: ConfigEntry, plantdevice: Entity
    ) -> None:
        """Initialize the sensor"""
        self._attr_unique_id = f"{config.entry_id}-current-humidity"
        self._external_sensor = config.data[FLOW_PLANT_INFO].get(FLOW_SENSOR_HUMIDITY)
        self._attr_icon = ICON_HUMIDITY
        self._attr_native_unit_of_measurement = PERCENTAGE
        super().__init__(hass, config, plantdevice)

    @property
    def device_class(self) -> str:
        """Device class"""
        return SensorDeviceClass.HUMIDITY


class PlantCurrentPpfd(PlantCurrentStatus):
    """Entity reporting current PPFD calculated from LX"""


    _attr_has_entity_name = True
    _attr_translation_key = "current_ppfd"
    def __init__(
        self, hass: HomeAssistant, config: ConfigEntry, plantdevice: Entity
    ) -> None:
        """Initialize the sensor"""
        self._attr_unique_id = f"{config.entry_id}-current-ppfd"
        self._attr_unit_of_measurement = UNIT_PPFD
        self._attr_native_unit_of_measurement = UNIT_PPFD
        self._plant = plantdevice
        self._external_sensor = self._plant.sensor_illuminance.entity_id
        self._attr_icon = ICON_PPFD
        super().__init__(hass, config, plantdevice)
        self._follow_unit = False
        
        # Setze Wert bei Neuerstellung zurück
        if config.data[FLOW_PLANT_INFO].get(ATTR_IS_NEW_PLANT, False):
            self._attr_native_value = None

    @property
    def device_class(self) -> str:
        """Device class"""
        return None

    @property
    def entity_category(self) -> str:
        """The entity category"""
        return EntityCategory.DIAGNOSTIC

    @property
    def entity_registry_visible_default(self) -> str:
        return False

    def ppfd(self, value: float | int | str) -> float | str:
        """
        Returns a calculated PPFD-value from the lx-value

        See https://community.home-assistant.io/t/light-accumulation-for-xiaomi-flower-sensor/111180/3
        https://www.apogeeinstruments.com/conversion-ppfd-to-lux/
        μmol/m²/s
        """
        if value is not None and value != STATE_UNAVAILABLE and value != STATE_UNKNOWN:
            factor = DEFAULT_LUX_TO_PPFD
            if self._plant.lux_to_ppfd and self._plant.lux_to_ppfd.native_value is not None:
                factor = self._plant.lux_to_ppfd.native_value
            value = float(value) * factor / 1000000
        else:
            value = None

        return value

    async def async_update(self) -> None:
        """Run on every update to allow for changes from the GUI and service call"""
        if not self.hass.states.get(self.entity_id):
            return
        if self.external_sensor != self._plant.sensor_illuminance.entity_id:
            self.replace_external_sensor(self._plant.sensor_illuminance.entity_id)
        if self.external_sensor:
            external_sensor = self.hass.states.get(self.external_sensor)
            if external_sensor:
                self._attr_native_value = self.ppfd(external_sensor.state)
            else:
                self._attr_native_value = None
        else:
            self._attr_native_value = None

    @callback
    def state_changed(self, entity_id: str, new_state: str) -> None:
        """Run on every update to allow for changes from the GUI and service call"""
        if not self.hass.states.get(self.entity_id):
            return
        if self._external_sensor != self._plant.sensor_illuminance.entity_id:
            self.replace_external_sensor(self._plant.sensor_illuminance.entity_id)
        if self.external_sensor:
            external_sensor = self.hass.states.get(self.external_sensor)
            if external_sensor:
                self._attr_native_value = self.ppfd(external_sensor.state)
            else:
                self._attr_native_value = None
        else:
            self._attr_native_value = None


class PlantTotalLightIntegral(IntegrationSensor):
    """Entity class to calculate PPFD from LX.

    Erbt von IntegrationSensor und nutzt dessen name-Parameter — kein
    translation_key-Pattern hier, sonst kollidieren beide Naming-Wege.
    """

    def __init__(
        self,
        hass: HomeAssistant,
        config: ConfigEntry,
        illuminance_ppfd_sensor: Entity,
        plantdevice: Entity,
    ) -> None:
        """Initialize the sensor"""
        self._config = config  # Speichere config für späteren Zugriff
        integration_kwargs = {
            "integration_method": METHOD_TRAPEZOIDAL,
            "name": f"{plantdevice.name} Total {READING_PPFD} Integral",
            # PPFD liegt in der Groessenordnung 1e-6 mol/s⋅m². Mit nur zwei
            # Nachkommastellen faellt jeder Zuwachs unter eine Stunde beim
            # Runden weg und das Integral bleibt auf demselben Wert stehen -
            # der DLI, der die Aenderung ueber 24 h misst, sieht dann 0.
            "round_digits": 6,
            "source_entity": illuminance_ppfd_sensor.entity_id,
            "unique_id": f"{config.entry_id}-ppfd-integral",
            "unit_prefix": None,
            "unit_time": UnitOfTime.SECONDS,
            # Ohne Takt rechnet das Integral nur, wenn die Quelle ihren
            # Zustand aendert. Bei konstantem Licht schreibt es dann stunden-
            # lang nichts. Eine Minute Takt haelt es am Laufen.
            "max_sub_interval": timedelta(minutes=1),
        }
        if _INTEGRATION_SENSOR_ACCEPTS_HASS:
            integration_kwargs["hass"] = hass
        if _INTEGRATION_SENSOR_TAKES_DEVICE_CLASS:
            integration_kwargs["device_class"] = None
        super().__init__(**integration_kwargs)
        self._attr_has_entity_name = False
        # The cards look their entities up by translation_key in the entity
        # registry, which is language independent. Without one this sensor was
        # the only entity they could not find that way -- which is why they had
        # to ask plant/get_info for it. It does not affect the name: with
        # has_entity_name False, the explicit name above still wins.
        self._attr_translation_key = "total_integral"
        self._unit_of_measurement = UNIT_PPFD  # Benutze PPFD Einheit statt DLI
        self._attr_native_unit_of_measurement = UNIT_PPFD  # Setze auch native unit
        self._attr_icon = ICON_DLI
        self._plant = plantdevice
        self._attr_native_value = 0  # Starte immer bei 0
        
        # Setze Wert bei Neuerstellung zurück
        if config.data[FLOW_PLANT_INFO].get(ATTR_IS_NEW_PLANT, False):
            self._attr_native_value = 0
            self._state = 0  # Wichtig für IntegrationSensor

    @property
    def entity_category(self) -> str:
        """The entity category"""
        return EntityCategory.DIAGNOSTIC

    @property
    def device_info(self) -> DeviceInfo:
        """Device info for devices"""
        return DeviceInfo(identifiers={(DOMAIN, self._plant.unique_id)})

    @property
    def entity_registry_visible_default(self) -> str:
        return False

    def _unit(self, source_unit: str) -> str:
        """Override unit"""
        return UNIT_PPFD  # Benutze immer PPFD als Einheit

    async def async_added_to_hass(self) -> None:
        """Handle entity which will be added."""
        await super().async_added_to_hass()
        
        # Bei einer neuen Plant nicht den alten State wiederherstellen
        if self._config.data[FLOW_PLANT_INFO].get(ATTR_IS_NEW_PLANT, False):
            self._attr_native_value = 0
            self._state = 0  # Wichtig für IntegrationSensor


class PlantDailyLightIntegral(StatisticsSensor):
    """Rollierender 24-Stunden-DLI.

    Zeigt die in den letzten 24 Stunden aufgenommene Lichtmenge, gleitend und
    ohne Reset um Mitternacht - das Verhalten, das dieser Sensor immer hatte.

    Neu ist nur der Unterbau: statt einer selbst gefuehrten Messreihe im
    Speicher rechnet jetzt Home Assistants Statistik-Sensor mit der Kennzahl
    "change" ueber einem 24-Stunden-Fenster. Das ist dieselbe Rechnung
    (Zaehlerstand jetzt minus Zaehlerstand vor 24 Stunden), nur dass HA die
    Messwerte haelt und aus der Recorder-Datenbank speist.
    """

    _attr_has_entity_name = True
    _attr_device_class = ATTR_DLI
    _attr_icon = ICON_DLI
    _attr_suggested_display_precision = 2
    _attr_translation_key = "dli"

    def __init__(
        self,
        hass: HomeAssistant,
        config: ConfigEntry,
        illuminance_integration_sensor: Entity,
        plantdevice: Entity,
    ) -> None:
        """Initialize the sensor"""
        self._plant = plantdevice

        statistics_kwargs = {
            "source_entity_id": illuminance_integration_sensor.entity_id,
            "name": READING_DLI,
            "unique_id": f"{config.entry_id}-dli",
            "state_characteristic": "change",
            "samples_max_buffer_size": None,  # unbegrenzt, das Fenster steuert max_age
            "samples_max_age": timedelta(hours=24),
            "samples_keep_last": True,
            "precision": 2,
            "percentile": 50,  # fuer "change" ohne Bedeutung, aber Pflichtargument
        }
        if _STATISTICS_SENSOR_ACCEPTS_HASS:
            statistics_kwargs["hass"] = hass
        super().__init__(**statistics_kwargs)
        # StatisticsSensor setzt _attr_name aus dem name-Argument. Das Attribut
        # muss weg - nicht auf None gesetzt: HA nimmt die Uebersetzung nur,
        # wenn _attr_name gar nicht existiert. None hiesse "kein Name".
        if hasattr(self, "_attr_name"):
            del self._attr_name

    @property
    def native_unit_of_measurement(self) -> str:
        """Einheit fest auf DLI statt der Einheit des Quellsensors."""
        return UNIT_DLI

    @property
    def device_info(self) -> DeviceInfo:
        """Return device info."""
        return DeviceInfo(identifiers={(DOMAIN, self._plant.unique_id)})

    async def async_will_remove_from_hass(self) -> None:
        """Den Aufraeum-Timer beim Entfernen abbestellen.

        StatisticsSensor legt seinen Purge-Timer ueber
        async_track_point_in_utc_time an, meldet ihn aber - anders als seine
        State-Listener - nicht bei async_on_remove an. Er ueberlebt sonst die
        Entitaet. _async_cancel_update_listener ist private HA-API, deshalb
        abgesichert aufgerufen.
        """
        await super().async_will_remove_from_hass()
        abbestellen = getattr(self, "_async_cancel_update_listener", None)
        if abbestellen is not None:
            abbestellen()


class PlantDummyStatus(SensorEntity):
    """Simple dummy sensors. Parent class"""

    _attr_has_entity_name = True

    def __init__(
        self, hass: HomeAssistant, config: ConfigEntry, plantdevice: Entity
    ) -> None:
        """Initialize the dummy sensor."""
        self._config = config
        self._default_state = STATE_UNKNOWN
        self._plant = plantdevice

        if not self._attr_native_value or self._attr_native_value == STATE_UNKNOWN:
            self._attr_native_value = self._default_state

    # @property
    # def device_info(self) -> dict:
    #     """Device info for devices"""
    #     return {
    #         "identifiers": {(DOMAIN, self._plant.unique_id)},
    #     }


class PlantDummyIlluminance(PlantDummyStatus):
    """Dummy sensor"""


    _attr_translation_key = "dummy_illuminance"
    def __init__(
        self, hass: HomeAssistant, config: ConfigEntry, plantdevice: Entity
    ) -> None:
        """Init the dummy sensor"""
        self._attr_unique_id = f"{config.entry_id}-dummy-illuminance"
        self._attr_icon = ICON_ILLUMINANCE
        self._attr_native_unit_of_measurement = LIGHT_LUX
        self._attr_native_value = random.randint(20, 50) * 1000

        super().__init__(hass, config, plantdevice)

    async def async_update(self) -> int:
        """Give out a dummy value"""
        if datetime.now().hour < 5:
            self._attr_native_value = random.randint(1, 10) * 100
        elif datetime.now().hour < 15:
            self._attr_native_value = random.randint(20, 50) * 1000
        else:
            self._attr_native_value = random.randint(1, 10) * 100

    @property
    def device_class(self) -> str:
        """Device class"""
        return SensorDeviceClass.ILLUMINANCE


class PlantDummyConductivity(PlantDummyStatus):
    """Dummy sensor"""


    _attr_translation_key = "dummy_conductivity"
    def __init__(
        self, hass: HomeAssistant, config: ConfigEntry, plantdevice: Entity
    ) -> None:
        """Init the dummy sensor"""
        self._attr_unique_id = f"{config.entry_id}-dummy-conductivity"
        self._attr_icon = ICON_CONDUCTIVITY
        self._attr_native_unit_of_measurement = UNIT_CONDUCTIVITY
        self._attr_native_value = random.randint(40, 200) * 10

        super().__init__(hass, config, plantdevice)

    async def async_update(self) -> int:
        """Give out a dummy value"""
        self._attr_native_value = random.randint(40, 200) * 10

    @property
    def device_class(self) -> str:
        """Device class"""
        return ATTR_CONDUCTIVITY


class PlantDummyMoisture(PlantDummyStatus):
    """Dummy sensor"""


    _attr_translation_key = "dummy_moisture"
    def __init__(
        self, hass: HomeAssistant, config: ConfigEntry, plantdevice: Entity
    ) -> None:
        """Init the dummy sensor"""
        self._attr_unique_id = f"{config.entry_id}-dummy-moisture"
        self._attr_icon = ICON_MOISTURE
        self._attr_native_unit_of_measurement = PERCENTAGE
        self._attr_native_value = random.randint(10, 70)

        super().__init__(hass, config, plantdevice)

    async def async_update(self) -> None:
        """Give out a dummy value"""
        self._attr_native_value = random.randint(10, 70)

    @property
    def device_class(self) -> str:
        """Device class"""
        return ATTR_MOISTURE


class PlantDummyTemperature(PlantDummyStatus):
    """Dummy sensor"""


    _attr_translation_key = "dummy_temperature"
    def __init__(
        self, hass: HomeAssistant, config: ConfigEntry, plantdevice: Entity
    ) -> None:
        """Init the dummy sensor"""
        self._attr_unique_id = f"{config.entry_id}-dummy-temperature"
        self._attr_icon = ICON_TEMPERATURE
        self._attr_native_unit_of_measurement = UnitOfTemperature.CELSIUS
        self._attr_native_value = random.randint(15, 20)

        super().__init__(hass, config, plantdevice)

    async def async_update(self) -> int:
        """Give out a dummy value"""
        self._attr_native_value = random.randint(15, 20)

    @property
    def device_class(self) -> str:
        """Device class"""
        return SensorDeviceClass.TEMPERATURE


class PlantDummyHumidity(PlantDummyStatus):
    """Dummy sensor"""


    _attr_translation_key = "dummy_humidity"
    def __init__(
        self, hass: HomeAssistant, config: ConfigEntry, plantdevice: Entity
    ) -> None:
        """Init the dummy sensor"""
        self._attr_unique_id = f"{config.entry_id}-dummy-humidity"
        self._attr_icon = ICON_HUMIDITY
        self._attr_native_unit_of_measurement = PERCENTAGE
        super().__init__(hass, config, plantdevice)
        self._attr_native_value = random.randint(25, 90)

    async def async_update(self) -> int:
        """Give out a dummy value"""
        test = random.randint(0, 100)
        if test > 50:
            self._attr_native_value = random.randint(25, 90)

    @property
    def device_class(self) -> str:
        """Device class"""
        return SensorDeviceClass.HUMIDITY


class CycleMedianSensor(SensorEntity):
    """Sensor that shows median values for a cycle."""

    def __init__(
        self,
        hass: HomeAssistant,
        config_entry: ConfigEntry,
        plant: PlantDevice,
        sensor_type: str,
    ) -> None:
        """Initialize the sensor."""
        # hass wird von HA's Entity.add_to_platform automatisch gesetzt —
        # nicht via self.hass = hass überschreiben (HA-Pattern). hass-Argument
        # nur lokal in __init__ verwenden, falls Units etc. nötig.
        self.config_entry = config_entry
        self.plant = plant
        self._sensor_type = sensor_type
        self._attr_has_entity_name = True
        self._attr_unique_id = f"{config_entry.entry_id}-median-{sensor_type}"

        # translation_key pro sensor_type — HA wählt den passenden
        # Übersetzungs-Eintrag aus entity.sensor.{key}.name.
        self._attr_translation_key = f"median_{sensor_type}"

        # Setze Icon und Unit basierend auf Sensor-Typ
        if sensor_type == "temperature":
            self._attr_native_unit_of_measurement = hass.config.units.temperature_unit
            self._attr_icon = ICON_TEMPERATURE
            self._attr_device_class = SensorDeviceClass.TEMPERATURE
        elif sensor_type == "moisture":
            self._attr_native_unit_of_measurement = PERCENTAGE
            self._attr_icon = ICON_MOISTURE
            self._attr_device_class = ATTR_MOISTURE
        elif sensor_type == "conductivity":
            self._attr_native_unit_of_measurement = UNIT_CONDUCTIVITY
            self._attr_icon = ICON_CONDUCTIVITY
            self._attr_device_class = ATTR_CONDUCTIVITY
        elif sensor_type == "illuminance":
            self._attr_native_unit_of_measurement = LIGHT_LUX
            self._attr_icon = ICON_ILLUMINANCE
            self._attr_device_class = SensorDeviceClass.ILLUMINANCE
        elif sensor_type == "humidity":
            self._attr_native_unit_of_measurement = PERCENTAGE
            self._attr_icon = ICON_HUMIDITY
            self._attr_device_class = SensorDeviceClass.HUMIDITY
        elif sensor_type == "ph":  # Neuer pH Sensor
            self._attr_native_unit_of_measurement = None  # pH hat keine Einheit
            self._attr_icon = ICON_PH
            self._attr_device_class = SensorDeviceClass.PH
        elif sensor_type == "ppfd":
            self._attr_native_unit_of_measurement = UNIT_PPFD
            self._attr_icon = ICON_PPFD
            self._attr_device_class = None
            self._attr_entity_category = EntityCategory.DIAGNOSTIC
        elif sensor_type == "dli":
            self._attr_native_unit_of_measurement = UNIT_DLI
            self._attr_icon = ICON_DLI
            self._attr_device_class = ATTR_DLI
        elif sensor_type == "total_integral":
            self._attr_native_unit_of_measurement = UNIT_DLI
            self._attr_icon = ICON_DLI
            self._attr_device_class = None
            self._attr_entity_category = EntityCategory.DIAGNOSTIC
        elif sensor_type == "moisture_consumption":
            self._attr_native_unit_of_measurement = UNIT_VOLUME
            self._attr_icon = ICON_WATER_CONSUMPTION
            self._attr_device_class = None
        elif sensor_type == "total_water_consumption":
            self._attr_native_unit_of_measurement = UNIT_VOLUME
            self._attr_icon = ICON_WATER_CONSUMPTION
            self._attr_device_class = None
            self._attr_entity_category = EntityCategory.DIAGNOSTIC
        elif sensor_type == "fertilizer_consumption":
            self._attr_native_unit_of_measurement = UNIT_CONDUCTIVITY_MILLI
            self._attr_icon = ICON_FERTILIZER_CONSUMPTION
            self._attr_device_class = None
        elif sensor_type == "total_fertilizer_consumption":
            self._attr_native_unit_of_measurement = UNIT_CONDUCTIVITY_MILLI
            self._attr_icon = ICON_FERTILIZER_CONSUMPTION
            self._attr_device_class = None
            self._attr_entity_category = EntityCategory.DIAGNOSTIC
        elif sensor_type == "power_consumption":
            self._attr_native_unit_of_measurement = "W"  # Watt für aktuelle Leistung
            self._attr_icon = ICON_POWER_CONSUMPTION
            self._attr_device_class = SensorDeviceClass.POWER
            self._attr_state_class = SensorStateClass.MEASUREMENT
        elif sensor_type == "total_power_consumption":  # Füge Total Power Consumption hinzu
            self._attr_native_unit_of_measurement = "kWh"
            self._attr_icon = ICON_POWER_CONSUMPTION
            self._attr_device_class = SensorDeviceClass.ENERGY
            self._attr_state_class = SensorStateClass.TOTAL_INCREASING
            self._attr_entity_category = EntityCategory.DIAGNOSTIC

        self._attr_native_value = None
        self._attr_should_poll = False

    @property
    def device_info(self) -> DeviceInfo:
        """Return device info."""
        return DeviceInfo(identifiers={(DOMAIN, self.plant.unique_id)})

    @property
    def state(self):
        """Return the median value."""
        return self.plant._median_sensors.get(self._sensor_type)

    @property
    def extra_state_attributes(self):
        """Return additional sensor attributes."""
        aggregation_method = self.plant._plant_info.get('aggregations', {}).get(
            self._sensor_type, DEFAULT_AGGREGATIONS[self._sensor_type]
        )
        return {
            "member_plants": self.plant._member_plants,
            "aggregation_method": aggregation_method
        }

    async def async_update(self) -> None:
        """Update the sensor."""
        self.plant._update_median_sensors()


    @property
    def state_class(self):
        return SensorStateClass.MEASUREMENT


def _shift_history(history: list, before, after) -> list:
    """Move a consumption window onto a new scale of the reading it sums.

    Changing a factor that rescales the reading moves it without anything being
    consumed, and the summing sensor would count the step between the last
    value on the old scale and the first on the new one -- 16 points for an EC
    factor of 0.015 at 2100 uS/cm. Shifting the stored values by the same
    amount keeps every difference already counted and makes that step zero.
    """
    try:
        delta = float(after) - float(before)
    except (TypeError, ValueError):
        return history
    return [(t, v + delta) for t, v in history]


class PlantCurrentMoistureConsumption(RestoreSensor):
    _attr_state_class = SensorStateClass.MEASUREMENT

    """Sensor to track water consumption based on moisture drop."""


    _attr_has_entity_name = True
    _attr_translation_key = "moisture_consumption"
    def __init__(
        self,
        hass: HomeAssistant,
        config: ConfigEntry,
        plant_device: Entity,
    ) -> None:
        """Initialize the sensor."""
        self._hass = hass
        self._config = config
        self._plant = plant_device
        self._attr_unique_id = f"{config.entry_id}-moisture-consumption"
        self._attr_native_unit_of_measurement = UNIT_VOLUME
        self._attr_icon = ICON_WATER_CONSUMPTION
        self._history = []
        self._last_update = None
        self._attr_native_value = 0  # Starte immer bei 0
        
        # Bei Neuerstellung explizit auf 0 setzen
        if config.data[FLOW_PLANT_INFO].get(ATTR_IS_NEW_PLANT, False):
            self._attr_native_value = 0
            self._history = []

    @property
    def device_info(self) -> DeviceInfo:
        """Return device info."""
        return DeviceInfo(identifiers={(DOMAIN, self._plant.unique_id)})

    @property
    def extra_state_attributes(self) -> dict:
        """Return additional sensor attributes."""
        return {
            "pot_size": self._plant.pot_size.native_value if self._plant.pot_size else None,
            "water_capacity": self._plant.water_capacity.native_value if self._plant.water_capacity else None,
            "last_update": self._last_update,
        }

    @property
    def extra_restore_state_data(self) -> PlantHistoryExtraStoredData:
        """Das 24h-Fenster über Neustarts hinweg sichern.

        Bewusst nicht als State-Attribut: Attribute schreibt der Recorder bei
        jeder Zustandsänderung vollständig in die Verlaufsdatenbank, was hier
        alle paar Minuten eine komplette Kopie der Messreihe bedeutete. Über
        extra_restore_state_data landen die Daten nur in core.restore_state,
        also genau dort, wo sie für den Neustart gebraucht werden.
        """
        return PlantHistoryExtraStoredData(
            self.native_value,
            self.native_unit_of_measurement,
            [(t.isoformat(), v) for t, v in self._history],
        )

    async def async_added_to_hass(self) -> None:
        """Handle entity which will be added."""
        await super().async_added_to_hass()

        if not self._config.data[FLOW_PLANT_INFO].get(ATTR_IS_NEW_PLANT, False):
            # Native value: bevorzugt aus async_get_last_sensor_data (überlebt UNAVAILABLE
            # beim Integration-Reload), Fallback last_state.
            last_data = await self.async_get_last_sensor_data()
            restored = False
            if last_data is not None and last_data.native_value is not None:
                try:
                    self._attr_native_value = float(last_data.native_value)
                    restored = True
                except (TypeError, ValueError):
                    pass
            last_state = await self.async_get_last_state()
            if not restored and last_state and last_state.state not in (STATE_UNKNOWN, STATE_UNAVAILABLE):
                try:
                    self._attr_native_value = float(last_state.state)
                except (TypeError, ValueError):
                    pass
            # Attribute (last_update + _history) auch wenn state UNAVAILABLE war.
            if last_state:
                if last_state.attributes.get("last_update"):
                    self._last_update = last_state.attributes["last_update"]
                # Neu: aus den Restore-Daten. Der Rückfall auf das alte Attribut
                # greift genau einmal, beim ersten Start nach dem Update.
                extra = await self.async_get_last_extra_data()
                hist_json = None
                if extra is not None:
                    wieder = PlantHistoryExtraStoredData.from_dict(extra.as_dict())
                    if wieder is not None:
                        hist_json = wieder.history
                if not hist_json:
                    hist_json = last_state.attributes.get("history_json")
                if hist_json:
                    try:
                        self._history = [
                            (dt_util.parse_datetime(t), float(v))
                            for t, v in hist_json
                            if dt_util.parse_datetime(t) is not None
                        ]
                    except (TypeError, ValueError):
                        self._history = []

        # Track moisture sensor changes
        async_track_state_change_event(
            self._hass,
            [self._plant.sensor_moisture.entity_id],
            self._state_changed_event,
        )

    @callback
    def _state_changed_event(self, event):
        """Handle moisture sensor state changes."""
        if self._config.data[FLOW_PLANT_INFO].get(ATTR_IS_NEW_PLANT, False):
            return  # Bei neuer Plant keine Änderungen verarbeiten

        new_state = event.data.get("new_state")
        if not new_state or new_state.state in (STATE_UNKNOWN, STATE_UNAVAILABLE):
            return

        try:
            # Auf dem geglaetteten Wert rechnen, solange die Pflanze ihn liefert.
            # Der veroeffentlichte Messwert zappelt um einen halben Prozentpunkt
            # zwischen zwei Messungen, und weil hier jeder Abwaertsschritt
            # aufaddiert wird, zaehlt dieses Zappeln als Verbrauch -- je haeufiger
            # eine Sonde meldet, desto mehr Wasser scheint die Pflanze zu ziehen.
            smoothed = getattr(self._plant.sensor_moisture, "smoothed_value", None)
            current_value = float(new_state.state) if smoothed is None else smoothed
            current_time = dt_util.utcnow()

            # Add to history
            self._history.append((current_time, current_value))

            # Remove entries older than 24 hours
            cutoff_time = current_time - timedelta(hours=24)
            self._history = [(t, v) for t, v in self._history if t >= cutoff_time]
            
            if len(self._history) >= 2:
                # Calculate total moisture drop
                drops = []
                for i in range(1, len(self._history)):
                    if self._history[i][1] < self._history[i-1][1]:  # Only negative changes
                        drop = self._history[i-1][1] - self._history[i][1]
                        drops.append(drop)
                
                total_drop = sum(drops)
                
                # Convert moisture drop to volume
                if self._plant.pot_size and self._plant.water_capacity:
                    pot_size = self._plant.pot_size.native_value
                    water_capacity = self._plant.water_capacity.native_value / 100  # Convert from % to decimal
                    volume_drop = (total_drop / 100) * pot_size * water_capacity  # Convert from % to L
                    
                    self._attr_native_value = round(volume_drop, 2)
                    self._last_update = current_time.isoformat()
                    self.async_write_ha_state()
                
        except (TypeError, ValueError):
            pass

    def rebase(self, before, after) -> None:
        """Shift the window after the moisture reading was rescaled."""
        self._history = _shift_history(self._history, before, after)


class PlantCurrentFertilizerConsumption(RestoreSensor):
    _attr_state_class = SensorStateClass.MEASUREMENT

    """Sensor to track fertilizer consumption based on conductivity drop."""


    _attr_has_entity_name = True
    _attr_translation_key = "fertilizer_consumption"
    def __init__(
        self,
        hass: HomeAssistant,
        config: ConfigEntry,
        plant_device: Entity,
    ) -> None:
        """Initialize the sensor."""
        self._hass = hass
        self._config = config
        self._plant = plant_device
        self._attr_unique_id = f"{config.entry_id}-fertilizer-consumption"
        self._attr_native_unit_of_measurement = UNIT_CONDUCTIVITY_MILLI
        self._attr_icon = ICON_FERTILIZER_CONSUMPTION
        self._history = []
        self._last_update = None
        self._attr_native_value = 0  # Starte immer bei 0
        self._last_value = None  # Initialisiere _last_value

        # Bei Neuerstellung explizit auf 0 setzen
        if config.data[FLOW_PLANT_INFO].get(ATTR_IS_NEW_PLANT, False):
            self._attr_native_value = 0
            self._history = []

    @property
    def device_info(self) -> DeviceInfo:
        """Return device info."""
        return DeviceInfo(identifiers={(DOMAIN, self._plant.unique_id)})

    @property
    def extra_state_attributes(self) -> dict:
        """Return additional sensor attributes."""
        return {
            "last_update": self._last_update,
        }

    @property
    def extra_restore_state_data(self) -> PlantHistoryExtraStoredData:
        """Das 24h-Fenster über Neustarts hinweg sichern.

        Bewusst nicht als State-Attribut: Attribute schreibt der Recorder bei
        jeder Zustandsänderung vollständig in die Verlaufsdatenbank, was hier
        alle paar Minuten eine komplette Kopie der Messreihe bedeutete. Über
        extra_restore_state_data landen die Daten nur in core.restore_state,
        also genau dort, wo sie für den Neustart gebraucht werden.
        """
        return PlantHistoryExtraStoredData(
            self.native_value,
            self.native_unit_of_measurement,
            [(t.isoformat(), v) for t, v in self._history],
        )

    async def async_added_to_hass(self) -> None:
        """Handle entity which will be added."""
        await super().async_added_to_hass()

        if not self._config.data[FLOW_PLANT_INFO].get(ATTR_IS_NEW_PLANT, False):
            # Native value über async_get_last_sensor_data (überlebt UNAVAILABLE),
            # fällt auf last_state zurück. KEINE µS→mS Migration mehr — die hat
            # legitime hohe mS-Werte (>100) fälschlich auf /1000 gestaucht und
            # damit kumulative Sensoren bei jedem Restart zerschossen.
            last_data = await self.async_get_last_sensor_data()
            restored = False
            if last_data is not None and last_data.native_value is not None:
                try:
                    self._attr_native_value = float(last_data.native_value)
                    restored = True
                except (TypeError, ValueError):
                    pass
            last_state = await self.async_get_last_state()
            if not restored and last_state and last_state.state not in (STATE_UNKNOWN, STATE_UNAVAILABLE):
                try:
                    self._attr_native_value = float(last_state.state)
                except (TypeError, ValueError):
                    pass
            if last_state:
                if last_state.attributes.get("last_update"):
                    self._last_update = last_state.attributes["last_update"]
                # Neu: aus den Restore-Daten. Der Rückfall auf das alte Attribut
                # greift genau einmal, beim ersten Start nach dem Update.
                extra = await self.async_get_last_extra_data()
                hist_json = None
                if extra is not None:
                    wieder = PlantHistoryExtraStoredData.from_dict(extra.as_dict())
                    if wieder is not None:
                        hist_json = wieder.history
                if not hist_json:
                    hist_json = last_state.attributes.get("history_json")
                if hist_json:
                    try:
                        self._history = [
                            (dt_util.parse_datetime(t), float(v))
                            for t, v in hist_json
                            if dt_util.parse_datetime(t) is not None
                        ]
                    except (TypeError, ValueError):
                        self._history = []

        # Track conductivity sensor changes
        async_track_state_change_event(
            self._hass,
            [self._plant.sensor_conductivity.entity_id],
            self._state_changed_event,
        )

    @callback
    def _state_changed_event(self, event):
        """Handle conductivity sensor state changes."""
        if self._config.data[FLOW_PLANT_INFO].get(ATTR_IS_NEW_PLANT, False):
            return  # Bei neuer Plant keine Änderungen verarbeiten

        new_state = event.data.get("new_state")
        if not new_state or new_state.state in (STATE_UNKNOWN, STATE_UNAVAILABLE):
            return

        try:
            current_value = float(new_state.state)
            current_time = dt_util.utcnow()

            # 24h-Rolling-Window analog MoistureConsumption: gezaehlt wird, was die
            # Pflanze aufnimmt, also die RUECKGAENGE der Leitfaehigkeit (µS/cm),
            # umgerechnet auf mS/cm. Vorher summierte der Sensor die Anstiege --
            # das ist die zugefuehrte Menge, nicht der Verbrauch, und damit die
            # Gegenrichtung zum Wasserverbrauch, der schon immer die Abfaelle zaehlt.
            self._history.append((current_time, current_value))
            cutoff_time = current_time - timedelta(hours=24)
            self._history = [(t, v) for t, v in self._history if t >= cutoff_time]

            if len(self._history) >= 2:
                drops_us = sum(
                    self._history[i-1][1] - self._history[i][1]
                    for i in range(1, len(self._history))
                    if self._history[i][1] < self._history[i-1][1]
                )
                self._attr_native_value = round(drops_us / 1000.0, 3)
                self._last_update = current_time.isoformat()
                self.async_write_ha_state()

        except (TypeError, ValueError):
            pass

    def rebase(self, before, after) -> None:
        """Shift the window after the conductivity reading was rescaled."""
        self._history = _shift_history(self._history, before, after)


class PlantTotalWaterConsumption(RestoreSensor):
    # MEASUREMENT (nicht TOTAL_INCREASING) damit Statistics mean/min/max
    # liefern — der Brokkoli-Graph nutzt rangeArea + line, beides braucht
    # diese Felder. Bei TOTAL_INCREASING wären mean/min/max null und der
    # ApexCharts-Renderer wirft "parser Error" beim Multiplizieren mit scale.
    _attr_state_class = SensorStateClass.MEASUREMENT


    _attr_has_entity_name = True
    _attr_translation_key = "total_water_consumption"
    def __init__(
        self,
        hass: HomeAssistant,
        config: ConfigEntry,
        plant_device: Entity,
    ) -> None:
        """Initialize the sensor."""
        self._hass = hass
        self._config = config
        self._plant = plant_device
        self._attr_unique_id = f"{config.entry_id}-total-water-consumption"
        self._attr_native_unit_of_measurement = UNIT_VOLUME
        self._attr_icon = ICON_WATER_CONSUMPTION
        self._attr_entity_category = EntityCategory.DIAGNOSTIC  # Füge Entity-Kategorie hinzu
        self._history = []
        self._last_update = None
        self._last_value = None  # Für Diff-Tracking auf restaurierten Wert
        self._attr_native_value = 0  # Starte immer bei 0
        
        # Bei Neuerstellung explizit auf 0 setzen
        if config.data[FLOW_PLANT_INFO].get(ATTR_IS_NEW_PLANT, False):
            self._attr_native_value = 0
            self._history = []

    @property
    def entity_category(self) -> str:
        """The entity category"""
        return EntityCategory.DIAGNOSTIC

    @property
    def device_info(self) -> DeviceInfo:
        """Return device info."""
        return DeviceInfo(identifiers={(DOMAIN, self._plant.unique_id)})

    @property
    def extra_state_attributes(self) -> dict:
        """Return additional sensor attributes."""
        return {
            "pot_size": self._plant.pot_size.native_value if self._plant.pot_size else None,
            "water_capacity": self._plant.water_capacity.native_value if self._plant.water_capacity else None,
            "last_update": self._last_update,
        }

    async def async_added_to_hass(self) -> None:
        """Handle entity which will be added."""
        await super().async_added_to_hass()

        if not self._config.data[FLOW_PLANT_INFO].get(ATTR_IS_NEW_PLANT, False):
            # Native value über async_get_last_sensor_data (überlebt UNAVAILABLE).
            last_data = await self.async_get_last_sensor_data()
            restored = False
            if last_data is not None and last_data.native_value is not None:
                try:
                    self._attr_native_value = float(last_data.native_value)
                    restored = True
                except (TypeError, ValueError):
                    pass
            last_state = await self.async_get_last_state()
            if not restored and last_state and last_state.state not in (STATE_UNKNOWN, STATE_UNAVAILABLE):
                try:
                    self._attr_native_value = float(last_state.state)
                except (TypeError, ValueError):
                    pass
            if last_state and last_state.attributes.get("last_update"):
                self._last_update = last_state.attributes["last_update"]

        # Track moisture sensor changes
        async_track_state_change_event(
            self._hass,
            [self._plant.sensor_moisture.entity_id],
            self._state_changed_event,
        )

    @callback
    def _state_changed_event(self, event):
        """Handle moisture sensor state changes."""
        if self._config.data[FLOW_PLANT_INFO].get(ATTR_IS_NEW_PLANT, False):
            return  # Bei neuer Plant keine Änderungen verarbeiten

        new_state = event.data.get("new_state")
        if not new_state or new_state.state in (STATE_UNKNOWN, STATE_UNAVAILABLE):
            return

        try:
            current_value = float(new_state.state)
            current_time = dt_util.utcnow()

            # Diff-Tracking: addiere Drop (% -> Liter) zum bestehenden (restaurierten) Wert.
            # Kein _history-Rebuild — Overwrite würde nach HA-Restart den Total auf 0 setzen.
            if self._last_value is not None and current_value < self._last_value:
                if self._plant.pot_size and self._plant.water_capacity:
                    pot_size = self._plant.pot_size.native_value
                    water_capacity = self._plant.water_capacity.native_value / 100
                    drop_pct = self._last_value - current_value
                    volume = (drop_pct / 100) * pot_size * water_capacity
                    if self._attr_native_value is None:
                        self._attr_native_value = 0
                    self._attr_native_value = round(self._attr_native_value + volume, 2)
                    self._last_update = current_time.isoformat()
                    self.async_write_ha_state()

            self._last_value = current_value

        except (TypeError, ValueError):
            pass


class PlantTotalFertilizerConsumption(RestoreSensor):
    # MEASUREMENT siehe PlantTotalWaterConsumption-Begründung.
    _attr_state_class = SensorStateClass.MEASUREMENT


    _attr_has_entity_name = True
    _attr_translation_key = "total_fertilizer_consumption"
    def __init__(
        self,
        hass: HomeAssistant,
        config: ConfigEntry,
        plant_device: Entity,
    ) -> None:
        """Initialize the sensor."""
        self._hass = hass
        self._config = config
        self._plant = plant_device
        self._attr_unique_id = f"{config.entry_id}-total-fertilizer-consumption"
        self._attr_native_unit_of_measurement = UNIT_CONDUCTIVITY_MILLI
        self._attr_icon = ICON_FERTILIZER_CONSUMPTION
        self._attr_entity_category = EntityCategory.DIAGNOSTIC  # Füge Entity-Kategorie hinzu
        self._history = []
        self._last_update = None
        self._attr_native_value = 0  # Starte immer bei 0
        self._last_value = None  # Initialisiere _last_value
    
        # Bei Neuerstellung explizit auf 0 setzen
        if config.data[FLOW_PLANT_INFO].get(ATTR_IS_NEW_PLANT, False):
            self._attr_native_value = 0
            self._history = []

    @property
    def entity_category(self) -> str:
        """The entity category"""
        return EntityCategory.DIAGNOSTIC

    @property
    def device_info(self) -> DeviceInfo:
        """Return device info."""
        return DeviceInfo(identifiers={(DOMAIN, self._plant.unique_id)})

    @property
    def extra_state_attributes(self) -> dict:
        """Return additional sensor attributes."""
        return {
            "last_update": self._last_update,
        }

    async def async_added_to_hass(self) -> None:
        """Handle entity which will be added."""
        await super().async_added_to_hass()

        # Restore previous state
        last_state = await self.async_get_last_state()
        if last_state and last_state.state not in (STATE_UNKNOWN, STATE_UNAVAILABLE):
            try:
                if not self._config.data[FLOW_PLANT_INFO].get(ATTR_IS_NEW_PLANT, False):
                    self._attr_native_value = float(last_state.state)
            except (TypeError, ValueError):
                self._attr_native_value = 0

        # Track conductivity sensor changes
        async_track_state_change_event(
            self._hass,
            [self._plant.sensor_conductivity.entity_id],
            self._state_changed_event,
        )

    @callback
    def _state_changed_event(self, event):
        """Handle conductivity sensor state changes."""
        if self._config.data[FLOW_PLANT_INFO].get(ATTR_IS_NEW_PLANT, False):
            return  # Bei neuer Plant keine Änderungen verarbeiten

        new_state = event.data.get("new_state")
        if not new_state or new_state.state in (STATE_UNKNOWN, STATE_UNAVAILABLE):
            return

        try:
            current_value = float(new_state.state)

            # Source-Sensor in µS/cm — akkumuliert in mS/cm (/1000).
            if self._last_value is not None:
                if current_value > self._last_value:
                    increase_milli = (current_value - self._last_value) / 1000.0
                    self._attr_native_value = round(self._attr_native_value + increase_milli, 3)

            # Speichere aktuellen Wert für nächste Berechnung
            self._last_value = current_value
            self.async_write_ha_state()

        except (TypeError, ValueError):
            pass


class PlantCurrentPowerConsumption(RestoreSensor):
    """Power consumption sensor for a plant."""


    _attr_has_entity_name = True
    _attr_translation_key = "current_power_consumption"
    def __init__(
        self, hass: HomeAssistant, config: ConfigEntry, plantdevice: Entity
    ) -> None:
        """Initialize the sensor."""
        super().__init__()
        self._hass = hass
        self._config = config
        self._plant = plantdevice
        self._attr_unique_id = f"{config.entry_id}-current-power-consumption"
        self._attr_icon = ICON_POWER_CONSUMPTION
        self._attr_native_unit_of_measurement = "W"  # Watt statt kWh
        self._attr_device_class = SensorDeviceClass.POWER  # POWER statt ENERGY
        self._attr_state_class = SensorStateClass.MEASUREMENT  # MEASUREMENT statt TOTAL_INCREASING
        self._last_value = None
        self._last_time = None
        self._attr_native_value = 0  # Starte immer bei 0
        
        # Bei Neuerstellung explizit auf 0 setzen
        if config.data[FLOW_PLANT_INFO].get(ATTR_IS_NEW_PLANT, False):
            self._attr_native_value = 0
            self._last_value = None
            self._last_time = None

    @property
    def device_info(self) -> DeviceInfo:
        """Return device info."""
        return DeviceInfo(identifiers={(DOMAIN, self._plant.unique_id)})

    async def async_added_to_hass(self) -> None:
        """Handle entity which will be added."""
        await super().async_added_to_hass()

        if self._plant.total_power_consumption:
            async_track_state_change_event(
                self._hass,
                [self._plant.total_power_consumption.entity_id],
                self._state_changed_event,
            )

    @callback
    def _state_changed_event(self, event):
        """Recalculate Watt only when the cumulative kWh sensor actually changes.

        Poll-based recalculation compared two arbitrary points in time that
        don't necessarily line up with when the source sensor itself ticked,
        so a burst of accumulated kWh landing just after a poll got divided by
        a much-too-short time_diff — producing unrealistic power spikes.
        """
        new_state = event.data.get("new_state")
        if not new_state or new_state.state in (STATE_UNKNOWN, STATE_UNAVAILABLE):
            return

        try:
            current_value = float(new_state.state)
            current_time = dt_util.utcnow()

            # Berechne aktuelle Leistung in Watt
            if self._last_value is not None and self._last_time is not None:
                time_diff = (current_time - self._last_time).total_seconds()
                if time_diff > 0:
                    # Umrechnung von kWh/s in Watt
                    power = ((current_value - self._last_value) * 3600 * 1000) / time_diff
                    self._attr_native_value = max(0, round(power, 0))  # Keine Nachkommastellen

            # Speichere aktuelle Werte für nächste Berechnung
            self._last_value = current_value
            self._last_time = current_time
            self.async_write_ha_state()

        except (TypeError, ValueError):
            pass


class PlantTotalPowerConsumption(RestoreSensor):
    """Entity class to calculate total power consumption without 24h window"""

    _unsub_external_sensor: CALLBACK_TYPE | None = None

    _attr_has_entity_name = True
    _attr_translation_key = "total_power_consumption"
    def __init__(
        self,
        hass: HomeAssistant,
        config: ConfigEntry,
        plant_device: Entity,
    ) -> None:
        """Initialize the sensor."""
        super().__init__()
        self._hass = hass
        self._config = config
        self._plant = plant_device
        self._attr_unique_id = f"{config.entry_id}-total-power-consumption"
        self._external_sensor = config.data[FLOW_PLANT_INFO].get(FLOW_SENSOR_POWER_CONSUMPTION)
        self._attr_icon = ICON_POWER_CONSUMPTION
        self._attr_native_unit_of_measurement = "kWh"
        self._attr_device_class = SensorDeviceClass.ENERGY
        self._attr_state_class = SensorStateClass.TOTAL_INCREASING
        self._attr_entity_category = EntityCategory.DIAGNOSTIC  # Füge Entity-Kategorie hinzu
        self._last_value = None
        self._attr_native_value = 0  # Starte immer bei 0
        
        # Bei Neuerstellung explizit auf 0 setzen
        if config.data[FLOW_PLANT_INFO].get(ATTR_IS_NEW_PLANT, False):
            self._attr_native_value = 0
            self._last_value = None

    @property
    def entity_category(self) -> str:
        """The entity category"""
        return EntityCategory.DIAGNOSTIC

    @property
    def device_info(self) -> DeviceInfo:
        """Return device info."""
        return DeviceInfo(identifiers={(DOMAIN, self._plant.unique_id)})

    @property
    def external_sensor(self) -> str:
        """The external sensor we are tracking"""
        return self._external_sensor

    @property
    def extra_state_attributes(self) -> dict:
        """Expose external_sensor wie die anderen Plant-Sensoren — sonst kann die
        Card nicht den aktuell konfigurierten Source-Sensor vor-auswählen."""
        return {"external_sensor": self._external_sensor} if self._external_sensor else {}

    def replace_external_sensor(self, new_sensor: str | None) -> None:
        """Modify the external sensor"""
        _LOGGER.info("Setting %s external sensor to %s", self.entity_id, new_sensor)
        self._external_sensor = new_sensor
        self._track_external_sensor()
        if not self._external_sensor:
            self._attr_native_value = 0
        # Beim Setup weist die Plattform den externen Sensor zu, bevor
        # async_add_entities die Entity fertig hinzugefuegt hat -- dann ist hass
        # noch None und async_write_ha_state wirft, was den kompletten
        # Plattform-Aufbau abbricht. Den Zustand schreibt HA ohnehin, sobald die
        # Entity hinzugefuegt ist.
        if self.hass is None:
            return
        self.async_write_ha_state()


    async def async_added_to_hass(self) -> None:
        """Handle entity which will be added."""
        await super().async_added_to_hass()

        # Restore previous state
        last_state = await self.async_get_last_state()
        if last_state and last_state.state not in (STATE_UNKNOWN, STATE_UNAVAILABLE):
            try:
                if not self._config.data[FLOW_PLANT_INFO].get(ATTR_IS_NEW_PLANT, False):
                    self._attr_native_value = float(last_state.state)
            except (TypeError, ValueError):
                self._attr_native_value = 0

        self._track_external_sensor()

    async def async_will_remove_from_hass(self) -> None:
        """Den Listener auf die externe Quelle mit der Entity abmelden."""
        await super().async_will_remove_from_hass()
        if self._unsub_external_sensor is not None:
            self._unsub_external_sensor()
            self._unsub_external_sensor = None

    def _track_external_sensor(self) -> None:
        """Genau einen Listener auf die aktuelle Quelle halten.

        Der alte wird vorher abgemeldet: sonst zaehlte nach einem Sensortausch
        die alte Quelle weiter mit, und weil die Plattform die Quelle schon vor
        async_added_to_hass zuweist, lief nach jedem Start jede Meldung doppelt ein.
        """
        if self._unsub_external_sensor is not None:
            self._unsub_external_sensor()
            self._unsub_external_sensor = None
        if self._external_sensor:
            self._unsub_external_sensor = async_track_state_change_event(
                self._hass,
                [self._external_sensor],
                self._state_changed_event,
            )

    @callback
    def _state_changed_event(self, event):
        """Handle changes of the tracked external power-consumption sensor."""
        new_state = event.data.get("new_state")
        if not new_state or new_state.state in (STATE_UNKNOWN, STATE_UNAVAILABLE):
            return

        try:
            current_value = float(new_state.state)

            # Berechne nur die Differenz seit dem letzten Wert
            if self._last_value is not None:
                if current_value > self._last_value:  # Nur positive Änderungen
                    increase = current_value - self._last_value
                    self._attr_native_value = round(self._attr_native_value + increase, 3)

            # Speichere aktuellen Wert für nächste Berechnung
            self._last_value = current_value
            self.async_write_ha_state()

        except (TypeError, ValueError):
            pass


# Neue Klasse für Energiekosten
class PlantEnergyCost(RestoreSensor):
    """Sensor für die Energiekosten."""


    _attr_has_entity_name = True
    _attr_translation_key = "energy_cost"
    def __init__(
        self,
        hass: HomeAssistant,
        config: ConfigEntry,
        plant_device: Entity,
    ) -> None:
        """Initialize the sensor."""
        self._hass = hass
        self._config = config
        self._plant = plant_device
        self._attr_unique_id = f"{config.entry_id}_energy_cost"
        self._attr_native_unit_of_measurement = "EUR"
        self._attr_icon = ICON_ENERGY_COST  # Füge das Icon hinzu
        self._attr_state_class = SensorStateClass.MEASUREMENT
        self._attr_entity_category = EntityCategory.DIAGNOSTIC

    @property
    def device_info(self) -> DeviceInfo:
        """Return device info."""
        return DeviceInfo(identifiers={(DOMAIN, self._plant.unique_id)})

    async def async_added_to_hass(self) -> None:
        """Handle entity which will be added."""
        await super().async_added_to_hass()
        
        state = await self.async_get_last_state()
        if state:
            try:
                self._attr_native_value = float(state.state)
            except (TypeError, ValueError):
                self._attr_native_value = 0.0

    async def async_update(self) -> None:
        """Update the sensor."""
        if not self._plant.total_power_consumption:
            self._attr_native_value = 0.0
            return

        try:
            total_power = float(self._plant.total_power_consumption.state)
            self._attr_native_value = round(total_power * self._plant.kwh_price, 2)
        except (TypeError, ValueError):
            self._attr_native_value = 0.0


class PlantCurrentPh(PlantCurrentStatus):
    """Entity class for the current pH meter"""


    _attr_has_entity_name = True
    _attr_translation_key = "current_ph"
    def __init__(
        self, hass: HomeAssistant, config: ConfigEntry, plantdevice: Entity
    ) -> None:
        """Initialize the sensor"""
        self._attr_unique_id = f"{config.entry_id}-current-ph"
        self._external_sensor = config.data[FLOW_PLANT_INFO].get(FLOW_SENSOR_PH)
        self._attr_icon = ICON_PH
        self._attr_native_unit_of_measurement = None  # pH hat keine Einheit
        super().__init__(hass, config, plantdevice)

    @property
    def device_class(self) -> str:
        """Device class"""
        return DEVICE_CLASS_PH  # Verwende unsere eigene Device Class
