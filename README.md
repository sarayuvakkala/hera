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

It starts with **no keys and no `.env`**. Without keys the app shows "Voice AI key not set — demo mode" and the **Demo ride** button plays a scripted ride. To use real voice AI, copy `.env.example` to `.env` and fill in your keys.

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
