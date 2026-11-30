"""Private image storage (spec 07 requirements 28 to 30).

`SupabaseImageStore` talks to Supabase Storage over its REST API with the service role key, which
exists only in this class. The bucket is private; objects are named `{user_id}/{avatar_id}.{ext}`.
No public or signed URL is ever produced: the API streams the bytes to the owner.
"""

import logging
from typing import Protocol

import httpx

log = logging.getLogger("app.imagegen")
BUCKET = "avatar-drafts"
TIMEOUT = 30.0


class StorageError(Exception):
    """An object operation failed. Carries no provider text."""


class ImageStore(Protocol):
    def put(self, path: str, data: bytes, mime: str) -> None: ...

    def get(self, path: str) -> bytes: ...

    def delete(self, path: str) -> None:
        """Delete the object. A missing object is not an error."""

    def delete_prefix(self, prefix: str) -> list[str]:
        """Delete every object under the prefix; return the full paths that were deleted."""


class SupabaseImageStore:
    def __init__(
        self, base_url: str, service_key: str, transport: httpx.BaseTransport | None = None
    ):
        self._client = httpx.Client(
            base_url=f"{base_url.rstrip('/')}/storage/v1",
            headers={"Authorization": f"Bearer {service_key}", "apikey": service_key},
            transport=transport,
            timeout=TIMEOUT,
            follow_redirects=False,
        )

    def _call(self, method: str, url: str, **kwargs) -> httpx.Response:
        try:
            return self._client.request(method, url, **kwargs)
        except httpx.HTTPError:
            raise StorageError("unreachable") from None

    def put(self, path: str, data: bytes, mime: str) -> None:
        r = self._call(
            "POST",
            f"/object/{BUCKET}/{path}",
            content=data,
            headers={"Content-Type": mime, "x-upsert": "false"},
        )
        if not r.is_success:
            raise StorageError(f"put {r.status_code}")

    def get(self, path: str) -> bytes:
        r = self._call("GET", f"/object/authenticated/{BUCKET}/{path}")
        if not r.is_success:
            raise StorageError(f"get {r.status_code}")
        return r.content

    def delete(self, path: str) -> None:
        r = self._call("DELETE", f"/object/{BUCKET}/{path}")
        if not r.is_success and r.status_code != 404:
            raise StorageError(f"delete {r.status_code}")

    def delete_prefix(self, prefix: str) -> list[str]:
        listing = self._call(
            "POST",
            f"/object/list/{BUCKET}",
            json={"prefix": prefix.rstrip("/") + "/", "limit": 1000, "offset": 0},
        )
        if not listing.is_success:
            raise StorageError(f"list {listing.status_code}")
        try:
            names = [o["name"] for o in listing.json() if isinstance(o.get("name"), str)]
        except (ValueError, AttributeError, TypeError):
            raise StorageError("list body") from None
        if not names:
            return []
        paths = [f"{prefix.rstrip('/')}/{n}" for n in names]
        r = self._call("DELETE", f"/object/{BUCKET}", json={"prefixes": paths})
        if not r.is_success:
            raise StorageError(f"delete {r.status_code}")
        return paths
