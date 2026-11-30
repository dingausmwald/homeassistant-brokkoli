"""Number platform for plant integration."""
from __future__ import annotations

import logging

from homeassistant.components.number import (
    NumberDeviceClass,
    NumberEntity,
    NumberMode,
    RestoreNumber,
)
from homeassistant.helpers.device_registry import DeviceInfo
from homeassistant.config_entries import ConfigEntry
from homeassistant.const import Platform, UnitOfConductivity
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity import EntityCategory
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from homeassistant.helpers.entity import async_generate_entity_id
from homeassistant.helpers.restore_state import RestoreEntity
from homeassistant.helpers import device_registry as dr
from homeassistant.helpers import entity_registry as er
from homeassistant.util import dt as dt_util

from .const import (
    ATTR_PLANT,
    DOMAIN,
    ATTR_FLOWERING_DURATION,
    FLOW_PLANT_INFO,
    ATTR_IS_NEW_PLANT,
    DEVICE_TYPE_CYCLE,
    DEVICE_TYPE_PLANT,
    AGGREGATION_MEAN,
    AGGREGATION_MIN,
    AGGREGATION_MAX,
    ATTR_POT_SIZE,
    DEFAULT_POT_SIZE,
    ATTR_WATER_CAPACITY,
    DEFAULT_WATER_CAPACITY,
    DEFAULT_LUX_TO_PPFD,
    HEALTH_MIN_VALUE,
    HEALTH_MAX_VALUE,
    HEALTH_STEP,
    HEALTH_DEFAULT,
    CONF_DEFAULT_HEALTH,
    DEFAULT_PORE_EXPONENT,
    CONF_DEFAULT_PORE_EXPONENT,
    CONF_DEFAULT_LUX_TO_PPFD,
    FLOW_MANUAL_PH,
    FLOW_MANUAL_CONDUCTIVITY,
    FLOW_SENSOR_PH,
    FLOW_SENSOR_CONDUCTIVITY,
    ICON_PH,
    ICON_CONDUCTIVITY,
)

from .plant_thresholds import (
    PlantMaxMoisture,
    PlantMinMoisture,
    PlantMaxTemperature,
    PlantMinTemperature,
    PlantMaxConductivity,
    PlantMinConductivity,
    PlantMaxIlluminance,
    PlantMinIlluminance,
    PlantMaxHumidity,
    PlantMinHumidity,
    PlantMaxDli,
    PlantMinDli,
    PlantMaxWaterConsumption,
    PlantMinWaterConsumption,
    PlantMaxFertilizerConsumption,
    PlantMinFertilizerConsumption,
    PlantMaxPowerConsumption,
    PlantMinPowerConsumption,
    PlantMaxPh,
    PlantMinPh,
)

_LOGGER = logging.getLogger(__name__)

async def async_setup_entry(
    hass: HomeAssistant, entry: ConfigEntry, async_add_entities: AddEntitiesCallback
):
    """Set up Number from a config entry."""
    plant = hass.data[DOMAIN][entry.entry_id][ATTR_PLANT]
    
    # Pot Size
    pot_size = PotSizeNumber(
        hass,
        entry,
        plant,
    )
    
    # Water Capacity
    water_capacity = WaterCapacityNumber(
        hass,
        entry,
        plant,
    )
    
    # Flowering Duration
    flowering_duration = FloweringDurationNumber(
        hass,
        entry,
        plant,
    )
    
    # Health Rating
    health_number = PlantHealthNumber(
        hass,
        entry,
        plant,
    )

    # Lux to PPFD conversion factor
    lux_to_ppfd = PlantLuxToPpfd(
        hass,
        entry,
        plant,
    )

    # Exponent of the pore water EC estimate
    pore_exponent = PlantPoreExponent(
        hass,
        entry,
        plant,
    )

    # Min/Max Thresholds
    max_moisture = PlantMaxMoisture(hass, entry, plant)
    min_moisture = PlantMinMoisture(hass, entry, plant)
    max_temperature = PlantMaxTemperature(hass, entry, plant)
    min_temperature = PlantMinTemperature(hass, entry, plant)
    max_conductivity = PlantMaxConductivity(hass, entry, plant)
    min_conductivity = PlantMinConductivity(hass, entry, plant)
    max_illuminance = PlantMaxIlluminance(hass, entry, plant)
    min_illuminance = PlantMinIlluminance(hass, entry, plant)
    max_humidity = PlantMaxHumidity(hass, entry, plant)
    min_humidity = PlantMinHumidity(hass, entry, plant)
    max_dli = PlantMaxDli(hass, entry, plant)
    min_dli = PlantMinDli(hass, entry, plant)

    # Water/Fertilizer/Power Consumption Thresholds
    max_water_consumption = PlantMaxWaterConsumption(hass, entry, plant)
    min_water_consumption = PlantMinWaterConsumption(hass, entry, plant)
    max_fertilizer_consumption = PlantMaxFertilizerConsumption(hass, entry, plant)
    min_fertilizer_consumption = PlantMinFertilizerConsumption(hass, entry, plant)
    max_power_consumption = PlantMaxPowerConsumption(hass, entry, plant)
    min_power_consumption = PlantMinPowerConsumption(hass, entry, plant)

    # pH Thresholds
    max_ph = PlantMaxPh(hass, entry, plant)
    min_ph = PlantMinPh(hass, entry, plant)

    entities = [
        pot_size,
        water_capacity,
        flowering_duration,
        health_number,
        lux_to_ppfd,
        pore_exponent,
        max_moisture,
        min_moisture,
        max_temperature,
        min_temperature,
        max_conductivity,
        min_conductivity,
        max_illuminance,
        min_illuminance,
        max_humidity,
        min_humidity,
        max_dli,
        min_dli,
        max_water_consumption,
        min_water_consumption,
        max_fertilizer_consumption,
        min_fertilizer_consumption,
        max_power_consumption,
        min_power_consumption,
        max_ph,
        min_ph,
    ]
    
    async_add_entities(entities)
    
    # Add entities to plant device
    plant.add_pot_size(pot_size)
    plant.add_water_capacity(water_capacity)
    plant.add_flowering_duration(flowering_duration)
    plant.add_health_number(health_number)
    plant.add_lux_to_ppfd(lux_to_ppfd)
    plant.add_pore_exponent(pore_exponent)
    plant.add_thresholds(
        max_moisture=max_moisture,
        min_moisture=min_moisture,
        max_temperature=max_temperature,
        min_temperature=min_temperature,
        max_conductivity=max_conductivity,
        min_conductivity=min_conductivity,
        max_illuminance=max_illuminance,
        min_illuminance=min_illuminance,
        max_humidity=max_humidity,
        min_humidity=min_humidity,
        max_dli=max_dli,
        min_dli=min_dli,
        max_water_consumption=max_water_consumption,
        min_water_consumption=min_water_consumption,
        max_fertilizer_consumption=max_fertilizer_consumption,
        min_fertilizer_consumption=min_fertilizer_consumption,
        max_power_consumption=max_power_consumption,
        min_power_consumption=min_power_consumption,
        max_ph=max_ph,
        min_ph=min_ph,
    )

    if plant.device_type == DEVICE_TYPE_PLANT:
        # Kept so the options flow can add an input helper later without
        # reloading the plant.
        hass.data[DOMAIN][entry.entry_id][DATA_ADD_NUMBERS] = async_add_entities
        manual = [
            MANUAL_INPUTS[key](hass, entry, plant)
            for key in MANUAL_INPUTS
            if entry.data[FLOW_PLANT_INFO].get(key)
        ]
        if manual:
            async_add_entities(manual)

    return True


DATA_ADD_NUMBERS = "add_number_entities"


def _update_plant_info(hass: HomeAssistant, entry: ConfigEntry, updates: dict) -> None:
    """Write keys into the plant info of a config entry.

    On a copy of the nested dict: changing it in place leaves the old and the
    new data equal, so async_update_entry would see no change and never save
    it. The plant keeps a reference to that dict, which is moved along.
    """
    info = dict(entry.data.get(FLOW_PLANT_INFO, {}))
    if all(info.get(key) == value for key, value in updates.items()):
        return
    info.update(updates)
    hass.config_entries.async_update_entry(
        entry, data={**entry.data, FLOW_PLANT_INFO: info}
    )
    plant = hass.data.get(DOMAIN, {}).get(entry.entry_id, {}).get(ATTR_PLANT)
    if plant is not None:
        plant._plant_info = info


def manual_input_entity_id(
    hass: HomeAssistant, entry: ConfigEntry, manual_key: str
) -> str | None:
    """The entity id of a plant's input helper, if it has one."""
    return er.async_get(hass).async_get_entity_id(
        Platform.NUMBER, DOMAIN, MANUAL_INPUTS[manual_key].unique_id_for(entry)
    )


def async_enable_manual_input(
    hass: HomeAssistant, entry: ConfigEntry, manual_key: str
) -> None:
    """Create the input helper; it assigns itself once it is added."""
    _update_plant_info(hass, entry, {manual_key: True})
    add_entities = hass.data[DOMAIN][entry.entry_id].get(DATA_ADD_NUMBERS)
    plant = hass.data[DOMAIN][entry.entry_id][ATTR_PLANT]
    if add_entities is not None and manual_input_entity_id(hass, entry, manual_key) is None:
        add_entities([MANUAL_INPUTS[manual_key](hass, entry, plant)])


def async_disable_manual_input(
    hass: HomeAssistant, entry: ConfigEntry, manual_key: str, replacement: str | None
) -> None:
    """Delete the input helper and assign `replacement` (or nothing) instead."""
    cls = MANUAL_INPUTS[manual_key]
    entity_id = manual_input_entity_id(hass, entry, manual_key)
    if entity_id is not None:
        er.async_get(hass).async_remove(entity_id)
    _update_plant_info(hass, entry, {manual_key: False, cls.sensor_key: replacement})
    plant = hass.data[DOMAIN][entry.entry_id][ATTR_PLANT]
    sensor = getattr(plant, cls.plant_sensor, None)
    if sensor is not None:
        sensor.replace_external_sensor(replacement)


class PlantManualInput(RestoreNumber):
    """A reading entered by hand, standing in for a probe.

    Assigned as the external sensor of the matching plant sensor, so it goes
    through exactly the path a probe's reading takes: thresholds, problem
    state, history, cycle aggregation.
    """

    _attr_has_entity_name = True
    _attr_mode = NumberMode.BOX

    sensor_key: str = ""     # the sensor assignment in the plant info
    plant_sensor: str = ""   # the attribute holding that sensor on the plant
    suffix: str = ""

    @classmethod
    def unique_id_for(cls, entry: ConfigEntry) -> str:
        return f"{entry.entry_id}-manual-{cls.suffix}"

    def __init__(self, hass: HomeAssistant, config: ConfigEntry, plant_device) -> None:
        self._hass = hass
        self._config = config
        self._plant = plant_device
        self._attr_unique_id = self.unique_id_for(config)
        self._attr_native_value = None  # nothing entered yet

    @property
    def device_info(self) -> DeviceInfo:
        """Return device info."""
        return DeviceInfo(identifiers={(DOMAIN, self._plant.unique_id)})

    async def async_added_to_hass(self) -> None:
        """Restore the last entry and assign this entity as the source."""
        await super().async_added_to_hass()
        last = await self.async_get_last_number_data()
        if last is not None and last.native_value is not None:
            self._attr_native_value = last.native_value

        # Linked here rather than in the flow: the entity id only exists from
        # now on, and it follows a rename of the entity on the next start.
        _update_plant_info(self._hass, self._config, {self.sensor_key: self.entity_id})
        sensor = getattr(self._plant, self.plant_sensor, None)
        if sensor is not None and sensor.external_sensor != self.entity_id:
            sensor.replace_external_sensor(self.entity_id)

    async def async_set_native_value(self, value: float) -> None:
        """Take a new reading; the plant sensor follows the state change."""
        self._attr_native_value = value
        self.async_write_ha_state()


class PlantManualPh(PlantManualInput):
    """pH entered by hand."""

    _attr_translation_key = "manual_ph"
    _attr_device_class = NumberDeviceClass.PH
    _attr_native_min_value = 0
    _attr_native_max_value = 14
    _attr_native_step = 0.1
    _attr_icon = ICON_PH

    sensor_key = FLOW_SENSOR_PH
    plant_sensor = "sensor_ph"
    suffix = "ph"


class PlantManualConductivity(PlantManualInput):
    """EC entered by hand, e.g. from a slurry test."""

    _attr_translation_key = "manual_conductivity"
    _attr_device_class = NumberDeviceClass.CONDUCTIVITY
    _attr_native_unit_of_measurement = UnitOfConductivity.MICROSIEMENS_PER_CM
    _attr_native_min_value = 0
    _attr_native_max_value = 20000
    _attr_native_step = 1
    _attr_icon = ICON_CONDUCTIVITY

    sensor_key = FLOW_SENSOR_CONDUCTIVITY
    plant_sensor = "sensor_conductivity"
    suffix = "conductivity"


MANUAL_INPUTS = {
    FLOW_MANUAL_PH: PlantManualPh,
    FLOW_MANUAL_CONDUCTIVITY: PlantManualConductivity,
}


class FloweringDurationNumber(NumberEntity, RestoreEntity):
    """Number to track flowering duration."""

    _attr_has_entity_name = True
    _attr_translation_key = "flowering_duration"

    def __init__(self, hass: HomeAssistant, config: ConfigEntry, plant_device) -> None:
        """Initialize the flowering duration number."""
        self._hass = hass
        self._config = config
        self._plant = plant_device
        self._attr_unique_id = f"{config.entry_id}_flowering_duration"
        self._attr_native_min_value = 0
        self._attr_native_max_value = 365
        self._attr_native_step = 1
        self._attr_native_unit_of_measurement = "Tage"
        self._attr_icon = "mdi:flower"
        self._attr_entity_category = None
        self._attr_mode = NumberMode.BOX

    @property
    def device_info(self) -> DeviceInfo:
        """Return device info."""
        return DeviceInfo(identifiers={(DOMAIN, self._plant.unique_id)})

    async def _update_cycle_duration(self) -> None:
        """Aktualisiert die flowering_duration für Cycles basierend auf den Member Plants."""
        if self._plant.device_type != DEVICE_TYPE_CYCLE or not self._plant._member_plants:
            return

        durations = []
        for plant_id in self._plant._member_plants:
            for entry_id in self._hass.data[DOMAIN]:
                if ATTR_PLANT in self._hass.data[DOMAIN][entry_id]:
                    plant = self._hass.data[DOMAIN][entry_id][ATTR_PLANT]
                    if plant.entity_id == plant_id:
                        if plant.flowering_duration and plant.flowering_duration.native_value is not None:
                            try:
                                durations.append(int(plant.flowering_duration.native_value))
                            except (ValueError, TypeError):
                                continue
                        break

        if not durations:
            self._attr_native_value = 0
            self.async_write_ha_state()
            return

        # Berechne aggregierten Wert
        aggregation_method = self._plant.flowering_duration_aggregation
        if aggregation_method == AGGREGATION_MEAN:
            new_duration = round(sum(durations) / len(durations))
        elif aggregation_method == AGGREGATION_MIN:
            new_duration = min(durations)
        elif aggregation_method == AGGREGATION_MAX:
            new_duration = max(durations)
        else:  # AGGREGATION_MEDIAN
            sorted_values = sorted(durations)
            n = len(sorted_values)
            if n % 2 == 0:
                new_duration = round((sorted_values[n//2 - 1] + sorted_values[n//2]) / 2)
            else:
                new_duration = sorted_values[n//2]

        self._attr_native_value = new_duration
        self.async_write_ha_state()

    async def async_set_native_value(self, value: float) -> None:
        """Update the current value."""
        self._attr_native_value = round(value)
        self.async_write_ha_state()

        # Wenn ein Cycle seine Blütedauer ändert, aktualisiere alle Member Plants
        if self._plant.device_type == DEVICE_TYPE_CYCLE:
            device_registry = dr.async_get(self._hass)
            
            # Finde das Cycle Device
            cycle_device = device_registry.async_get_device(
                identifiers={(DOMAIN, self._plant.unique_id)}
            )
            
            if cycle_device:
                # Finde alle zugehörigen Plant Devices
                for device_entry in device_registry.devices.values():
                    if device_entry.via_device_id == cycle_device.id:
                        # Finde die zugehörige Plant Entity
                        for entry_id in self._hass.data[DOMAIN]:
                            if ATTR_PLANT in self._hass.data[DOMAIN][entry_id]:
                                plant = self._hass.data[DOMAIN][entry_id][ATTR_PLANT]
                                if (plant.device_type != DEVICE_TYPE_CYCLE and 
                                    plant.unique_id == next(iter(device_entry.identifiers))[1]):
                                    # Aktualisiere die Blütedauer der Plant
                                    if plant.flowering_duration:
                                        await plant.flowering_duration.async_set_native_value(value)
                                    break

        # Bestehende Logik für Plant -> Cycle Update
        elif self._plant.device_type == DEVICE_TYPE_PLANT:
            device_registry = dr.async_get(self._hass)
            plant_device = device_registry.async_get_device(
                identifiers={(DOMAIN, self._plant.unique_id)}
            )
            
            if plant_device and plant_device.via_device_id:
                # Suche das Cycle Device
                for device in device_registry.devices.values():
                    if device.id == plant_device.via_device_id:
                        cycle_device = device
                        # Finde den zugehörigen Cycle
                        for entry_id in self._hass.data[DOMAIN]:
                            if ATTR_PLANT in self._hass.data[DOMAIN][entry_id]:
                                cycle = self._hass.data[DOMAIN][entry_id][ATTR_PLANT]
                                if (cycle.device_type == DEVICE_TYPE_CYCLE and 
                                    cycle.unique_id == next(iter(cycle_device.identifiers))[1]):
                                    # Aktualisiere die Blütedauer des Cycles
                                    if cycle.flowering_duration:
                                        await cycle.flowering_duration._update_cycle_duration()
                                    break
                        break

    async def async_added_to_hass(self) -> None:
        """Handle entity which will be added."""
        await super().async_added_to_hass()
        
        # Prüfe ob es eine Neuerstellung ist
        if self._config.data[FLOW_PLANT_INFO].get(ATTR_IS_NEW_PLANT, False):
            # Neue Plant - nutze Config Flow Werte
            try:
                self._attr_native_value = int(self._config.data[FLOW_PLANT_INFO].get(ATTR_FLOWERING_DURATION, 0))
            except (ValueError, TypeError):
                self._attr_native_value = 0
        else:
            # Neustart - stelle letzten Zustand wieder her
            last_state = await self.async_get_last_state()
            if last_state is not None:
                try:
                    self._attr_native_value = int(float(last_state.state))
                except (TypeError, ValueError):
                    self._attr_native_value = 0


class PotSizeNumber(NumberEntity, RestoreEntity):
    """Number to track pot size in liters."""

    _attr_has_entity_name = True
    _attr_translation_key = "pot_size"

    def __init__(self, hass: HomeAssistant, config: ConfigEntry, plant_device) -> None:
        """Initialize the pot size number."""
        self._hass = hass
        self._config = config
        self._plant = plant_device
        self._attr_unique_id = f"{config.entry_id}_pot_size"
        self._attr_native_min_value = 0
        self._attr_native_max_value = 100
        self._attr_native_step = 0.1
        self._attr_native_unit_of_measurement = "L"
        self._attr_icon = "mdi:cup"
        self._attr_entity_category = None
        self._attr_mode = "box"

        # Setze den initialen Wert aus der Config Entry
        self._attr_native_value = self._config.data[FLOW_PLANT_INFO].get(ATTR_POT_SIZE, DEFAULT_POT_SIZE)

    @property
    def device_info(self) -> DeviceInfo:
        """Return device info."""
        return DeviceInfo(identifiers={(DOMAIN, self._plant.unique_id)})

    async def _update_cycle_pot_size(self) -> None:
        """Aktualisiert die pot_size für Cycles basierend auf den Member Plants."""
        if self._plant.device_type != DEVICE_TYPE_CYCLE or not self._plant._member_plants:
            return

        pot_sizes = []
        for plant_id in self._plant._member_plants:
            for entry_id in self._hass.data[DOMAIN]:
                if ATTR_PLANT in self._hass.data[DOMAIN][entry_id]:
                    plant = self._hass.data[DOMAIN][entry_id][ATTR_PLANT]
                    if plant.entity_id == plant_id:
                        if plant.pot_size and plant.pot_size.native_value is not None:
                            pot_sizes.append(plant.pot_size.native_value)
                        break

        if not pot_sizes:
            self._attr_native_value = 0
            self.async_write_ha_state()
            return

        # Berechne aggregierten Wert
        aggregation_method = self._plant.pot_size_aggregation
        if aggregation_method == AGGREGATION_MEAN:
            new_size = sum(pot_sizes) / len(pot_sizes)
        elif aggregation_method == AGGREGATION_MIN:
            new_size = min(pot_sizes)
        elif aggregation_method == AGGREGATION_MAX:
            new_size = max(pot_sizes)
        else:  # AGGREGATION_MEDIAN
            sorted_values = sorted(pot_sizes)
            n = len(sorted_values)
            if n % 2 == 0:
                new_size = (sorted_values[n//2 - 1] + sorted_values[n//2]) / 2
            else:
                new_size = sorted_values[n//2]

        self._attr_native_value = round(new_size, 1)
        self.async_write_ha_state()

    async def async_set_native_value(self, value: float) -> None:
        """Update the current value."""
        self._attr_native_value = value
        self.async_write_ha_state()

        # Wenn ein Cycle seine Topfgröße ändert, aktualisiere alle Member Plants
        if self._plant.device_type == DEVICE_TYPE_CYCLE:
            device_registry = dr.async_get(self._hass)
            
            # Finde das Cycle Device
            cycle_device = device_registry.async_get_device(
                identifiers={(DOMAIN, self._plant.unique_id)}
            )
            
            if cycle_device:
                # Finde alle zugehörigen Plant Devices
                for device_entry in device_registry.devices.values():
                    if device_entry.via_device_id == cycle_device.id:
                        # Finde die zugehörige Plant Entity
                        for entry_id in self._hass.data[DOMAIN]:
                            if ATTR_PLANT in self._hass.data[DOMAIN][entry_id]:
                                plant = self._hass.data[DOMAIN][entry_id][ATTR_PLANT]
                                if (plant.device_type != DEVICE_TYPE_CYCLE and 
                                    plant.unique_id == next(iter(device_entry.identifiers))[1]):
                                    # Aktualisiere die Topfgröße der Plant
                                    if plant.pot_size:
                                        await plant.pot_size.async_set_native_value(value)
                                    break

        # Bestehende Logik für Plant -> Cycle Update
        elif self._plant.device_type == DEVICE_TYPE_PLANT:
            device_registry = dr.async_get(self._hass)
            plant_device = device_registry.async_get_device(
                identifiers={(DOMAIN, self._plant.unique_id)}
            )
            
            if plant_device and plant_device.via_device_id:
                # Suche das Cycle Device
                for device in device_registry.devices.values():
                    if device.id == plant_device.via_device_id:
                        cycle_device = device
                        # Finde den zugehörigen Cycle
                        for entry_id in self._hass.data[DOMAIN]:
                            if ATTR_PLANT in self._hass.data[DOMAIN][entry_id]:
                                cycle = self._hass.data[DOMAIN][entry_id][ATTR_PLANT]
                                if (cycle.device_type == DEVICE_TYPE_CYCLE and 
                                    cycle.unique_id == next(iter(cycle_device.identifiers))[1]):
                                    # Aktualisiere die Topfgröße des Cycles
                                    if cycle.pot_size:
                                        await cycle.pot_size._update_cycle_pot_size()
                                    break
                        break

    async def async_added_to_hass(self) -> None:
        """Handle entity which will be added."""
        await super().async_added_to_hass()
        
        # Prüfe ob es eine Neuerstellung ist
        if self._config.data[FLOW_PLANT_INFO].get(ATTR_IS_NEW_PLANT, False):
            # Neue Plant - nutze Config Flow Werte
            self._attr_native_value = self._config.data[FLOW_PLANT_INFO].get(ATTR_POT_SIZE, DEFAULT_POT_SIZE)
        else:
            # Neustart - stelle letzten Zustand wieder her
            last_state = await self.async_get_last_state()
            if last_state is not None:
                try:
                    self._attr_native_value = float(last_state.state)
                except (TypeError, ValueError):
                    self._attr_native_value = DEFAULT_POT_SIZE


class WaterCapacityNumber(NumberEntity, RestoreEntity):
    """Number to track water capacity in percent."""

    _attr_has_entity_name = True
    _attr_translation_key = "water_capacity"

    def __init__(self, hass: HomeAssistant, config: ConfigEntry, plant_device) -> None:
        """Initialize the water capacity number."""
        self._hass = hass
        self._config = config
        self._plant = plant_device
        self._attr_unique_id = f"{config.entry_id}_water_capacity"
        self._attr_native_min_value = 0
        self._attr_native_max_value = 100
        self._attr_native_step = 1
        self._attr_native_unit_of_measurement = "%"
        self._attr_icon = "mdi:water-percent"
        self._attr_entity_category = None
        self._attr_mode = "box"
        
        # Setze den initialen Wert aus der Config Entry
        self._attr_native_value = self._config.data[FLOW_PLANT_INFO].get(ATTR_WATER_CAPACITY, DEFAULT_WATER_CAPACITY)

    @property
    def device_info(self) -> DeviceInfo:
        """Return device info."""
        return DeviceInfo(identifiers={(DOMAIN, self._plant.unique_id)})

    async def _update_cycle_water_capacity(self) -> None:
        """Aktualisiert die water_capacity für Cycles basierend auf den Member Plants."""
        if self._plant.device_type != DEVICE_TYPE_CYCLE or not self._plant._member_plants:
            return

        capacities = []
        for plant_id in self._plant._member_plants:
            for entry_id in self._hass.data[DOMAIN]:
                if ATTR_PLANT in self._hass.data[DOMAIN][entry_id]:
                    plant = self._hass.data[DOMAIN][entry_id][ATTR_PLANT]
                    if plant.entity_id == plant_id:
                        if plant.water_capacity and plant.water_capacity.native_value is not None:
                            capacities.append(plant.water_capacity.native_value)
                        break

        if not capacities:
            self._attr_native_value = DEFAULT_WATER_CAPACITY
            self.async_write_ha_state()
            return

        # Berechne aggregierten Wert
        aggregation_method = self._plant.pot_size_aggregation  # Nutze die gleiche Aggregationsmethode wie für pot_size
        if aggregation_method == AGGREGATION_MEAN:
            new_capacity = sum(capacities) / len(capacities)
        elif aggregation_method == AGGREGATION_MIN:
            new_capacity = min(capacities)
        elif aggregation_method == AGGREGATION_MAX:
            new_capacity = max(capacities)
        else:  # AGGREGATION_MEDIAN
            sorted_values = sorted(capacities)
            n = len(sorted_values)
            if n % 2 == 0:
                new_capacity = (sorted_values[n//2 - 1] + sorted_values[n//2]) / 2
            else:
                new_capacity = sorted_values[n//2]

        self._attr_native_value = round(new_capacity)
        self.async_write_ha_state()

    async def async_set_native_value(self, value: float) -> None:
        """Update the current value."""
        self._attr_native_value = value
        self.async_write_ha_state()

        # Wenn ein Cycle seine Wasserkapazität ändert, aktualisiere alle Member Plants
        if self._plant.device_type == DEVICE_TYPE_CYCLE:
            device_registry = dr.async_get(self._hass)
            
            # Finde das Cycle Device
            cycle_device = device_registry.async_get_device(
                identifiers={(DOMAIN, self._plant.unique_id)}
            )
            
            if cycle_device:
                # Finde alle zugehörigen Plant Devices
                for device_entry in device_registry.devices.values():
                    if device_entry.via_device_id == cycle_device.id:
                        # Finde die zugehörige Plant Entity
                        for entry_id in self._hass.data[DOMAIN]:
                            if ATTR_PLANT in self._hass.data[DOMAIN][entry_id]:
                                plant = self._hass.data[DOMAIN][entry_id][ATTR_PLANT]
                                if (plant.device_type != DEVICE_TYPE_CYCLE and 
                                    plant.unique_id == next(iter(device_entry.identifiers))[1]):
                                    # Aktualisiere die Wasserkapazität der Plant
                                    if plant.water_capacity:
                                        await plant.water_capacity.async_set_native_value(value)
                                    break

        # Bestehende Logik für Plant -> Cycle Update
        elif self._plant.device_type == DEVICE_TYPE_PLANT:
            device_registry = dr.async_get(self._hass)
            plant_device = device_registry.async_get_device(
                identifiers={(DOMAIN, self._plant.unique_id)}
            )
            
            if plant_device and plant_device.via_device_id:
                # Suche das Cycle Device
                for device in device_registry.devices.values():
                    if device.id == plant_device.via_device_id:
                        cycle_device = device
                        # Finde den zugehörigen Cycle
                        for entry_id in self._hass.data[DOMAIN]:
                            if ATTR_PLANT in self._hass.data[DOMAIN][entry_id]:
                                cycle = self._hass.data[DOMAIN][entry_id][ATTR_PLANT]
                                if (cycle.device_type == DEVICE_TYPE_CYCLE and 
                                    cycle.unique_id == next(iter(cycle_device.identifiers))[1]):
                                    # Aktualisiere die Wasserkapazität des Cycles
                                    if cycle.water_capacity:
                                        await cycle.water_capacity._update_cycle_water_capacity()
                                    break
                        break

    async def async_added_to_hass(self) -> None:
        """Handle entity which will be added."""
        await super().async_added_to_hass()
        
        # Prüfe ob es eine Neuerstellung ist
        if self._config.data[FLOW_PLANT_INFO].get(ATTR_IS_NEW_PLANT, False):
            # Neue Plant - nutze Config Flow Werte
            self._attr_native_value = self._config.data[FLOW_PLANT_INFO].get(ATTR_WATER_CAPACITY, DEFAULT_WATER_CAPACITY)
        else:
            # Neustart - stelle letzten Zustand wieder her
            last_state = await self.async_get_last_state()
            if last_state is not None:
                try:
                    self._attr_native_value = float(last_state.state)
                except (TypeError, ValueError):
                    self._attr_native_value = DEFAULT_WATER_CAPACITY


class PlantHealthNumber(RestoreNumber):
    """Number entity for plant health rating."""

    _attr_has_entity_name = True
    _attr_translation_key = "health"

    def __init__(self, hass: HomeAssistant, config: ConfigEntry, plant_device) -> None:
        """Initialize the health number entity."""
        self._attr_native_min_value = HEALTH_MIN_VALUE
        self._attr_native_max_value = HEALTH_MAX_VALUE
        self._attr_native_step = HEALTH_STEP
        self._attr_mode = NumberMode.BOX

        # Hole Default-Wert aus Config Node oder nutze Standard
        default_value = HEALTH_DEFAULT
        for entry in hass.config_entries.async_entries(DOMAIN):
            if entry.data.get("is_config", False):
                default_value = entry.data[FLOW_PLANT_INFO].get(CONF_DEFAULT_HEALTH, HEALTH_DEFAULT)
                break

        self._attr_native_value = default_value
        self._attr_icon = "mdi:heart-pulse"

        self._config = config
        self._hass = hass
        self._plant = plant_device
        self._attr_unique_id = f"{config.entry_id}-health"

        # Initialize health history (friendly_name nicht hardcoded — HA-Pattern)
        self._attr_extra_state_attributes = {
            "health_history": []
        }

    @property
    def device_info(self) -> DeviceInfo:
        """Return device info."""
        return DeviceInfo(identifiers={(DOMAIN, self._plant.unique_id)})

    async def _update_cycle_health(self) -> None:
        """Aktualisiere den Health-Wert im Cycle basierend auf den Member Plants."""
        if self._plant.device_type != DEVICE_TYPE_CYCLE:
            return

        # Sammle Health-Werte von allen Member Plants
        health_values = []
        for plant_id in self._plant._member_plants:
            plant = None
            # Suche die Plant Entity
            for entry_id in self._hass.data[DOMAIN]:
                if ATTR_PLANT in self._hass.data[DOMAIN][entry_id]:
                    if self._hass.data[DOMAIN][entry_id][ATTR_PLANT].entity_id == plant_id:
                        plant = self._hass.data[DOMAIN][entry_id][ATTR_PLANT]
                        break

            if not plant or not plant.health_number:
                continue

            # Verwende native_value anstelle von state
            if plant.health_number.native_value is not None:
                health_values.append(plant.health_number.native_value)

        if not health_values:
            return

        # Bestimme die Aggregationsmethode
        aggregation_method = self._plant.health_aggregation

        # Berechne den aggregierten Wert
        if aggregation_method == AGGREGATION_MEAN:
            value = sum(health_values) / len(health_values)
        elif aggregation_method == AGGREGATION_MIN:
            value = min(health_values)
        elif aggregation_method == AGGREGATION_MAX:
            value = max(health_values)
        else:  # AGGREGATION_MEDIAN
            sorted_values = sorted(health_values)
            n = len(sorted_values)
            if n % 2 == 0:
                value = (sorted_values[n//2 - 1] + sorted_values[n//2]) / 2
            else:
                value = sorted_values[n//2]

        # Runde auf erlaubte Schritte
        value = round(value / self._attr_native_step) * self._attr_native_step
        
        # Aktualisiere den Wert
        self._attr_native_value = value
        self.async_write_ha_state()

    async def async_added_to_hass(self) -> None:
        """Handle entity which will be added."""
        await super().async_added_to_hass()
        
        # Prüfe ob es eine Neuerstellung ist
        if self._config.data[FLOW_PLANT_INFO].get(ATTR_IS_NEW_PLANT, False):
            # Neue Plant - initialisiere mit Default
            self._attr_native_value = HEALTH_DEFAULT
        else:
            # Neustart - stelle letzten Zustand wieder her
            last_state = await self.async_get_last_number_data()
            if last_state:
                self._attr_native_value = last_state.native_value
                if hasattr(last_state, 'extra_data') and last_state.extra_data:
                    self._attr_extra_state_attributes.update(last_state.extra_data)

    async def async_set_native_value(self, value: float) -> None:
        """Update the current value."""
        # Runde auf erlaubte Schritte
        value = round(value / self._attr_native_step) * self._attr_native_step
        
        # Füge neuen Eintrag zur Historie hinzu
        health_history = list(self._attr_extra_state_attributes.get("health_history", []))
        health_history.append({
            "date": dt_util.now().strftime("%Y-%m-%d"),
            "rating": value,
            "stars": "⭐" * int(value) + ("½" if value % 1 else "")  # Visuelle Darstellung für die Historie
        })
        
        self._attr_extra_state_attributes["health_history"] = health_history
        self._attr_native_value = value
        self.async_write_ha_state()
        
        _LOGGER.debug(
            "Added health rating %.1f to history for %s",
            value,
            self._plant.entity_id
        )

        # Wenn ein Cycle seinen Health-Wert ändert, aktualisiere alle Member Plants
        if self._plant.device_type == DEVICE_TYPE_CYCLE:
            device_registry = dr.async_get(self._hass)
            
            # Finde das Cycle Device
            cycle_device = device_registry.async_get_device(
                identifiers={(DOMAIN, self._plant.unique_id)}
            )
            
            if cycle_device:
                # Finde alle zugehörigen Plant Devices
                for device_entry in device_registry.devices.values():
                    if device_entry.via_device_id == cycle_device.id:
                        # Finde die zugehörige Plant Entity
                        for entry_id in self._hass.data[DOMAIN]:
                            if ATTR_PLANT in self._hass.data[DOMAIN][entry_id]:
                                plant = self._hass.data[DOMAIN][entry_id][ATTR_PLANT]
                                if (plant.device_type != DEVICE_TYPE_CYCLE and 
                                    plant.unique_id == next(iter(device_entry.identifiers))[1]):
                                    # Aktualisiere den Health-Wert der Plant
                                    if plant.health_number:
                                        await plant.health_number.async_set_native_value(value)
                                    break

        # Bestehende Logik für Plant -> Cycle Update
        elif self._plant.device_type == DEVICE_TYPE_PLANT:
            device_registry = dr.async_get(self._hass)
            plant_device = device_registry.async_get_device(
                identifiers={(DOMAIN, self._plant.unique_id)}
            )
            
            if plant_device and plant_device.via_device_id:
                # Suche das Cycle Device
                for device in device_registry.devices.values():
                    if device.id == plant_device.via_device_id:
                        cycle_device = device
                        # Finde den zugehörigen Cycle
                        for entry_id in self._hass.data[DOMAIN]:
                            if ATTR_PLANT in self._hass.data[DOMAIN][entry_id]:
                                cycle = self._hass.data[DOMAIN][entry_id][ATTR_PLANT]
                                if (cycle.device_type == DEVICE_TYPE_CYCLE and 
                                    cycle.unique_id == next(iter(cycle_device.identifiers))[1]):
                                    # Aktualisiere den Health-Wert des Cycles
                                    if cycle.health_number:
                                        await cycle.health_number._update_cycle_health()
                                    break
                        break


class _PlantGlobalDefaultNumber(NumberEntity, RestoreEntity):
    """A per-plant factor that starts from a global default.

    Same shape as PlantLuxToPpfd, but the initial value comes from the
    configuration node instead of a constant, so a grower sets the value that
    fits their probes once and every new plant inherits it.

    Subclasses set: default_const, config_key, _attr_unique_id suffix, range.
    """

    _attr_has_entity_name = True

    default_const: float = 0.0
    config_key: str = ""

    def __init__(self, hass: HomeAssistant, config: ConfigEntry, plant_device) -> None:
        self._hass = hass
        self._config = config
        self._plant = plant_device
        self._attr_entity_category = EntityCategory.CONFIG
        self._attr_mode = NumberMode.BOX

        # Global default from the configuration node. "is_config" is the flag
        # the config flow actually writes.
        default_value = self.default_const
        for entry in hass.config_entries.async_entries(DOMAIN):
            if entry.data.get("is_config", False):
                default_value = entry.data.get(FLOW_PLANT_INFO, {}).get(
                    self.config_key, self.default_const
                )
                break
        self._attr_native_value = default_value

    @property
    def device_info(self) -> DeviceInfo:
        """Return device info."""
        return DeviceInfo(identifiers={(DOMAIN, self._plant.unique_id)})

    async def async_set_native_value(self, value: float) -> None:
        """Update the current value."""
        self._attr_native_value = value
        self.async_write_ha_state()
        # The moisture sensor reads this on every calculation, but nothing tells
        # it the factor moved -- push a recalculation so the change is visible
        # at once instead of at the next poll.
        await self._notify_sensors()

    async def _notify_sensors(self) -> None:
        """Recalculate whatever depends on this factor."""
        return

    async def async_added_to_hass(self) -> None:
        """Handle entity which will be added."""
        await super().async_added_to_hass()

        if not self._config.data[FLOW_PLANT_INFO].get(ATTR_IS_NEW_PLANT, False):
            # Neustart - stelle letzten Zustand wieder her
            last_state = await self.async_get_last_state()
            if last_state is not None:
                try:
                    self._attr_native_value = float(last_state.state)
                except (TypeError, ValueError):
                    pass


class PlantLuxToPpfd(_PlantGlobalDefaultNumber):
    """Number to configure the Lux to PPFD conversion factor."""

    _attr_translation_key = "lux_to_ppfd"

    default_const = DEFAULT_LUX_TO_PPFD
    config_key = CONF_DEFAULT_LUX_TO_PPFD

    def __init__(self, hass: HomeAssistant, config: ConfigEntry, plant_device) -> None:
        self._attr_unique_id = f"{config.entry_id}_lux_to_ppfd"
        self._attr_native_min_value = 0
        self._attr_native_max_value = 1
        self._attr_native_step = 0.0001
        self._attr_icon = "mdi:white-balance-sunny"
        super().__init__(hass, config, plant_device)


class PlantPoreExponent(_PlantGlobalDefaultNumber):
    """Exponent of the water term in the pore water EC estimate.

    Bulk EC is divided by (moisture/100)**p. Only used when the conductivity
    sensor runs in pore water mode.
    """

    _attr_translation_key = "pore_exponent"

    default_const = DEFAULT_PORE_EXPONENT
    config_key = CONF_DEFAULT_PORE_EXPONENT

    def __init__(self, hass: HomeAssistant, config: ConfigEntry, plant_device) -> None:
        self._attr_unique_id = f"{config.entry_id}_pore_exponent"
        self._attr_native_min_value = 0.5
        self._attr_native_max_value = 4.0
        self._attr_native_step = 0.05
        self._attr_icon = "mdi:flask-outline"
        super().__init__(hass, config, plant_device)

    async def _notify_sensors(self) -> None:
        sensor = getattr(self._plant, "sensor_conductivity", None)
        if sensor is not None and getattr(sensor, "hass", None) is not None:
            await sensor.async_rescale()


