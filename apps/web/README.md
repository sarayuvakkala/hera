# Hera web

The passenger app: Next.js (App Router), TypeScript strict, Tailwind v4, Motion. Owner: Deepak.
The API contract lives in [`lib/contract.ts`](lib/contract.ts) and mirrors PRD section 9.

## Run

```bash
pnpm install
pnpm dev            # http://localhost:3000, expects the API at NEXT_PUBLIC_API_URL (default http://localhost:8000)
pnpm test           # WAV encoder, ride reducer and the silent-SOS rule
pnpm lint
pnpm build && pnpm start
```

`dev` and `build` first copy the Silero VAD model and onnxruntime wasm into `public/vad/` (generated, not committed).

With no backend, or no Sarvam key, the app shows "demo mode" and the **Demo ride** still plays (from `GET /demo/ride`, or a bundled copy if the API can't be reached).

## How it is laid out

| Path | What |
|---|---|
| `app/page.tsx` | Landing page (`/`): photos, how it works, safety promises, drivers |
| `app/app/` | The app: Ride (`/app`), Setup, Alert log, Summary |
| `components/ride/` | Listening orb, transcript bubbles, fare card, route check-in, map, demo drawer, hold-to-talk, phrase chips |
| `components/landing/` | Landing sections and scroll animations |
| `components/brand/Logo.tsx` | The Hera mark (also `app/icon.svg`) |
| `lib/ride/store.ts` | One reducer for every server event. `sos_state` only touches the Alert log |
| `lib/ride/engine.tsx` | WebSocket, mic + VAD, playback queue, simulated GPS, demo player |
| `lib/audio/` | 16 kHz WAV encoding, VAD turns, hold-to-talk recorder, chime + playback queue |
| `lib/profile.tsx` | Her profile, voiceprint and `voice_id`, in IndexedDB only |

Screen sizes: under 768 px the app fills the screen. From 768 px it sits in a phone frame in a vivid crimson scene (`components/shell/PhoneStage.tsx`).

Theme: "crimson & peach" (`app/globals.css`), built from red/pink Awwwards Sites of the Day: crimson #B00E2F + peach #FEE5CA, salmon #FF9398, coral #FF6464, teal #49C5B6, mustard #ECD06F. `ink`/`paper` tokens swap for the daytime theme; the named brand colours never swap. Phones sit on `VividBackdrop` (drifting colour + grain).

Photos are from Pexels (free licence). They are in `public/images/` and credited in `lib/photos.ts` and the landing page footer.

## The silent SOS rule

The Ride screen reads `useRide()`, and the Alert log reads `useAlertLog()`. These are separate React contexts.
On `sos_state` the reducer returns the **same** ride object, so nothing on the Ride screen re-renders: no colour, text, sound, vibration or badge.
The engine gives `sos_state` no side effect at all. The tab bar has no unread badge for the same reason. `tests/sos-silence.test.ts` checks this.

## Deploy

The build bakes in `NEXT_PUBLIC_API_URL`. Point it at the HTTPS API (HF Space). The mic needs HTTPS.

**Vercel:** import the repo and set **Root Directory** to `apps/web`. The framework is detected as Next.js and pnpm comes from `packageManager`. Add the env var `NEXT_PUBLIC_API_URL=https://<space>.hf.space`.

**Render:** create a new **Web Service** from the repo with Runtime **Docker**, Root Directory `apps/web` and Dockerfile `./Dockerfile`. Add the build-time env var `NEXT_PUBLIC_API_URL`. The container listens on port 3000.

**Docker (judges):** run `docker compose up` from the repo root. It works with no `.env`.

## Open items for Sarayu

- `neutral_voice` on `POST /ride/start` (agreed 27 Nov) is sent as optional. Please add it to PRD §9 and `models.py`.
- There's no client event for the fare-dispute buttons (Accept ₹X / Use meter / End ride) or for tapping "Haan/Nahi". Live rides apply those locally and rely on voice. Do we want `{ "type": "fare_choice" }` / `{ "type": "answer" }`?
- Multipart field names are sent as `clips`, `wake`, `safe`, `voiceprint` and `consent` (the PRD writes `clips[]`).
- Voice preview looks for `demo/audio/voice_<voice_id>.mp3`. If you generate those with the demo assets, the preview uses real Sarvam audio instead of the phone's voice.
- The Kannada and Hindi lines in the bundled demo, the summary card and the stage still need a native-speaker check.
