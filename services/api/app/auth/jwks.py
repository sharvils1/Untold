"""Safe JWKS retrieval and caching.

- Only EC and RSA public keys are kept. Symmetric (`oct`) entries are ignored so a JWKS can
  never be used for algorithm-confusion attacks.
- Keys are cached for `ttl` seconds. An unknown key id triggers at most one refetch per
  `min_refetch` seconds (key rotation without letting a caller force a fetch per request).
- Any retrieval problem raises AuthUnavailable: verification fails closed.
"""

import json
import threading
import time
from collections.abc import Callable

import httpx
from jwt import PyJWK

from app.auth.errors import AuthError, AuthUnavailable

Fetch = Callable[[str], bytes]


def http_fetch(
    url: str,
    *,
    timeout: float = 5.0,
    max_bytes: int = 100_000,
    transport: httpx.BaseTransport | None = None,
) -> bytes:
    """GET `url`. No redirects, bounded time and size. Raises AuthUnavailable on any problem."""
    try:
        with httpx.Client(timeout=timeout, follow_redirects=False, transport=transport) as client:
            with client.stream("GET", url, headers={"Accept": "application/json"}) as r:
                if r.status_code != 200:
                    raise AuthUnavailable("jwks_http_status")
                buf = bytearray()
                for chunk in r.iter_bytes():
                    buf += chunk
                    if len(buf) > max_bytes:
                        raise AuthUnavailable("jwks_too_large")
                return bytes(buf)
    except httpx.HTTPError:
        raise AuthUnavailable("jwks_network") from None


class JwksProvider:
    def __init__(
        self,
        url: str,
        *,
        fetch: Fetch | None = None,
        ttl: float = 600.0,
        min_refetch: float = 30.0,
        clock: Callable[[], float] = time.monotonic,
    ):
        self._url = url
        self._fetch = fetch or http_fetch
        self._ttl = ttl
        self._min_refetch = min_refetch
        self._clock = clock
        self._lock = threading.Lock()
        self._keys: dict[str, PyJWK] = {}
        self._fetched_at: float | None = None
        self._last_attempt: float | None = None

    def get_key(self, kid: str) -> PyJWK:
        with self._lock:
            now = self._clock()
            fresh = self._fetched_at is not None and now - self._fetched_at < self._ttl
            if fresh and kid in self._keys:
                return self._keys[kid]
            # Cache empty, expired, or key id unknown (possible rotation): refetch if allowed.
            if self._last_attempt is not None and now - self._last_attempt < self._min_refetch:
                raise AuthError("unknown_kid") if fresh else AuthUnavailable("jwks_unavailable")
            self._last_attempt = now
            keys = self._parse(self._call_fetch())
            self._keys, self._fetched_at = keys, now
            if kid not in keys:
                raise AuthError("unknown_kid")
            return keys[kid]

    def _call_fetch(self) -> bytes:
        try:
            return self._fetch(self._url)
        except AuthUnavailable:
            raise
        except Exception:
            raise AuthUnavailable("jwks_fetch_failed") from None

    @staticmethod
    def _parse(raw: bytes) -> dict[str, PyJWK]:
        try:
            data = json.loads(raw)
            entries = data["keys"]
            if not isinstance(entries, list):
                raise TypeError
        except (ValueError, KeyError, TypeError):
            raise AuthUnavailable("jwks_invalid") from None
        keys: dict[str, PyJWK] = {}
        for entry in entries:
            if not isinstance(entry, dict):
                continue
            kid = entry.get("kid")
            if not isinstance(kid, str) or entry.get("kty") not in {"EC", "RSA"}:
                continue
            if entry.get("use") not in (None, "sig"):
                continue
            try:
                keys[kid] = PyJWK(entry)
            except Exception:  # noqa: BLE001 - one bad entry must not poison the others
                continue
        if not keys:
            raise AuthUnavailable("jwks_empty")
        return keys
