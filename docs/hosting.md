# Hosting the Hera API publicly

The web app is on Vercel and runs in demo mode on its own. A **live ride** (speech, translation, cloned voice, alerts)
needs the FastAPI server in `services/api` to be reachable over **HTTPS with WebSockets** (`/ws/ride`). Vercel cannot
run it. Any host that runs a Docker image works.

## The image
`services/api/Dockerfile` builds from the **repo root** (it copies `services/api` and `demo`):

```bash
docker build -f services/api/Dockerfile -t hera-api .
docker run -p 8000:8000 -e SARVAM_API_KEY=... hera-api
```

- It listens on `$PORT` (default 8000), so Render, Railway, Cloud Run and Hugging Face Spaces work unchanged.
- It also runs as a non-root user (for example uid 1000): the app and cache folders are writable by anyone.
- Memory: about 2 GB with the speaker model. On a 512 MB plan build with `--build-arg INSTALL_SPEAKER=0`
  (voice matching then falls back to language routing; `/health` shows `speaker_model: fallback`).

## Environment on the host (set as secrets, never commit)
| Variable | Value |
|---|---|
| `SARVAM_API_KEY` | your key (STT, translation, TTS, voice cloning) |
| `CORS_ORIGINS` | `https://hera-phi.vercel.app` (the web origin) |
| `TRUST_PROXY` | `1`, so each visitor is counted by their real address |
| `ALERTS_MODE` | `mock` (default). `telegram` only with `TELEGRAM_*` set. 112 is always simulated. |
| `RIDES_PER_IP_PER_HOUR` | default 20 |
| `RIDES_PER_HOUR_TOTAL` | e.g. 60 so the whole demo cannot spend more than that per hour |
| `MAX_LIVE_RIDES` | e.g. 3 |
| `ACCESS_CODE` | optional. Needs the web app to send it as header `X-Access-Code`, so leave it empty until Deepak adds that |

Limits answer `429` with `{"detail": {"code": "rate_limited", ...}}` and a `Retry-After` header. `/health` and
`/demo/*` are never limited. Memory only: nothing about a visitor is stored beyond timestamps for one hour.

## Then
1. In Vercel set `NEXT_PUBLIC_API_URL` to the server's `https://` URL and redeploy (it is read at build time).
2. Check `GET <url>/health` shows `sarvam: ok`, and run `python services/api/scripts/container_check.py <url>`.
3. On a phone over HTTPS: Setup with the clone consent ticked, then a live ride.
