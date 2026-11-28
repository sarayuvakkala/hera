import math

import pytest

from app.fare import (
    FareDecision,
    decide_fare,
    lock_at_meter,
    meter_fare,
    parse_amount,
    route_fare,
)
from app.mock_route import MOCK_ROUTE


@pytest.mark.parametrize(
    "km, rupees",
    [
        (0, 36),  # minimum fare
        (1.0, 36),
        (2.0, 36),
        (2.02, 36),  # 36 + 0.36 rounds down
        (2.03, 37),  # 36 + 0.54 rounds up
        (3.0, 54),
        (7.0, 126),
        (7.5, 135),
        (10.0, 180),
    ],
)
def test_meter_fare(km, rupees):
    assert meter_fare(km) == rupees


@pytest.mark.parametrize("bad", [-1, -0.001, math.nan, math.inf, None, "7"])
def test_meter_fare_rejects_nonsense(bad):
    with pytest.raises(ValueError):
        meter_fare(bad)


def test_demo_route_is_about_seven_km_and_costs_126():
    assert MOCK_ROUTE.length_km == pytest.approx(7.0, abs=0.02)
    assert route_fare(MOCK_ROUTE) == 126


def test_no_quote_yet_is_just_the_meter():
    assert decide_fare(126, None) == FareDecision("quoted", 126)


def test_quote_equal_to_meter_locks():
    assert decide_fare(126, 126) == FareDecision("locked", 126, 126, 126)


def test_a_lower_quote_locks_at_the_lower_price():
    assert decide_fare(126, 100) == FareDecision("locked", 126, 100, 100)


def test_a_higher_quote_is_a_dispute_with_nothing_agreed():
    d = decide_fare(126, 200)
    assert d == FareDecision("disputed", 126, 200, None)
    assert d.agreed is None


def test_a_quote_one_rupee_over_is_still_a_dispute():
    assert decide_fare(126, 127).state == "disputed"


def test_lock_at_meter():
    assert lock_at_meter(126) == FareDecision("locked", 126, None, 126)


@pytest.mark.parametrize(
    "text, amount",
    [
        ("200 aagutte", 200),
        ("₹200", 200),
        ("Rs. 200/-", 200),
        ("२०० रुपये", 200),  # Devanagari digits
        ("೨೦೦", 200),  # Kannada digits
        ("1,200 rupees", 1200),
        ("2 km, 200", 200),  # 2 is too small to be a fare
        ("126 126", 126),  # the same number twice is still one amount
        ("meter fare is 126.00", 126),
        ("120 ರೂಪಾಯಿ ಆಗುತ್ತೆ ಮೇಡಂ.", 120),
        ("ಇನ್ನೂ 10 ನಿಮಿಷ ಆಗುತ್ತೆ, 120 ರೂಪಾಯಿ", 120),  # the minutes are not the price
        ("15 minutes, Rs 150", 150),
        ("5 km 100 rupees", 100),
        ("30 ರೂಪಾಯಿ ಆಗುತ್ತೆ ಮೇಡಂ.", 30),
    ],
)
def test_parse_amount(text, amount):
    assert parse_amount(text) == amount


@pytest.mark.parametrize(
    "text",
    [
        "",
        "no number here",
        "दो सौ",  # number words are not understood yet
        "two hundred",
        "5",  # too small to be a fare
        "100000",  # too big
        "126 or 200",  # two believable amounts: ambiguous, ask again
        "ಇನ್ನೂ 10 ನಿಮಿಷ ಆಗುತ್ತೆ ಮೇಡಂ.",  # "10 more minutes": a live test locked the fare at Rs 10 on this
        "ಇನ್ನೂ 30 ನಿಮಿಷ ಆಗುತ್ತೆ",
        "it will take 25 minutes",
        "about 40 min",
        "2 hours",
        "it is 12 km away",
        "ಹತ್ತು ಕಿಲೋಮೀಟರ್ 20 ಕಿ.ಮೀ",
        "10 मिनट लगेंगे",
        "20 घंटे",
        "15",  # below the lowest believable fare
    ],
)
def test_parse_amount_gives_up_instead_of_guessing(text):
    assert parse_amount(text) is None
