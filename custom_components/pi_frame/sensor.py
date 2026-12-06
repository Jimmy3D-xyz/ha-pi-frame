"""Sensors: what's on screen, when it changes, and how the frame is doing."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from typing import Any

from homeassistant.components.sensor import (
    SensorDeviceClass,
    SensorEntity,
    SensorEntityDescription,
    SensorStateClass,
)
from homeassistant.const import PERCENTAGE, EntityCategory, UnitOfInformation, UnitOfTemperature
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from .const import SLIDESHOW_STYLES
from .coordinator import PiFrameConfigEntry, PiFrameData
from .entity import PiFrameEntity

DIAG = EntityCategory.DIAGNOSTIC
LEVELS = ["ok", "warn", "bad"]


def _ts(value: Any) -> datetime | None:
    try:
        return datetime.fromtimestamp(float(value), tz=UTC) if value else None
    except (TypeError, ValueError, OSError):
        return None


def _current_name(d: PiFrameData) -> str | None:
    cur = d.status.get("current")
    if not isinstance(cur, dict):
        return None
    path = str(cur.get("filepath") or cur.get("url") or cur.get("source") or "")
    return path.rsplit("/", 1)[-1] or None


def _worst(d: PiFrameData) -> str | None:
    lines = d.maintenance.get("summary") or []
    if not lines:
        return None
    return max((ln.get("level", "ok") for ln in lines), key=lambda lv: LEVELS.index(lv) if lv in LEVELS else 0)


def _started(d: PiFrameData) -> datetime | None:
    up = d.system.get("uptime")
    if up is None:
        return None
    # rounded to the minute, so the state doesn't change on every read
    t = datetime.now(UTC) - timedelta(seconds=int(up))
    return t.replace(second=0, microsecond=0)


def _storage_free(d: PiFrameData) -> float | None:
    free = (d.maintenance.get("storage") or {}).get("free")
    return None if free is None else round(free / 1e9, 1)


def _storage_used_pct(d: PiFrameData) -> float | None:
    st = d.maintenance.get("storage") or {}
    if not st.get("total"):
        return None
    return round(st.get("used", 0) * 100 / st["total"], 1)


@dataclass(frozen=True, kw_only=True)
class PiFrameSensorDescription(SensorEntityDescription):
    value: Callable[[PiFrameData], Any]
    attrs: Callable[[PiFrameData], dict[str, Any]] | None = None


SENSORS: tuple[PiFrameSensorDescription, ...] = (
    PiFrameSensorDescription(
        key="current_picture", translation_key="current_picture", value=_current_name,
        attrs=lambda d: dict(d.status.get("current") or {}),
    ),
    PiFrameSensorDescription(
        key="next_change", translation_key="next_change", device_class=SensorDeviceClass.TIMESTAMP,
        value=lambda d: _ts(d.status.get("next_rotation")),
    ),
    PiFrameSensorDescription(
        key="last_change", translation_key="last_change", device_class=SensorDeviceClass.TIMESTAMP,
        value=lambda d: _ts(d.status.get("last_rotation")),
    ),
    PiFrameSensorDescription(
        key="style_now", translation_key="style_now", device_class=SensorDeviceClass.ENUM,
        options=SLIDESHOW_STYLES, value=lambda d: d.status.get("style_now") if d.status.get("style_now") in SLIDESHOW_STYLES else None,
    ),
    PiFrameSensorDescription(
        key="photos", translation_key="photos", state_class=SensorStateClass.MEASUREMENT,
        value=lambda d: (d.maintenance.get("library") or {}).get("photos"),
    ),
    PiFrameSensorDescription(
        key="videos", translation_key="videos", state_class=SensorStateClass.MEASUREMENT,
        value=lambda d: (d.maintenance.get("library") or {}).get("videos"),
    ),
    PiFrameSensorDescription(
        key="health", translation_key="health", device_class=SensorDeviceClass.ENUM, options=LEVELS,
        value=_worst, attrs=lambda d: {ln["area"]: ln["text"] for ln in d.maintenance.get("summary") or [] if "area" in ln},
    ),
    PiFrameSensorDescription(
        key="cpu_temperature", translation_key="cpu_temperature", device_class=SensorDeviceClass.TEMPERATURE,
        native_unit_of_measurement=UnitOfTemperature.CELSIUS, state_class=SensorStateClass.MEASUREMENT,
        suggested_display_precision=0, entity_category=DIAG,
        value=lambda d: (d.maintenance.get("power") or {}).get("cpu_temp_c"),
    ),
    PiFrameSensorDescription(
        key="storage_free", translation_key="storage_free", device_class=SensorDeviceClass.DATA_SIZE,
        native_unit_of_measurement=UnitOfInformation.GIGABYTES, state_class=SensorStateClass.MEASUREMENT,
        entity_category=DIAG, value=_storage_free,
    ),
    PiFrameSensorDescription(
        key="storage_used", translation_key="storage_used", native_unit_of_measurement=PERCENTAGE,
        state_class=SensorStateClass.MEASUREMENT, entity_category=DIAG, value=_storage_used_pct,
    ),
    PiFrameSensorDescription(
        key="wifi_network", translation_key="wifi_network", entity_category=DIAG,
        value=lambda d: d.status.get("ssid") or None,
    ),
    PiFrameSensorDescription(
        key="wifi_signal", translation_key="wifi_signal", native_unit_of_measurement=PERCENTAGE,
        state_class=SensorStateClass.MEASUREMENT, entity_category=DIAG, entity_registry_enabled_default=False,
        value=lambda d: (d.maintenance.get("network") or {}).get("signal_pct"),
    ),
    PiFrameSensorDescription(
        key="started", translation_key="started", device_class=SensorDeviceClass.TIMESTAMP,
        entity_category=DIAG, value=_started,
    ),
)


async def async_setup_entry(
    hass: HomeAssistant, entry: PiFrameConfigEntry, async_add_entities: AddConfigEntryEntitiesCallback
) -> None:
    async_add_entities(PiFrameSensor(entry.runtime_data, d) for d in SENSORS)


class PiFrameSensor(PiFrameEntity, SensorEntity):
    entity_description: PiFrameSensorDescription

    def __init__(self, coordinator, description: PiFrameSensorDescription) -> None:
        super().__init__(coordinator, description.key)
        self.entity_description = description

    @property
    def native_value(self) -> Any:
        return self.entity_description.value(self.coordinator.data)

    @property
    def extra_state_attributes(self) -> dict[str, Any] | None:
        if self.entity_description.attrs is None:
            return None
        return self.entity_description.attrs(self.coordinator.data)
