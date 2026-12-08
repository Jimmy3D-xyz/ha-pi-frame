"""Choices: slideshow style, jokes and facts, picture changes, collage size and more."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from typing import Any

from homeassistant.components.select import SelectEntity, SelectEntityDescription
from homeassistant.const import EntityCategory
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from .const import SLIDESHOW_STYLES
from .coordinator import PiFrameConfigEntry
from .entity import PiFrameEntity


@dataclass(frozen=True, kw_only=True)
class PiFrameSelectDescription(SelectEntityDescription):
    read: Callable[[dict], str | None]
    write: Callable[[str], dict]


def _plain(key: str) -> tuple[Callable[[dict], str | None], Callable[[str], dict]]:
    return (lambda c: c.get(key)), (lambda v: {key: v})


def _numbers(key: str, off: str) -> tuple[Callable[[dict], str | None], Callable[[str], dict]]:
    """A number setting where 0 has a name ("mix", "off")."""
    return (lambda c: off if c.get(key) == 0 else str(c.get(key))), (lambda v: {key: 0 if v == off else int(v)})


def _style(c: dict) -> str | None:
    styles = c.get("slideshow_styles") or [c.get("slideshow_style")]
    return styles[0] if len(styles) == 1 else None  # several taking turns: none of these on its own


SELECTS: tuple[PiFrameSelectDescription, ...] = (
    PiFrameSelectDescription(
        key="slideshow_style", translation_key="slideshow_style", options=SLIDESHOW_STYLES,
        read=_style, write=lambda v: {"slideshow_styles": [v]},
    ),
    PiFrameSelectDescription(
        key="overlay_fun", translation_key="jokes_facts", options=["off", "jokes", "facts", "both"],
        read=_plain("overlay_fun")[0], write=_plain("overlay_fun")[1],
    ),
    PiFrameSelectDescription(
        key="transition_effects", translation_key="transition_effects", options=["fade", "moves", "all"],
        read=_plain("transition_effects")[0], write=_plain("transition_effects")[1],
    ),
    PiFrameSelectDescription(
        key="collage_count", translation_key="collage_count", options=["mix", "1", "2", "3", "4", "5", "6"],
        read=_numbers("collage_count", "mix")[0], write=_numbers("collage_count", "mix")[1],
    ),
    PiFrameSelectDescription(
        key="clip_every_minutes", translation_key="video_moments", options=["off", "15", "30", "60", "120", "240"],
        read=_numbers("clip_every_minutes", "off")[0], write=_numbers("clip_every_minutes", "off")[1],
    ),
    PiFrameSelectDescription(
        key="sd_rotation_mode", translation_key="order", options=["random", "sequential"],
        read=_plain("sd_rotation_mode")[0], write=_plain("sd_rotation_mode")[1],
        entity_category=EntityCategory.CONFIG,
    ),
    PiFrameSelectDescription(
        key="overlay_corner", translation_key="overlay_corner",
        options=["bottom-left", "bottom-right", "top-left", "top-right"],
        read=_plain("overlay_corner")[0], write=_plain("overlay_corner")[1],
        entity_category=EntityCategory.CONFIG,
    ),
    PiFrameSelectDescription(
        key="overlay_size", translation_key="overlay_size", options=["small", "medium", "large"],
        read=_plain("overlay_size")[0], write=_plain("overlay_size")[1],
        entity_category=EntityCategory.CONFIG,
    ),
)


async def async_setup_entry(
    hass: HomeAssistant, entry: PiFrameConfigEntry, async_add_entities: AddConfigEntryEntitiesCallback
) -> None:
    coord = entry.runtime_data
    async_add_entities(PiFrameSelect(coord, d) for d in SELECTS if d.key in coord.data.config)


class PiFrameSelect(PiFrameEntity, SelectEntity):
    entity_description: PiFrameSelectDescription

    def __init__(self, coordinator, description: PiFrameSelectDescription) -> None:
        super().__init__(coordinator, description.key)
        self.entity_description = description

    @property
    def current_option(self) -> str | None:
        value = self.entity_description.read(self.cfg)
        return value if value in self.options else None

    @property
    def extra_state_attributes(self) -> dict[str, Any] | None:
        if self.entity_description.key == "slideshow_style":
            return {"taking_turns": self.cfg.get("slideshow_styles") or []}
        return None

    async def async_select_option(self, option: str) -> None:
        await self._set(self.entity_description.write(option))
