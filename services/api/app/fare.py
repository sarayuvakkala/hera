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

MIN_PLAUSIBLE_FARE = 20  # no auto ride costs less; "10 minutes" must never become a price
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


# A number followed by one of these is a time or a distance, not a price: "10 minutes", "5 km".
_UNIT_WORDS = frozenset("min mins minute minutes hr hrs hour hours km kms kilometer kilometers kilometre kilometres sec secs".split())
_UNIT_STEMS = ("ನಿಮಿಷ", "ಗಂಟೆ", "ಕಿಲೋಮೀಟರ್", "ಕಿ.ಮೀ", "ಕಿಮೀ", "मिनट", "घंट", "किलोमीटर", "किमी", "सेकंड")
# Words that say a number is money.
_MONEY_WORDS = frozenset("rs rupee rupees rupaye rupaiye रुपये रुपए रूपये रुपया रु रू ರೂ ರು".split())
_MONEY_STEMS = ("ರೂಪಾಯಿ", "रुप", "रूप", "rupe")
# The words after a number. Not \\w: the vowel signs of Kannada and Devanagari are not word characters.
_NEXT_WORDS = re.compile(r"[^\s\d,;:!?()\[\]/\\|\-–—_'\"।₹]+")


def _is_unit(token: str) -> bool:
    return token in _UNIT_WORDS or token.startswith(_UNIT_STEMS)


def _is_money(token: str) -> bool:
    return token in _MONEY_WORDS or token.startswith(_MONEY_STEMS)


def parse_amount(text: str) -> int | None:
    """The rupee amount in `text`, or None if there isn't exactly one believable amount.

    Reads digits only (ASCII, Devanagari, Kannada). Number words ("दो सौ", "two hundred") are NOT
    understood yet: check how Sarvam's speech-to-text writes numbers before relying on this.
    A number followed by a unit of time or distance ("10 minutes") is not a price. If some numbers are marked
    as rupees and others are not, only the marked ones count. Several different believable amounts
    ("126 or 200") are ambiguous, so None: ask again.
    """
    text = text.translate(_DIGITS)
    found: list[tuple[int, bool]] = []  # (amount, said with a rupee word or sign)
    for match in _NUMBER.finditer(text):
        after = [w.rstrip(".").lower() for w in _NEXT_WORDS.findall(text[match.end() : match.end() + 24])[:2]]
        if after and _is_unit(after[0]):
            continue
        value = int(float(match.group().replace(",", "")))
        if not MIN_PLAUSIBLE_FARE <= value <= MAX_PLAUSIBLE_FARE:
            continue
        before = text[max(0, match.start() - 4) : match.start()].lower()
        marked = "₹" in before or bool(re.search(r"\brs\.?\s*$", before)) or (bool(after) and _is_money(after[0]))
        found.append((value, marked))
    marked_only = {v for v, marked in found if marked}
    amounts = marked_only or {v for v, _ in found}
    return amounts.pop() if len(amounts) == 1 else None
