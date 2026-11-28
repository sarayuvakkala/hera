import pytest
from fastapi.testclient import TestClient

from app.main import app

KEY_VARS = [
    "SARVAM_API_KEY",
    "WISPR_API_KEY",
    "TELEGRAM_BOT_TOKEN",
    "ALERTS_MODE",
    "STT_PROVIDER",
]


@pytest.fixture(autouse=True)
def clean_env(monkeypatch):
    for name in KEY_VARS:
        monkeypatch.delenv(name, raising=False)


@pytest.fixture
def client():
    return TestClient(app)


def test_health_starts_with_no_keys(client):
    body = client.get("/health").json()
    assert body["status"] == "ok"
    assert body["alerts_mode"] == "mock"
    assert body["stt_provider"] == "sarvam"
    assert body["providers"] == {
        "sarvam": "key_not_set",
        "wispr": "key_not_set",
        "telegram": "key_not_set",
        "speaker_model": "fallback",
    }


def test_health_reports_a_key_when_set(client, monkeypatch):
    monkeypatch.setenv("SARVAM_API_KEY", "test-key")
    assert client.get("/health").json()["providers"]["sarvam"] == "ok"


def test_invalid_modes_fall_back_to_defaults(client, monkeypatch):
    monkeypatch.setenv("ALERTS_MODE", "carrier-pigeon")
    monkeypatch.setenv("STT_PROVIDER", "nonsense")
    body = client.get("/health").json()
    assert body["alerts_mode"] == "mock"
    assert body["stt_provider"] == "sarvam"


def test_demo_ride_works_without_keys(client):
    body = client.get("/demo/ride").json()
    assert body["audio_base_url"] == "/demo/audio"
    assert len(body["events"]) > 0


def test_default_demo_dir_never_crashes_on_shallow_paths():
    # In Docker the code lives at /app/app, with no deep parent folders.
    from app.config import _default_demo_dir

    assert _default_demo_dir().name == "demo"


def test_unbuilt_endpoints_say_not_implemented(client):
    assert client.post("/ride/complaint").status_code == 501


def test_websocket_sends_status_first(client):
    with client.websocket_connect("/ws/ride") as ws:
        first = ws.receive_json()
        assert first["type"] == "status"
        assert first["providers"]["sarvam"] == "key_not_set"
