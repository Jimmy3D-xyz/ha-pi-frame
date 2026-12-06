"""The Pi Frame integration: a Raspberry Pi photo frame in Home Assistant."""

from __future__ import annotations

from homeassistant.const import CONF_HOST, CONF_PASSWORD, CONF_PORT, Platform
from homeassistant.core import HomeAssistant
from homeassistant.helpers import config_validation as cv
from homeassistant.helpers.aiohttp_client import async_create_clientsession
from homeassistant.helpers.typing import ConfigType

from .api import PiFrameClient
from .const import CONF_ADMIN_PASSWORD, DEFAULT_PORT, DOMAIN
from .coordinator import PiFrameConfigEntry, PiFrameCoordinator
from .services import async_setup_services

PLATFORMS = [
    Platform.BINARY_SENSOR,
    Platform.BUTTON,
    Platform.IMAGE,
    Platform.LIGHT,
    Platform.NUMBER,
    Platform.SELECT,
    Platform.SENSOR,
    Platform.SWITCH,
    Platform.TIME,
    Platform.UPDATE,
]

CONFIG_SCHEMA = cv.config_entry_only_config_schema(DOMAIN)


async def async_setup(hass: HomeAssistant, config: ConfigType) -> bool:
    async_setup_services(hass)
    return True


def make_client(hass: HomeAssistant, data: dict) -> PiFrameClient:
    # a session of its own, so the frame's cookies never mix with other integrations'
    return PiFrameClient(
        async_create_clientsession(hass),
        data[CONF_HOST],
        data.get(CONF_PORT, DEFAULT_PORT),
        data.get(CONF_PASSWORD),
        data.get(CONF_ADMIN_PASSWORD),
    )


async def async_setup_entry(hass: HomeAssistant, entry: PiFrameConfigEntry) -> bool:
    coordinator = PiFrameCoordinator(hass, entry, make_client(hass, dict(entry.data)))
    await coordinator.async_config_entry_first_refresh()
    entry.runtime_data = coordinator
    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    return True


async def async_unload_entry(hass: HomeAssistant, entry: PiFrameConfigEntry) -> bool:
    return await hass.config_entries.async_unload_platforms(entry, PLATFORMS)
