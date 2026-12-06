"""The picture on the frame's screen, as an image entity (with the clock and other on-screen info)."""

from __future__ import annotations

from homeassistant.components.image import ImageEntity
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback
from homeassistant.util import dt as dt_util

from .api import PiFrameError
from .coordinator import PiFrameConfigEntry, PiFrameCoordinator
from .entity import PiFrameEntity


async def async_setup_entry(
    hass: HomeAssistant, entry: PiFrameConfigEntry, async_add_entities: AddConfigEntryEntitiesCallback
) -> None:
    async_add_entities([PiFrameImage(hass, entry.runtime_data)])


class PiFrameImage(PiFrameEntity, ImageEntity):
    _attr_translation_key = "on_screen"
    _attr_content_type = "image/jpeg"

    def __init__(self, hass: HomeAssistant, coordinator: PiFrameCoordinator) -> None:
        PiFrameEntity.__init__(self, coordinator, "on_screen")
        ImageEntity.__init__(self, hass)
        self._version = coordinator.data.status.get("thumb_version")
        self._attr_image_last_updated = dt_util.utcnow()

    @callback
    def _handle_coordinator_update(self) -> None:
        version = self.coordinator.data.status.get("thumb_version")
        if version != self._version:
            self._version = version
            self._attr_image_last_updated = dt_util.utcnow()
            self._cached_image = None
        super()._handle_coordinator_update()

    async def async_image(self) -> bytes | None:
        try:
            return await self.coordinator.client.current_image("large")
        except PiFrameError:
            return None
