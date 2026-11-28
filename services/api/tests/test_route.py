import math

import pytest

from app import config
from app.mock_route import MOCK_ROUTE
from app.route import Polyline, RouteWatcher, haversine_m, offset_point, valid_point

STEP = 10  # seconds between GPS fixes
ROUTE = MOCK_ROUTE


def events_for(watcher, fixes):
    """Feed (point, timestamp) pairs; return [(kind, timestamp), ...]."""
    out = []
    for point, ts in fixes:
        event = watcher.update(point, ts)
        if event:
            out.append((event.kind, ts))
    return out


def ride(progress_m, ticks, off_east_m=0.0, start_ts=0):
    """A drive: `ticks` fixes, each `progress_m` further along, optionally pushed sideways."""
    fixes = []
    for i in range(ticks):
        p = ROUTE.point_at(progress_m(i))
        if off_east_m:
            p = offset_point(p, east_m=off_east_m)
        fixes.append((p, start_ts + i * STEP))
    return fixes


# --- geometry ---------------------------------------------------------------
def test_haversine_known_distances():
    assert haversine_m((0, 0), (0, 0)) == 0
    assert haversine_m((0, 0), (0, 1)) == pytest.approx(111_195, abs=50)  # one degree on the equator
    assert haversine_m((12.9, 77.6), (13.9, 77.6)) == pytest.approx(111_195, abs=50)


def test_polyline_needs_two_valid_points():
    with pytest.raises(ValueError):
        Polyline([(12.9, 77.6)])
    with pytest.raises(ValueError):
        Polyline([(12.9, 77.6), (95.0, 77.6)])


def test_point_at_clamps_and_hits_the_ends():
    assert ROUTE.point_at(0) == ROUTE.start
    assert ROUTE.point_at(-50) == ROUTE.start
    assert ROUTE.point_at(ROUTE.length_m) == pytest.approx(ROUTE.end)
    assert ROUTE.point_at(ROUTE.length_m + 500) == pytest.approx(ROUTE.end)


def test_project_a_point_on_the_route():
    d, progress = ROUTE.project(ROUTE.point_at(2500))
    assert d < 1
    assert progress == pytest.approx(2500, abs=2)


def test_project_a_point_beside_the_route():
    d, progress = ROUTE.project(offset_point(ROUTE.point_at(2500), east_m=-500))
    assert d == pytest.approx(500, abs=5)
    assert progress == pytest.approx(2500, abs=5)


def test_offset_point_is_about_right():
    p = (12.95, 77.64)
    assert haversine_m(p, offset_point(p, north_m=300)) == pytest.approx(300, abs=1)
    assert haversine_m(p, offset_point(p, east_m=300)) == pytest.approx(300, abs=1)


@pytest.mark.parametrize(
    "p, ok",
    [((12.9, 77.6), True), ((90, 180), True), ((91, 0), False), ((0, 181), False),
     ((math.nan, 0), False), ((0, math.inf), False), (None, False), ("ab", False), ((1,), False)],
)
def test_valid_point(p, ok):
    assert valid_point(p) is ok


# --- watcher: a normal ride ---------------------------------------------------
def test_a_normal_ride_only_ever_arrives():
    fixes = ride(lambda i: i * 80, int(ROUTE.length_m // 80) + 1)  # last fix is 39 m from the end
    watcher = RouteWatcher(ROUTE)
    events = events_for(watcher, fixes)
    assert [kind for kind, _ in events] == ["arrived"]
    assert watcher.arrived


def test_nothing_fires_after_arrival():
    watcher = RouteWatcher(ROUTE)
    assert watcher.update(ROUTE.point_at(ROUTE.length_m - 30), 0).kind == "arrived"
    far = offset_point(ROUTE.end, north_m=2000)
    assert events_for(watcher, [(far, 10 + i * STEP) for i in range(40)]) == []


# --- watcher: detours ---------------------------------------------------------
def test_detour_fires_after_sixty_seconds_off_route_and_only_once():
    # 3 fixes on the route, then 12 fixes 500 m off (moving, parallel to the road)
    fixes = ride(lambda i: 1500 + i * 40, 3) + ride(lambda i: 1620 + i * 40, 12, off_east_m=-500, start_ts=30)
    events = events_for(RouteWatcher(ROUTE), fixes)
    assert events == [("detour", 90)]  # off since t=30, so 60 s later


def test_hovering_below_the_limit_never_fires():
    fixes = ride(lambda i: 1700 + i * 40, 20, off_east_m=-250)  # 250 m < 300 m
    assert events_for(RouteWatcher(ROUTE), fixes) == []


def test_a_short_spike_off_route_is_ignored():
    on = ride(lambda i: 1500 + i * 40, 5)
    spike = ride(lambda i: 1700 + i * 40, 3, off_east_m=-500, start_ts=50)  # 30 s off
    back = ride(lambda i: 1820 + i * 40, 10, start_ts=80)
    assert events_for(RouteWatcher(ROUTE), on + spike + back) == []


def test_hovering_near_the_edge_does_not_reset_the_timer():
    # 500 m off for 30 s, then 280 m (inside the limit but outside the 240 m return line) for 40 s
    far = ride(lambda i: 1700 + i * 40, 3, off_east_m=-500)
    near = ride(lambda i: 1820 + i * 40, 4, off_east_m=-280, start_ts=30)
    events = events_for(RouteWatcher(ROUTE), far + near)
    assert events == [("detour", 60)]


def test_a_second_detour_fires_again_after_returning_to_the_route():
    fixes = (
        ride(lambda i: 1500 + i * 40, 5)
        + ride(lambda i: 1700 + i * 40, 8, off_east_m=-500, start_ts=50)
        + ride(lambda i: 2020 + i * 40, 5, start_ts=130)
        + ride(lambda i: 2220 + i * 40, 8, off_east_m=-500, start_ts=180)
    )
    events = events_for(RouteWatcher(ROUTE), fixes)
    assert [kind for kind, _ in events] == ["detour", "detour"]
    assert events == [("detour", 110), ("detour", 240)]


# --- watcher: stops -----------------------------------------------------------
def test_long_stop_fires_after_three_minutes_even_with_gps_jitter():
    base = ROUTE.point_at(1500)
    jitter = [(0, 0), (5, 3), (-4, 2), (2, -5), (-3, -3)]
    fixes = [(offset_point(base, *jitter[i % 5]), i * STEP) for i in range(24)]
    events = events_for(RouteWatcher(ROUTE), fixes)
    assert events == [("long_stop", 180)]


def test_a_stop_shorter_than_three_minutes_is_fine():
    base = ROUTE.point_at(1500)
    still = [(base, i * STEP) for i in range(17)]  # 160 s
    moving = ride(lambda i: 1500 + (i + 1) * 80, 10, start_ts=170)
    assert events_for(RouteWatcher(ROUTE), still + moving) == []


def test_stopping_at_the_destination_is_arrival_not_a_long_stop():
    near_end = ROUTE.point_at(ROUTE.length_m - 30)
    events = events_for(RouteWatcher(ROUTE), [(near_end, i * STEP) for i in range(40)])
    assert events == [("arrived", 0)]


def test_detour_is_reported_before_a_simultaneous_long_stop():
    # stuck 500 m off the route: both are due on the same fix, the detour goes first, the stop next
    stuck = offset_point(ROUTE.point_at(2000), east_m=-500)
    watcher = RouteWatcher(ROUTE, detour_seconds=60, long_stop_seconds=60)
    events = events_for(watcher, [(stuck, i * STEP) for i in range(10)])
    assert events == [("detour", 60), ("long_stop", 70)]


# --- watcher: snooze and simulate --------------------------------------------
def test_after_she_says_ok_it_stays_quiet_then_asks_again_if_still_off_route():
    watcher = RouteWatcher(ROUTE)  # cooldown 120 s, detour 60 s
    fixes = ride(lambda i: 1500 + i * 40, 30, off_east_m=-500)
    events = []
    for point, ts in fixes:
        event = watcher.update(point, ts)
        if event:
            events.append((event.kind, ts))
            if len(events) == 1:
                watcher.snooze(ts)  # "haan, sab theek hai"
    assert events == [("detour", 60), ("detour", 240)]  # quiet until 180, then 60 s more


def test_simulate_raises_the_event_immediately():
    watcher = RouteWatcher(ROUTE)
    event = watcher.simulate("detour", 5)
    assert (event.kind, event.at) == ("detour", 5)
    assert watcher.simulate("long_stop", 6).kind == "long_stop"
    with pytest.raises(ValueError):
        watcher.simulate("fire", 7)


def test_a_simulated_detour_does_not_block_a_real_one_later():
    watcher = RouteWatcher(ROUTE)
    watcher.simulate("detour", 0)
    on_route = ride(lambda i: 1500 + i * 40, 3, start_ts=10)
    off_route = ride(lambda i: 1620 + i * 40, 10, off_east_m=-500, start_ts=40)
    assert events_for(watcher, on_route + off_route) == [("detour", 100)]


def test_a_simulated_detour_is_not_repeated_by_the_real_timer_in_the_same_episode():
    watcher = RouteWatcher(ROUTE)
    off = ride(lambda i: 1500 + i * 40, 12, off_east_m=-500)
    assert watcher.update(*off[0]) is None
    watcher.simulate("detour", 5)
    assert events_for(watcher, off[1:]) == []


# --- watcher: bad data ----------------------------------------------------------
def test_bad_or_repeated_fixes_are_ignored_not_fatal():
    watcher = RouteWatcher(ROUTE)
    p = ROUTE.point_at(1000)
    assert watcher.update((200, 0), 1) is None
    assert watcher.update((math.nan, 0), 2) is None
    assert watcher.update(p, math.nan) is None
    assert watcher.update(p, 10) is None  # first good fix
    assert watcher.update(offset_point(p, east_m=-900), 10) is None  # same timestamp: ignored
    assert watcher.last_off_route_m == pytest.approx(0, abs=1)  # the ignored fix changed nothing
    assert watcher.update(offset_point(p, east_m=-900), 5) is None  # older timestamp: ignored


def test_defaults_come_from_config():
    w = RouteWatcher(ROUTE)
    assert w._detour_distance_m == config.DETOUR_DISTANCE_M == 300
    assert w._detour_seconds == config.DETOUR_SECONDS == 60
    assert w._long_stop_seconds == config.LONG_STOP_SECONDS == 180
