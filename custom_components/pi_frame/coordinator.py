"""Keeps Home Assistant's copy of the frame's state up to date."""

from __future__ import annotations

import asyncio
import logging
import time
from dataclasses import dataclass, field
from datetime import UTC, datetime, timedelta

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import ConfigEntryAuthFailed
from homeassistant.helpers import device_registry as dr
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator, UpdateFailed

from .api import PiFrameAdminError, PiFrameAuthError, PiFrameClient, PiFrameError
from .const import DOMAIN, SCAN_INTERVAL, SLOW_INTERVAL

_LOGGER = logging.getLogger(__name__)


@dataclass
class PiFrameData:
    """Everything the entities read."""

    system: dict = field(default_factory=dict)
    status: dict = field(default_factory=dict)
    config: dict = field(default_factory=dict)
    monitor: dict = field(default_factory=dict)
    presence: dict = field(default_factory=dict)
    maintenance: dict = field(default_factory=dict)
    albums: list[dict] = field(default_factory=list)
    github: dict | None = None  # only with the admin password
    admin_error: str | None = None
    started: datetime | None = None  # when the frame last started (steady between reads)


type PiFrameConfigEntry = ConfigEntry[PiFrameCoordinator]


class PiFrameCoordinator(DataUpdateCoordinator[PiFrameData]):
    """Reads the quick things every few seconds and the slow ones every couple of minutes."""

    config_entry: PiFrameConfigEntry

    def __init__(self, hass: HomeAssistant, entry: PiFrameConfigEntry, client: PiFrameClient) -> None:
        super().__init__(hass, _LOGGER, config_entry=entry, name=DOMAIN, update_interval=SCAN_INTERVAL)
        self.client = client
        self._slow_at = 0.0
        self._admin_warned = False

    @staticmethod
    def _started(uptime, before: datetime | None) -> datetime | None:
        """When the frame started, from its uptime. Each reading lands a second or two
        apart, so the time is kept unless it moved by more than a couple of minutes
        (a restart): otherwise the Started sensor flickers between neighbouring minutes."""
        if uptime is None:
            return before
        t = (datetime.now(UTC) - timedelta(seconds=int(uptime))).replace(second=0, microsecond=0)
        if before is not None and abs((t - before).total_seconds()) <= 120:
            return before
        return t

    def _note_version(self, version: str | None) -> None:
        """Keep the device's firmware version in step after the frame updates
        (Home Assistant only reads it when the integration loads otherwise)."""
        if not version:
            return
        reg = dr.async_get(self.hass)
        device = reg.async_get_device(identifiers={(DOMAIN, self.config_entry.unique_id)})
        if device is not None and device.sw_version != version:
            reg.async_update_device(device.id, sw_version=version)

    def refresh_slow_soon(self) -> None:
        """Read the slow details on the next refresh too (after an album or update change)."""
        self._slow_at = 0.0

    async def _async_update_data(self) -> PiFrameData:
        old = self.data or PiFrameData()
        c = self.client
        try:
            status, config, monitor, presence = await asyncio.gather(
                c.status(), c.config(), c.monitor(), c.presence()
            )
            data = PiFrameData(
                system=old.system, status=status, config=config, monitor=monitor, presence=presence,
                maintenance=old.maintenance, albums=old.albums, github=old.github, admin_error=old.admin_error,
                started=old.started,
            )
            if time.monotonic() >= self._slow_at or not data.system:
                data.system, data.maintenance, data.albums = await asyncio.gather(
                    c.system_info(), c.maintenance(), c.albums()
                )
                if c.has_admin:
                    await self._read_github(data)
                self._slow_at = time.monotonic() + SLOW_INTERVAL.total_seconds()
            self._note_version(data.status.get("version"))
            data.started = self._started(data.system.get("uptime"), old.started)
        except PiFrameAuthError as err:
            raise ConfigEntryAuthFailed(str(err)) from err
        except PiFrameError as err:
            raise UpdateFailed(str(err)) from err
        return data

    async def _read_github(self, data: PiFrameData) -> None:
        try:
            data.github = await self.client.github_update()
            data.admin_error = None
            self._admin_warned = False
        except PiFrameAdminError as err:
            data.github, data.admin_error = None, str(err)
            if not self._admin_warned:
                _LOGGER.warning("Pi Frame admin options: %s", err)
                self._admin_warned = True
