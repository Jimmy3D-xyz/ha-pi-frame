"""A pretend Pi Frame for the tests."""

from __future__ import annotations

import copy

import pytest
from homeassistant.const import CONF_HOST, CONF_PORT
from pytest_homeassistant_custom_component.common import MockConfigEntry
from pytest_homeassistant_custom_component.test_util.aiohttp import AiohttpClientMocker

from custom_components.pi_frame.const import CONF_ADMIN_PASSWORD, DOMAIN

HOST = "192.168.1.50"
BASE = f"http://{HOST}"
DEVICE_ID = "dca632aabbcc"

SYSTEM = {
    "device_name": "Pi Frame", "device_id": DEVICE_ID, "board_name": "raspberrypi_lcd",
    "board_model": "Raspberry Pi 4 Model B Rev 1.5", "uptime": 3600, "width": 2560, "height": 1440,
}
STATUS = {
    "current": {"source": "storage", "filepath": "Default/wedding-01.jpg", "shown_at": 1765000000},
    "screen_on": True, "next_rotation": 1765000600.0, "style_now": "story", "last_rotation": 1765000000.0,
    "thumb_version": 4, "playing": None, "ssid": "Home", "away": False, "version": "0.38.0",
}
CONFIG = {
    "device_name": "Pi Frame", "auto_rotate": True, "video_enabled": True, "video_sound": False,
    "overlay_clock": True, "overlay_date": True, "overlay_weather": False, "overlay_photo_info": True,
    "overlay_memories": True, "showcase_mode": False, "screen_schedule_enabled": True,
    "monitor_night_enabled": False, "monitor_standby": False, "local_collage": True,
    "slideshow_styles": ["story"], "slideshow_style": "story", "overlay_fun": "off",
    "transition_effects": "all", "collage_count": 0, "clip_every_minutes": 30, "sd_rotation_mode": "random",
    "overlay_corner": "bottom-left", "overlay_size": "medium", "video_volume": 70, "single_minutes": 10,
    "collage_minutes": 5, "living_minutes": 5, "build_minutes": 1, "mixed_minutes": 1, "monitor_night_brightness": 40, "monitor_brightness": 80,
    "screen_on_time": "07:00", "screen_off_time": "22:30", "monitor_night_from": "21:00",
    "monitor_night_to": "07:00",
}
MONITOR = {"available": True, "brightness": 80, "max": 100, "target": 80}
PRESENCE = {"enabled": True, "active": True, "present": True}
MAINTENANCE = {
    "power": {"cpu_temp_c": 52.3}, "storage": {"total": 64e9, "used": 16e9, "free": 48e9},
    "network": {"signal_pct": 70}, "library": {"photos": 412, "videos": 9},
    "summary": [
        {"area": "Network", "level": "ok", "text": "Connected on 5 GHz"},
        {"area": "Backups", "level": "warn", "text": "No backup for 9 days"},
    ],
    "github_update": {"level": "ok", "text": "Version 0.39.0 is available"},
}
ALBUMS = [{"name": "Default", "enabled": True}, {"name": "Wedding", "enabled": False}]
GITHUB = {"available": {"version": "0.39.0", "name": "Pi Frame 0.39.0", "notes": "New things", "url": "https://x"},
          "busy": None}


@pytest.fixture(autouse=True)
def auto_enable_custom_integrations(enable_custom_integrations):
    yield


@pytest.fixture
def frame(aioclient_mock: AiohttpClientMocker) -> AiohttpClientMocker:
    for path, body in {
        "/api/system-info": SYSTEM, "/api/status": STATUS, "/api/config": CONFIG, "/api/monitor": MONITOR,
        "/api/presence": PRESENCE, "/api/maintenance": MAINTENANCE, "/api/albums": ALBUMS,
    }.items():
        aioclient_mock.get(BASE + path, json=copy.deepcopy(body))
    for path in ("/api/rotate", "/api/config", "/api/screen", "/api/display-image", "/api/previous"):
        aioclient_mock.post(BASE + path, json={"status": "success"})
    aioclient_mock.put(BASE + "/api/albums/enabled", json={"status": "success"})
    aioclient_mock.get(BASE + "/api/current_image", content=b"\xff\xd8jpeg", headers={"Content-Type": "image/jpeg"})
    return aioclient_mock


@pytest.fixture
def entry() -> MockConfigEntry:
    return MockConfigEntry(domain=DOMAIN, unique_id=DEVICE_ID, title="Pi Frame",
                           data={CONF_HOST: HOST, CONF_PORT: 80})


@pytest.fixture
def admin_entry() -> MockConfigEntry:
    return MockConfigEntry(domain=DOMAIN, unique_id=DEVICE_ID, title="Pi Frame",
                           data={CONF_HOST: HOST, CONF_PORT: 80, CONF_ADMIN_PASSWORD: "secret123"})
