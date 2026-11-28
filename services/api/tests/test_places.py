"""The place lookup: cleaning the spoken sentence into a place name, and the two OpenStreetMap requests (faked
with httpx's mock transport, so nothing here uses the network)."""

import httpx
import pytest

from app import config
from app.places import OpenStreetMapPlaces, PlacesUnavailable, covers, ordered_queries, pick, place_queries, search_box, short_name

ORIGIN = (12.9352, 77.6245)  # Koramangala


@pytest.mark.parametrize("said, first", [
    ("I want to go to Indiranagar Metro", "indiranagar metro"),
    ("Take me to Phoenix Marketcity please", "phoenix marketcity"),
    ("I want to go to the airport", "airport"),
    ("drop me at Church Street, madam", "church street"),
    ("Mall of Asia", "mall of asia"),  # filler words are trimmed from the ends only, never from the middle
    ("Koramangala", "koramangala"),
])
def test_the_place_is_what_is_left_after_the_filler(said, first):
    assert first in place_queries(said)[:2]


def test_a_kind_of_place_can_be_dropped_when_the_full_name_finds_nothing():
    assert place_queries("Indiranagar Metro Station") == ["indiranagar metro station", "indiranagar metro", "indiranagar"]


def test_a_word_that_is_part_of_the_name_is_never_dropped():
    assert place_queries("Forum Mall") == ["forum mall"]  # not "forum": that is a different place
    assert place_queries("Phoenix Marketcity") == ["phoenix marketcity"]


def test_a_metro_means_the_station_so_that_is_looked_up_first():
    assert place_queries("Indiranagar Metro")[:2] == ["indiranagar metro station", "indiranagar metro"]


def test_a_common_short_name_is_spelled_out():
    assert place_queries("take me to MG Road")[0] == "mahatma gandhi road"


@pytest.mark.parametrize("said", ["", "I want to go", "please sir", "how much"])
def test_nothing_but_filler_is_no_place(said):
    assert place_queries(said) == []


def test_the_search_is_limited_to_a_box_around_her():
    west, north, east, south = search_box(ORIGIN)
    assert west < ORIGIN[1] < east and south < ORIGIN[0] < north
    assert round(east - west, 6) == round(2 * config.PLACES_SEARCH_RADIUS_DEG, 6)


def test_the_name_read_back_is_short():
    assert short_name({"name": "Indiranagar Metro Station", "display_name": "Indiranagar Metro Station, Bengaluru, Karnataka, India"}) == "Indiranagar Metro Station"
    assert short_name({"name": "", "display_name": "Cubbon Park, Bengaluru, India"}) == "Cubbon Park"
    assert short_name({}) == ""


# --- the two requests --------------------------------------------------------------------------------------------
def finder(handler) -> OpenStreetMapPlaces:
    return OpenStreetMapPlaces(httpx.AsyncClient(transport=httpx.MockTransport(handler)), min_interval=0)


def osm(places=None, metres=6800.0, calls=None):
    """A fake OpenStreetMap: `places` maps a search text to (name, lat, lon); the road is `metres` long."""
    places = places or {}

    def handler(request: httpx.Request) -> httpx.Response:
        if calls is not None:
            calls.append(request)
        if "nominatim" in request.url.host:
            hit = places.get(request.url.params["q"])
            body = [{"name": hit[0], "lat": str(hit[1]), "lon": str(hit[2]), "display_name": hit[0]}] if hit else []
            return httpx.Response(200, json=body)
        return httpx.Response(200, json={"code": "Ok", "routes": [{"distance": metres}]})

    return handler


async def test_a_found_place_gives_the_name_and_the_road_distance():
    calls = []
    places = finder(osm({"indiranagar metro station": ("Indiranagar Metro Station", 12.9784, 77.6408)}, 6800.0, calls))
    trip = await places.trip(["I want to go to Indiranagar Metro"], ORIGIN)
    assert trip is not None
    assert (trip.destination, trip.distance_km) == ("Indiranagar Metro Station", 6.8)
    search = calls[0].url.params
    assert search["bounded"] == "1" and search["countrycodes"] == "in" and "viewbox" in search
    assert calls[0].headers["user-agent"] == config.PLACES_USER_AGENT  # no personal details in it


async def test_a_looser_name_is_tried_when_the_full_one_finds_nothing():
    places = finder(osm({"indiranagar": ("Indiranagar", 12.97, 77.64)}))
    trip = await places.trip(["Indiranagar Metro Station"], ORIGIN)
    assert trip is not None and trip.destination == "Indiranagar"


async def test_no_such_place_is_none_and_not_an_error():
    assert await finder(osm({})).trip(["Nowhereville"], ORIGIN) is None


async def test_filler_alone_makes_no_request_at_all():
    calls = []
    assert await finder(osm({}, calls=calls)).trip(["I want to go"], ORIGIN) is None
    assert calls == []


async def test_a_place_too_far_for_an_auto_ride_is_not_found():
    places = finder(osm({"delhi": ("Delhi", 28.6, 77.2)}, metres=2_100_000.0))
    assert await places.trip(["Delhi"], ORIGIN) is None


async def test_no_road_between_them_is_none():
    def handler(request):
        if "nominatim" in request.url.host:
            return httpx.Response(200, json=[{"name": "An island", "lat": "12.9", "lon": "77.6"}])
        return httpx.Response(200, json={"code": "NoRoute", "routes": []})

    assert await finder(handler).trip(["an island"], ORIGIN) is None


@pytest.mark.parametrize("failure", [
    lambda request: httpx.Response(503, text="busy"),
    lambda request: httpx.Response(200, text="not json"),
    lambda request: (_ for _ in ()).throw(httpx.ConnectError("no internet")),
    lambda request: (_ for _ in ()).throw(httpx.ReadTimeout("slow")),
])
async def test_a_service_that_cannot_be_reached_is_reported_so_the_demo_route_can_take_over(failure):
    with pytest.raises(PlacesUnavailable):
        await finder(failure).trip(["Indiranagar"], ORIGIN)


# --- choosing the right result (what OpenStreetMap really returned for these searches on 28 Nov) ---------------------
def hit(name, importance=0.0, display=None, lat="12.97", lon="77.64"):
    return {"name": name, "display_name": display or name, "importance": importance, "lat": lat, "lon": lon}


def test_all_her_words_must_be_in_the_name():
    assert covers("indiranagar metro", "Indiranagar Metro Station")
    assert not covers("indiranagar metro", "Metro")
    assert covers("koramangala", "Kormangala East")  # a small spelling difference is fine
    assert covers("indira nagar metro", "Indiranagar Metro Station")  # written with a space, or without
    assert not covers("indira nagar metro", "Metro")
    assert not covers("", "anything")


def test_a_shop_whose_address_mentions_her_words_is_not_the_place():
    results = [hit("Metro", display="Metro, 100 Feet Road, Defence Colony, Indiranagar, Bengaluru"),
               hit("Namma Metro - Reach 1", display="Namma Metro - Reach 1, Indiranagar"),
               hit("S V Road Metro Station Parking", display="S V Road Metro Station Parking, Indiranagar")]
    assert pick("indiranagar metro", results) is None


def test_a_mall_known_only_through_an_address_is_found_and_her_own_words_are_read_back():
    only = [hit("Starbucks", display="Starbucks, Phoenix Marketcity Bangalore, Whitefield Main Road, Bengaluru")]
    assert pick("phoenix marketcity", only)[0] == "Phoenix Marketcity"


def test_of_several_fitting_results_the_best_known_wins():
    results = [hit("HAL Airport", 0.49, lat="12.95", lon="77.67"), hit("Kempegowda International Airport", 0.51, lat="13.2", lon="77.7")]
    assert pick("airport", results)[0] == "Kempegowda International Airport"


def test_among_ordinary_places_with_the_same_name_the_nearest_to_her_wins():
    far = hit("Forum Mall", lat="12.99", lon="77.75")  # 16 km away
    near = hit("Forum Mall", lat="12.9340", lon="77.6112")  # Koramangala
    assert pick("forum mall", [far, near], ORIGIN) == ("Forum Mall", (12.9340, 77.6112))
    assert pick("forum mall", [far, near]) == ("Forum Mall", (12.99, 77.75))  # without her position: the first one


def test_a_well_known_place_beats_a_nearer_namesake():
    results = [hit("Airport Road", 0.05, lat="12.9353", lon="77.6246"), hit("Airport Road", 0.5, lat="13.2", lon="77.7")]
    assert pick("airport road", results, ORIGIN)[1] == (13.2, 77.7)


def test_every_way_she_was_written_is_tried_before_any_looser_name():
    ways = ["I want to go to Indira Nagar Metro", "Indiranagar metro jaana hai"]
    assert ordered_queries(ways) == [
        "indira nagar metro station", "indiranagar metro station", "indira nagar metro", "indiranagar metro",
        "indira nagar", "indiranagar",
    ]


def test_hindi_filler_in_english_letters_is_dropped():
    assert place_queries("Forum mall jaana hai")[0] == "forum mall"
    assert place_queries("Bhaiya mujhe Church Street chalna hai")[0] == "church street"
    assert place_queries("Phoenix MarketCity chalo")[0] == "phoenix marketcity"


async def test_the_second_spelling_finds_the_place_when_the_first_is_wrong():
    places = finder(osm({"forum mall": ("Forum Mall", 12.934, 77.611)}))
    trip = await places.trip(["Forum Mall is open", "Forum mall jaana hai"], ORIGIN)
    assert trip is not None and trip.destination == "Forum Mall"


async def test_nothing_to_look_up_makes_no_request():
    calls = []
    assert await finder(osm({}, calls=calls)).trip([], ORIGIN) is None
    assert calls == []


async def test_the_road_line_comes_back_with_the_distance_for_the_route_watch():
    def handler(request):
        if "nominatim" in request.url.host:
            return httpx.Response(200, json=[{"name": "Cubbon Park", "lat": "12.97", "lon": "77.59", "display_name": "Cubbon Park"}])
        assert request.url.params["geometries"] == "geojson"
        line = {"coordinates": [[77.6245, 12.9352], [77.60, 12.95], [77.59, 12.97]]}  # GeoJSON is [lng, lat]
        return httpx.Response(200, json={"code": "Ok", "routes": [{"distance": 9700.0, "geometry": line}]})

    trip = await finder(handler).trip(["Cubbon Park"], ORIGIN)
    assert trip is not None and trip.route == ((12.9352, 77.6245), (12.95, 77.60), (12.97, 77.59))


async def test_a_missing_road_line_is_an_empty_route_not_an_error():
    trip = await finder(osm({"cubbon park": ("Cubbon Park", 12.97, 77.59)})).trip(["Cubbon Park"], ORIGIN)
    assert trip is not None and trip.route == ()


async def test_searches_are_spaced_out_for_the_public_server():
    import asyncio
    import time

    places = OpenStreetMapPlaces(httpx.AsyncClient(transport=httpx.MockTransport(osm({}))), min_interval=0.15)
    started = time.monotonic()
    await asyncio.gather(places.find("a", ORIGIN), places.find("b", ORIGIN), places.find("c", ORIGIN))  # three rides at once
    assert time.monotonic() - started >= 0.28  # the second waited 0.15 s, the third another 0.15 s


@pytest.mark.parametrize("said, place", [
    ("No, I want to go to Cubbon Park", "cubbon park"),
    ("Nahin, Indiranagar metro jaana hai", "indiranagar metro station"),
    ("Sorry, I meant Church Street", "church street"),
])
def test_a_correction_in_front_of_the_place_is_not_part_of_the_name(said, place):
    assert place_queries(said)[0] == place
