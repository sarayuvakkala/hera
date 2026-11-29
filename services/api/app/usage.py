"""Usage caps and an optional access code, so a public link cannot spend our Sarvam credit.

Every live ride and every setup check calls a paid provider. These limits keep a single visitor (or a script)
from draining the credit; /health and /demo/* never count. Everything is read from the environment on each call
and every limit can be switched off with 0, so a local `docker compose up` is never in the way.

Memory only: nothing about anyone is stored beyond a list of timestamps per address, and that is forgotten
after an hour. No audio, text or names pass through here.
"""

from __future__ import annotations

import hmac
import os
import time
from collections import deque
from collections.abc import Callable

from fastapi import HTTPException, Request

WINDOW_SECONDS = 3600.0


def _int_env(name: str, default: int) -> int:
    try:
        return max(0, int(os.getenv(name, str(default)).strip()))
    except ValueError:
        return default


def rides_per_ip_per_hour() -> int:
    return _int_env("RIDES_PER_IP_PER_HOUR", 20)


def rides_per_hour_total() -> int:
    return _int_env("RIDES_PER_HOUR_TOTAL", 0)


def setup_calls_per_ip_per_hour() -> int:
    return _int_env("SETUP_CALLS_PER_IP_PER_HOUR", 120)


def max_live_rides() -> int:
    return _int_env("MAX_LIVE_RIDES", 0)


def max_utterances_per_ride() -> int:
    return _int_env("MAX_UTTERANCES_PER_RIDE", 400)


def access_code() -> str:
    return os.getenv("ACCESS_CODE", "").strip()


def trust_proxy() -> bool:
    """True behind a host's proxy (Hugging Face, Render, Railway...): then the real address is in X-Forwarded-For."""
    return os.getenv("TRUST_PROXY", "").strip().lower() in ("1", "true", "yes", "on")


def client_id(request: Request) -> str:
    if trust_proxy():
        forwarded = request.headers.get("x-forwarded-for", "")
        first = forwarded.split(",")[0].strip()
        if first:
            return first
    return request.client.host if request.client else "unknown"


def limited(message: str, retry_after: int) -> HTTPException:
    return HTTPException(
        status_code=429,
        detail={"code": "rate_limited", "message": message},
        headers={"Retry-After": str(max(1, retry_after))},
    )


class UsageLimits:
    """A sliding one-hour window of timestamps, per address and overall."""

    def __init__(self, clock: Callable[[], float] = time.time) -> None:
        self.clock = clock
        self._rides: dict[str, deque[float]] = {}
        self._setup: dict[str, deque[float]] = {}
        self._all_rides: deque[float] = deque()

    def _trim(self, window: deque[float], now: float) -> None:
        while window and now - window[0] >= WINDOW_SECONDS:
            window.popleft()

    def _forget_idle(self, table: dict[str, deque[float]], now: float) -> None:
        for key in [k for k, w in table.items() if not w or now - w[-1] >= WINDOW_SECONDS]:
            del table[key]

    def _hit(self, table: dict[str, deque[float]], who: str, cap: int) -> int | None:
        """Record one use. Returns None if allowed, or the seconds to wait if the cap is reached."""
        if cap <= 0:
            return None
        now = self.clock()
        self._forget_idle(table, now)
        window = table.setdefault(who, deque())
        self._trim(window, now)
        if len(window) >= cap:
            return int(WINDOW_SECONDS - (now - window[0])) + 1
        window.append(now)
        return None

    def check_ride_start(self, who: str, live_rides: int) -> None:
        now = self.clock()
        cap_live = max_live_rides()
        if cap_live and live_rides >= cap_live:
            raise limited("Hera is busy with other rides right now. Please try again in a few minutes.", 60)
        total_cap = rides_per_hour_total()
        if total_cap:
            self._trim(self._all_rides, now)
            if len(self._all_rides) >= total_cap:
                wait = int(WINDOW_SECONDS - (now - self._all_rides[0])) + 1
                raise limited("The demo has reached its hourly limit of live rides. Please try again later.", wait)
        wait_ip = self._hit(self._rides, who, rides_per_ip_per_hour())
        if wait_ip is not None:
            raise limited("You have reached the limit of live rides for this hour. Please try again later.", wait_ip)
        if total_cap:
            self._all_rides.append(now)

    def check_setup_call(self, who: str) -> None:
        wait = self._hit(self._setup, who, setup_calls_per_ip_per_hour())
        if wait is not None:
            raise limited("Too many setup checks from this connection. Please try again later.", wait)


def check_access_code(request: Request) -> None:
    """If ACCESS_CODE is set, the request must carry it (X-Access-Code header or ?access_code=)."""
    expected = access_code()
    if not expected:
        return
    given = request.headers.get("x-access-code") or request.query_params.get("access_code") or ""
    if not hmac.compare_digest(given.encode(), expected.encode()):
        raise HTTPException(
            status_code=401,
            detail={"code": "access_code_required", "message": "This demo needs an access code."},
        )
