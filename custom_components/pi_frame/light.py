"""The frame's screen as a light: on/off, and the monitor's brightness."""

from __future__ import annotations

from typing import Any

from homeassistant.components.light import ATTR_BRIGHTNESS, ColorMode, LightEntity
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from .coordinator import PiFrameConfigEntry
from .entity import PiFrameEntity


async def async_setup_entry(
    hass: HomeAssistant, entry: PiFrameConfigEntry, async_add_entities: AddConfigEntryEntitiesCallback
) -> None:
    async_add_entities([PiFrameScreen(entry.runtime_data, "screen")])


def _pct(level: int) -> int:
    return max(1, min(255, round(level * 255 / 100)))


class PiFrameScreen(PiFrameEntity, LightEntity):
    """On and off follow the frame's screen; brightness is the monitor's own (or a dimmed picture
    when the monitor can't be told). While night dimming is on, it shows the night level."""

    _attr_translation_key = "screen"
    _attr_color_mode = ColorMode.BRIGHTNESS
    _attr_supported_color_modes = {ColorMode.BRIGHTNESS}

    @property
    def is_on(self) -> bool:
        return bool(self.coordinator.data.status.get("screen_on"))

    @property
    def brightness(self) -> int | None:
        mon = self.coordinator.data.monitor
        target = mon.get("target", self.cfg.get("monitor_brightness", -1))
        if target is not None and target >= 0:
            return _pct(target)
        # "leave the monitor alone": show what the monitor says, if it can say
        if mon.get("brightness") is not None and mon.get("max"):
            return _pct(round(mon["brightness"] * 100 / mon["max"]))
        return 255

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        mon = self.coordinator.data.monitor
        return {
            "monitor_control": bool(mon.get("available")),
            "night_dimming": bool(self.cfg.get("monitor_night_enabled")),
        }

    async def async_turn_on(self, **kwargs: Any) -> None:
        if ATTR_BRIGHTNESS in kwargs:
            level = max(1, round(kwargs[ATTR_BRIGHTNESS] * 100 / 255))
            await self._set({"monitor_brightness": level})
        if not self.is_on:
            await self._act(self.coordinator.client.set_screen(True))

    async def async_turn_off(self, **kwargs: Any) -> None:
        await self._act(self.coordinator.client.set_screen(False))
