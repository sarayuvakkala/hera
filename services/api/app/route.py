"""Route geometry, and the watcher that decides when a detour or a long stop is worth asking about.

Plain maths, no network and no AI, so it is cheap to test. Positions are (lat, lng) tuples and
timestamps are seconds (any consistent clock). The watcher never decides what to say or do: it
returns a RouteEvent and the ride logic acts on it.
"""

from __future__ import annotations

import math
from bisect import bisect_right
from dataclasses import dataclass
from typing import Literal, Sequence

from . import config

EARTH_RADIUS_M = 6_371_008.8
M_PER_DEG_LAT = EARTH_RADIUS_M * math.pi / 180

Point = tuple[float, float]  # (lat, lng)


def valid_point(p: object) -> bool:
    try:
        lat, lng = p  # type: ignore[misc]
        return (
            math.isfinite(lat) and math.isfinite(lng) and -90 <= lat <= 90 and -180 <= lng <= 180
        )
    except (TypeError, ValueError):
        return False


def haversine_m(a: Point, b: Point) -> float:
    la1, lo1, la2, lo2 = map(math.radians, (a[0], a[1], b[0], b[1]))
    h = math.sin((la2 - la1) / 2) ** 2 + math.cos(la1) * math.cos(la2) * math.sin((lo2 - lo1) / 2) ** 2
    return 2 * EARTH_RADIUS_M * math.asin(min(1.0, math.sqrt(h)))


def offset_point(p: Point, north_m: float = 0.0, east_m: float = 0.0) -> Point:
    """The point `north_m` metres north and `east_m` metres east of p (small distances)."""
    dlat = north_m / M_PER_DEG_LAT
    dlng = east_m / (M_PER_DEG_LAT * math.cos(math.radians(p[0])))
    return (p[0] + dlat, p[1] + dlng)


class Polyline:
    """A route as a list of points. Distances along it are measured in metres from the start."""

    def __init__(self, points: Sequence[Point]) -> None:
        if len(points) < 2:
            raise ValueError("a route needs at least two points")
        if not all(valid_point(p) for p in points):
            raise ValueError("route contains an invalid point")
        self.points: tuple[Point, ...] = tuple((float(a), float(b)) for a, b in points)
        self._cum = [0.0]
        for i in range(len(self.points) - 1):
            self._cum.append(self._cum[-1] + haversine_m(self.points[i], self.points[i + 1]))

    @property
    def length_m(self) -> float:
        return self._cum[-1]

    @property
    def length_km(self) -> float:
        return self.length_m / 1000

    def shifted_to(self, start: Point) -> "Polyline":
        """The same route, moved so that it begins at `start` (the demo route, from wherever she really is)."""
        lat0, lng0 = self.points[0]
        if abs(start[0] - lat0) < 1e-6 and abs(start[1] - lng0) < 1e-6:  # about 0.1 m: already there
            return self
        # Moved in metres, not degrees: a degree of longitude is shorter the farther from the equator, so shifting by
        # degrees would change the length (and with it the fare).
        m_lng = M_PER_DEG_LAT * math.cos(math.radians(lat0))
        return Polyline(
            [offset_point(start, north_m=(lat - lat0) * M_PER_DEG_LAT, east_m=(lng - lng0) * m_lng) for lat, lng in self.points]
        )

    @property
    def start(self) -> Point:
        return self.points[0]

    @property
    def end(self) -> Point:
        return self.points[-1]

    def project(self, p: Point) -> tuple[float, float]:
        """(distance from p to the route in metres, how far along the route the nearest point is)."""
        m_lng = M_PER_DEG_LAT * math.cos(math.radians(p[0]))
        best_d, best_progress = math.inf, 0.0
        for i in range(len(self.points) - 1):
            a, b = self.points[i], self.points[i + 1]
            ax, ay = (a[1] - p[1]) * m_lng, (a[0] - p[0]) * M_PER_DEG_LAT
            bx, by = (b[1] - p[1]) * m_lng, (b[0] - p[0]) * M_PER_DEG_LAT
            vx, vy = bx - ax, by - ay
            seg2 = vx * vx + vy * vy
            t = 0.0 if seg2 == 0 else max(0.0, min(1.0, -(ax * vx + ay * vy) / seg2))
            d = math.hypot(ax + t * vx, ay + t * vy)
            if d < best_d:
                best_d = d
                best_progress = self._cum[i] + t * (self._cum[i + 1] - self._cum[i])
        return best_d, best_progress

    def distance_to_route_m(self, p: Point) -> float:
        return self.project(p)[0]

    def point_at(self, distance_m: float) -> Point:
        """The point `distance_m` along the route (clamped to the ends). Handy for simulating a drive."""
        d = max(0.0, min(self.length_m, distance_m))
        i = min(bisect_right(self._cum, d) - 1, len(self.points) - 2)
        seg = self._cum[i + 1] - self._cum[i]
        frac = 0.0 if seg == 0 else (d - self._cum[i]) / seg
        a, b = self.points[i], self.points[i + 1]
        return (a[0] + frac * (b[0] - a[0]), a[1] + frac * (b[1] - a[1]))


@dataclass(frozen=True)
class RouteEvent:
    kind: Literal["detour", "long_stop", "arrived"]
    at: float
    off_route_m: float | None = None
    stopped_for_s: float | None = None


class RouteWatcher:
    """Feed it positions; it returns an event when something is worth asking her about.

    * detour:    more than `detour_distance_m` from the route for `detour_seconds` in a row.
    * long_stop: standing still (within `stop_radius_m`) for `long_stop_seconds`.
    * arrived:   within `arrived_radius_m` of the end. After that, no more alerts.

    Each event fires once per episode. A detour episode ends when she is back close to the route
    (inside 80% of the limit, so hovering near the edge doesn't reset the timer). If she says she's
    OK, call snooze() to stay quiet for a while; if the problem continues, it asks again afterwards.
    """

    RETURN_FACTOR = 0.8

    def __init__(
        self,
        route: Polyline | None,
        *,
        detour_distance_m: float = config.DETOUR_DISTANCE_M,
        detour_seconds: float = config.DETOUR_SECONDS,
        long_stop_seconds: float = config.LONG_STOP_SECONDS,
        stop_radius_m: float = config.STOP_RADIUS_M,
        arrived_radius_m: float = config.ARRIVED_RADIUS_M,
        cooldown_seconds: float = config.ALERT_COOLDOWN_SECONDS,
        stop_arm_m: float = 0.0,
    ) -> None:
        self._route = route  # None = no route to compare with yet: only long stops are watched
        self._detour_distance_m = detour_distance_m
        self._detour_seconds = detour_seconds
        self._long_stop_seconds = long_stop_seconds
        self._stop_radius_m = stop_radius_m
        self._arrived_radius_m = arrived_radius_m
        self._cooldown_seconds = cooldown_seconds
        # A long stop is only suspicious once the auto has been underway: waiting at the pickup, or a phone on a desk,
        # is not "stopped on the way". 0 = count from the first fix.
        self._stop_arm_m = stop_arm_m
        self._first_fix: Point | None = None
        self._underway = stop_arm_m <= 0

        self._last_ts: float | None = None
        self._is_off = False
        self._off_since: float = 0.0
        self._anchor: Point | None = None
        self._stop_since: float = 0.0
        self._fired: set[str] = set()
        self._snooze_until = -math.inf
        self.arrived = False
        self.last_off_route_m: float | None = None

    def update(self, point: Point, ts: float) -> RouteEvent | None:
        # Ignore bad data instead of crashing a live ride.
        if not valid_point(point) or not isinstance(ts, (int, float)) or not math.isfinite(ts):
            return None
        if self._last_ts is not None and ts <= self._last_ts:
            return None  # duplicate or out-of-order fix
        self._last_ts = ts
        if self.arrived:
            return None

        snoozed = ts < self._snooze_until
        detour_due = False
        off_m: float | None = None
        if self._route is not None:
            off_m = self._route.distance_to_route_m(point)
            self.last_off_route_m = off_m
            if haversine_m(point, self._route.end) <= self._arrived_radius_m:
                self.arrived = True
                return RouteEvent("arrived", ts, off_route_m=off_m)
            detour_due = self._track_detour(off_m, ts, snoozed)
        if self._first_fix is None:
            self._first_fix = point
        if not self._underway and haversine_m(point, self._first_fix) >= self._stop_arm_m:
            self._underway = True
        stop_due = self._track_stop(point, ts, snoozed) and self._underway

        # One event per update. If both are due, the detour goes first and the stop follows next tick.
        if detour_due:
            self._fired.add("detour")
            return RouteEvent("detour", ts, off_route_m=off_m)
        if stop_due:
            self._fired.add("long_stop")
            return RouteEvent("long_stop", ts, stopped_for_s=ts - self._stop_since)
        return None

    def _track_detour(self, off_m: float, ts: float, snoozed: bool) -> bool:
        if self._is_off:
            if off_m <= self._detour_distance_m * self.RETURN_FACTOR:
                self._is_off = False
                self._fired.discard("detour")
                return False
        elif off_m > self._detour_distance_m:
            self._is_off = True
            self._off_since = ts
        else:
            self._fired.discard("detour")  # on route: any earlier alert (even a simulated one) is over
            return False

        if snoozed:
            self._off_since = max(self._off_since, self._snooze_until)
            return False
        return "detour" not in self._fired and ts - self._off_since >= self._detour_seconds

    def _track_stop(self, point: Point, ts: float, snoozed: bool) -> bool:
        if self._anchor is None or haversine_m(point, self._anchor) > self._stop_radius_m:
            self._anchor = point
            self._stop_since = ts
            self._fired.discard("long_stop")
            return False
        if snoozed:
            self._stop_since = max(self._stop_since, self._snooze_until)
            return False
        return "long_stop" not in self._fired and ts - self._stop_since >= self._long_stop_seconds

    def set_route(self, route: Polyline) -> None:
        """The real route is known now (she named the place): watch for detours from here on."""
        self._route = route
        self._is_off = False
        self._fired.discard("detour")
        self.arrived = False
        self.last_off_route_m = None

    def clear_route(self) -> None:
        """She said the place was wrong: no route to compare with until she names the right one."""
        self._route = None
        self._is_off = False
        self._fired.discard("detour")
        self.arrived = False
        self.last_off_route_m = None

    def snooze(self, now: float, seconds: float | None = None) -> None:
        """She said she's OK: stay quiet, then count again from the end of the quiet period."""
        self._snooze_until = now + (self._cooldown_seconds if seconds is None else seconds)
        self._fired.clear()

    def simulate(self, kind: Literal["detour", "long_stop"], now: float) -> RouteEvent:
        """The demo's "Simulate detour / long stop" buttons: raise the event immediately."""
        if kind not in ("detour", "long_stop"):
            raise ValueError(f"unknown simulation: {kind!r}")
        self._fired.add(kind)
        if kind == "detour":
            return RouteEvent("detour", now, off_route_m=self.last_off_route_m)
        return RouteEvent("long_stop", now, stopped_for_s=float(self._long_stop_seconds))
