"""Measurements and text states."""

from homeassistant.components.sensor import (
    DEVICE_CLASS_STATE_CLASSES,
    DEVICE_CLASS_UNITS,
    SensorDeviceClass,
    SensorEntity,
    SensorStateClass,
)

from .entity import ElectricalEntity, discover


async def async_setup_entry(hass, entry, async_add_entities):
    async_add_entities(discover(entry, Reading, False))


class Reading(ElectricalEntity, SensorEntity):
    def __init__(self, coordinator, key, point):
        super().__init__(coordinator, key, point)
        if point.kind != "value":
            return
        self._attr_native_unit_of_measurement = point.unit
        if point.device_class in SensorDeviceClass:
            dc = SensorDeviceClass(point.device_class)
            if point.unit in DEVICE_CLASS_UNITS.get(dc, set()):
                self._attr_device_class = dc
                if point.state_class in DEVICE_CLASS_STATE_CLASSES.get(dc, set()):
                    self._attr_state_class = SensorStateClass(point.state_class)

    @property
    def native_value(self):
        return self.read()
