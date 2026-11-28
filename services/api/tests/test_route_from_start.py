"""The route watch must follow where she really is. A rider far from Koramangala used to be "off the route" from the
first second (a false "Sab theek hai?"), because the watched route was the fixed Koramangala one."""

from app.alerts import MockAlerts
from app.mock_route import MOCK_ROUTE
from app.places import Trip
from app.ride import Ride, RideConfig
from app.route import Polyline, haversine_m, offset_point
from tests.test_ride import PLATE, SAFE, WAKE, Clock, FakeSpeech

DELHI = (28.6139, 77.2090)  # nowhere near Koramangala


def alerts_in(events):
    return [e for e in events if e["type"] == "route_alert"]


async def ride_from(origin, *, places=None):
    ride = Ride(RideConfig("r_far", "hi-IN", PLATE, WAKE, SAFE, contacts=("Mom",), origin=origin),
                FakeSpeech(), MockAlerts(), places=places, clock=Clock())
    await ride.start()
    return ride


async def drive(ride, points, *, start=1000.0, step=10.0):
    """Send GPS fixes; every route_alert that comes back."""
    out = []
    for i, p in enumerate(points):
        out += alerts_in(await ride.handle_location(p[0], p[1], start + i * step))
    return out


# --- the demo route, begun where she is ----------------------------------------------------------------------------
def test_the_demo_route_can_be_begun_from_anywhere_without_changing_its_length():
    moved = MOCK_ROUTE.shifted_to(DELHI)
    assert haversine_m(moved.start, DELHI) < 1
    assert abs(moved.length_m - MOCK_ROUTE.length_m) < 10  # the shape and the 7 km stay
    assert MOCK_ROUTE.shifted_to(MOCK_ROUTE.start) is MOCK_ROUTE


async def test_a_rider_far_from_koramangala_is_not_off_the_route():
    ride = await ride_from(DELHI)
    assert haversine_m(ride.route.start, DELHI) < 1
    along = [ride.route.point_at(d) for d in range(0, 3000, 50)]  # a drive along the route, a fix every 10 s
    assert await drive(ride, along) == []


async def test_the_fare_for_the_demo_route_does_not_depend_on_where_she_starts():
    from app.fare import route_fare

    ride = await ride_from(DELHI)
    assert route_fare(ride.route) == route_fare(MOCK_ROUTE) == 126


async def test_a_route_given_on_purpose_is_left_alone():
    given = Polyline([(1.0, 1.0), (1.0, 1.05)])
    ride = Ride(RideConfig("r", "hi-IN", PLATE, WAKE, SAFE, origin=DELHI), FakeSpeech(), MockAlerts(), route=given)
    assert ride.route is given


# --- with the map lookup on: no route is watched until the place is known ------------------------------------------
class NoPlaces:
    async def trip(self, wordings, origin):
        return None


async def test_before_she_names_the_place_there_is_no_route_to_be_off():
    ride = await ride_from(DELHI, places=NoPlaces())
    wandering = [offset_point(DELHI, north_m=i * 40, east_m=-i * 25) for i in range(40)]  # any direction, 400 s
    assert await drive(ride, wandering) == []


async def test_a_long_stop_is_noticed_once_the_auto_has_been_underway_even_before_the_place_is_known():
    ride = await ride_from(DELHI, places=NoPlaces())
    moving = [offset_point(DELHI, east_m=i * 60) for i in range(8)]  # 420 m in 70 s
    seen = await drive(ride, moving + [moving[-1]] * 20)  # then 190 s in one spot
    assert [e["kind"] for e in seen] == ["long_stop"]


async def test_waiting_where_the_ride_began_is_not_a_long_stop():
    """A live test, phone on a desk: 3 minutes in one place asked "Sab theek hai?" and then told her family."""
    ride = await ride_from(DELHI, places=NoPlaces())
    assert await drive(ride, [DELHI] * 60) == []  # ten minutes without moving
    ride = await ride_from(DELHI)  # the demo route is watched too
    assert await drive(ride, [DELHI] * 60) == []


def road(origin, km=5.0):
    """A straight road heading east from `origin`, as OSRM would give it."""
    return tuple(offset_point(origin, east_m=m) for m in range(0, int(km * 1000) + 1, 500))


async def test_once_the_place_is_known_a_real_detour_from_the_real_road_is_noticed():
    ride = await ride_from(DELHI, places=NoPlaces())
    ride._watcher.set_route(Polyline(road(DELHI)))  # what the fare quote does when the place is found
    on_road = [offset_point(DELHI, east_m=i * 40) for i in range(20)]
    assert await drive(ride, on_road, start=1000.0) == []
    off_road = [offset_point(DELHI, east_m=800, north_m=900) for _ in range(10)]  # 900 m off the road, 100 s
    seen = await drive(ride, off_road, start=2000.0)
    assert [e["kind"] for e in seen] == ["detour"]


async def test_the_fare_quote_starts_watching_the_road_it_priced():
    from tests.test_real_destination import SAID, EnglishSpeech, FakePlaces

    places = FakePlaces(Trip("Indiranagar Metro Station", 5.0, offset_point(DELHI, east_m=5000), road(DELHI)))
    ride = await ride_from(DELHI, places=places)
    ride.speech = EnglishSpeech()
    from app.models import UtteranceEvent
    import base64

    ride.speech.heard[b"clip"] = __import__("app.speech", fromlist=["Transcript"]).Transcript(SAID, "hi-IN", 1.0)
    await ride.handle_utterance(UtteranceEvent(seq=1, ts=1000.0, source="hold", audio_b64=base64.b64encode(b"clip").decode()))
    assert ride.trip is not None
    off_road = [offset_point(DELHI, east_m=800, north_m=900) for _ in range(10)]
    assert [e["kind"] for e in await drive(ride, off_road, start=2000.0)] == ["detour"]


async def test_a_found_place_without_a_road_line_just_means_no_detour_watch():
    ride = await ride_from(DELHI, places=NoPlaces())
    from tests.test_real_destination import SAID, EnglishSpeech, FakePlaces
    import base64
    from app.models import UtteranceEvent
    from app.speech import Transcript

    ride.places = FakePlaces(Trip("Somewhere", 3.0, offset_point(DELHI, east_m=3000)))  # no points
    ride.speech = EnglishSpeech()
    ride.speech.heard[b"clip"] = Transcript(SAID, "hi-IN", 1.0)
    await ride.handle_utterance(UtteranceEvent(seq=1, ts=1000.0, source="hold", audio_b64=base64.b64encode(b"clip").decode()))
    assert ride.trip is not None
    assert await drive(ride, [offset_point(DELHI, north_m=5000)] * 12, start=2000.0) == []


async def test_when_she_says_the_place_was_wrong_the_old_road_is_forgotten():
    ride = await ride_from(DELHI, places=NoPlaces())
    ride._watcher.set_route(Polyline(road(DELHI)))
    ride._forget_destination()
    off_road = [offset_point(DELHI, east_m=800, north_m=900) for _ in range(10)]
    assert await drive(ride, off_road) == []  # no road to be off until the right place is known
