# Hera

A hands-free, voice-first ride companion for women riding autos alone in a city whose language they don't speak. Built for the **India Runs on Voice** hackathon (Scaler × Wispr Flow), track **Everyday access**.

> The driver speaks Kannada. She speaks Hindi. Each hears the other translated, the fare is agreed before the ride, and one everyday sentence from her silently alerts her family and a simulated 112.

The product spec is [PRD.md](PRD.md). Hera is a mobile-sized website: only the passenger controls it, by voice.

## Try it

- **Demo video (YouTube, under 3 minutes):** https://youtu.be/G8LMTrQjZcM
- **Live demo:** https://hera-phi.vercel.app. Hera's main screen and the scripted **demo ride**, with no keys and no microphone. This site has no voice-AI backend, so it shows a calm "Demo site" note: that is expected. The audible demo ride plays her sentence and the translated reply.
- **Full version (live voice, translation, alerts):** run `docker compose up` (below) and open http://localhost:3000.
- **Pitch deck:** [deck/hera-pitch-deck.pdf](deck/hera-pitch-deck.pdf)

## Run it

```bash
docker compose up
```

- Web app: http://localhost:3000 (Hera's main screen)
- API: http://localhost:8000 (health check at `/health`)

It starts with **no keys and no `.env`**. Without keys the app says "Voice AI key not set (demo mode)" and **Play the demo ride** plays a scripted ride (no microphone, no network). The first start also downloads a speaker-verification model in the background (about 40 seconds); `/health` shows `speaker_model: loaded` when it is ready, and until then Hera tells her voice from the driver's by language.

To use the real voice AI, copy `.env.example` to `.env` and fill in the keys you have. All variables have safe defaults.

## What it does

1. **Setup (once, on her phone).** Her language, contacts (names only), a face for her and the driver, three reading sentences to learn her voice (a voiceprint kept on her phone), and her own wake phrase, **secret safe phrase** and end-of-ride phrase. Her voice is copied only with her tick-box consent.
2. **Start.** She says her wake phrase. The auto's number plate is read by the in-app camera, spoken, or typed, and read back to her. Her location is the start point.
3. **Destination and fare.** She says where she is going. Hera finds the place on OpenStreetMap, reads back the place and distance, and works out the meter fare. The driver hears Kannada. Both say yes and the fare is locked; if he asks for more, she chooses.
4. **Conversation.** Hands-free: her sentences go to the driver in Kannada (in her own cloned voice if she agreed, otherwise a natural app voice); his go to her in Hindi in a natural app voice. His voice is never cloned. Every translated sentence starts with a chime and is labelled "Translated · AI voice".
5. **Route watch.** A detour or a long stop gets a quiet "Sab theek hai?" on her screen. If she does not answer, her family is told.
6. **Silent alarm.** Her safe phrase (or "Hera help") sends the family a Telegram alert with her live location, and after 20 seconds a **simulated** 112 message with voice notes in Kannada, Hindi and English. The Ride screen shows nothing. Only her voice can cancel it, by saying her safe phrase again (or "Hera cancel").
7. **End.** She says her end phrase. The conversation is cleared from the screen.

## Services it uses

| Service | For | Needs a key? |
|---|---|---|
| Sarvam AI | speech to text, translation, text to speech, voice cloning | yes (`SARVAM_API_KEY`) |
| Telegram Bot API | family alerts and the simulated 112 chat | optional (`TELEGRAM_BOT_TOKEN`) |
| OpenStreetMap (Nominatim, OSRM, Photon, Overpass) | the place she names, driving distance, police stations | no (public servers, demo-scale) |
| CARTO / OpenStreetMap tiles, MapLibre | the map | no |
| SpeechBrain (ECAPA) from Hugging Face | is this voice hers? | no (downloaded at start) |

If any of these is down or has no key, Hera falls back: the demo route and fare, language-based speaker routing, the neutral voice, an in-memory alert log. `PLACES_LOOKUP=off` stops the server's place lookups (the fare then uses the demo route).

## Telegram alerts (optional)

1. In Telegram, talk to `@BotFather`, send `/newbot`, and put the token in `.env` as `TELEGRAM_BOT_TOKEN`.
2. Each family member opens the bot and sends `/start`. For the demo "112 dispatcher", use a second chat or group.
3. Run `python services/api/scripts/telegram_check.py` to list the chat ids, then set `TELEGRAM_FAMILY_CHAT_IDS` (comma separated), `TELEGRAM_DISPATCH_CHAT_ID` and `ALERTS_MODE=telegram`.
4. Check `GET /health`: `alerts_mode` should say `telegram`.

## Privacy and safety

- **112 is always simulated.** Hera never places a real emergency call; the message and voice notes go to a demo chat.
- **Only her voice is cloned**, with her consent. **The driver's voice is never cloned, and his audio is never stored.**
- **Nothing the two of them say is stored.** The conversation lives in memory for the ride and is cleared when it ends; the server's logs hold numbers (scores, timings), never words.
- **Her voiceprint, phrases and contacts stay on her phone** (IndexedDB), sent with each request, never kept on the server. There is no database.
- **Map services see a rounded position** (about 1 km), her exact position stays on the phone; the place she names goes to OpenStreetMap's public servers, with no name, voice or number.
- Translated speech is announced with a chime and labelled.

## Layout

```
apps/web/        Next.js mobile-sized frontend
services/api/    FastAPI backend (speech, translation, safety, alerts)
demo/            scripted demo ride (works without keys)
deck/            pitch deck
docs/            build logs (Wispr Flow), native-speaker review sheet
```

## Develop and test

```bash
# backend
cd services/api
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt -r requirements-dev.txt
uvicorn app.main:app --reload --port 8000
pytest

# frontend
cd apps/web
pnpm install && pnpm dev
pnpm test
```

To check a running API end to end (for example the container): `python services/api/scripts/container_check.py http://localhost:8000` (no keys, about 50 seconds).

## Honest limits

- **Tested with generated speech and a few live tests with two people and a phone**, not with real riders and drivers. The voice-match thresholds were set from one phone's measurements and may need tuning.
- **The Kannada and Hindi lines have not yet been checked by a native speaker**; a one-page review sheet is in `docs/`.
- **The fare uses an assumed tariff** (₹36 for the first 2 km, ₹18 per km after), not the checked rate of any city.
- **The OpenStreetMap servers are free public ones** for demo-scale use, not a launch.
- **Not legal advice:** before a real launch, the consent notices, data-protection duties and "AI voice" labelling need a lawyer's review.

Built by Sarayu (backend, voice AI, safety, Docker) and Deepak (frontend). Everything written in words, from prompts to specs to commit messages, was dictated with Wispr Flow; see `docs/`.
