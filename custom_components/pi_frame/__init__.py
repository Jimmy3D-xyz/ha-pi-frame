"""The Pi Frame integration: a Raspberry Pi photo frame in Home Assistant."""

from __future__ import annotations

from pathlib import Path

from homeassistant.components.frontend import add_extra_js_url
from homeassistant.components.http import StaticPathConfig
from homeassistant.const import CONF_HOST, CONF_PASSWORD, CONF_PORT, Platform
from homeassistant.core import HomeAssistant
from homeassistant.helpers import config_validation as cv
from homeassistant.helpers.aiohttp_client import async_create_clientsession
from homeassistant.helpers.typing import ConfigType
from homeassistant.loader import async_get_integration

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


CARD_URL = "/pi_frame/pi-frame-card.js"


async def async_setup(hass: HomeAssistant, config: ConfigType) -> bool:
    async_setup_services(hass)
    await _register_card(hass)
    return True


async def _register_card(hass: HomeAssistant) -> None:
    """Serve the Pi Frame dashboard card and load it on every dashboard, so it's in "Add card"."""
    if hass.data.get(f"{DOMAIN}_card") or "frontend" not in hass.config.components:
        return
    hass.data[f"{DOMAIN}_card"] = True
    path = Path(__file__).parent / "frontend" / "pi-frame-card.js"
    await hass.http.async_register_static_paths([StaticPathConfig(CARD_URL, str(path), cache_headers=False)])
    # the version in the address makes browsers fetch the card again after an update
    version = (await async_get_integration(hass, DOMAIN)).version
    add_extra_js_url(hass, f"{CARD_URL}?v={version}")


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
