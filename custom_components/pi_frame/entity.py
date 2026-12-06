"""Shared base for Pi Frame entities."""

from __future__ import annotations

from collections.abc import Awaitable
from typing import Any

from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers.device_registry import CONNECTION_NETWORK_MAC, DeviceInfo
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .api import PiFrameError
from .const import DOMAIN, MANUFACTURER
from .coordinator import PiFrameCoordinator


def device_info(coordinator: PiFrameCoordinator) -> DeviceInfo:
    d = coordinator.data
    dev_id = coordinator.config_entry.unique_id
    connections = set()
    if dev_id and len(dev_id) == 12:  # the frame uses its Wi-Fi (or Ethernet) MAC address as its ID
        connections.add((CONNECTION_NETWORK_MAC, ":".join(dev_id[i:i + 2] for i in range(0, 12, 2))))
    return DeviceInfo(
        identifiers={(DOMAIN, dev_id)},
        connections=connections,
        name=d.config.get("device_name") or d.system.get("device_name") or "Pi Frame",
        manufacturer=MANUFACTURER,
        model=d.system.get("board_model") or "Raspberry Pi",
        sw_version=d.status.get("version"),
        configuration_url=coordinator.client.base_url,
    )


class PiFrameEntity(CoordinatorEntity[PiFrameCoordinator]):
    """An entity on a Pi Frame device."""

    _attr_has_entity_name = True

    def __init__(self, coordinator: PiFrameCoordinator, key: str) -> None:
        super().__init__(coordinator)
        self._attr_unique_id = f"{coordinator.config_entry.unique_id}_{key}"
        self._attr_device_info = device_info(coordinator)

    @property
    def cfg(self) -> dict:
        return self.coordinator.data.config

    async def _act(self, call: Awaitable[Any], *, refresh: bool = True) -> None:
        """Run a call on the frame, turning its errors into a message HA shows."""
        try:
            await call
        except PiFrameError as err:
            raise HomeAssistantError(str(err)) from err
        if refresh:
            await self.coordinator.async_request_refresh()

    async def _set(self, changes: dict) -> None:
        """Change frame settings, and show the change straight away."""
        await self._act(self.coordinator.client.set_config(changes), refresh=False)
        self.coordinator.data.config.update(changes)
        self.coordinator.async_update_listeners()
        await self.coordinator.async_request_refresh()
