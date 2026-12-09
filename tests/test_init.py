"""Setting up a frame, and its entities."""

from __future__ import annotations

from homeassistant.core import HomeAssistant
from homeassistant.helpers import device_registry as dr

from custom_components.pi_frame.const import DOMAIN

from .conftest import BASE, DEVICE_ID, GITHUB


def _calls(mock, method, path):
    return [c for c in mock.mock_calls if c[0] == method and str(c[1]).split("?")[0] == BASE + path]


async def _setup(hass, entry):
    entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()


async def test_entities(hass: HomeAssistant, frame, entry) -> None:
    await _setup(hass, entry)

    assert hass.states.get("light.pi_frame_screen").state == "on"
    assert hass.states.get("light.pi_frame_screen").attributes["brightness"] == 204
    assert hass.states.get("sensor.pi_frame_picture").state == "wedding-01.jpg"
    assert hass.states.get("sensor.pi_frame_style_now").state == "story"
    assert hass.states.get("sensor.pi_frame_photos").state == "412"
    assert hass.states.get("sensor.pi_frame_health").state == "warn"
    assert hass.states.get("sensor.pi_frame_cpu_temperature").state == "52.3"
    assert hass.states.get("sensor.pi_frame_storage_free").state == "48.0"
    assert hass.states.get("binary_sensor.pi_frame_someone_nearby").state == "on"
    assert hass.states.get("binary_sensor.pi_frame_needs_attention").state == "on"
    assert hass.states.get("binary_sensor.pi_frame_video_playing").state == "off"
    assert hass.states.get("switch.pi_frame_slideshow").state == "on"
    assert hass.states.get("switch.pi_frame_album_wedding").state == "off"
    assert hass.states.get("select.pi_frame_slideshow_style").state == "story"
    assert hass.states.get("select.pi_frame_photos_in_a_collage").state == "mix"
    assert hass.states.get("select.pi_frame_video_moments").state == "30"
    assert hass.states.get("number.pi_frame_video_volume").state == "70"
    assert hass.states.get("number.pi_frame_build_up_minutes_per_photo").state == "1"
    assert hass.states.get("number.pi_frame_living_collage_minutes_per_swap").state == "5"
    assert hass.states.get("time.pi_frame_screen_off_at").state == "22:30:00"
    assert hass.states.get("image.pi_frame_on_screen") is not None
    # without the admin password: no restart buttons, and updates can't be installed from HA
    assert hass.states.get("button.pi_frame_restart_the_pi") is None
    upd = hass.states.get("update.pi_frame_software")
    assert upd.state == "on" and upd.attributes["latest_version"] == "0.39.0"
    assert upd.attributes["supported_features"] == 0

    device = dr.async_get(hass).async_get_device(identifiers={(DOMAIN, DEVICE_ID)})
    assert device.model == "Raspberry Pi 4 Model B Rev 1.5" and device.sw_version == "0.38.0"


async def test_controls(hass: HomeAssistant, frame, entry) -> None:
    await _setup(hass, entry)

    await hass.services.async_call("button", "press", {"entity_id": "button.pi_frame_next_picture"}, blocking=True)
    assert len(_calls(frame, "POST", "/api/rotate")) == 1

    await hass.services.async_call("switch", "turn_off", {"entity_id": "switch.pi_frame_slideshow"}, blocking=True)
    await hass.services.async_call(
        "select", "select_option", {"entity_id": "select.pi_frame_slideshow_style", "option": "living"}, blocking=True
    )
    await hass.services.async_call(
        "select", "select_option", {"entity_id": "select.pi_frame_photos_in_a_collage", "option": "4"}, blocking=True
    )
    await hass.services.async_call(
        "time", "set_value", {"entity_id": "time.pi_frame_screen_on_at", "time": "06:45:00"}, blocking=True
    )
    await hass.services.async_call(
        "light", "turn_on", {"entity_id": "light.pi_frame_screen", "brightness_pct": 50}, blocking=True
    )
    bodies = [c[2] for c in _calls(frame, "POST", "/api/config")]
    assert {"auto_rotate": False} in bodies
    assert {"slideshow_styles": ["living"]} in bodies
    assert {"collage_count": 4} in bodies
    assert {"screen_on_time": "06:45"} in bodies
    assert {"monitor_brightness": 50} in bodies

    await hass.services.async_call("light", "turn_off", {"entity_id": "light.pi_frame_screen"}, blocking=True)
    assert _calls(frame, "POST", "/api/screen")[-1][2] == {"on": False}

    await hass.services.async_call("switch", "turn_on", {"entity_id": "switch.pi_frame_album_wedding"}, blocking=True)
    put = _calls(frame, "PUT", "/api/albums/enabled")[-1]
    assert put[1].query["name"] == "Wedding" and put[2] == {"enabled": True}


async def test_show_image(hass: HomeAssistant, frame, entry) -> None:
    await _setup(hass, entry)
    frame.get("https://example.com/door.jpg", content=b"\xff\xd8door", headers={"Content-Type": "image/jpeg"})
    device = dr.async_get(hass).async_get_device(identifiers={(DOMAIN, DEVICE_ID)})
    await hass.services.async_call(
        DOMAIN, "show_image", {"device_id": device.id, "url": "https://example.com/door.jpg", "seconds": 30},
        blocking=True,
    )
    assert len(_calls(frame, "POST", "/api/display-image")) == 1


async def test_admin(hass: HomeAssistant, frame, admin_entry) -> None:
    frame.post(BASE + "/api/admin/unlock", json={"unlocked": True}, cookies={"pf_admin": "tok"})
    frame.get(BASE + "/api/maintenance/update/github", json=GITHUB)
    frame.post(BASE + "/api/maintenance/reboot", json={"status": "success"})
    frame.post(BASE + "/api/maintenance/shutdown", json={"status": "success"})
    frame.post(BASE + "/api/maintenance/update/github/install", json={"status": "success"})
    await _setup(hass, admin_entry)

    upd = hass.states.get("update.pi_frame_software")
    assert upd.attributes["latest_version"] == "0.39.0" and upd.attributes["supported_features"] != 0

    await hass.services.async_call("button", "press", {"entity_id": "button.pi_frame_restart_the_pi"}, blocking=True)
    reboot = _calls(frame, "POST", "/api/maintenance/reboot")
    assert len(reboot) == 1 and reboot[0][3]["Cookie"] == "pf_admin=tok"
    await hass.services.async_call("button", "press", {"entity_id": "button.pi_frame_shut_down_the_pi"}, blocking=True)
    assert len(_calls(frame, "POST", "/api/maintenance/shutdown")) == 1

    await hass.services.async_call("update", "install", {"entity_id": "update.pi_frame_software"}, blocking=True)
    assert len(_calls(frame, "POST", "/api/maintenance/update/github/install")) == 1
    assert hass.states.get("update.pi_frame_software").attributes["in_progress"] is True


async def test_unreachable(hass: HomeAssistant, aioclient_mock, entry) -> None:
    aioclient_mock.get(BASE + "/api/status", exc=TimeoutError())
    entry.add_to_hass(hass)
    assert not await hass.config_entries.async_setup(entry.entry_id)
    assert entry.state.name == "SETUP_RETRY"


async def test_firmware_version_follows_the_frame(hass: HomeAssistant, frame, entry) -> None:
    """After the frame updates itself, the device shows the new version without a reload."""
    import copy

    from .conftest import STATUS

    await _setup(hass, entry)
    reg = dr.async_get(hass)
    device = reg.async_get_device(identifiers={(DOMAIN, DEVICE_ID)})
    assert device.sw_version == "0.38.0"
    frame.clear_requests()
    frame.get(BASE + "/api/status", json={**copy.deepcopy(STATUS), "version": "0.38.1"})
    for path in ("/api/system-info", "/api/config", "/api/monitor", "/api/presence", "/api/maintenance", "/api/albums"):
        from . import conftest
        body = {"/api/system-info": conftest.SYSTEM, "/api/config": conftest.CONFIG, "/api/monitor": conftest.MONITOR,
                "/api/presence": conftest.PRESENCE, "/api/maintenance": conftest.MAINTENANCE,
                "/api/albums": conftest.ALBUMS}[path]
        frame.get(BASE + path, json=copy.deepcopy(body))
    await entry.runtime_data.async_refresh()
    await hass.async_block_till_done()
    assert reg.async_get_device(identifiers={(DOMAIN, DEVICE_ID)}).sw_version == "0.38.1"


def test_started_stays_put_between_reads() -> None:
    """Readings of the uptime land a second or two apart: the Started time mustn't
    flick between neighbouring minutes (each flick filled the logbook)."""
    from datetime import UTC, datetime, timedelta

    from custom_components.pi_frame.coordinator import PiFrameCoordinator

    first = PiFrameCoordinator._started(3600, None)
    assert first == (datetime.now(UTC) - timedelta(seconds=3600)).replace(second=0, microsecond=0)
    assert PiFrameCoordinator._started(3600 - 61, first) == first  # same start, read a bit off
    restarted = PiFrameCoordinator._started(30, first)  # a restart: the new time
    assert restarted != first
    assert PiFrameCoordinator._started(None, first) == first
