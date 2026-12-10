"""Numbers: video volume, how long photos stay (and Living collage and Build-up steps), night brightness."""

from __future__ import annotations

from homeassistant.components.number import NumberEntity, NumberEntityDescription, NumberMode
from homeassistant.const import PERCENTAGE, EntityCategory, UnitOfTime
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from .coordinator import PiFrameConfigEntry
from .entity import PiFrameEntity

NUMBERS: tuple[NumberEntityDescription, ...] = (
    NumberEntityDescription(
        key="video_volume", translation_key="video_volume", native_min_value=0, native_max_value=100,
        native_step=5, native_unit_of_measurement=PERCENTAGE, mode=NumberMode.SLIDER,
    ),
    NumberEntityDescription(
        key="single_minutes", translation_key="single_minutes", native_min_value=1, native_max_value=240,
        native_step=1, native_unit_of_measurement=UnitOfTime.MINUTES, mode=NumberMode.BOX,
    ),
    NumberEntityDescription(
        key="collage_minutes", translation_key="collage_minutes", native_min_value=1, native_max_value=240,
        native_step=1, native_unit_of_measurement=UnitOfTime.MINUTES, mode=NumberMode.BOX,
    ),
    NumberEntityDescription(
        key="living_minutes", translation_key="living_minutes", native_min_value=1, native_max_value=240,
        native_step=1, native_unit_of_measurement=UnitOfTime.MINUTES, mode=NumberMode.BOX,
    ),
    NumberEntityDescription(
        key="build_minutes", translation_key="build_minutes", native_min_value=1, native_max_value=240,
        native_step=1, native_unit_of_measurement=UnitOfTime.MINUTES, mode=NumberMode.BOX,
    ),
    NumberEntityDescription(
        key="mixed_minutes", translation_key="mixed_minutes", native_min_value=1, native_max_value=240,
        native_step=1, native_unit_of_measurement=UnitOfTime.MINUTES, mode=NumberMode.BOX,
    ),
    NumberEntityDescription(
        key="monitor_night_brightness", translation_key="night_brightness", native_min_value=0,
        native_max_value=100, native_step=5, native_unit_of_measurement=PERCENTAGE, mode=NumberMode.SLIDER,
        entity_category=EntityCategory.CONFIG,
    ),
)


async def async_setup_entry(
    hass: HomeAssistant, entry: PiFrameConfigEntry, async_add_entities: AddConfigEntryEntitiesCallback
) -> None:
    coord = entry.runtime_data
    async_add_entities(PiFrameNumber(coord, d) for d in NUMBERS if d.key in coord.data.config)


class PiFrameNumber(PiFrameEntity, NumberEntity):
    def __init__(self, coordinator, description: NumberEntityDescription) -> None:
        super().__init__(coordinator, description.key)
        self.entity_description = description

    @property
    def native_value(self) -> float | None:
        return self.cfg.get(self.entity_description.key)

    async def async_set_native_value(self, value: float) -> None:
        await self._set({self.entity_description.key: int(value)})
