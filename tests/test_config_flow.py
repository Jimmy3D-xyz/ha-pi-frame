"""Adding a frame."""

from __future__ import annotations

from ipaddress import ip_address
from unittest.mock import patch

from homeassistant import config_entries
from homeassistant.core import HomeAssistant
from homeassistant.data_entry_flow import FlowResultType
from homeassistant.helpers.service_info.zeroconf import ZeroconfServiceInfo

from custom_components.pi_frame.const import DOMAIN

from .conftest import BASE, DEVICE_ID, HOST, SYSTEM

NO_SETUP = patch("custom_components.pi_frame.async_setup_entry", return_value=True)


async def test_user(hass: HomeAssistant, frame) -> None:
    result = await hass.config_entries.flow.async_init(DOMAIN, context={"source": config_entries.SOURCE_USER})
    assert result["type"] is FlowResultType.FORM
    with NO_SETUP:
        result = await hass.config_entries.flow.async_configure(result["flow_id"], {"host": HOST, "port": 80})
    assert result["type"] is FlowResultType.CREATE_ENTRY, result.get("errors")
    assert result["result"].unique_id == DEVICE_ID
    assert result["data"] == {"host": HOST, "port": 80}


async def test_user_esp32(hass: HomeAssistant, aioclient_mock) -> None:
    aioclient_mock.get(BASE + "/api/system-info", json={**SYSTEM, "board_name": "reterminal_e1002"})
    result = await hass.config_entries.flow.async_init(DOMAIN, context={"source": config_entries.SOURCE_USER})
    result = await hass.config_entries.flow.async_configure(result["flow_id"], {"host": HOST, "port": 80})
    assert result["errors"] == {"base": "not_pi_frame"}


async def test_user_page_password(hass: HomeAssistant, aioclient_mock) -> None:
    aioclient_mock.get(BASE + "/api/system-info", status=401)
    result = await hass.config_entries.flow.async_init(DOMAIN, context={"source": config_entries.SOURCE_USER})
    result = await hass.config_entries.flow.async_configure(result["flow_id"], {"host": HOST, "port": 80})
    assert result["errors"] == {"password": "invalid_auth"}


async def test_user_wrong_admin(hass: HomeAssistant, frame) -> None:
    frame.post(BASE + "/api/admin/unlock", status=403, json={"status": "error", "message": "nope"})
    result = await hass.config_entries.flow.async_init(DOMAIN, context={"source": config_entries.SOURCE_USER})
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], {"host": HOST, "port": 80, "admin_password": "wrong"}
    )
    assert result["errors"] == {"admin_password": "invalid_admin"}


async def test_zeroconf(hass: HomeAssistant, frame) -> None:
    info = ZeroconfServiceInfo(
        ip_address=ip_address(HOST), ip_addresses=[ip_address(HOST)], hostname="piframe.local.",
        name="piframe._esp32-pframe._tcp.local.", port=80, type="_esp32-pframe._tcp.local.",
        properties={"board": "raspberrypi_lcd", "display": "rgb"},
    )
    result = await hass.config_entries.flow.async_init(
        DOMAIN, context={"source": config_entries.SOURCE_ZEROCONF}, data=info
    )
    assert result["step_id"] == "discovery_confirm"
    with NO_SETUP:
        result = await hass.config_entries.flow.async_configure(result["flow_id"], {})
    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert result["data"] == {"host": HOST, "port": 80}


async def test_zeroconf_esp32(hass: HomeAssistant) -> None:
    info = ZeroconfServiceInfo(
        ip_address=ip_address(HOST), ip_addresses=[ip_address(HOST)], hostname="photoframe.local.",
        name="photoframe._esp32-pframe._tcp.local.", port=80, type="_esp32-pframe._tcp.local.",
        properties={"board": "reterminal_e1002"},
    )
    result = await hass.config_entries.flow.async_init(
        DOMAIN, context={"source": config_entries.SOURCE_ZEROCONF}, data=info
    )
    assert result["reason"] == "not_pi_frame"


def _found(props: dict, host: str = HOST, hostname: str = "piframe.local.") -> ZeroconfServiceInfo:
    return ZeroconfServiceInfo(
        ip_address=ip_address(host), ip_addresses=[ip_address(host)], hostname=hostname,
        name="piframe._esp32-pframe._tcp.local.", port=80, type="_esp32-pframe._tcp.local.",
        properties={"board": "raspberrypi_lcd", "display": "rgb", **props},
    )


async def test_zeroconf_known_by_its_announced_id(hass: HomeAssistant, entry, aioclient_mock) -> None:
    """A frame we already have, with a page password: its announced ID is enough
    (the frame would refuse to tell us without the password)."""
    entry.add_to_hass(hass)
    aioclient_mock.get("http://192.168.1.77/api/system-info", status=401)
    result = await hass.config_entries.flow.async_init(
        DOMAIN, context={"source": config_entries.SOURCE_ZEROCONF},
        data=_found({"id": DEVICE_ID}, host="192.168.1.77"),
    )
    assert result["type"] is FlowResultType.ABORT and result["reason"] == "already_configured"
    assert entry.data["host"] == "192.168.1.77"  # and it learns the frame's new address


async def test_zeroconf_older_frame_known_by_its_address(hass: HomeAssistant, entry, aioclient_mock) -> None:
    """A frame from before 0.38.1 (no ID announced) with a page password, at an
    address we already have: not shown as new."""
    entry.add_to_hass(hass)
    aioclient_mock.get(BASE + "/api/system-info", status=401)
    result = await hass.config_entries.flow.async_init(
        DOMAIN, context={"source": config_entries.SOURCE_ZEROCONF}, data=_found({})
    )
    assert result["type"] is FlowResultType.ABORT and result["reason"] == "already_configured"


async def test_zeroconf_older_frame_known_by_its_name(hass: HomeAssistant, aioclient_mock) -> None:
    from pytest_homeassistant_custom_component.common import MockConfigEntry

    MockConfigEntry(domain=DOMAIN, unique_id=DEVICE_ID, data={"host": "piframe.local", "port": 80}).add_to_hass(hass)
    aioclient_mock.get(BASE + "/api/system-info", status=401)
    result = await hass.config_entries.flow.async_init(
        DOMAIN, context={"source": config_entries.SOURCE_ZEROCONF}, data=_found({})
    )
    assert result["type"] is FlowResultType.ABORT and result["reason"] == "already_configured"


async def test_zeroconf_new_frame_with_a_page_password_is_offered(hass: HomeAssistant, entry, aioclient_mock) -> None:
    entry.add_to_hass(hass)
    aioclient_mock.get("http://192.168.1.88/api/system-info", status=401)
    result = await hass.config_entries.flow.async_init(
        DOMAIN, context={"source": config_entries.SOURCE_ZEROCONF},
        data=_found({"id": "dca632001122"}, host="192.168.1.88", hostname="kitchen.local."),
    )
    assert result["type"] is FlowResultType.FORM and result["step_id"] == "discovery_confirm"
