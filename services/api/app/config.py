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
CANCEL_SIMILARITY_MIN = 0.80
UNCLEAR_BAND = (0.60, 0.75)
PHRASE_MATCH_MIN = 80  # rapidfuzz token_set_ratio

# --- Turn taking ---------------------------------------------------------
TURN_END_SILENCE_MS = 800
MIN_SPEECH_MS = 500
ECHO_MATCH_MIN = 90  # drop utterances that match what Hera just played

# --- Route watch ---------------------------------------------------------
DETOUR_DISTANCE_M = 300
DETOUR_SECONDS = 60
LONG_STOP_SECONDS = 180
ASK_TIMEOUT_SECONDS = 20

# --- Safety --------------------------------------------------------------
SOS_CANCEL_WINDOW_SECONDS = 20
CLONE_TIMEOUT_SECONDS = 3

# --- Fare (verify against the current Bengaluru tariff) ------------------
FARE_BASE_RUPEES = 36
FARE_BASE_KM = 2
FARE_PER_KM_RUPEES = 18

# --- Languages -----------------------------------------------------------
PASSENGER_LANGUAGES = ("hi-IN", "en-IN")
DRIVER_LANGUAGE = "kn-IN"
SUPPORTED_LANGUAGES = ("hi-IN", "en-IN", "kn-IN")

STT_PROVIDERS = ("sarvam", "wispr", "wispr_then_sarvam")
ALERTS_MODES = ("mock", "telegram")

def _default_demo_dir() -> Path:
    """Find the demo folder: next to the repo root locally, or /demo in Docker (DEMO_DIR overrides)."""
    here = Path(__file__).resolve()
    for parent in here.parents:
        if (parent / "demo").is_dir():
            return parent / "demo"
    return here.parent / "demo"


_DEFAULT_DEMO_DIR = _default_demo_dir()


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


def load_settings() -> Settings:
    """Read settings from the environment. Everything is optional: the app must start with none."""
    stt = os.getenv("STT_PROVIDER", "sarvam")
    alerts = os.getenv("ALERTS_MODE", "mock")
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
    )
