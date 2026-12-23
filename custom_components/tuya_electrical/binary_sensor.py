"""Read-only switch states and binary alarms."""

from homeassistant.components.binary_sensor import (
    BinarySensorDeviceClass,
    BinarySensorEntity,
)

from .entity import ElectricalEntity, discover


async def async_setup_entry(hass, entry, async_add_entities):
    async_add_entities(discover(entry, Flag, True))


class Flag(ElectricalEntity, BinarySensorEntity):
    def __init__(self, coordinator, key, point):
        super().__init__(coordinator, key, point)
        if point.alarm:
            self._attr_device_class = BinarySensorDeviceClass.PROBLEM

    @property
    def is_on(self):
        return self.read()
