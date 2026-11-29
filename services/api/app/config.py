"""Single source of truth for thresholds and environment settings.

The similarity values are starting points, not tested numbers. They apply to the
*calibrated* 0-1 speaker score, not to raw cosine similarity (see PRD section 5).
Keep these identical to apps/web/lib/contract.ts.
"""

from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path

# --- Voice match ---------------------------------------------------------
WAKE_SIMILARITY_MIN = 0.75
SAFE_SIMILARITY_MIN = 0.60
CANCEL_SIMILARITY_MIN = 0.80  # "Hera cancel": two words, so even her own voice rarely scores this high (real test: 0.45-0.51)
# Her end-of-ride phrase has its own bar, lower than the wake phrase's: ending a ride is low risk, and a real test
# scored her own 4-word end phrase at 0.50 against the old bar of 0.75. Still above what a stranger's voice scores.
END_SIMILARITY_MIN = 0.60
# Cancel by saying the safe phrase AGAIN while the countdown runs: a long phrase, so her voice scores like it did when
# she raised the alarm (0.71-0.74), and the same bar as raising it (SAFE_SIMILARITY_MIN). Not in the first seconds, so
# one phrase heard twice (the same audio split in two) can never cancel itself.
SOS_CANCEL_MIN_DELAY_SECONDS = 3.0
UNCLEAR_BAND = (0.60, 0.75)
PHRASE_MATCH_MIN = 80  # % of the phrase's words that must be heard, in order (see matching.py)
PHRASE_MIN_WORDS = 3  # her wake and safe phrases must be at least this long
SOUND_MATCH_MIN = 85  # % sound-skeleton similarity that also counts as "the same phrase" (real speech is misheard: "Amma main" / "Mom and")
SOUND_MIN_LETTERS = 6  # a phrase whose consonant skeleton is shorter than this never matches by sound alone
PHRASE_SPAN_SLACK = 2  # the words may be spread over at most (phrase length + this) spoken words
WORD_MATCH_MIN = 85  # fuzzy score for two words to count as the same word
ENROLL_TOO_SIMILAR_MIN = 60  # wake and safe phrases sharing this % of words are "too similar"
MAX_YES_NO_WORDS = 6  # a longer reply is not treated as a yes/no answer

# --- Turn taking ---------------------------------------------------------
TURN_END_SILENCE_MS = 800
MIN_SPEECH_MS = 500
ECHO_MATCH_MIN = 90  # drop utterances that match what Hera just played
ECHO_NOISY_MIN = 62  # ... or, for a sentence of at least ECHO_NOISY_MIN_CHARS, this much alike: the speech-to-text garbles
ECHO_NOISY_MIN_CHARS = 12  # Hera's own voice coming back through a speaker (Kannada echoes were 65-100, real driver replies <= 44)
ECHO_WINDOW_SECONDS = 20  # ... if Hera played it within this long
END_WAKE_MATCH_MIN = 60  # "<wake phrase> ride khatam": the wake phrase only has to be mostly there
TICK_SECONDS = 1.0  # how often the server checks the alarm countdown and question timeouts
RIDE_KEEP_SECONDS = 600  # an ended ride stays available this long, then is forgotten

# --- Route watch ---------------------------------------------------------
DETOUR_DISTANCE_M = 300
DETOUR_SECONDS = 60
LONG_STOP_SECONDS = 180
STOP_RADIUS_M = 30  # GPS jitter inside this radius still counts as standing still
ARRIVED_RADIUS_M = 100  # within this of the route's end the ride has arrived: no more alerts
ALERT_COOLDOWN_SECONDS = 120  # after she says she's OK, stay quiet this long before asking again
ASK_TIMEOUT_SECONDS = 20

# --- Safety --------------------------------------------------------------
SOS_CANCEL_WINDOW_SECONDS = 20
ALERT_INLINE_SECONDS = 1.5  # the alarm waits at most this long for an alert to be delivered; the rest continues in the background
ALERT_LOCATION_INTERVAL_SECONDS = 10  # how often the family's live location pin is updated during an alarm
TELEGRAM_TIMEOUT_SECONDS = 8.0  # per Telegram request
TELEGRAM_LIVE_PERIOD_SECONDS = 3600  # how long the shared live location stays live (Telegram allows 60 to 86400)
CLONE_TIMEOUT_SECONDS = 3
CLONE_MIN_REFERENCE_SECONDS = 3.0  # a shorter reference is not enough to copy a voice: use the neutral voice
CLONE_MAX_REFERENCE_SECONDS = 12.0  # Sarvam allows 15 s; 10-15 s is recommended

# --- Speaker verification (is this voice HERS?) --------------------------------
SPEAKER_MODEL_SOURCE = "speechbrain/spkrec-ecapa-voxceleb"
SPEAKER_MODEL_ID = "ecapa-voxceleb"  # written into her voiceprint: a different model means she must enrol again
SPEAKER_SAMPLE_RATE = 16000
SPEAKER_TIMEOUT_SECONDS = 1.5  # per utterance: slower than this and that utterance falls back to language routing
SPEAKER_ENROLL_TIMEOUT_SECONDS = 20.0  # for her three reading clips together
SPEAKER_MIN_AUDIO_SECONDS = 0.5  # a shorter clip cannot be judged: it falls back to language routing
SPEAKER_ENROLL_MIN_SECONDS = 1.5  # each reading clip must be at least this long
SPEAKER_MAX_INFLIGHT = 3  # if this many are already being worked on, new ones fall back instead of queueing
SPEAKER_MIN_GENUINE = 0.30  # her three clips must match each other at least this well, else she reads again
SPEAKER_MIN_SPREAD = 0.15  # ... and her own voice must beat the other voices by at least this much
SPEAKER_DEFAULT_IMPOSTOR = 0.10  # used if there are no reference voices to compare against
SPEAKER_MODES = ("auto", "off")

# --- Fare (verify against the current Bengaluru tariff) ------------------
FARE_BASE_RUPEES = 36
FARE_BASE_KM = 2
FARE_PER_KM_RUPEES = 18
FARE_TOLERANCE_RUPEES = 0  # a quote above the meter by more than this is a dispute

LONG_STOP_ARM_M = 200  # "stopped for a long time" counts only once the auto has gone this far from where it started
ASK_EXTENSIONS = 1  # a check-in question: if she is speaking (just not answering), wait one more ASK_TIMEOUT_SECONDS


# --- Where she is going (OpenStreetMap, no key; see places.py) -----------
NOMINATIM_URL = "https://nominatim.openstreetmap.org/search"
OSRM_URL = "https://router.project-osrm.org/route/v1/driving"
PLACES_USER_AGENT = "HeraHackathonDemo/1.0"  # the public servers ask for a name for the app: no personal details
PLACES_TIMEOUT_SECONDS = 4.0  # per request
NOMINATIM_MIN_INTERVAL_SECONDS = 1.1  # the public Nominatim server allows one request a second, from everyone using this server
PLACES_TOTAL_SECONDS = 10.0  # all lookups for one destination; slower than this and the demo route is used
PLACES_SEARCH_RADIUS_DEG = 0.4  # looks about 45 km each way around her
PLACES_MAX_KM = 60.0  # a place farther than this is not an auto ride: treat as not found
PLACES_WELL_KNOWN = 0.3  # OpenStreetMap's own importance score: at or above this, the best-known match wins over the nearest
PLACES_MAX_MISSES = 2  # after this many "place not found", the demo route is used instead of asking again


def places_lookup_enabled() -> bool:
    """On unless PLACES_LOOKUP=off (tests and offline demos): then every ride uses the demo route."""
    return os.getenv("PLACES_LOOKUP", "on").strip().lower() != "off"


# --- Languages -----------------------------------------------------------
PASSENGER_LANGUAGES = ("hi-IN", "en-IN")
DRIVER_LANGUAGE = "kn-IN"
SUPPORTED_LANGUAGES = ("hi-IN", "en-IN", "kn-IN")

STT_PROVIDERS = ("sarvam", "wispr", "wispr_then_sarvam")
ALERTS_MODES = ("mock", "telegram")

# --- Sarvam (names confirmed against their docs and a live test on 27 Nov) ---
SARVAM_BASE_URL = "https://api.sarvam.ai"
STT_MODEL = "saaras:v4"
# mayura:v1 was less consistent than sarvam-translate:v1 in our 4-phrase test. Re-check with a
# native Kannada speaker; critical phrases skip translation anyway (see phrases.py).
TRANSLATE_MODEL = "sarvam-translate:v1"
TRANSLATE_MODE = "formal"
# The driver is taken to be a man (the app says "he" everywhere). Without this, Sarvam turns his Kannada into Hindi with
# feminine verbs ("जाऊँगी", "आ रही हूँ"), so he would sound like a woman. Tested live on 29 Nov: "Male" fixes it on
# sarvam-translate:v1 ("जाऊँगा", "आ रहा हूँ"). Only sentences FROM the driver use it.
DRIVER_SPEAKER_GENDER = "Male"
TTS_MODEL = "bulbul:v4-flash"
# Neutral (non-cloned) voices. The hi-IN and kn-IN names worked in a live call; en-IN is from the docs.
NEUTRAL_VOICES = {
    "hi-IN": "simran_hi_assistant",
    "kn-IN": "chetan_kn_conversation",
    "en-IN": "simran_en_customer",
}
# Voices for TRANSLATED sentences: human-sounding "conversation" personas. Chosen by ear on 28 Nov: Hindi = amit (sample
# hi_C), Kannada = chetan (sample kn_A). Note both are male voices, so her Kannada, when her own cloned voice is not used,
# is spoken in a man's voice.
# The neutral voices above stay for the app's own lines (boarding, fare and route announcements, the 112 message).
# `pace` (0.5-2.0) and `temperature` (0.01-1.0, more variation) are left at the provider's defaults until a
# listening test picks values. Change a voice here and nowhere else.
TRANSLATION_VOICES = {
    "hi-IN": {"speaker": "amit_hi_conversational", "pace": None, "temperature": None},
    "kn-IN": {"speaker": "chetan_kn_conversation", "pace": None, "temperature": None},
    "en-IN": {"speaker": "dev_en_conversational", "pace": None, "temperature": None},
}
TRANSLATION_SAMPLE_RATE = 24000  # Bulbul's native rate: no resampling
# Words we must not mishear (Sarvam's `keyterms` hint, up to 50 terms of 64 characters).
# In a live test, "मीटर" (meter) was heard as "नीट" without this.
DEFAULT_KEYTERMS = (
    "मीटर", "meter", "रोकिए", "रोको", "उतरना", "उतरूंगी", "बाएं", "दाएं", "सीधे",
    "गलत रास्ता", "कितना होगा", "धीरे चलिए", "सिग्नल", "मेट्रो", "ऑटो", "रुकिए",
)
MAX_STT_BYTES = 30 * 16000 * 2 + 1024  # REST accepts 30 s; 16 kHz, 16-bit, mono
MAX_TRANSLATE_CHARS = 1000
MAX_TTS_CHARS = 2500
MAX_CLONE_CHARS = 1000  # Sarvam's limit for one cloned sentence; longer text is spoken in the neutral voice

def _default_demo_dir() -> Path:
    """Find the demo folder: next to the repo root locally, or /demo in Docker (DEMO_DIR overrides)."""
    here = Path(__file__).resolve()
    for parent in here.parents:
        if (parent / "demo").is_dir():
            return parent / "demo"
    return here.parent / "demo"


_DEFAULT_DEMO_DIR = _default_demo_dir()
_DEFAULT_CACHE_DIR = Path(__file__).resolve().parents[1] / ".cache"  # services/api/.cache, /app/.cache in Docker


def _csv(value: str) -> tuple[str, ...]:
    return tuple(part.strip() for part in value.split(",") if part.strip())


@dataclass(frozen=True)
class Settings:
    sarvam_api_key: str
    wispr_api_key: str
    stt_provider: str
    alerts_mode: str
    telegram_bot_token: str
    telegram_family_chat_ids: tuple[str, ...]
    telegram_dispatch_chat_id: str
    cors_origins: tuple[str, ...]
    demo_dir: Path
    cache_dir: Path
    speaker_mode: str


def load_settings() -> Settings:
    """Read settings from the environment. Everything is optional: the app must start with none."""
    stt = os.getenv("STT_PROVIDER", "sarvam")
    alerts = os.getenv("ALERTS_MODE", "mock")
    speaker = os.getenv("SPEAKER_VERIFICATION", "auto")
    return Settings(
        sarvam_api_key=os.getenv("SARVAM_API_KEY", ""),
        wispr_api_key=os.getenv("WISPR_API_KEY", ""),
        stt_provider=stt if stt in STT_PROVIDERS else "sarvam",
        alerts_mode=alerts if alerts in ALERTS_MODES else "mock",
        telegram_bot_token=os.getenv("TELEGRAM_BOT_TOKEN", ""),
        telegram_family_chat_ids=_csv(os.getenv("TELEGRAM_FAMILY_CHAT_IDS", "")),
        telegram_dispatch_chat_id=os.getenv("TELEGRAM_DISPATCH_CHAT_ID", ""),
        cors_origins=_csv(os.getenv("CORS_ORIGINS", "*")) or ("*",),
        demo_dir=Path(os.getenv("DEMO_DIR", str(_DEFAULT_DEMO_DIR))),
        cache_dir=Path(os.getenv("CACHE_DIR", str(_DEFAULT_CACHE_DIR))),
        speaker_mode=speaker if speaker in SPEAKER_MODES else "auto",
    )
