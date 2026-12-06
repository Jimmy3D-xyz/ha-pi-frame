"""Binary sensors: someone in front of the frame, a video playing, needs attention."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from typing import Any

from homeassistant.components.binary_sensor import (
    BinarySensorDeviceClass,
    BinarySensorEntity,
    BinarySensorEntityDescription,
)
from homeassistant.const import EntityCategory
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from .coordinator import PiFrameConfigEntry, PiFrameData
from .entity import PiFrameEntity


def _attention(d: PiFrameData) -> bool | None:
    lines = d.maintenance.get("summary")
    if lines is None:
        return None
    return any(ln.get("level") in ("warn", "bad") for ln in lines)


@dataclass(frozen=True, kw_only=True)
class PiFrameBinaryDescription(BinarySensorEntityDescription):
    value: Callable[[PiFrameData], bool | None]
    available: Callable[[PiFrameData], bool] = lambda d: True
    attrs: Callable[[PiFrameData], dict[str, Any]] | None = None


BINARY: tuple[PiFrameBinaryDescription, ...] = (
    PiFrameBinaryDescription(
        key="presence", translation_key="presence", device_class=BinarySensorDeviceClass.OCCUPANCY,
        value=lambda d: bool(d.presence.get("present")),
        # only when the frame has a presence sensor switched on and working
        available=lambda d: bool(d.presence.get("enabled") and d.presence.get("active")),
    ),
    PiFrameBinaryDescription(
        key="video_playing", translation_key="video_playing", device_class=BinarySensorDeviceClass.RUNNING,
        value=lambda d: d.status.get("playing") is not None,
        attrs=lambda d: dict(d.status.get("playing") or {}),
    ),
    PiFrameBinaryDescription(
        key="needs_attention", translation_key="needs_attention", device_class=BinarySensorDeviceClass.PROBLEM,
        entity_category=EntityCategory.DIAGNOSTIC, value=_attention,
        attrs=lambda d: {
            ln["area"]: ln["text"] for ln in d.maintenance.get("summary") or [] if ln.get("level") in ("warn", "bad")
        },
    ),
    PiFrameBinaryDescription(
        key="away", translation_key="away", entity_category=EntityCategory.DIAGNOSTIC,
        entity_registry_enabled_default=False, value=lambda d: bool(d.status.get("away")),
    ),
)


async def async_setup_entry(
    hass: HomeAssistant, entry: PiFrameConfigEntry, async_add_entities: AddConfigEntryEntitiesCallback
) -> None:
    async_add_entities(PiFrameBinarySensor(entry.runtime_data, d) for d in BINARY)


class PiFrameBinarySensor(PiFrameEntity, BinarySensorEntity):
    entity_description: PiFrameBinaryDescription

    def __init__(self, coordinator, description: PiFrameBinaryDescription) -> None:
        super().__init__(coordinator, description.key)
        self.entity_description = description

    @property
    def available(self) -> bool:
        return super().available and self.entity_description.available(self.coordinator.data)

    @property
    def is_on(self) -> bool | None:
        return self.entity_description.value(self.coordinator.data)

    @property
    def extra_state_attributes(self) -> dict[str, Any] | None:
        if self.entity_description.attrs is None:
            return None
        return self.entity_description.attrs(self.coordinator.data)
