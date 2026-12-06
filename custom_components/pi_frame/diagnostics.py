"""Diagnostics download, with passwords and network names hidden."""

from __future__ import annotations

from dataclasses import asdict
from typing import Any

from homeassistant.components.diagnostics import async_redact_data
from homeassistant.const import CONF_PASSWORD
from homeassistant.core import HomeAssistant

from .const import CONF_ADMIN_PASSWORD
from .coordinator import PiFrameConfigEntry

REDACT = {
    CONF_PASSWORD, CONF_ADMIN_PASSWORD, "access_token", "http_header_value", "openai_api_key",
    "google_api_key", "ssid", "connection", "bssid", "wifi_ssid", "weather_location", "addresses", "ip",
}


async def async_get_config_entry_diagnostics(hass: HomeAssistant, entry: PiFrameConfigEntry) -> dict[str, Any]:
    return {
        "entry": async_redact_data(dict(entry.data), REDACT),
        "frame": async_redact_data(asdict(entry.runtime_data.data), REDACT),
    }
