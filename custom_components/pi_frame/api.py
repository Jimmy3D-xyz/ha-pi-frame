"""A small client for the Pi Frame's web API.

The frame has two levels of access:

- everyday use, open on the home network or behind the optional page password
  (HTTP basic auth, the user name is ignored);
- admin options (updates, restart, reboot), unlocked with the admin password.
  An unlock is a token in the ``pf_admin`` cookie that lasts 15 minutes after
  its last use, so we keep it ourselves and unlock again when it runs out.
"""

from __future__ import annotations

import asyncio
import json as _json
import logging
from typing import Any

import aiohttp

_LOGGER = logging.getLogger(__name__)

ADMIN_COOKIE = "pf_admin"
TIMEOUT = aiohttp.ClientTimeout(total=15)


class PiFrameError(Exception):
    """The frame couldn't be reached, or said no."""


class PiFrameConnectionError(PiFrameError):
    """The frame couldn't be reached."""


class PiFrameAuthError(PiFrameError):
    """The page password is missing or wrong."""


class PiFrameAdminError(PiFrameError):
    """The admin options couldn't be unlocked."""


class PiFrameClient:
    """Talks to one Pi Frame."""

    def __init__(
        self,
        session: aiohttp.ClientSession,
        host: str,
        port: int = 80,
        password: str | None = None,
        admin_password: str | None = None,
    ) -> None:
        self._session = session
        self.host = host
        self.port = port
        self._auth = aiohttp.BasicAuth("pi-frame", password) if password else None
        self._admin_password = admin_password or None
        self._admin_token: str | None = None
        self._unlock_lock = asyncio.Lock()

    @property
    def base_url(self) -> str:
        host = f"[{self.host}]" if ":" in self.host else self.host
        return f"http://{host}" if self.port == 80 else f"http://{host}:{self.port}"

    @property
    def has_admin(self) -> bool:
        return self._admin_password is not None

    # ---------- plumbing ----------
    async def _send(
        self,
        method: str,
        path: str,
        *,
        json: Any = None,
        data: Any = None,
        params: dict | None = None,
        headers: dict | None = None,
        admin: bool = False,
        timeout: aiohttp.ClientTimeout = TIMEOUT,
    ) -> tuple[int, bytes, str]:
        hdrs = dict(headers or {})
        if admin and self._admin_token:
            hdrs["Cookie"] = f"{ADMIN_COOKIE}={self._admin_token}"
        try:
            async with self._session.request(
                method,
                self.base_url + path,
                json=json,
                data=data,
                params=params,
                headers=hdrs,
                auth=self._auth,
                timeout=timeout,
            ) as resp:
                body = await resp.read()
                if resp.status == 200 and path == "/api/admin/unlock":
                    cookie = resp.cookies.get(ADMIN_COOKIE)
                    if cookie is not None:
                        self._admin_token = cookie.value
                return resp.status, body, resp.headers.get("Content-Type", "")
        except (TimeoutError, aiohttp.ClientError) as err:
            raise PiFrameConnectionError(f"Couldn't reach the frame at {self.base_url}: {err}") from err

    @staticmethod
    def _decode(status: int, body: bytes, ctype: str) -> Any:
        if "json" not in ctype and body.lstrip()[:1] not in (b"{", b"["):
            return body

        try:
            return _json.loads(body or b"null")
        except ValueError:
            return None

    async def _request(self, method: str, path: str, *, admin: bool = False, raw: bool = False, **kw: Any) -> Any:
        if admin and not self._admin_token:
            await self.unlock()
        status, body, ctype = await self._send(method, path, admin=admin, **kw)
        result = self._decode(status, body, ctype)
        if status == 403 and admin and isinstance(result, dict) and result.get("admin") == "locked":
            # the unlock ran out (or the frame restarted): unlock again and try once more
            self._admin_token = None
            await self.unlock()
            status, body, ctype = await self._send(method, path, admin=admin, **kw)
            result = self._decode(status, body, ctype)
        if status == 401:
            raise PiFrameAuthError("The frame asked for its page password")
        if status == 429:
            raise PiFrameError("The frame is slowing down password tries; try again in a few minutes")
        if status >= 400:
            msg = result.get("message") if isinstance(result, dict) else None
            if admin and isinstance(result, dict) and result.get("admin") == "no-password":
                raise PiFrameAdminError(msg or "The frame has no admin password yet")
            raise PiFrameError(msg or f"The frame answered {status} to {path}")
        return body if raw else result

    async def unlock(self) -> None:
        """Unlock the admin options with the admin password."""
        if not self._admin_password:
            raise PiFrameAdminError("No admin password is set in Home Assistant for this frame")
        async with self._unlock_lock:
            status, body, ctype = await self._send(
                "POST", "/api/admin/unlock", json={"password": self._admin_password}
            )
            if status == 401:
                raise PiFrameAuthError("The frame asked for its page password")
            if status != 200 or not self._admin_token:
                result = self._decode(status, body, ctype)
                msg = result.get("message") if isinstance(result, dict) else None
                raise PiFrameAdminError(msg or "Couldn't unlock the admin options")

    # ---------- reading ----------
    async def system_info(self) -> dict:
        return await self._request("GET", "/api/system-info")

    async def status(self) -> dict:
        return await self._request("GET", "/api/status")

    async def config(self) -> dict:
        return await self._request("GET", "/api/config")

    async def monitor(self) -> dict:
        return await self._request("GET", "/api/monitor")

    async def presence(self) -> dict:
        return await self._request("GET", "/api/presence")

    async def maintenance(self) -> dict:
        return await self._request("GET", "/api/maintenance", timeout=aiohttp.ClientTimeout(total=30))

    async def albums(self) -> list[dict]:
        return await self._request("GET", "/api/albums")

    async def current_image(self, size: str = "large") -> bytes | None:
        try:
            return await self._request("GET", "/api/current_image", params={"size": size}, raw=True)
        except PiFrameError as err:
            if isinstance(err, (PiFrameConnectionError, PiFrameAuthError)):
                raise
            return None  # nothing on screen yet

    async def github_update(self) -> dict:
        return await self._request("GET", "/api/maintenance/update/github", admin=True)

    # ---------- doing ----------
    async def set_config(self, changes: dict) -> None:
        await self._request("POST", "/api/config", json=changes)

    async def set_screen(self, on: bool) -> None:
        await self._request("POST", "/api/screen", json={"on": on})

    async def next(self) -> None:
        await self._request("POST", "/api/rotate", timeout=aiohttp.ClientTimeout(total=60))

    async def previous(self) -> None:
        await self._request("POST", "/api/previous")

    async def next_set(self) -> None:
        await self._request("POST", "/api/next-set")

    async def next_3d(self, kind: str | None = None) -> None:
        await self._request("POST", "/api/next-3d", json={"kind": kind} if kind else {},
                            timeout=aiohttp.ClientTimeout(total=60))

    async def video_now(self, clip: bool = False) -> None:
        await self._request("POST", "/api/video/now", json={"clip": clip})

    async def video_stop(self) -> None:
        await self._request("POST", "/api/video/stop")

    async def set_album_enabled(self, name: str, enabled: bool) -> None:
        await self._request("PUT", "/api/albums/enabled", params={"name": name}, json={"enabled": enabled})

    async def display_image(self, data: bytes, content_type: str = "image/jpeg") -> None:
        form = aiohttp.FormData()
        form.add_field("image", data, filename="home-assistant.jpg", content_type=content_type)
        await self._request("POST", "/api/display-image", data=form, timeout=aiohttp.ClientTimeout(total=60))

    async def restart(self) -> None:
        await self._request("POST", "/api/maintenance/restart", admin=True)

    async def reboot(self) -> None:
        await self._request("POST", "/api/maintenance/reboot", admin=True)

    async def shutdown(self) -> None:
        await self._request("POST", "/api/maintenance/shutdown", admin=True)

    async def github_check(self) -> dict:
        return await self._request("POST", "/api/maintenance/update/github/check", admin=True,
                                   timeout=aiohttp.ClientTimeout(total=60))

    async def github_install(self) -> dict:
        return await self._request("POST", "/api/maintenance/update/github/install", admin=True,
                                   timeout=aiohttp.ClientTimeout(total=60))
