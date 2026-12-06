"""Named accounts, roles and a lockout for repeated wrong tokens.

Roles, lowest to highest:
  viewer    reads the dashboard, the log and the exports
  operator  also feeds SCADA values, enters readings, acknowledges, runs the playbook and drills
  admin     also changes the site profile

Accounts live in a JSON file named by HYDROWITNESS_USERS. It stores only the SHA-256 of each token, never the token:
    {"alice": {"role": "operator", "token_sha256": "<64 hex>"}}
`python -m hydrowitness.security.access new-token` prints a fresh random token and the line to store.
With no accounts file, the single HYDROWITNESS_TOKEN keeps working and acts as one admin called "admin".
Tokens are long random strings, so a plain SHA-256 is enough to store them; this is not a password database.
"""
from __future__ import annotations

import hashlib
import hmac
import json
import secrets
import sys
import threading
import time
from collections import deque
from dataclasses import dataclass
from pathlib import Path
from typing import Optional

ROLES = {"viewer": 1, "operator": 2, "admin": 3}


@dataclass(frozen=True)
class Principal:
    name: str
    role: str

    def allows(self, role: str) -> bool:
        return ROLES[self.role] >= ROLES[role]


def hash_token(token: str) -> str:
    return hashlib.sha256(token.encode("utf-8")).hexdigest()


class AccessControl:
    def __init__(self, accounts: Optional[dict[str, dict]] = None, single_token: Optional[str] = None, *,
                 max_failures: int = 8, window_s: float = 60.0, lockout_s: float = 60.0):
        self.by_hash: dict[str, Principal] = {}
        for name, a in (accounts or {}).items():
            if a.get("role") not in ROLES:
                raise ValueError(f"account {name!r}: role must be one of {sorted(ROLES)}")
            h = str(a.get("token_sha256", "")).lower()
            if len(h) != 64 or any(c not in "0123456789abcdef" for c in h):
                raise ValueError(f"account {name!r}: token_sha256 must be 64 hex characters")
            self.by_hash[h] = Principal(name, a["role"])
        if single_token:
            self.by_hash.setdefault(hash_token(single_token), Principal("admin", "admin"))
        self.required = bool(self.by_hash)
        self.max_failures, self.window_s, self.lockout_s = max_failures, window_s, lockout_s
        self._fails: dict[str, deque] = {}
        self._locked_until: dict[str, float] = {}
        self._lock = threading.Lock()

    @classmethod
    def from_env(cls, single_token: Optional[str], users_path: Optional[str]) -> "AccessControl":
        accounts = json.loads(Path(users_path).read_text()) if users_path else None
        return cls(accounts, single_token)

    def locked(self, client: str, now: float) -> float:
        """Seconds left on a lockout, 0 if none."""
        with self._lock:
            return max(0.0, self._locked_until.get(client, 0.0) - now)

    def check(self, supplied: str, client: str, now: Optional[float] = None) -> tuple[Optional[Principal], str]:
        """Returns (principal, reason). reason is 'ok', 'locked' or 'bad_token'."""
        now = time.monotonic() if now is None else now
        if self.locked(client, now) > 0:
            return None, "locked"
        if not supplied:                       # no token at all is the normal first page load, not a guess
            return None, "bad_token"
        # constant-time comparison against every stored hash, so timing does not reveal which one is close
        found = None
        h = hash_token(supplied or "")
        for stored, pr in self.by_hash.items():
            if hmac.compare_digest(stored, h):
                found = pr
        p = found
        with self._lock:
            if p is not None:
                self._fails.pop(client, None)
                return p, "ok"
            q = self._fails.setdefault(client, deque())
            q.append(now)
            while q and now - q[0] > self.window_s:
                q.popleft()
            if len(q) >= self.max_failures:
                self._locked_until[client] = now + self.lockout_s
                q.clear()
            if len(self._fails) > 5000:                      # never grow without bound under a scan
                self._fails.clear()
        return None, "bad_token"


class RateLimiter:
    """At most `limit` calls per `per_s` seconds for each key (used on the unauthenticated node endpoint)."""

    def __init__(self, limit: int, per_s: float = 60.0):
        self.limit, self.per_s = limit, per_s
        self._hits: dict[str, deque] = {}
        self._lock = threading.Lock()

    def allow(self, key: str, now: Optional[float] = None) -> bool:
        now = time.monotonic() if now is None else now
        with self._lock:
            q = self._hits.setdefault(key, deque())
            while q and now - q[0] > self.per_s:
                q.popleft()
            if len(q) >= self.limit:
                return False
            q.append(now)
            if len(self._hits) > 5000:
                self._hits.clear()
            return True


def _main(argv: list[str]) -> int:
    if argv[:1] == ["new-token"]:
        t = secrets.token_urlsafe(32)
        role = argv[1] if len(argv) > 1 else "operator"
        name = argv[2] if len(argv) > 2 else "alice"
        print(f"token (give it to the person, store it nowhere else): {t}")
        print(f'line for the users file: "{name}": {json.dumps({"role": role, "token_sha256": hash_token(t)})}')
        return 0
    print("usage: python -m hydrowitness.security.access new-token [viewer|operator|admin] [name]")
    return 2


if __name__ == "__main__":
    sys.exit(_main(sys.argv[1:]))
