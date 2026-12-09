"""Buttons: the slideshow, videos, and (with the admin password) restart and reboot."""

from __future__ import annotations

from collections.abc import Callable, Coroutine
from dataclasses import dataclass
from typing import Any

from homeassistant.components.button import ButtonDeviceClass, ButtonEntity, ButtonEntityDescription
from homeassistant.const import EntityCategory
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from .api import PiFrameClient
from .coordinator import PiFrameConfigEntry
from .entity import PiFrameEntity


@dataclass(frozen=True, kw_only=True)
class PiFrameButtonDescription(ButtonEntityDescription):
    press: Callable[[PiFrameClient], Coroutine[Any, Any, Any]]
    admin: bool = False
    slow: bool = False  # read the slow details again afterwards


BUTTONS: tuple[PiFrameButtonDescription, ...] = (
    PiFrameButtonDescription(key="next", translation_key="next", press=lambda c: c.next()),
    PiFrameButtonDescription(key="previous", translation_key="previous", press=lambda c: c.previous()),
    PiFrameButtonDescription(key="next_set", translation_key="next_set", press=lambda c: c.next_set()),
    PiFrameButtonDescription(key="turn_3d", translation_key="turn_3d", press=lambda c: c.next_3d()),
    PiFrameButtonDescription(key="play_video", translation_key="play_video", press=lambda c: c.video_now()),
    PiFrameButtonDescription(key="play_clip", translation_key="play_clip", press=lambda c: c.video_now(clip=True)),
    PiFrameButtonDescription(key="stop_video", translation_key="stop_video", press=lambda c: c.video_stop()),
    PiFrameButtonDescription(
        key="restart", translation_key="restart", entity_category=EntityCategory.CONFIG,
        press=lambda c: c.restart(), admin=True,
    ),
    PiFrameButtonDescription(
        key="reboot", translation_key="reboot", device_class=ButtonDeviceClass.RESTART,
        entity_category=EntityCategory.CONFIG, press=lambda c: c.reboot(), admin=True,
    ),
    PiFrameButtonDescription(
        key="shutdown", translation_key="shutdown", entity_category=EntityCategory.CONFIG,
        press=lambda c: c.shutdown(), admin=True,
    ),
    PiFrameButtonDescription(
        key="check_updates", translation_key="check_updates", entity_category=EntityCategory.DIAGNOSTIC,
        press=lambda c: c.github_check(), admin=True, slow=True,
    ),
)


async def async_setup_entry(
    hass: HomeAssistant, entry: PiFrameConfigEntry, async_add_entities: AddConfigEntryEntitiesCallback
) -> None:
    coord = entry.runtime_data
    async_add_entities(
        PiFrameButton(coord, d) for d in BUTTONS if not d.admin or coord.client.has_admin
    )


class PiFrameButton(PiFrameEntity, ButtonEntity):
    entity_description: PiFrameButtonDescription

    def __init__(self, coordinator, description: PiFrameButtonDescription) -> None:
        super().__init__(coordinator, description.key)
        self.entity_description = description

    async def async_press(self) -> None:
        if self.entity_description.slow:
            self.coordinator.refresh_slow_soon()
        await self._act(self.entity_description.press(self.coordinator.client))
