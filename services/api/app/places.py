"""Where she is going: turn what she said into a place on the map, and the road distance to it.

Two free OpenStreetMap services, no key needed:
  * Nominatim finds the place from its name (searched only near where she is, so "airport" or "metro" means the
    one next to her).
  * OSRM gives the driving distance, from which the meter fare follows.

Both are public demo servers: fine for a demo and a pilot, not for a launch (they have fair-use limits and no
uptime promise). The place name she said is sent to them, with no name, voice or phone number. Nothing here logs
what she said. If they cannot be reached, the ride falls back to the built-in demo route, so a demo never breaks.
"""

from __future__ import annotations

import asyncio
import math
import re
import time
from dataclasses import dataclass
from typing import Protocol, Sequence

import httpx
from rapidfuzz import fuzz

from . import config
from .route import Point, haversine_m

# Words around the place name ("I want to go to ___ please"). Only trimmed from the two ends, never from the middle,
# so "Mall of Asia" or "Tin Factory" keep their words.
_FILLER = frozenset(
    "i we us me my want wants wanted to go going gone need needs have has take drop leave reach get come coming "
    "please pls can could would will shall you your do does is are am the a an at near towards toward from here "
    "there now just let lets let's like how much far long time fare price cost charge for of in on and sir madam "
    "mam ma'am brother bhaiya bhaiyya bhai driver uncle anna ok okay hello hi namaste right then first "
    # Hindi, written in English letters
    "mujhe mujhko mera meri hume humein hamein hum main mai hai hain jana jaana jaane jao jaao jaiye jaaiye chalna "
    "chalo chalen chaliye chal le lo lelo lijiye karo kijiye kripya kripaya ko se par mein me ka ki ke toh to ek ab abhi "
    "pehle phir ji "
    # a correction: "No, Cubbon Park" / "nahin, Cubbon Park chalo"
    "no nope not nahi nahin haan han yes yeah galat wrong sorry actually wait ruko arre oh mean said meant".split()
)


_HEADERS = {"User-Agent": config.PLACES_USER_AGENT, "Accept-Language": "en"}  # the public servers want the app named


# A word that only says what kind of place it is. Dropped from the end when the full name finds nothing.
_KINDS = frozenset("metro station stand stop bus junction signal circle road rd".split())

# Short names people say that OpenStreetMap spells out.
_ALIASES = {"mg road": "mahatma gandhi road", "m g road": "mahatma gandhi road"}


@dataclass(frozen=True)
class Trip:
    """A real trip: where it ends, and how far the road goes."""

    destination: str  # a short name for reading back to her
    distance_km: float
    place: Point
    route: tuple[Point, ...] = ()  # the road from where she is to the place, for the route watch (may be empty)


class PlacesUnavailable(Exception):
    """The map services could not be reached (no internet, a timeout, an error). The demo route is used instead."""


class PlaceFinder(Protocol):
    async def trip(self, wordings: Sequence[str], origin: Point) -> Trip | None:
        """`wordings`: what she said, in English letters, in more than one way (best first).

        None = no such place near her. Raises PlacesUnavailable if the services cannot be reached.
        """
        ...


def place_queries(english_words: str) -> list[str]:
    """The place names to look up, best first: "I want to go to Indiranagar Metro please" -> ["indiranagar metro", ...].

    Pure, so it can be tested without a network. Empty if nothing but filler was said.
    """
    words = [w for w in re.split(r"[^\w']+", english_words.lower().replace("’", "'")) if w]
    while words and words[0] in _FILLER:
        words.pop(0)
    while words and words[-1] in _FILLER:
        words.pop()
    if not words:
        return []
    full = " ".join(words)
    full = _ALIASES.get(full, full)
    queries = [full + " station"] if full.endswith(" metro") else []  # "Indiranagar metro" means the station
    queries.append(full)
    words = full.split()
    # Drop the kind of place at the end ("indiranagar metro station" -> "indiranagar metro" -> "indiranagar"), but never
    # a word that is part of the name itself: "Forum Mall" must not become "Forum" and find some other Forum.
    while len(words) > 1 and words[-1] in _KINDS:
        words = words[:-1]
        queries.append(" ".join(words))
    return list(dict.fromkeys(queries))


def ordered_queries(wordings: Sequence[str]) -> list[str]:
    """The place names to try, from every way she was written down: all the full names first, then the looser ones."""
    per_wording = [place_queries(w) for w in wordings]
    ordered: list[str] = []
    for rank in range(max((len(q) for q in per_wording), default=0)):
        ordered += [q[rank] for q in per_wording if rank < len(q)]
    return list(dict.fromkeys(ordered))


def search_box(origin: Point, half_width_deg: float = config.PLACES_SEARCH_RADIUS_DEG) -> tuple[float, float, float, float]:
    """(west, north, east, south) around her: where Nominatim may look."""
    lat, lng = origin
    return (lng - half_width_deg, lat + half_width_deg, lng + half_width_deg, lat - half_width_deg)


def _words(text: str) -> list[str]:
    return re.findall(r"\w+", text.lower())


def covers(query: str, text: str) -> bool:
    """Is every word she said in `text` (allowing for a small spelling difference, like Koramangala / Kormangala)?"""
    wanted, have = _words(query), _words(text)
    if not wanted:
        return False
    if all(any(fuzz.ratio(w, h) >= 85 for h in have) for w in wanted):
        return True
    # "Indira Nagar" and "Indiranagar" are the same place written with and without a space.
    squashed_query, squashed_text = "".join(wanted), "".join(have)
    return len(squashed_text) >= len(squashed_query) and fuzz.partial_ratio(squashed_query, squashed_text) >= 90


def pick(query: str, results: list[dict], origin: Point | None = None) -> tuple[str, Point] | None:
    """The result that is really the place she named, not just something near it.

    OpenStreetMap's search also returns shops and cafes whose ADDRESS mentions her words ("Metro" in Indiranagar,
    "Starbucks" in Phoenix Marketcity), so a result must carry all her words in its own NAME. When there is only one
    result and her words are in its address (a mall, whose own name has no entry), it is used and she hears her own
    words read back. Of several fitting results, a well-known one (an airport, a suburb) wins; among ordinary ones
    (shops, bus stops, signals, which all have the same low rank) the one nearest to her wins.
    """
    named = [r for r in results if covers(query, short_name(r))]
    if named:
        best = max(named, key=lambda r: float(r.get("importance") or 0))  # max keeps the first of equals
        if float(best.get("importance") or 0) < config.PLACES_WELL_KNOWN and origin is not None:
            best = min(named, key=lambda r: _distance_m(origin, r))
        name = short_name(best)
    elif len(results) == 1 and covers(query, str(results[0].get("display_name") or "")):
        best, name = results[0], query.title()
    else:
        return None
    try:
        return name, (float(best["lat"]), float(best["lon"]))
    except (KeyError, TypeError, ValueError):
        return None


def _distance_m(origin: Point, result: dict) -> float:
    try:
        return haversine_m(origin, (float(result["lat"]), float(result["lon"])))
    except (KeyError, TypeError, ValueError):
        return math.inf


def short_name(result: dict) -> str:
    """A name short enough to read out: "Indiranagar Metro Station", not the whole postal address."""
    name = str(result.get("name") or "").strip()
    if name:
        return name
    return str(result.get("display_name") or "").split(",")[0].strip()


class OpenStreetMapPlaces:
    def __init__(
        self,
        client: httpx.AsyncClient | None = None,
        *,
        timeout: float = config.PLACES_TIMEOUT_SECONDS,
        min_interval: float = config.NOMINATIM_MIN_INTERVAL_SECONDS,
    ) -> None:
        self._client = client or httpx.AsyncClient(timeout=timeout)
        self._min_interval = min_interval
        self._pace_lock = asyncio.Lock()
        self._last_search = -math.inf

    async def aclose(self) -> None:
        await self._client.aclose()

    async def _get(self, url: str, params: dict | None = None) -> object:
        try:
            response = await self._client.get(url, params=params, headers=_HEADERS)
        except httpx.HTTPError as exc:
            raise PlacesUnavailable(type(exc).__name__) from exc
        if response.status_code != 200:
            raise PlacesUnavailable(f"HTTP {response.status_code}")
        try:
            return response.json()
        except ValueError as exc:
            raise PlacesUnavailable("not JSON") from exc

    async def _pace(self) -> None:
        """Nominatim's rule: at most one search a second. One finder serves every ride, so they take turns."""
        async with self._pace_lock:
            wait = self._last_search + self._min_interval - time.monotonic()
            if wait > 0:
                await asyncio.sleep(wait)
            self._last_search = time.monotonic()

    async def find(self, query: str, origin: Point) -> tuple[str, Point] | None:
        west, north, east, south = search_box(origin)
        await self._pace()
        found = await self._get(
            config.NOMINATIM_URL,
            {
                "q": query,
                "format": "jsonv2",
                "limit": 10,
                "viewbox": f"{west},{north},{east},{south}",
                "bounded": 1,
                "countrycodes": "in",
            },
        )
        if not isinstance(found, list) or not found:
            return None
        return pick(query, [r for r in found if isinstance(r, dict)], origin)

    async def road(self, origin: Point, place: Point) -> tuple[float, tuple[Point, ...]] | None:
        """(driving distance in km, the road as points) or None if there is no road between them."""
        url = f"{config.OSRM_URL}/{origin[1]},{origin[0]};{place[1]},{place[0]}"
        body = await self._get(url, {"overview": "simplified", "geometries": "geojson"})
        try:
            route = body["routes"][0]  # type: ignore[index]
            metres = float(route["distance"])
        except (KeyError, IndexError, TypeError, ValueError):
            return None
        if not math.isfinite(metres) or metres < 0:
            return None
        points: list[Point] = []
        try:
            for lng, lat in route["geometry"]["coordinates"]:
                points.append((float(lat), float(lng)))
        except (KeyError, TypeError, ValueError):
            points = []
        return metres / 1000, tuple(points) if len(points) >= 2 else ()

    async def trip(self, wordings: Sequence[str], origin: Point) -> Trip | None:
        for query in ordered_queries(wordings):
            match = await self.find(query, origin)
            if match is None:
                continue
            name, place = match
            road = await self.road(origin, place)
            if road is None:  # no road between them: try the next, looser, name
                continue
            km, points = road
            if km > config.PLACES_MAX_KM or haversine_m(origin, place) > config.PLACES_MAX_KM * 1000:
                continue
            return Trip(name or query.title(), round(km, 1), place, points)
        return None
