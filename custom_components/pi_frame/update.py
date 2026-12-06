"""New Pi Frame versions, in Home Assistant's Updates list.

With the admin password, it reads the frame's own update check and can install
from Home Assistant. Without it, it shows when the frame says a version is
available (from Maintenance), and installing stays on the frame's page.
"""

from __future__ import annotations

import re
import time
from typing import Any

from homeassistant.components.update import UpdateDeviceClass, UpdateEntity, UpdateEntityFeature
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from .coordinator import PiFrameConfigEntry
from .entity import PiFrameEntity

AVAILABLE = re.compile(r"Version (\S+) is available")
INSTALL_TIMEOUT = 15 * 60  # stop showing "installing" if the frame never comes back with a new version


async def async_setup_entry(
    hass: HomeAssistant, entry: PiFrameConfigEntry, async_add_entities: AddConfigEntryEntitiesCallback
) -> None:
    async_add_entities([PiFrameUpdate(entry.runtime_data)])


class PiFrameUpdate(PiFrameEntity, UpdateEntity):
    _attr_translation_key = "software"
    _attr_device_class = UpdateDeviceClass.FIRMWARE
    _attr_title = "Pi Frame"

    def __init__(self, coordinator) -> None:
        super().__init__(coordinator, "software")
        if coordinator.client.has_admin:
            self._attr_supported_features = (
                UpdateEntityFeature.INSTALL | UpdateEntityFeature.PROGRESS | UpdateEntityFeature.RELEASE_NOTES
            )
        # the version the frame had when we asked it to install, and when
        self._installing_from: str | None = None
        self._installing_since = 0.0

    @callback
    def _handle_coordinator_update(self) -> None:
        if self._installing_from is not None and (
            self.installed_version != self._installing_from
            or time.monotonic() - self._installing_since > INSTALL_TIMEOUT
        ):
            # the frame is back on its new version: read the update check again straight away
            self._installing_from = None
            self.coordinator.refresh_slow_soon()
            self.hass.async_create_task(self.coordinator.async_request_refresh())
        super()._handle_coordinator_update()

    @property
    def _available(self) -> dict | None:
        gh = self.coordinator.data.github
        return gh.get("available") if gh else None

    @property
    def installed_version(self) -> str | None:
        return self.coordinator.data.status.get("version")

    @property
    def latest_version(self) -> str | None:
        if self.coordinator.data.github is not None:
            avail = self._available
            return avail["version"] if avail else self.installed_version
        text = (self.coordinator.data.maintenance.get("github_update") or {}).get("text", "")
        if m := AVAILABLE.search(text):
            return m.group(1)
        return self.installed_version

    @property
    def release_url(self) -> str | None:
        avail = self._available
        if avail and avail.get("url"):
            return avail["url"]
        return "https://github.com/Jimmy3D-xyz/pi-frame/releases"

    @property
    def release_summary(self) -> str | None:
        avail = self._available
        return (avail.get("name") or None) if avail else None

    @property
    def in_progress(self) -> bool:
        if self._installing_from is not None:
            return True
        gh = self.coordinator.data.github
        return bool(gh and gh.get("busy") == "downloading")

    async def async_release_notes(self) -> str | None:
        avail = self._available
        return avail.get("notes") if avail else None

    async def async_install(self, version: str | None, backup: bool, **kwargs: Any) -> None:
        # the frame installs, then restarts itself; it shows as unavailable for a minute or so
        await self._act(self.coordinator.client.github_install(), refresh=False)
        self._installing_from = self.installed_version
        self._installing_since = time.monotonic()
        self.async_write_ha_state()
