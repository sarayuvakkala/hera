"""Meter fare, the driver's quote, and reading an amount out of what someone said.

The tariff (₹36 for the first 2 km, ₹18/km after) is in config.py and must be checked against the
current Bengaluru auto tariff before the demo.
"""

from __future__ import annotations

import math
import re
from dataclasses import dataclass
from typing import Literal

from . import config
from .route import Polyline

MIN_PLAUSIBLE_FARE = 10
MAX_PLAUSIBLE_FARE = 5000

# Devanagari and Kannada digits -> ASCII, so "२००" and "೨೦೦" read as 200.
_DIGITS = str.maketrans("०१२३४५६७८९೦೧೨೩೪೫೬೭೮೯", "01234567890123456789")
_NUMBER = re.compile(r"\d+(?:,\d{3})*(?:\.\d+)?")


def meter_fare(distance_km: float) -> int:
    """Whole rupees: the base fare covers the first km, then a rate per km (pro rata), rounded to the rupee."""
    if not isinstance(distance_km, (int, float)) or not math.isfinite(distance_km) or distance_km < 0:
        raise ValueError(f"invalid distance: {distance_km!r}")
    extra_km = max(0.0, distance_km - config.FARE_BASE_KM)
    return math.floor(config.FARE_BASE_RUPEES + config.FARE_PER_KM_RUPEES * extra_km + 0.5)


def route_fare(route: Polyline) -> int:
    return meter_fare(route.length_km)


@dataclass(frozen=True)
class FareDecision:
    state: Literal["quoted", "locked", "disputed"]
    meter: int
    quoted: int | None = None
    agreed: int | None = None  # the amount both sides accepted, once locked


def lock_at_meter(meter: int) -> FareDecision:
    """Both said yes to the meter fare."""
    return FareDecision("locked", meter, None, meter)


def decide_fare(meter: int, quoted: int | None) -> FareDecision:
    """No quote yet -> "quoted" (meter only). Quote at or below the meter -> locked at the lower of the two.
    A higher quote is a dispute: she chooses (accept it, use the meter, or end the ride)."""
    if quoted is None:
        return FareDecision("quoted", meter)
    if quoted <= meter + config.FARE_TOLERANCE_RUPEES:
        return FareDecision("locked", meter, quoted, min(quoted, meter))
    return FareDecision("disputed", meter, quoted)


def parse_amount(text: str) -> int | None:
    """The rupee amount in `text`, or None if there isn't exactly one believable amount.

    Reads digits only (ASCII, Devanagari, Kannada). Number words ("दो सौ", "two hundred") are NOT
    understood yet: check how Sarvam's speech-to-text writes numbers before relying on this.
    Several different believable amounts ("126 or 200") are ambiguous, so None: ask again.
    """
    amounts: set[int] = set()
    for match in _NUMBER.findall(text.translate(_DIGITS)):
        value = int(float(match.replace(",", "")))
        if MIN_PLAUSIBLE_FARE <= value <= MAX_PLAUSIBLE_FARE:
            amounts.add(value)
    return amounts.pop() if len(amounts) == 1 else None
