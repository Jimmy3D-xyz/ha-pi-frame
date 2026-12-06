"""Times: when the screen schedule and night dimming start and end."""

from __future__ import annotations

from datetime import time

from homeassistant.components.time import TimeEntity, TimeEntityDescription
from homeassistant.const import EntityCategory
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from .coordinator import PiFrameConfigEntry
from .entity import PiFrameEntity

TIMES: tuple[TimeEntityDescription, ...] = tuple(
    TimeEntityDescription(key=key, translation_key=key, entity_category=EntityCategory.CONFIG)
    for key in ("screen_on_time", "screen_off_time", "monitor_night_from", "monitor_night_to")
)


async def async_setup_entry(
    hass: HomeAssistant, entry: PiFrameConfigEntry, async_add_entities: AddConfigEntryEntitiesCallback
) -> None:
    coord = entry.runtime_data
    async_add_entities(PiFrameTime(coord, d) for d in TIMES if d.key in coord.data.config)


class PiFrameTime(PiFrameEntity, TimeEntity):
    def __init__(self, coordinator, description: TimeEntityDescription) -> None:
        super().__init__(coordinator, description.key)
        self.entity_description = description

    @property
    def native_value(self) -> time | None:
        try:
            h, m = str(self.cfg.get(self.entity_description.key, "")).split(":")[:2]
            return time(int(h), int(m))
        except ValueError:
            return None

    async def async_set_value(self, value: time) -> None:
        await self._set({self.entity_description.key: value.strftime("%H:%M")})
