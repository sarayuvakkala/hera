"""A number plate said out loud, turned into text: "K A zero five A B one two three four" -> KA05AB1234.

The speech-to-text writes a spoken plate in many ways: "KA 05 AB 1234", "के ए शून्य पाँच ए बी एक दो तीन चार",
"KA zero five AB double two three four". This reads all of them: letters (Latin, or Devanagari letter names),
digits (as digits, or English / Hindi number words) and "double" / "triple". The result is only a suggestion:
the app reads it back to her ("KA 05 AB 1234, sahi hai?") before anything starts.

Nothing here logs or stores what she said.
"""

from __future__ import annotations

import re
import unicodedata

# State and union-territory codes of Indian plates. A plate must start with one of them.
STATE_CODES = frozenset(
    "AN AP AR AS BR CG CH DD DL DN GA GJ HR HP JH JK KA KL LA LD MH ML MN MP MZ NL OD OR PB PY RJ SK TN TR TS UK UP WB".split()
)

# 2 letters, the district (01-99, never 00), 0-3 letters (the series), 1-4 digits (the number).
PLATE_RE = re.compile(r"([A-Z]{2})(0[1-9]|[1-9]\d?)([A-Z]{0,3})(\d{1,4})")

_DIGIT_WORDS = {
    # English
    "zero": "0", "oh": "0", "one": "1", "two": "2", "three": "3", "four": "4", "five": "5", "six": "6",
    "seven": "7", "eight": "8", "nine": "9",
    # Hindi, in Devanagari
    "शून्य": "0", "ज़ीरो": "0", "जीरो": "0", "ज़ीरों": "0", "एक": "1", "दो": "2", "तीन": "3", "चार": "4", "पांच": "5",
    "पाँच": "5", "पाच": "5",
    # English numbers as Hindi speakers say them, in Devanagari
    "वन": "1", "टू": "2", "थ्री": "3", "फोर": "4", "फाइव": "5", "सिक्स": "6", "सेवन": "7", "एट": "8", "नाइन": "9", "छह": "6", "छः": "6", "छे": "6", "छ": "6", "सात": "7", "आठ": "8", "नौ": "9", "नो": "9",
    # Hindi, written in Latin letters
    "shunya": "0", "ek": "1", "do": "2", "teen": "3", "char": "4", "chaar": "4", "panch": "5", "paanch": "5",
    "chhe": "6", "chhah": "6", "cheh": "6", "chah": "6", "saat": "7", "sat": "7", "aath": "8", "ath": "8", "nau": "9",
}
_DEV_DIGITS = str.maketrans("०१२३४५६७८९", "0123456789")
_REPEAT_WORDS = {"double": 2, "डबल": 2, "triple": 3, "ट्रिपल": 3}

# Letter names as they are said in Hindi and written in Devanagari.
_DEV_LETTERS = {
    "ए": "A", "बी": "B", "सी": "C", "डी": "D", "ई": "E", "एफ": "F", "जी": "G", "एच": "H", "आई": "I", "जे": "J",
    "के": "K", "एल": "L", "एम": "M", "एन": "N", "ओ": "O", "पी": "P", "क्यू": "Q", "आर": "R", "एस": "S", "टी": "T",
    "यू": "U", "वी": "V", "डब्ल्यू": "W", "डब्लू": "W", "एक्स": "X", "वाई": "Y", "जेड": "Z", "ज़ेड": "Z", "ज़ी": "Z",
}
# Longest first, so "क्यू" is not read as "क" + "्यू" and "एम" not as "ए" + "म".
_DEV_SORTED = sorted(_DEV_LETTERS, key=len, reverse=True)


def _split_devanagari(token: str) -> list[str] | None:
    """"केए" -> ["K", "A"]; None if the token is not made only of letter names."""
    out: list[str] = []
    i = 0
    while i < len(token):
        for name in _DEV_SORTED:
            if token.startswith(name, i):
                out.append(_DEV_LETTERS[name])
                i += len(name)
                break
        else:
            return None
    return out or None


def _symbols(text: str) -> list[str]:
    """One character (a letter or a digit) per spoken symbol, in order."""
    text = unicodedata.normalize("NFC", text).lower().translate(_DEV_DIGITS)
    # Words are split on anything that is not a letter, digit or part of a Devanagari word (matras are not \w).
    tokens = [t for t in re.split(r"[^\w\u0900-\u0963\u0966-\u097F]+", text) if t]
    out: list[str] = []
    repeat = 1
    for token in tokens:
        if token in _REPEAT_WORDS:
            repeat = _REPEAT_WORDS[token]
            continue
        if token in _DIGIT_WORDS:
            symbols = [_DIGIT_WORDS[token]]
        elif re.fullmatch(r"[0-9a-z]+", token):  # "ka05ab1234", "ka", "05", "a"
            symbols = list(token.upper())
        else:
            symbols = _split_devanagari(token) or []
        if symbols:
            out.extend(symbols * repeat if len(symbols) == 1 else symbols)
            repeat = 1
    return out


def plate_from_speech(text: str) -> str | None:
    """"KA05AB1234" from what she said, or None if no plate-shaped number can be made of it."""
    joined = "".join(_symbols(text))
    for start in range(len(joined)):  # a stray letter in front must not hide the plate
        match = PLATE_RE.match(joined, start)
        if match and match.group(1) in STATE_CODES:
            state, district, series, number = match.groups()
            return f"{state}{district.zfill(2)}{series}{number}"
    return None
