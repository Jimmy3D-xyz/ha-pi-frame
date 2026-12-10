"""Constants for the Pi Frame integration."""

from __future__ import annotations

from datetime import timedelta

DOMAIN = "pi_frame"

CONF_ADMIN_PASSWORD = "admin_password"

DEFAULT_PORT = 80
# Quick things (the picture, the screen, the presence sensor) are read this often...
SCAN_INTERVAL = timedelta(seconds=10)
# ...and the slower health details (temperature, storage, albums, updates) this often.
SLOW_INTERVAL = timedelta(minutes=2)

# The board name a Pi Frame reports (ESP32 frames report their own boards).
PI_FRAME_BOARD = "raspberrypi_lcd"

MANUFACTURER = "Pi Frame"

SLIDESHOW_STYLES = ["classic", "story", "spotlight", "living", "buildup", "mixed"]

SERVICE_SHOW_IMAGE = "show_image"
ATTR_URL = "url"
ATTR_ENTITY = "entity_id"
ATTR_SECONDS = "seconds"
ATTR_WAKE_SCREEN = "wake_screen"
ATTR_DEVICE = "device_id"
