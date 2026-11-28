# Hera

A hands-free, voice-first ride companion for women riding autos alone in a city whose language they don't speak. Built for the **India Runs on Voice** hackathon (Scaler × Wispr Flow), track Everyday access.

> The driver speaks Kannada. She hears Hindi. Each hears the other in the other person's own voice, the fare is agreed before the ride, and one everyday sentence from her silently alerts her family and a simulated 112.

The product spec is in [PRD.md](PRD.md).

## Run it

```bash
docker compose up
```

- Web app: http://localhost:3000
- API: http://localhost:8000 (health check at `/health`)

To check a running API end to end (for example the container), run `python services/api/scripts/container_check.py http://localhost:8000`. It needs no keys and takes about 50 seconds.

The first start also downloads the speaker-verification model (about 40 seconds, in the background; the app answers straight away, and `/health` shows `speaker_model: loaded` when it is ready). If it cannot download, Hera tells her voice from the driver's by language instead.

It starts with **no keys and no `.env`**. Without keys the app shows "Voice AI key not set — demo mode" and the **Demo ride** button plays a scripted ride. To use real voice AI, copy `.env.example` to `.env` and fill in your keys.

## Share the trip on WhatsApp

On the start-ride screen, "Share the number on WhatsApp" opens WhatsApp with the plate and time typed (a `wa.me` link, no account or key needed). She picks the person and taps Send. It is a tap-to-send convenience before the ride, not the silent alert, which goes out through Telegram.

## Telegram alerts (optional)

Without these the app still works: alerts are kept in memory and nothing is sent.

1. In Telegram, talk to `@BotFather`, send `/newbot`, and put the token in `.env` as `TELEGRAM_BOT_TOKEN`.
2. Each family member opens the bot and sends `/start`. For the demo "112 dispatcher", use a second chat or group.
3. Run `python services/api/scripts/telegram_check.py` to list the chat ids, then set `TELEGRAM_FAMILY_CHAT_IDS` (comma separated), `TELEGRAM_DISPATCH_CHAT_ID` and `ALERTS_MODE=telegram`.
4. Check `GET /health`: `alerts_mode` should say `telegram`.

112 is always a simulation: the message and voice notes go to the demo dispatcher chat, and no real emergency call is ever made.

## Layout

```
apps/web/        Next.js mobile-sized frontend
services/api/    FastAPI backend (speech, translation, safety, alerts)
demo/            scripted demo ride and its audio (works without keys)
deck/            pitch deck
docs/            build logs
```

## Local development

Backend:

```bash
cd services/api
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt -r requirements-dev.txt
uvicorn app.main:app --reload --port 8000
pytest
```

Frontend: see `apps/web`.

## Safety notes

- 112 is **always simulated**; Hera never calls a real emergency number.
- Driver audio is never stored. A rider's voiceprint stays on her own device.
- Translated speech is announced with a chime and labelled "Translated · AI voice".
