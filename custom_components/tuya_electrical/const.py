"""Identifiers for the independent integration."""

from homeassistant.const import Platform

DOMAIN = "tuya_electrical"
CATEGORIES = frozenset({"dlq", "zndb"})
PLATFORMS = (Platform.SENSOR, Platform.BINARY_SENSOR)
