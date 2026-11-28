"""Fixed critical phrases: human-written Kannada for the sentences that must never be mistranslated.

Machine translation was inconsistent in testing (the same Hindi sentence once came back as "I must
do it" instead of "I need to get off"). Anything safety-critical therefore bypasses translation:
if the rider's words match one of these phrases, we speak the fixed Kannada instead.

!! Every Kannada line below is UNVERIFIED. A native Kannada speaker must check them before the
!! demo. Flip `verified=True` only after that.

Matching rules (see match_fixed_phrase):
  * "contains": the trigger may appear anywhere in the sentence ("please stop here, I need to get off").
  * "whole":    the sentence must be (almost) just the trigger, so "turn left at the temple" is NOT
                reduced to "turn left" and lose its meaning. Longer sentences go to machine translation.
  * exact_only: left and right must match a trigger exactly. बाएं (left) and दाएं (right) differ by one
                character, so fuzzy matching could turn one into the other. Anything else goes to
                machine translation.
  * Exact matches always beat fuzzy ones. If two different phrases score almost the same, we match
    neither and fall back to machine translation rather than guess.
  * A negation (don't, मत, नहीं, ...) blocks every phrase except those that handle it themselves,
    so "don't stop here" can never be turned into "stop here".
"""

from __future__ import annotations

import re
import unicodedata
from dataclasses import dataclass
from typing import Literal

from rapidfuzz import fuzz

CONTAINS_MIN = 90  # fuzzy score needed for a "contains" trigger (exact word match scores 100)
WHOLE_MIN = 90  # fuzzy score needed for a "whole" trigger
MIN_CONTAINS_TRIGGER_CHARS = 4
AMBIGUITY_MARGIN = 8  # two different phrases this close (and neither exact) => match neither

_PUNCTUATION = "!\"#$%&'()*+,-./:;<=>?@[\\]^_`{|}~।॥…–—“”‘’"
_STRIP = str.maketrans("", "", _PUNCTUATION)  # not \w-based: Devanagari vowel signs must survive

NEGATION_TOKENS = frozenset(
    {"dont", "not", "never", "no", "मत", "नहीं", "नही", "nahi", "nahin", "mat"}
)


@dataclass(frozen=True)
class FixedPhrase:
    key: str
    meaning_en: str
    kannada: str
    triggers: tuple[str, ...]
    match: Literal["contains", "whole"]
    critical: bool = True
    allows_negation: bool = False
    exact_only: bool = False  # "whole" phrases only: no fuzzy matching (used for left and right)
    verified: bool = False  # set True only after a native Kannada speaker has checked `kannada`


def normalize(text: str) -> str:
    """Lowercase, drop punctuation (keeping Devanagari signs) and collapse spaces.

    Chandrabindu (बाएँ) and anusvara (बाएं) are two spellings of the same sound, so both become anusvara.
    """
    # One spelling of composed letters (ड़ as one character or as ड + a dot), so typed and heard text compare equal.
    text = unicodedata.normalize("NFC", text)
    return " ".join(text.lower().replace("ँ", "ं").translate(_STRIP).split())


def fold(text: str) -> str:
    """`normalize`, and also without the nukta dot, so सफ़र = सफर, ख़त्म = खत्म, साड़ी = साडी. For comparing, never for showing.

    Keyboards and speech-to-text disagree about the dot; a phrase must not fail because of it.
    """
    return normalize(unicodedata.normalize("NFC", unicodedata.normalize("NFD", text).replace("\u093c", "")))


# Order is priority: the first phrase that matches wins, so the more specific one goes first.
PHRASES: tuple[FixedPhrase, ...] = (
    FixedPhrase(
        key="dont_stop",
        meaning_en="Don't stop anywhere",
        kannada="ಎಲ್ಲಿಯೂ ನಿಲ್ಲಿಸಬೇಡಿ.",
        triggers=(
            "don't stop", "do not stop", "dont stop",
            "मत रुको", "मत रुकिए", "मत रोको", "मत रोकिए",
            "रुकना मत", "रुकिए मत", "रोको मत", "रोकिए मत",
            "ruko mat", "mat ruko", "roko mat", "mat roko", "rukiye mat",
        ),
        match="contains",
        allows_negation=True,
    ),
    FixedPhrase(
        key="get_off",
        meaning_en="Stop here, I need to get off",
        kannada="ಇಲ್ಲಿ ನಿಲ್ಲಿಸಿ, ನಾನು ಇಳಿಯಬೇಕು.",
        triggers=(
            "get off", "need to get off", "want to get off", "let me off", "drop me here",
            "उतरना है", "उतरना", "उतरूंगी", "उतरूँगी", "उतार दो", "उतार दीजिए",
            "utarna hai", "utarna", "utrungi", "utar do",
        ),
        match="contains",
    ),
    FixedPhrase(
        key="stop_here",
        meaning_en="Stop here",
        kannada="ಇಲ್ಲಿ ನಿಲ್ಲಿಸಿ.",
        triggers=(
            "stop here", "stop the auto", "stop the vehicle", "pull over",
            "यहाँ रोको", "यहां रोको", "यहाँ रोकिए", "यहां रोकिए",
            "यहाँ रोक दीजिए", "यहां रोक दीजिए", "यहाँ रुकिए", "यहां रुकिए", "यहाँ रुको", "यहां रुको",
            "yahan roko", "yaha roko", "yahan rukiye", "yahan ruko",
        ),
        match="contains",
    ),
    FixedPhrase(
        key="stop",
        meaning_en="Stop",
        kannada="ನಿಲ್ಲಿಸಿ.",
        triggers=("stop", "रोको", "रोकिए", "रुको", "रुकिए", "roko", "ruko", "rukiye"),
        match="whole",
    ),
    FixedPhrase(
        key="wrong_way",
        meaning_en="This is the wrong way, please take the main road",
        kannada="ಇದು ತಪ್ಪು ದಾರಿ, ದಯವಿಟ್ಟು ಮುಖ್ಯ ರಸ್ತೆಯಲ್ಲಿ ಹೋಗಿ.",
        triggers=(
            "wrong way", "wrong route", "wrong road",
            "गलत रास्ता", "गलत रास्ते", "गलत रोड", "रास्ता गलत",
            "galat raasta", "galat rasta", "galat road",
        ),
        match="contains",
    ),
    FixedPhrase(
        key="meter_on",
        meaning_en="Please use the meter",
        kannada="ದಯವಿಟ್ಟು ಮೀಟರ್ ಹಾಕಿ.",
        triggers=(
            "meter on", "turn on the meter", "put the meter", "use the meter", "by the meter",
            "meter se", "मीटर से", "मीटर चालू", "मीटर लगाओ", "मीटर लगाइए", "मीटर डालो", "मीटर डालिए",
            "meter lagao", "meter chalu",
        ),
        match="contains",
    ),
    FixedPhrase(
        key="how_much",
        meaning_en="How much will it be?",
        kannada="ಎಷ್ಟು ಆಗುತ್ತದೆ?",
        triggers=(
            "how much", "how much will it be", "how much is it",
            "कितना होगा", "कितना लगेगा", "कितने पैसे", "कितना हुआ", "कितना हो गया",
            "kitna hoga", "kitna lagega", "kitne paise",
        ),
        match="whole",
        critical=False,
    ),
    FixedPhrase(
        key="left",
        meaning_en="Turn left",
        kannada="ಎಡಕ್ಕೆ ತಿರುಗಿ.",
        triggers=(
            "turn left", "take a left", "go left",
            "बाएं", "बायें", "बाएँ", "बाएं मुड़ो", "बाएं मुड़िए", "बाईं तरफ",
            "baye", "baayen", "left lo", "left le lo",
        ),
        match="whole",
        critical=False,
        exact_only=True,
    ),
    FixedPhrase(
        key="right",
        meaning_en="Turn right",
        kannada="ಬಲಕ್ಕೆ ತಿರುಗಿ.",
        triggers=(
            "turn right", "take a right", "go right",
            "दाएं", "दायें", "दाएँ", "दाएं मुड़ो", "दाएं मुड़िए", "दाईं तरफ",
            "daye", "daayen", "right lo", "right le lo",
        ),
        match="whole",
        critical=False,
        exact_only=True,
    ),
    FixedPhrase(
        key="straight",
        meaning_en="Go straight",
        kannada="ನೇರವಾಗಿ ಹೋಗಿ.",
        triggers=(
            "go straight", "straight", "straight ahead", "keep going straight",
            "सीधे", "सीधा", "सीधे चलो", "सीधे चलिए", "seedha", "sidhe chalo", "seedha chalo",
        ),
        match="whole",
        critical=False,
    ),
    FixedPhrase(
        key="slow_down",
        meaning_en="Please go slowly",
        kannada="ದಯವಿಟ್ಟು ನಿಧಾನವಾಗಿ ಹೋಗಿ.",
        triggers=(
            "slow down", "go slow", "slowly please",
            "धीरे चलो", "धीरे चलिए", "धीरे चलाओ", "धीमे चलिए",
            "dheere chalo", "slow chalo",
        ),
        match="contains",
        critical=False,
    ),
)

# Fixed lines Hera itself speaks. Also unverified Kannada: check with a native speaker.
SYSTEM_LINES: dict[str, dict[str, str]] = {
    "boarding": {
        "kn-IN": "ನಮಸ್ಕಾರ, ಈ ಪ್ರಯಾಣವನ್ನು ಕುಟುಂಬದೊಂದಿಗೆ ಹಂಚಿಕೊಳ್ಳಲಾಗಿದೆ, ಲೈವ್ ಟ್ರ್ಯಾಕ್ ಆಗುತ್ತದೆ.",
        "hi-IN": "राइड शुरू हो गई है। ट्रिप परिवार के साथ शेयर कर दी गई है।",
    },
    # Said when the place she named could not be found on the map. She is asked to say it again.
    "destination_unclear": {
        "hi-IN": "मुझे यह जगह नहीं मिली। कृपया जगह का नाम फिर से बताइए।",
        "en-IN": "I could not find that place. Please say the place name again.",
    },
    # Said when she answers "no" to a fare quoted for a place found on the map: the place was probably wrong.
    "destination_again": {
        "hi-IN": "ठीक है। कृपया जगह का नाम फिर से बताइए।",
        "en-IN": "Okay. Please say the place name again.",
    },
    # The long-stop check-in. It says what happened: a stop, not a changed route.
    "long_stop_rider": {
        "hi-IN": "ऑटो काफ़ी देर से रुका है। सब ठीक है?",
        "en-IN": "The auto has been stopped for a long time. Are you okay?",
    },
    "long_stop_driver": {
        "kn-IN": "ಯಾಕೆ ನಿಲ್ಲಿಸಿದ್ದೀರಿ? ದಯವಿಟ್ಟು ಮುಂದೆ ಹೋಗಿ.",
    },
    "route_check_driver": {
        "kn-IN": "ದಾರಿ ಬದಲಾಗಿದೆ, ದಯವಿಟ್ಟು ಮುಖ್ಯ ರಸ್ತೆಗೆ ಬನ್ನಿ.",
    },
    "route_check_rider": {
        "hi-IN": "रास्ता बदल गया है। सब ठीक है?",
        "en-IN": "The route has changed. Are you okay?",
    },
}


# Lines with a blank to fill in. Same warning as above: all Kannada and Hindi here is UNVERIFIED.
TEMPLATES: dict[str, dict[str, str]] = {
    "fare_quote": {
        "hi-IN": "मीटर से किराया लगभग ₹{meter} होगा। ठीक है?",
        "en-IN": "The meter fare will be about ₹{meter}. Is that okay?",
        "kn-IN": "ಮೀಟರ್ ಪ್ರಕಾರ ಬಾಡಿಗೆ ಸುಮಾರು ₹{meter} ಆಗುತ್ತದೆ. ಸರಿಯೇ?",
    },
    # The quote when the destination was found on the map: the place is read back so a mishearing is caught.
    "fare_quote_place": {
        "hi-IN": "{place}, लगभग {km} किलोमीटर। मीटर से किराया लगभग ₹{meter} होगा। ठीक है?",
        "en-IN": "{place}, about {km} km. The meter fare will be about ₹{meter}. Is that okay?",
    },
    "fare_dispute_rider": {
        "hi-IN": "ड्राइवर ₹{quoted} मांग रहे हैं, मीटर का किराया ₹{meter} है। मीटर से चलें, या ₹{quoted} मान लें?",
        "en-IN": "The driver is asking ₹{quoted}. The meter fare is ₹{meter}. Use the meter, or accept ₹{quoted}?",
    },
    "fare_dispute_driver": {
        "kn-IN": "ಮೀಟರ್ ಬಾಡಿಗೆ ₹{meter}. ದಯವಿಟ್ಟು ಮೀಟರ್ ಪ್ರಕಾರ ಹೋಗಿ.",
    },
    "ride_ended": {
        "hi-IN": "सवारी पूरी हुई। किराया ₹{amount}।",
        "en-IN": "The ride is over. The fare is ₹{amount}.",
        "kn-IN": "ಸವಾರಿ ಮುಗಿದಿದೆ. ಬಾಡಿಗೆ ₹{amount}.",
    },
    "ride_ended_plain": {
        "hi-IN": "सवारी पूरी हुई।",
        "en-IN": "The ride is over.",
        "kn-IN": "ಸವಾರಿ ಮುಗಿದಿದೆ.",
    },
    # The simulated 112 message. It goes to the dispatcher channel, never out loud in the auto.
    "emergency_112": {
        "en-IN": "Automated alert from Hera on behalf of {name}. A woman is in danger in auto {plate}. "
        "Last known location: {location}. She speaks {language}.",
        "hi-IN": "हेरा की ओर से स्वचालित अलर्ट, {name} की ओर से। एक महिला ऑटो {plate} में खतरे में है। "
        "आखिरी ज्ञात स्थान: {location}। वह {language} बोलती है।",
        "kn-IN": "ಹೆರಾ ಕಡೆಯಿಂದ ಸ್ವಯಂಚಾಲಿತ ಎಚ್ಚರಿಕೆ, {name} ಪರವಾಗಿ. ಆಟೋ {plate} ನಲ್ಲಿ ಒಬ್ಬ ಮಹಿಳೆ ಅಪಾಯದಲ್ಲಿದ್ದಾರೆ. "
        "ಕೊನೆಯ ತಿಳಿದ ಸ್ಥಳ: {location}. ಅವರು {language} ಮಾತನಾಡುತ್ತಾರೆ.",
    },
}
LANGUAGE_NAMES = {  # "she speaks ...", written in the language of the message
    "en-IN": {"hi-IN": "Hindi", "en-IN": "English", "kn-IN": "Kannada"},
    "hi-IN": {"hi-IN": "हिंदी", "en-IN": "अंग्रेज़ी", "kn-IN": "कन्नड़"},
    "kn-IN": {"hi-IN": "ಹಿಂದಿ", "en-IN": "ಇಂಗ್ಲಿಷ್", "kn-IN": "ಕನ್ನಡ"},
}
UNNAMED_RIDER = {"en-IN": "a passenger", "hi-IN": "एक यात्री", "kn-IN": "ಪ್ರಯಾಣಿಕರು"}
_LOCATION_WORDS = {
    "en-IN": ("latitude", "longitude", "not available"),
    "hi-IN": ("अक्षांश", "देशांतर", "उपलब्ध नहीं"),
    "kn-IN": ("ಅಕ್ಷಾಂಶ", "ರೇಖಾಂಶ", "ಲಭ್ಯವಿಲ್ಲ"),
}


def render(key: str, lang: str, **values: object) -> str:
    return TEMPLATES[key][lang].format(**values)


def spoken_plate(plate: str) -> str:
    """KA05AB1234 -> "KA 05 AB 1234", so it is read out in groups."""
    return " ".join(re.findall(r"[A-Za-z]+|\d+", plate)) or plate


def spoken_location(location: tuple[float, float] | None, lang: str) -> str:
    lat_word, lng_word, unknown = _LOCATION_WORDS[lang]
    if location is None:
        return unknown
    return f"{lat_word} {location[0]:.4f}, {lng_word} {location[1]:.4f}"


def _tokens(norm: str) -> set[str]:
    return set(norm.split())


def has_negation(norm: str) -> bool:
    return bool(_tokens(norm) & NEGATION_TOKENS)


_NORMALIZED_TRIGGERS: dict[str, tuple[str, ...]] = {
    p.key: tuple(normalize(t) for t in p.triggers) for p in PHRASES
}


def _score(phrase: FixedPhrase, trigger: str, norm: str) -> float:
    """100 for an exact match; otherwise a fuzzy score (0 if this phrase doesn't allow fuzzy)."""
    if phrase.match == "contains":
        if len(trigger) < MIN_CONTAINS_TRIGGER_CHARS:
            return 0
        if f" {trigger} " in f" {norm} ":
            return 100
        # If the sentence is shorter than the trigger, "contained in" would be backwards
        # ("stop" is inside "stop here"), so compare the whole strings instead.
        if len(norm) >= len(trigger):
            return fuzz.partial_ratio(trigger, norm)
        return fuzz.ratio(trigger, norm)
    if norm == trigger:
        return 100
    return 0 if phrase.exact_only else fuzz.ratio(trigger, norm)


def match_fixed_phrase(text: str) -> FixedPhrase | None:
    """Return the fixed phrase that covers `text`, or None to fall back to machine translation."""
    norm = normalize(text)
    if not norm:
        return None
    negated = has_negation(norm)

    scored: list[tuple[float, int, FixedPhrase]] = []
    for index, phrase in enumerate(PHRASES):
        if negated and not phrase.allows_negation:
            continue
        best = max(_score(phrase, t, norm) for t in _NORMALIZED_TRIGGERS[phrase.key])
        threshold = CONTAINS_MIN if phrase.match == "contains" else WHOLE_MIN
        if best >= threshold:
            scored.append((best, index, phrase))
    if not scored:
        return None

    exact = [s for s in scored if s[0] == 100]
    if exact:
        # Several exact matches: the earlier phrase is more specific ("get off" beats "stop here").
        return min(exact, key=lambda s: s[1])[2]

    scored.sort(key=lambda s: (-s[0], s[1]))
    top = scored[0]
    if any(
        other[2].key != top[2].key and top[0] - other[0] < AMBIGUITY_MARGIN for other in scored[1:]
    ):
        return None  # two phrases look about equally likely: don't guess
    return top[2]
