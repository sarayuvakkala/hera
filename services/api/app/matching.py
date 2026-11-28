"""Matching what she says: her wake phrase, her secret safe phrase, "Hera help" / "Hera cancel",
yes/no answers, and the checks on the phrases she records during setup.

Text only. Her VOICE is checked separately (speaker verification); the ride logic combines the two:
a wake phrase needs her voice, the safe phrase accepts a looser voice match, and "Hera cancel"
needs a strict one so the driver can never cancel an alert.

How a phrase matches
  * Her phrase is stored as the speech-to-text output of her own recordings. Later speech can come
    back in Devanagari or in English letters, so words are compared by a rough "sound key"
    (consonants only, see phonetic_key). "मिनट" and "minute" both become "mnt".
  * At least PHRASE_MATCH_MIN percent of the phrase's words must be heard, IN ORDER, within a short
    window. So extra words around it are fine ("arre <phrase> tum chinta mat karna"), but a single
    word of it ("Amma") or the words scattered through a long sentence never match. That matters:
    a false match on the safe phrase would raise a silent alarm.
  * Kannada script is matched exactly (no sound key); the Kannada yes/no words are listed in full.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Literal, Sequence

from rapidfuzz import fuzz

from . import config
from .phrases import fold, normalize

# --- Sound key --------------------------------------------------------------
_DEV_CONSONANTS = {
    "क": "k", "ख": "kh", "ग": "g", "घ": "gh", "ङ": "n",
    "च": "ch", "छ": "chh", "ज": "j", "झ": "jh", "ञ": "n",
    "ट": "t", "ठ": "th", "ड": "d", "ढ": "dh", "ण": "n",
    "त": "t", "थ": "th", "द": "d", "ध": "dh", "न": "n",
    "प": "p", "फ": "ph", "ब": "b", "भ": "bh", "म": "m",
    "य": "y", "र": "r", "ल": "l", "व": "v", "श": "sh", "ष": "sh", "स": "s", "ह": "h",
}
_DEV_NUKTA = {"क": "k", "ख": "kh", "ग": "g", "ज": "z", "ड": "r", "ढ": "rh", "फ": "f", "य": "y"}
_NUKTA = "़"


def phonetic_key(word: str) -> str:
    """A rough sound key: consonants only, so Devanagari and English spellings of a word agree.

    Vowels are dropped (spellings vary too much), aspirates fold (kh -> k, sh -> s), doubled letters
    collapse, and c reads as k or s. Kannada and other scripts have no key (empty): they match exactly.
    It is deliberately loose; the in-order and window rules in phrase_score keep that safe.
    """
    letters: list[str] = []
    chars = list(word)
    i = 0
    while i < len(chars):
        c = chars[i]
        if c in _DEV_CONSONANTS:
            base = _DEV_CONSONANTS[c]
            if i + 1 < len(chars) and chars[i + 1] == _NUKTA:
                base = _DEV_NUKTA.get(c, base)
                i += 1
            letters.append(base)
        elif c in "ंँ":  # anusvara and chandrabindu: the nasal sound
            letters.append("n")
        elif c == "ः":
            letters.append("h")
        elif c.isascii() and (c.isalpha() or c.isdigit()):
            letters.append(c.lower())
        i += 1
    s = "".join(letters)
    s = s.replace("w", "v").replace("z", "j").replace("q", "k").replace("x", "ks")
    s = re.sub(r"c(?=[eiy])", "s", s)  # "cancel": c before e/i/y sounds like s ...
    s = re.sub(r"c(?!h)", "k", s)  # ... otherwise like k (but keep "ch")
    s = re.sub(r"[aeiou]", "", s)
    while True:  # aspirates: kh gh ch th ph sh (and chh) lose their h
        folded = re.sub(r"(?<=[bcdgjkpst])h", "", s)
        if folded == s:
            break
        s = folded
    return re.sub(r"(.)\1+", r"\1", s)


def same_word(a: str, b: str) -> bool:
    if a == b:
        return True
    ka, kb = phonetic_key(a), phonetic_key(b)
    if not ka or not kb:
        return False  # no sound key (e.g. Kannada script): only an exact match counts
    if ka == kb:
        return True
    return len(ka) >= 3 and len(kb) >= 3 and fuzz.ratio(ka, kb) >= config.WORD_MATCH_MIN


def _words(text: str) -> list[str]:
    return fold(text).split()  # without the nukta dot: सफ़र and सफर are the same word


def _lcs_len(phrase: list[str], heard: list[str]) -> int:
    """Longest run of the phrase's words that appear in the same order in `heard`."""
    prev = [0] * (len(heard) + 1)
    for p in phrase:
        cur = [0]
        for j, h in enumerate(heard, 1):
            cur.append(prev[j - 1] + 1 if same_word(p, h) else max(prev[j], cur[j - 1]))
        prev = cur
    return prev[-1]


def phrase_score(utterance: str, phrase: str) -> float:
    """0-100: the share of the phrase's words found in the utterance, in order, within a short window."""
    p, u = _words(phrase), _words(utterance)
    if not p or not u:
        return 0.0
    window = len(p) + config.PHRASE_SPAN_SLACK
    best = 0
    for start in range(max(1, len(u) - window + 1)):
        best = max(best, _lcs_len(p, u[start : start + window]))
        if best == len(p):
            break
    return 100.0 * best / len(p)


def _skeleton(words: Sequence[str]) -> str:
    """The consonants of all the words run together: spelling, script and where the spaces fall do not matter."""
    return "".join(phonetic_key(w) for w in words)


def sound_score(utterance: str, phrase: str) -> float:
    """0-100: how much the consonant skeleton of the phrase resembles the best stretch of the utterance.

    Real speech is misheard word by word ("Amma main" as "Mom and", "start hui" as "starthui"), which the
    word-by-word phrase_score punishes hard on a short phrase. The skeleton of the whole phrase barely moves.
    Phrases with no sound key (Kannada script) and very short skeletons never score here.
    """
    words, heard = _words(phrase), _words(utterance)
    target = _skeleton(words)
    if len(target) < config.SOUND_MIN_LETTERS or not heard:
        return 0.0
    best = 0.0
    for size in range(max(1, len(words) - 1), len(words) + 3):
        for start in range(max(1, len(heard) - size + 1)):
            chunk = _skeleton(heard[start : start + size])
            if chunk:
                best = max(best, fuzz.ratio(target, chunk))
    return best


def matches_phrase(utterance: str, phrase: str, minimum: float = config.PHRASE_MATCH_MIN) -> bool:
    if len(_words(phrase)) < config.PHRASE_MIN_WORDS:
        return False  # too short to be a safe trigger: refuse to match rather than fire on a word
    return phrase_score(utterance, phrase) >= minimum or sound_score(utterance, phrase) >= config.SOUND_MATCH_MIN


# --- "Hera help" / "Hera cancel" --------------------------------------------
Command = Literal["help", "cancel"]

_HELP_WORDS = ("help", "हेल्प", "मदद", "madad", "bachao", "बचाओ", "sahayata", "सहायता", "ಸಹಾಯ")
_CANCEL_WORDS = ("cancel", "कैंसल", "कैन्सल", "रद्द", "radd", "ಕ್ಯಾನ್ಸಲ್", "ರದ್ದು")
_HERA_KEY = phonetic_key("hera")  # also matches हेरा, हीरा, heera, hira, hara ...
_HELP_KEYS = {phonetic_key(w) for w in _HELP_WORDS} - {""}
_CANCEL_KEYS = {phonetic_key(w) for w in _CANCEL_WORDS} - {""}
_HELP_EXACT = {normalize(w) for w in _HELP_WORDS}
_CANCEL_EXACT = {normalize(w) for w in _CANCEL_WORDS}
_NEGATIONS = frozenset({"dont", "not", "never", "no", "मत", "नहीं", "नही", "nahi", "nahin", "mat"})


def _is_hera(token: str) -> bool:
    return len(token) >= 3 and phonetic_key(token) == _HERA_KEY


def _is(token: str, exact: set[str], keys: set[str]) -> bool:
    return token in exact or (phonetic_key(token) in keys)


def _scan_commands(text: str) -> tuple[set[str], bool]:
    """Which command words are spoken near "Hera", and whether there is a negation anywhere."""
    tokens = _words(text)
    negated = any(t in _NEGATIONS for t in tokens)
    found: set[str] = set()
    for i, token in enumerate(tokens):
        if not _is_hera(token):
            continue
        # a person in distress may say a few words in between ("Hera, I don't know, help")
        for j in range(max(0, i - 3), min(len(tokens), i + 6)):
            if j == i:
                continue
            if _is(tokens[j], _HELP_EXACT, _HELP_KEYS):
                found.add("help")
            elif _is(tokens[j], _CANCEL_EXACT, _CANCEL_KEYS):
                found.add("cancel")
    return found, negated


def detect_command(text: str) -> Command | None:
    """"Hera help" -> "help"; "Hera cancel" -> "cancel". The word must be spoken within a few words of "Hera".

    "help" wins if both are heard (raising an alert wrongly is better than missing one), and "help"
    ignores negation. "cancel" is blocked by a negation ("Hera, don't cancel") so it can't cancel by mistake.
    """
    found, negated = _scan_commands(text)
    if "help" in found:
        return "help"
    if "cancel" in found and not negated:
        return "cancel"
    return None


def addressed_to_hera(text: str) -> bool:
    """Is she talking TO Hera ("Hera help", "Hera, don't cancel")? Such speech is never translated for
    the driver, even when it is not a command that does anything (like a negated cancel)."""
    return bool(_scan_commands(text)[0])


def check_sos(text: str, safe_phrase: str) -> Literal["help", "safe_phrase"] | None:
    """Is this the silent alarm? Either "Hera help" or her secret safe phrase."""
    if detect_command(text) == "help":
        return "help"
    if matches_phrase(text, safe_phrase):
        return "safe_phrase"
    return None


def is_wake(text: str, wake_phrase: str) -> bool:
    return matches_phrase(text, wake_phrase)


# --- Yes / no ---------------------------------------------------------------
def _norm_set(*words: str) -> frozenset[str]:
    return frozenset(normalize(w) for w in words)


# Yes: Hindi / English / Kannada, in Latin script, Devanagari and Kannada script.
_YES = _norm_set(
    "ha", "haa", "haan", "han", "haanji", "yes", "yeah", "yep", "yup", "ok", "okay", "okey", "sure",
    "correct", "theek", "thik", "sahi", "safe", "ji", "jee", "haudu", "houdu", "sari", "seri",
    "aayitu", "aaytu", "oppige",
    "हां", "हा", "हाँ", "हांजी", "जी", "ठीक", "सही", "ओके", "येस", "यस", "हौदु", "सरी",
    "ಹೌದು", "ಸರಿ", "ಆಯಿತು", "ಒಪ್ಪಿಗೆ", "ಓಕೆ",
)
_NO = _norm_set(
    "no", "nope", "nahi", "nahin", "nahee", "illa", "beda", "galat", "wrong",
    "नहीं", "नही", "नो", "इल्ला", "बेडा", "गलत",
    "ಇಲ್ಲ", "ಬೇಡ", "ತಪ್ಪು",
)
# "theek nahi" / "sari illa" = no. Only these descriptive words are negated by a following "nahi".
_DESCRIPTIVE = _norm_set("theek", "thik", "sahi", "safe", "ok", "okay", "okey", "sari", "seri",
                         "ठीक", "सही", "ओके", "सरी", "ಸರಿ", "ಓಕೆ")
_POST_NEGATORS = _norm_set("nahi", "nahin", "nahee", "illa", "नहीं", "नही", "इल्ला", "ಇಲ್ಲ")
_PRE_NEGATORS = _norm_set("not", "never")  # "not okay"
# Polite extras that may sit around a yes/no without changing it ("haan ji", "yes please", "nahi bhaiya").
_FILLERS = _norm_set(
    "hai", "hain", "ho", "please", "pls", "plz", "ji", "jee", "bhaiya", "bhai", "sir", "madam", "maam", "ma'am",
    "sab", "bilkul", "bas", "thanks", "thank", "you", "it", "is", "fine", "all", "right", "to", "toh", "a",
    "है", "हैं", "जी", "भैया", "भाई", "सर", "मैडम", "प्लीज", "प्लीज़", "सब", "बिल्कुल", "बस",
    "ದಯವಿಟ್ಟು", "ಸರ್", "ಅಣ್ಣ", "ರೀ", "ಮೇಡಂ",
)
_MEANS_YES = tuple(
    normalize(p)
    for p in ("no problem", "no worries", "koi baat nahi", "koi problem nahi", "कोई बात नहीं", "कोई प्रॉब्लम नहीं")
)


def parse_yes_no(text: str, *, strict: bool = False) -> Literal["yes", "no"] | None:
    """The answer to a yes/no question, or None if it isn't clear (ask again, then fail safe).

    Short replies only. "no problem" means yes, "theek nahi" / "not okay" mean no, and a reply with
    both a yes and a no ("haan nahi") is unclear.

    strict=True is for answering a question Hera has just asked: every word must be a yes/no word or a
    polite filler. Otherwise "ಟ್ರಾಫಿಕ್ ಇಲ್ಲ" ("no traffic") would be taken for a "no" to the fare question,
    and "traffic nahi" could even answer "is everything OK?" with a no and raise a false alarm.
    """
    norm = normalize(text)
    tokens = norm.split()
    if not tokens or len(tokens) > config.MAX_YES_NO_WORDS:
        return None
    if any(p in norm for p in _MEANS_YES):
        return "yes"
    if strict:
        known = _YES | _NO | _FILLERS | _PRE_NEGATORS | _POST_NEGATORS
        if any(t not in known for t in tokens):
            return None

    verdicts: list[str] = []
    i = 0
    while i < len(tokens):
        t = tokens[i]
        nxt = tokens[i + 1] if i + 1 < len(tokens) else None
        if t in _PRE_NEGATORS and nxt in _YES:
            verdicts.append("no")
            i += 2
            continue
        if t in _YES:
            if t in _DESCRIPTIVE and nxt in _POST_NEGATORS:
                verdicts.append("no")
                i += 2
                continue
            verdicts.append("yes")
        elif t in _NO:
            verdicts.append("no")
        i += 1
    kinds = set(verdicts)
    if kinds == {"yes"}:
        return "yes"
    if kinds == {"no"}:
        return "no"
    return None


# --- Recording her phrases during setup -------------------------------------
Reason = Literal["too_short", "too_similar", "not_consistent"]

# Sentences people really say in a ride or on a call from one. A safe phrase that is (nearly) one of
# these would raise a silent alarm whenever she says it normally, so setup rejects it.
# This list is small. Grow it with real phrases; the safe phrase must stay distinctive.
EVERYDAY_PHRASES = (
    "main das minute mein pahunch jaungi", "main thodi der mein pahunch jaungi", "main abhi pahunch gayi",
    "main ghar pahunch gayi", "main raste mein hoon", "main aa rahi hoon", "mummy main aa rahi hoon",
    "papa main aa rahi hoon", "main auto mein hoon", "main office se nikal gayi", "ghar pahunch kar phone karungi",
    "main yahin utar jaungi", "traffic bahut hai", "chalo chalte hain", "ride shuru karo bhaiya",
    "mera stop aa gaya", "amma main aa rahi hoon", "khana kha liya", "phone rakhti hoon",
    "I am on my way", "I will be there in ten minutes", "I will reach in ten minutes", "I am reaching home",
    "I will call you back", "call me when you reach", "I am in an auto", "I will reach home soon",
    "stop here please", "please use the meter", "can you drop me at the metro",
    "मैं दस मिनट में पहुंच जाऊंगी", "मैं रास्ते में हूं", "मैं आ रही हूं", "मैं घर पहुंच गई", "मैं ऑटो में हूं",
    "ट्रैफिक बहुत है", "मम्मी मैं आ रही हूं", "मैं थोड़ी देर में पहुंच जाऊंगी",
)


def _too_common(phrase: str) -> bool:
    return any(phrase_score(sentence, phrase) >= config.PHRASE_MATCH_MIN for sentence in EVERYDAY_PHRASES)


Field = Literal["wake", "safe", "end"]

# What she is told. Fixed sentences: they never contain what she said.
MESSAGES = {
    "not_consistent": "Hera heard your three takes of the {field} phrase differently. Record all three again, the same way each time, at a normal speed.",
    "too_short": "Your {field} phrase is too short. Use at least three words.",
    "command": "Your {field} phrase is too close to a Hera command (help, cancel) or to a yes or no. Pick a different one.",
    "everyday": "Your {field} phrase is too much like everyday talk, so it could trigger by accident. Pick a more unusual one.",
    "alike_wake_safe": "Your wake phrase and safe phrase sound too alike. Change one of them.",
    "alike_end_wake": "Your end phrase sounds too much like your wake phrase. Change one of them.",
    "alike_end_safe": "Your end phrase sounds too much like your safe phrase. Change one of them.",
}


@dataclass(frozen=True)
class PhraseValidation:
    accepted: bool
    wake_text: str | None = None
    safe_text: str | None = None
    end_text: str | None = None
    reason: Reason | None = None
    detail: str | None = None  # for logs only
    field: Field | None = None  # which phrase to record again
    cause: str | None = None  # a key of MESSAGES

    @property
    def message(self) -> str | None:
        if self.cause is None:
            return None
        return MESSAGES[self.cause].format(field=self.field or "")


def _fail(reason: Reason, cause: str, field: Field, detail: str) -> PhraseValidation:
    return PhraseValidation(False, reason=reason, detail=detail, field=field, cause=cause)


def _agree(a: str, b: str) -> float:
    """How well two recordings of one phrase agree: by words, or (new) by sound when words were misheard."""
    by_words = min(phrase_score(a, b), phrase_score(b, a))
    by_sound = min(sound_score(a, b), sound_score(b, a))
    return max(by_words, by_sound if by_sound >= config.SOUND_MATCH_MIN else 0.0)


def _canonical(norms: Sequence[str]) -> str:
    """The recording that agrees best with the others (the 'middle' one)."""
    def total(i: int) -> float:
        return sum(_agree(norms[i], norms[j]) for j in range(len(norms)) if j != i)

    return norms[max(range(len(norms)), key=total)]


def _check_one(name: Field, texts: Sequence[str]) -> tuple[str | None, PhraseValidation | None]:
    norms = [normalize(t) for t in texts]
    spoken = [n for n in norms if n]
    if len(norms) != 3 or len(spoken) < 2:
        return None, _fail("not_consistent", "not_consistent", name, f"{name}: fewer than two of the three takes were heard")
    canon = _canonical(spoken) if len(spoken) == 3 else spoken[0]
    if len(canon.split()) < config.PHRASE_MIN_WORDS:
        return None, _fail("too_short", "too_short", name, f"{name}: fewer than {config.PHRASE_MIN_WORDS} words")
    # Two takes that agree are enough: one muffled or cut-off take should not fail her setup.
    agreeing = sum(1 for n in spoken if _agree(n, canon) >= config.PHRASE_MATCH_MIN)
    if agreeing < 2:
        return None, _fail("not_consistent", "not_consistent", name, f"{name}: the takes differ")
    if detect_command(canon) is not None or parse_yes_no(canon) is not None:
        return None, _fail("too_similar", "command", name, f"{name}: clashes with a built-in phrase (Hera help/cancel, yes/no)")
    if _too_common(canon):
        return None, _fail("too_similar", "everyday", name, f"{name}: too much like everyday speech")
    return canon, None


def validate_enrollment(
    wake_texts: Sequence[str], safe_texts: Sequence[str], end_texts: Sequence[str] | None = None
) -> PhraseValidation:
    """Check her three wake-phrase and three safe-phrase recordings (as transcribed by speech-to-text).

    Rejects: fewer than 3 words (too_short), recordings that don't agree (not_consistent), a phrase
    that clashes with "Hera help/cancel", a yes/no word or everyday speech, or a wake phrase and safe
    phrase that are too alike (too_similar). Returns the phrase to store: the recording the other two
    agree with best. `end_texts` is her optional personal end-of-ride phrase (three recordings): it gets the
    same rules and must not be too like her wake phrase or her safe phrase. Without it, ending the ride
    uses the built-in words ("<wake phrase> ride khatam") as before.
    """
    wake, failure = _check_one("wake", wake_texts)
    if failure:
        return failure
    safe, failure = _check_one("safe", safe_texts)
    if failure:
        return failure
    assert wake is not None and safe is not None
    if (
        max(phrase_score(wake, safe), phrase_score(safe, wake)) >= config.ENROLL_TOO_SIMILAR_MIN
        or fuzz.ratio(wake, safe) >= 70
    ):
        return _fail("too_similar", "alike_wake_safe", "safe", "wake and safe phrases are too alike")
    end = None
    if end_texts is not None:
        end, failure = _check_one("end", end_texts)
        if failure:
            return failure
        assert end is not None
        for other_name, other in (("wake", wake), ("safe", safe)):
            if max(phrase_score(end, other), phrase_score(other, end)) >= config.ENROLL_TOO_SIMILAR_MIN or fuzz.ratio(end, other) >= 70:
                return _fail("too_similar", f"alike_end_{other_name}", "end", f"end and {other_name} phrases are too alike")
    return PhraseValidation(True, wake_text=wake, safe_text=safe, end_text=end)
