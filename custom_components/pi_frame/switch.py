"""Switches: frame settings that are on or off, and one for each album."""

from __future__ import annotations

from typing import Any

from homeassistant.components.switch import SwitchEntity, SwitchEntityDescription
from homeassistant.const import EntityCategory
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from .coordinator import PiFrameConfigEntry, PiFrameCoordinator
from .entity import PiFrameEntity

CFG = EntityCategory.CONFIG

# (setting on the frame, translation key, entity category)
SETTINGS: tuple[SwitchEntityDescription, ...] = (
    SwitchEntityDescription(key="auto_rotate", translation_key="slideshow"),
    SwitchEntityDescription(key="video_enabled", translation_key="videos"),
    SwitchEntityDescription(key="video_sound", translation_key="video_sound"),
    SwitchEntityDescription(key="overlay_clock", translation_key="clock"),
    SwitchEntityDescription(key="overlay_date", translation_key="date"),
    SwitchEntityDescription(key="overlay_weather", translation_key="weather"),
    SwitchEntityDescription(key="overlay_photo_info", translation_key="photo_info"),
    SwitchEntityDescription(key="overlay_memories", translation_key="memories"),
    SwitchEntityDescription(key="showcase_mode", translation_key="showcase"),
    SwitchEntityDescription(key="screen_schedule_enabled", translation_key="screen_schedule", entity_category=CFG),
    SwitchEntityDescription(key="monitor_night_enabled", translation_key="night_dimming", entity_category=CFG),
    SwitchEntityDescription(key="monitor_standby", translation_key="monitor_standby", entity_category=CFG),
    SwitchEntityDescription(key="local_collage", translation_key="collages", entity_category=CFG),
)


async def async_setup_entry(
    hass: HomeAssistant, entry: PiFrameConfigEntry, async_add_entities: AddConfigEntryEntitiesCallback
) -> None:
    coord = entry.runtime_data
    async_add_entities(PiFrameSettingSwitch(coord, d) for d in SETTINGS if d.key in coord.data.config)

    known: set[str] = set()

    @callback
    def add_albums() -> None:
        new = [a["name"] for a in coord.data.albums if a.get("name") and a["name"] not in known]
        if new:
            known.update(new)
            async_add_entities(PiFrameAlbumSwitch(coord, name) for name in new)

    add_albums()
    entry.async_on_unload(coord.async_add_listener(add_albums))


class PiFrameSettingSwitch(PiFrameEntity, SwitchEntity):
    def __init__(self, coordinator: PiFrameCoordinator, description: SwitchEntityDescription) -> None:
        super().__init__(coordinator, description.key)
        self.entity_description = description

    @property
    def is_on(self) -> bool:
        return bool(self.cfg.get(self.entity_description.key))

    async def async_turn_on(self, **kwargs: Any) -> None:
        await self._set({self.entity_description.key: True})

    async def async_turn_off(self, **kwargs: Any) -> None:
        await self._set({self.entity_description.key: False})


class PiFrameAlbumSwitch(PiFrameEntity, SwitchEntity):
    """Include an album in the slideshow, or leave it out."""

    _attr_translation_key = "album"
    _attr_entity_category = CFG

    def __init__(self, coordinator: PiFrameCoordinator, album: str) -> None:
        super().__init__(coordinator, f"album_{album}")
        self.album = album
        self._attr_translation_placeholders = {"album": album}

    def _find(self) -> dict | None:
        return next((a for a in self.coordinator.data.albums if a.get("name") == self.album), None)

    @property
    def available(self) -> bool:
        return super().available and self._find() is not None

    @property
    def is_on(self) -> bool:
        a = self._find()
        return bool(a and a.get("enabled"))

    async def _turn(self, on: bool) -> None:
        await self._act(self.coordinator.client.set_album_enabled(self.album, on), refresh=False)
        if a := self._find():
            a["enabled"] = on
        self.async_write_ha_state()
        self.coordinator.refresh_slow_soon()

    async def async_turn_on(self, **kwargs: Any) -> None:
        await self._turn(True)

    async def async_turn_off(self, **kwargs: Any) -> None:
        await self._turn(False)
