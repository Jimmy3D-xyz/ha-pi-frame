"""Adding a Pi Frame: found on the network, or typed in."""

from __future__ import annotations

import logging
from collections.abc import Mapping
from typing import Any

import voluptuous as vol
from homeassistant.config_entries import ConfigFlow, ConfigFlowResult
from homeassistant.const import CONF_HOST, CONF_PASSWORD, CONF_PORT
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.helpers.service_info.zeroconf import ZeroconfServiceInfo

from .api import PiFrameAdminError, PiFrameAuthError, PiFrameClient, PiFrameConnectionError, PiFrameError
from .const import CONF_ADMIN_PASSWORD, DEFAULT_PORT, DOMAIN, PI_FRAME_BOARD

_LOGGER = logging.getLogger(__name__)


class NotPiFrame(Exception):
    """It's a photo frame, but an ESP32 one."""


async def _check(hass, data: dict) -> dict:
    """Talk to the frame with these details. Returns its system info."""
    client = PiFrameClient(
        async_get_clientsession(hass),
        data[CONF_HOST],
        data.get(CONF_PORT, DEFAULT_PORT),
        data.get(CONF_PASSWORD),
        data.get(CONF_ADMIN_PASSWORD),
    )
    info = await client.system_info()
    if not isinstance(info, dict) or info.get("board_name") != PI_FRAME_BOARD:
        raise NotPiFrame
    await client.status()  # the page password covers everything; system-info alone might not show it
    if data.get(CONF_ADMIN_PASSWORD):
        await client.unlock()
    return info


def _passwords_schema(defaults: Mapping[str, Any]) -> dict:
    return {
        vol.Optional(CONF_PASSWORD, description={"suggested_value": defaults.get(CONF_PASSWORD)}): str,
        vol.Optional(CONF_ADMIN_PASSWORD, description={"suggested_value": defaults.get(CONF_ADMIN_PASSWORD)}): str,
    }


def _clean(data: dict) -> dict:
    return {k: v for k, v in data.items() if v not in (None, "")}


class PiFrameConfigFlow(ConfigFlow, domain=DOMAIN):
    """Set up a Pi Frame."""

    VERSION = 1

    def __init__(self) -> None:
        self._host: str | None = None
        self._port: int = DEFAULT_PORT
        self._name: str = "Pi Frame"

    async def _try(self, data: dict) -> tuple[dict | None, dict[str, str]]:
        errors: dict[str, str] = {}
        try:
            return await _check(self.hass, data), errors
        except NotPiFrame:
            errors["base"] = "not_pi_frame"
        except PiFrameAuthError:
            errors[CONF_PASSWORD] = "invalid_auth"
        except PiFrameAdminError:
            errors[CONF_ADMIN_PASSWORD] = "invalid_admin"
        except PiFrameConnectionError:
            errors["base"] = "cannot_connect"
        except PiFrameError:
            _LOGGER.exception("Unexpected answer from the frame")
            errors["base"] = "unknown"
        return None, errors

    # ---------- typed in ----------
    async def async_step_user(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        errors: dict[str, str] = {}
        if user_input is not None:
            data = _clean(user_input)
            info, errors = await self._try(data)
            if info:
                await self.async_set_unique_id(info["device_id"])
                self._abort_if_unique_id_configured(updates={CONF_HOST: data[CONF_HOST], CONF_PORT: data[CONF_PORT]})
                return self.async_create_entry(title=info.get("device_name") or "Pi Frame", data=data)
        defaults = user_input or {}
        schema = vol.Schema(
            {
                vol.Required(CONF_HOST, default=defaults.get(CONF_HOST, "piframe.local")): str,
                vol.Required(CONF_PORT, default=defaults.get(CONF_PORT, DEFAULT_PORT)): int,
                **_passwords_schema(defaults),
            }
        )
        return self.async_show_form(step_id="user", data_schema=schema, errors=errors)

    # ---------- found on the network ----------
    async def async_step_zeroconf(self, discovery_info: ZeroconfServiceInfo) -> ConfigFlowResult:
        if discovery_info.properties.get("board") != PI_FRAME_BOARD:
            return self.async_abort(reason="not_pi_frame")
        self._host = str(discovery_info.ip_address)
        self._port = discovery_info.port or DEFAULT_PORT
        # frames from 0.38.1 announce their ID: a frame we already have is known
        # without asking it (which its page password would refuse)
        if frame_id := discovery_info.properties.get("id"):
            await self.async_set_unique_id(frame_id)
            self._abort_if_unique_id_configured(updates={CONF_HOST: self._host, CONF_PORT: self._port})
        # older frames: one we already have at this address, or by this name
        names = {self._host, (discovery_info.hostname or "").rstrip(".").lower()} - {""}
        for entry in self._async_current_entries(include_ignore=False):
            if str(entry.data.get(CONF_HOST, "")).lower() in names:
                return self.async_abort(reason="already_configured")
        try:
            info = await PiFrameClient(async_get_clientsession(self.hass), self._host, self._port).system_info()
        except PiFrameAuthError:
            info = None  # a page password: we'll learn its ID once it's given
        except PiFrameError:
            return self.async_abort(reason="cannot_connect")
        if info:
            if info.get("board_name") != PI_FRAME_BOARD:
                return self.async_abort(reason="not_pi_frame")
            await self.async_set_unique_id(info["device_id"])
            self._abort_if_unique_id_configured(updates={CONF_HOST: self._host, CONF_PORT: self._port})
            self._name = info.get("device_name") or self._name
        self.context["title_placeholders"] = {"name": self._name}
        return await self.async_step_discovery_confirm()

    async def async_step_discovery_confirm(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        errors: dict[str, str] = {}
        if user_input is not None:
            data = _clean({CONF_HOST: self._host, CONF_PORT: self._port, **user_input})
            info, errors = await self._try(data)
            if info:
                await self.async_set_unique_id(info["device_id"], raise_on_progress=False)
                self._abort_if_unique_id_configured(updates={CONF_HOST: self._host, CONF_PORT: self._port})
                return self.async_create_entry(title=info.get("device_name") or self._name, data=data)
        return self.async_show_form(
            step_id="discovery_confirm",
            data_schema=vol.Schema(_passwords_schema(user_input or {})),
            description_placeholders={"name": self._name, "host": self._host or ""},
            errors=errors,
        )

    # ---------- the page password changed ----------
    async def async_step_reauth(self, entry_data: Mapping[str, Any]) -> ConfigFlowResult:
        return await self.async_step_reauth_confirm()

    async def async_step_reauth_confirm(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        entry = self._get_reauth_entry()
        errors: dict[str, str] = {}
        if user_input is not None:
            data = _clean({**entry.data, **user_input})
            if not user_input.get(CONF_PASSWORD):
                data.pop(CONF_PASSWORD, None)
            info, errors = await self._try(data)
            if info:
                return self.async_update_reload_and_abort(entry, data=data)
        return self.async_show_form(
            step_id="reauth_confirm",
            data_schema=vol.Schema({vol.Optional(CONF_PASSWORD): str}),
            description_placeholders={"name": entry.title},
            errors=errors,
        )

    # ---------- change the address or passwords later ----------
    async def async_step_reconfigure(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        entry = self._get_reconfigure_entry()
        errors: dict[str, str] = {}
        if user_input is not None:
            data = _clean(user_input)
            info, errors = await self._try(data)
            if info:
                await self.async_set_unique_id(info["device_id"])
                self._abort_if_unique_id_mismatch(reason="wrong_frame")
                return self.async_update_reload_and_abort(entry, data=data)
        defaults = user_input or entry.data
        schema = vol.Schema(
            {
                vol.Required(CONF_HOST, default=defaults.get(CONF_HOST)): str,
                vol.Required(CONF_PORT, default=defaults.get(CONF_PORT, DEFAULT_PORT)): int,
                **_passwords_schema(defaults),
            }
        )
        return self.async_show_form(step_id="reconfigure", data_schema=schema, errors=errors)
