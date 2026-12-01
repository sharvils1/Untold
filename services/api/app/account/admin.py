"""Supabase Auth admin calls, isolated here. This is the only place that deletes an auth user.

It uses the service role key, which exists only on the server. The key is never logged and never
leaves this class. A user that is already gone counts as deleted, so a retry is safe.
"""

import logging
import uuid
from typing import Protocol

import httpx

log = logging.getLogger("app.account")
TIMEOUT = 20.0


class AuthAdminError(Exception):
    """The auth provider could not delete the user. Carries no provider text."""


class AuthAdmin(Protocol):
    def delete_user(self, user_id: uuid.UUID) -> bool:
        """Delete the auth user. Return False if there was none (already deleted)."""


class SupabaseAuthAdmin:
    def __init__(
        self, base_url: str, service_key: str, transport: httpx.BaseTransport | None = None
    ):
        self._client = httpx.Client(
            base_url=f"{base_url.rstrip('/')}/auth/v1",
            headers={"Authorization": f"Bearer {service_key}", "apikey": service_key},
            transport=transport,
            timeout=TIMEOUT,
            follow_redirects=False,
        )

    def delete_user(self, user_id: uuid.UUID) -> bool:
        try:
            r = self._client.request(
                "DELETE", f"/admin/users/{user_id}", json={"should_soft_delete": False}
            )
        except httpx.HTTPError:
            raise AuthAdminError("unreachable") from None
        if r.status_code == 404:
            return False
        if not r.is_success:
            raise AuthAdminError(f"delete {r.status_code}")
        return True
