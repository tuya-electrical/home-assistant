"""Shared device identity and state."""

from homeassistant.helpers.device_registry import DeviceInfo
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .const import DOMAIN


class ElectricalEntity(CoordinatorEntity):
    _attr_has_entity_name = True

    def __init__(self, coordinator, key, point):
        super().__init__(coordinator)
        self.point = point
        self.key = key
        device = coordinator.cloud.devices[key]
        self._attr_unique_id = f"{key}:{point.code}"
        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, key)}, name=device.name, model=device.category
        )
        self._attr_name = point.name
        self._attr_suggested_object_id = f"{key}_{point.code}"

    def read(self):
        return self.point.parse(self.coordinator.data.get((self.key, self.point.code)))


def discover(entry, entity_type, binary):
    coordinator = entry.runtime_data
    return [
        entity_type(coordinator, key, point)
        for key, points in coordinator.cloud.specs.items()
        for point in points
        if (point.kind == "boolean") == binary
    ]
