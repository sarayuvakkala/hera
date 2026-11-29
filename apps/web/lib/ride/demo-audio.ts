import type { ClipRequest } from "../audio/player";
import type { ServerEvent } from "../contract";

/**
 * The demo ride's voice clips (made once by scripts/make-demo-audio.mjs, served from public/demo-audio).
 * Every line is heard twice, like in a real ride: first in the speaker's own language, then translated.
 * Her translation is in her own (cloned) voice; the driver's is in the app's voice, never his.
 */
export const DEMO_AUDIO_BASE = "/demo-audio";

/** Lines that have an original clip and a translated clip. */
const TWO_PART = new Set(["t_1", "t_2", "t_3", "t_4"]);
/** Hera's own questions: one clip, in Hera's voice. */
const HERA_ASKS = new Set(["q_1"]);

const url = (id: string, part: "orig" | "trans") => `${DEMO_AUDIO_BASE}/${id}-${part}.mp3`;

/** Every clip the demo can play, so they can be fetched before they are needed. */
export const DEMO_CLIP_URLS: readonly string[] = [
  ...[...TWO_PART].flatMap((id) => [url(id, "orig"), url(id, "trans")]),
  ...[...HERA_ASKS].map((id) => url(id, "orig")),
];

/**
 * What the demo should play for an event, in order, or null when it has no clips (the caller then keeps
 * its old behaviour). A transcript line: the original with no chime, then the translation after the
 * "Translated · AI voice" chime, both lighting the same speaker's face. Hera's question: her voice, no chime.
 */
export function demoClipsFor(event: ServerEvent): ClipRequest[] | null {
  if (event.type === "transcript" && TWO_PART.has(event.id) && event.translation) {
    const who = event.speaker === "you" || event.speaker === "driver" ? event.speaker : null;
    return [
      { url: url(event.id, "orig"), codec: "mp3", chime: false, who },
      { url: url(event.id, "trans"), codec: "mp3", chime: true, who },
    ];
  }
  if (event.type === "ask_user" && HERA_ASKS.has(event.id)) {
    return [{ url: url(event.id, "orig"), codec: "mp3", chime: false }];
  }
  return null;
}

/** Warm the browser cache so each clip starts on time. Never throws; a missing clip just isn't played. */
export function preloadDemoClips(fetcher: typeof fetch = fetch): Promise<void> {
  return Promise.allSettled(DEMO_CLIP_URLS.map((u) => fetcher(u, { signal: AbortSignal.timeout(8000) }))).then(() => undefined);
}
