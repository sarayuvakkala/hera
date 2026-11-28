"""Is this sentence her telling the driver where to go? Only then does Hera quote the fare.

The first thing she says used to be taken as the destination, so "Bhaiya, how long will it take?" got the answer
"the meter fare is about 126 rupees, OK?". A question, a price remark or a route instruction is not a destination.
This is a rule of thumb, not understanding: it only has to avoid the obvious mistakes, because when it says "no" the
sentence is still translated and spoken, and the next sentence gets its turn.
"""

from __future__ import annotations

import re

from .phrases import normalize

# Words that make a sentence a QUESTION or a remark about time or money, in Hindi (Devanagari and Latin) and English.
_QUESTION = (
    "कितना", "कितनी", "कितने", "कब", "क्या", "कैसे", "क्यों", "कौन", "कहां", "कहाँ",
    "kitna", "kitni", "kitne", "kab", "kya", "kaise", "kyun", "kyon", "kaun", "kahan",
    "how", "what", "when", "why", "which", "where", "who",
    "टाइम", "समय", "देर", "मिनट", "घंटा", "घंटे", "time", "long", "minutes", "minute", "hours", "hour", "late",
    "लगेगा", "लगेगी", "लगेंगे", "lagega", "lagegi", "lagenge",
)
_MONEY = (
    "मीटर", "पैसे", "पैसा", "किराया", "रुपये", "रुपया", "रूपये", "भाड़ा", "फेयर",
    "meter", "paise", "paisa", "kiraya", "rupees", "rupee", "rs", "fare", "charge", "price", "cost", "₹",
)
# Route instructions ("go by the main road", "turn left", "slow down"): about the way, not the place.
_ROUTE = (
    "रास्ता", "रास्ते", "दाएं", "बाएं", "दायें", "बायें", "सीधे", "मुड़ो", "मुड़ना", "मुड़िए", "रोको", "रुको", "रुकिए", "धीरे", "तेज",
    "से चलिए", "से चलो", "से चलें", "से चलना", "se chaliye", "se chalo", "se chalna", "raasta", "rasta",
    "left", "right", "straight", "slow", "stop", "turn", "via", "main road se",
)
# "I want to go to ..." style markers: they win over a question word ("Koramangala jaana hai, kitna lagega?").
_GO = (
    "जाना", "जाऊंगी", "जाऊँगी", "जाएंगे", "चलो", "चलना", "छोड़", "पहुंचाओ", "पहुँचाओ",
    "jaana", "jana", "jaungi", "chalo", "chalna", "chhod", "pahuncha", "drop", "take me", "go to", "reach",
)
_GREETING = {"नमस्ते", "नमस्कार", "भैया", "भाई", "अंकल", "namaste", "namaskar", "bhaiya", "bhai", "uncle", "hello", "hi", "sir"}


def _has(words: list[str], text: str, options: tuple[str, ...]) -> bool:
    for option in options:
        if " " in option:
            if option in text:
                return True
        elif option in words:
            return True
    return False


def could_be_destination(text: str) -> bool:
    raw = text.strip()
    norm = normalize(raw)
    words = norm.split()
    if not words or all(w in _GREETING for w in words):
        return False
    if _has(words, norm, _MONEY):
        return False  # a remark about the meter or the price is not a place
    if _has(words, norm, _ROUTE):
        return False
    if _has(words, norm, _GO) and not re.search(r"(मीटर|meter|पैसे|paise|किराया|fare)", norm):
        return True  # "Indiranagar metro jaana hai", even with a question tacked on
    if "?" in raw or "？" in raw or "؟" in raw or _has(words, norm, _QUESTION):
        return False
    return True
