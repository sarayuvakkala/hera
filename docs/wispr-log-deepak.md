# Wispr Flow log: Deepak

Everything written in words (prompts, specs, PR descriptions, commit messages) is dictated with Wispr Flow.
Add one row per work block, and a Flow-history screenshot in `docs/wispr-proof/`.
Keep API keys, phone numbers and Telegram chat IDs out of this log and out of screenshots.

| Date | Block | Dictated into | What was dictated | Screenshot |
|---|---|---|---|---|
| 27 Nov, 22:26 IST | 1. Web app scaffold | Claude Code (Claude desktop app) | Block prompt, 70 words: set up `apps/web` with pnpm, Next.js App Router, TypeScript strict, Tailwind tokens and a 430 px phone frame. Build Setup, Ride, Alert log and Summary on mock data, mirror PRD §9 in `lib/contract.ts`, add the demo-mode banner from `/health` and a standalone Node 20 Dockerfile. Commit `228b155`. | [`deepak-1`](wispr-proof/deepak-1-27nov-web-app-scaffold.png) |
| 27 Nov, 22:31 IST | 2. Live ride | Claude Code (Claude desktop app) | Block prompt, 98 words: mic capture with echo cancellation, Silero VAD turns as 16 kHz WAV over the ride WebSocket with reconnect, big listening indicator, You/Driver transcript bubbles, playback queue with chime and "Translated · AI voice" label, fare card with the three dispute buttons, Leaflet map with simulated GPS, and detour/long-stop buttons in a demo drawer. Also asked for the driver's voice to be cloned when possible, else a generic voice she can choose. Commit `d9b6336`. | [`deepak-2`](wispr-proof/deepak-2-27nov-live-ride.png) |
| 27 Nov, 22:33 IST | 3. Safety and setup | Claude Code (Claude desktop app) | Block prompt, 125 words: SOS completely silent on the Ride screen and logged only in the Alert log, Demo ride with no keys and no mic, Kannada fallback chips, hold to talk, QR plate scan with typed fallback, setup flow (language, two contacts, consent, three reading clips, wake and safe phrase ×3), voiceprint and voice ID in IndexedDB only, driver voice picker with preview sent as `neutral_voice` in ride start (agreed with Sarayu on our call), wake phrase listening and the Summary screen. Commit `d76c498`. | [`deepak-3`](wispr-proof/deepak-3-27nov-safety-setup.png) |
| 27 Nov, 22:34 IST | 4. Polish and verify | Claude Code (Claude desktop app) | Block prompt, 77 words: polish for laptop with the app in a phone frame beside a panel showing what the driver hears in Kannada and the family's phone getting the alert in the demo. Accessibility pass (large text, focus states, reduced motion), Docker check from a clean clone with `docker compose up` and no env file, and getting ready for Vercel or Render. Commit `7c0d5fc`. | [`deepak-4`](wispr-proof/deepak-4-27nov-polish-verify.png) |
| 28 Nov, 22:54 IST | 5. Map-first ride screen | Claude Code (Claude desktop app) | Block prompt, 231 words: the conversation took too much of the screen, so make the whole app a map like Uber or Rapido, always showing the nearest police stations and friends' houses; put the dialogue in a shelf that slides up from the bottom; keep the transcript only for the ride and delete it after; keep the Awwwards template but use 21st.dev for the map and icons; add two customisable avatars (her and the driver) that grow and send out voice ripples while that person speaks. | `wispr-proof/deepak-5-28nov-map-first.png` (to add) |

## Proof from Wispr Flow history

Screenshots of Flow's own history (Home, "Yesterday's dictations", taken 28 Nov). Each one shows the dictation and the time Flow recorded it. Flow's transcripts keep a few mishearings ("max for 30 px" for 430 px, "note 20" for Node 20, "face card" for fare card, "right screen" for Ride screen); the prompts above are what each one asked for.

Flow history with blocks 4 and 3 at the top:

![Wispr Flow history, 27 Nov](wispr-proof/deepak-0-27nov-flow-history.png)

1. Web app scaffold, 10:26 pm

   ![Block 1 dictation](wispr-proof/deepak-1-27nov-web-app-scaffold.png)

2. Live ride, 10:31 pm

   ![Block 2 dictation](wispr-proof/deepak-2-27nov-live-ride.png)

3. Safety and setup, 10:33 pm

   ![Block 3 dictation](wispr-proof/deepak-3-27nov-safety-setup.png)

4. Polish and verify, 10:34 pm

   ![Block 4 dictation](wispr-proof/deepak-4-27nov-polish-verify.png)
