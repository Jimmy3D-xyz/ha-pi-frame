"""The "Show on Pi Frame" action: a camera snapshot, a picture or a web address on the frame."""

from __future__ import annotations

import logging
from collections.abc import Callable

import voluptuous as vol
from homeassistant.config_entries import ConfigEntryState
from homeassistant.core import HomeAssistant, ServiceCall, callback
from homeassistant.exceptions import HomeAssistantError, ServiceValidationError
from homeassistant.helpers import config_validation as cv
from homeassistant.helpers import device_registry as dr
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.helpers.event import async_call_later

from .api import PiFrameError
from .const import (
    ATTR_DEVICE,
    ATTR_ENTITY,
    ATTR_SECONDS,
    ATTR_URL,
    ATTR_WAKE_SCREEN,
    DOMAIN,
    SERVICE_SHOW_IMAGE,
)
from .coordinator import PiFrameCoordinator

_LOGGER = logging.getLogger(__name__)
MAX_BYTES = 30 * 1024 * 1024

SHOW_IMAGE_SCHEMA = vol.All(
    vol.Schema(
        {
            vol.Required(ATTR_DEVICE): vol.All(cv.ensure_list, [cv.string]),
            vol.Optional(ATTR_ENTITY): cv.entity_id,
            vol.Optional(ATTR_URL): cv.url,
            vol.Optional(ATTR_SECONDS): vol.All(vol.Coerce(int), vol.Range(min=5, max=3600)),
            vol.Optional(ATTR_WAKE_SCREEN, default=True): cv.boolean,
        }
    ),
    cv.has_at_least_one_key(ATTR_ENTITY, ATTR_URL),
)

# Frames showing something from an action, and the timer that carries the slideshow on afterwards.
_RESUME: dict[str, Callable[[], None]] = {}


def _coordinators(hass: HomeAssistant, device_ids: list[str]) -> list[PiFrameCoordinator]:
    reg = dr.async_get(hass)
    out = []
    for dev_id in device_ids:
        device = reg.async_get(dev_id)
        if device is None:
            raise ServiceValidationError(f"Unknown device {dev_id}")
        for entry_id in device.config_entries:
            entry = hass.config_entries.async_get_entry(entry_id)
            if entry and entry.domain == DOMAIN and entry.state is ConfigEntryState.LOADED:
                out.append(entry.runtime_data)
                break
        else:
            raise ServiceValidationError(f"{device.name} isn't a Pi Frame that's set up and running")
    return out


async def _picture(hass: HomeAssistant, call: ServiceCall) -> tuple[bytes, str]:
    entity_id = call.data.get(ATTR_ENTITY)
    if entity_id:
        domain = entity_id.split(".", 1)[0]
        if domain == "camera":
            from homeassistant.components.camera import async_get_image as camera_image

            img = await camera_image(hass, entity_id, timeout=15)
            return img.content, img.content_type
        if domain == "image":
            from homeassistant.components.image import async_get_image as image_image

            img = await image_image(hass, entity_id)
            return img.content, img.content_type
        raise ServiceValidationError("Choose a camera or an image entity")

    session = async_get_clientsession(hass)
    try:
        async with session.get(call.data[ATTR_URL], timeout=30) as resp:
            if resp.status != 200:
                raise HomeAssistantError(f"The address answered {resp.status}")
            if int(resp.headers.get("Content-Length") or 0) > MAX_BYTES:
                raise HomeAssistantError("That picture is too large (over 30 MB)")
            data = await resp.read()
            if len(data) > MAX_BYTES:
                raise HomeAssistantError("That picture is too large (over 30 MB)")
            return data, resp.headers.get("Content-Type", "image/jpeg")
    except HomeAssistantError:
        raise
    except Exception as err:
        raise HomeAssistantError(f"Couldn't get the picture: {err}") from err


@callback
def async_setup_services(hass: HomeAssistant) -> None:
    async def show_image(call: ServiceCall) -> None:
        coordinators = _coordinators(hass, call.data[ATTR_DEVICE])
        data, ctype = await _picture(hass, call)
        if not ctype.startswith("image/"):
            raise HomeAssistantError(f"That isn't a picture ({ctype})")
        for coord in coordinators:
            client = coord.client
            key = coord.config_entry.entry_id
            if cancel := _RESUME.pop(key, None):
                cancel()
            try:
                if call.data[ATTR_WAKE_SCREEN] and not coord.data.status.get("screen_on"):
                    await client.set_screen(True)
                await client.display_image(data, ctype)
            except PiFrameError as err:
                raise HomeAssistantError(f"{coord.data.config.get('device_name', 'Pi Frame')}: {err}") from err

            if seconds := call.data.get(ATTR_SECONDS):
                async def carry_on(_now, client=client, key=key) -> None:
                    _RESUME.pop(key, None)
                    try:
                        await client.next()
                    except PiFrameError as err:
                        _LOGGER.warning("Couldn't carry on with the slideshow: %s", err)

                _RESUME[key] = async_call_later(hass, seconds, carry_on)
            await coord.async_request_refresh()

    hass.services.async_register(DOMAIN, SERVICE_SHOW_IMAGE, show_image, schema=SHOW_IMAGE_SCHEMA)
