"""Home Assistant entry point for Tuya Electrical."""

import logging
from datetime import timedelta

from homeassistant.const import EVENT_HOMEASSISTANT_STOP
from homeassistant.core import callback
from homeassistant.exceptions import ConfigEntryAuthFailed, ConfigEntryNotReady
from homeassistant.helpers import config_validation as cv
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator, UpdateFailed
from requests import RequestException
from tuya_sharing.exceptions import ApiRequestException

from .cloud import Cloud
from .const import DOMAIN, PLATFORMS

CONFIG_SCHEMA = cv.config_entry_only_config_schema(DOMAIN)
_LOG = logging.getLogger(__name__)


class ElectricalCoordinator(DataUpdateCoordinator):
    def __init__(self, hass, entry):
        super().__init__(
            hass,
            _LOG,
            name=DOMAIN,
            config_entry=entry,
            update_interval=timedelta(minutes=10),
        )
        self.cloud = Cloud(entry.data, self.token_changed)
        self.timestamps = {}
        self.closed = False

    def token_changed(self, token):
        self.hass.loop.call_soon_threadsafe(self.save_token, token)

    @callback
    def save_token(self, token):
        if not self.closed:
            self.hass.config_entries.async_update_entry(
                self.config_entry, data={**self.config_entry.data, "token_info": token}
            )

    async def _async_setup(self):
        try:
            await self.hass.async_add_executor_job(self.cloud.discover)
        except (
            RequestException,
            ApiRequestException,
            ValueError,
            TypeError,
            KeyError,
        ) as err:
            self.problem(err)
        if not self.cloud.devices:
            raise ConfigEntryNotReady(
                "No supported devices with an active energy model"
            )
        if self.cloud.failed:
            _LOG.warning(
                "%d devices have no supported specifications", self.cloud.failed
            )

    def problem(self, err):
        if isinstance(err, ApiRequestException) and str(err.error_code) in {
            "1010",
            "1011",
            "1012",
            "1013",
        }:
            raise ConfigEntryAuthFailed("Sign in again") from None
        raise UpdateFailed("Could not read Tuya energy data") from None

    def merge(self, base, snapshots):
        result = dict(base or {})
        for key, rows in snapshots.items():
            if key not in self.cloud.specs:
                continue
            allowed = {point.code for point in self.cloud.specs[key]}
            for row in rows:
                if (
                    not isinstance(row, dict)
                    or row.get("code") not in allowed
                    or "value" not in row
                ):
                    continue
                pair = key, row["code"]
                try:
                    stamp = int(row.get("time") or row.get("t") or 0)
                except (TypeError, ValueError):
                    stamp = 0
                if stamp and stamp < self.timestamps.get(pair, 0):
                    continue
                if stamp:
                    self.timestamps[pair] = stamp
                result[pair] = row["value"]
        return result

    async def _async_update_data(self):
        try:
            snapshots = await self.hass.async_add_executor_job(self.cloud.snapshot)
            return self.merge(self.data, snapshots)
        except (
            RequestException,
            ApiRequestException,
            ValueError,
            TypeError,
            KeyError,
        ) as err:
            self.problem(err)

    def message(self, msg):
        if not self.closed and isinstance(msg, dict) and msg.get("protocol") == 4:
            data = msg.get("data") or {}
            self.hass.loop.call_soon_threadsafe(self.push, data)

    @callback
    def push(self, data):
        if self.closed or data.get("devId") not in self.cloud.devices:
            return
        if isinstance(data.get("status"), list):
            updated = self.merge(self.data, {data["devId"]: data["status"]})
            if updated != self.data:
                self.async_set_updated_data(updated)

    async def stop(self, event=None):
        if not self.closed:
            self.closed = True
            await self.hass.async_add_executor_job(self.cloud.stop)


async def async_setup_entry(hass, entry) -> None:
    coordinator = ElectricalCoordinator(hass, entry)
    await coordinator.async_config_entry_first_refresh()
    entry.runtime_data = coordinator
    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    entry.async_on_unload(
        hass.bus.async_listen_once(EVENT_HOMEASSISTANT_STOP, coordinator.stop)
    )
    await hass.async_add_executor_job(coordinator.cloud.start, coordinator.message)


async def async_unload_entry(hass, entry) -> None:
    await hass.config_entries.async_unload_platforms_or_raise(entry, PLATFORMS)
    await entry.runtime_data.stop()
