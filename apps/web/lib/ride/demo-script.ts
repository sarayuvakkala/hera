import type { DemoScript } from "../contract";

/**
 * Bundled copy of the demo ride, used when GET /demo/ride can't be reached
 * (e.g. the web app is deployed alone) or has no audio. Same shape as demo/script.json.
 * Timed so each line's two voice clips (public/demo-audio, see lib/ride/demo-audio.ts) finish before the next.
 * Kannada and Hindi lines still need a native-speaker check before the video.
 *
 * Note what is NOT here: her safe phrase is never transcribed or translated,
 * and the sos_state events only ever reach the Alert log.
 */
export const BUNDLED_DEMO: DemoScript = {
  title: "Hera demo ride (bundled)",
  placeholder: true,
  duration_s: 40,
  events: [
    { at: 0.4, event: { type: "status", providers: { sarvam: "key_not_set" } } },
    {
      at: 1.6,
      event: {
        type: "transcript",
        id: "t_1",
        speaker: "you",
        text: "इंदिरानगर मेट्रो जाना है",
        translation: "ಇಂದಿರಾನಗರ ಮೆಟ್ರೋಗೆ ಹೋಗಬೇಕು",
        lang: "hi-IN",
        ts: 1.6,
      },
    },
    { at: 9.2, event: { type: "fare", state: "quoted", meter: 126, quoted: null } },
    {
      at: 9.6,
      event: {
        type: "transcript",
        id: "t_2",
        speaker: "driver",
        text: "ಸರಿ, ಮೀಟರ್ ಹಾಕ್ತೀನಿ",
        translation: "ठीक है, मीटर से चलूँगा",
        lang: "kn-IN",
        ts: 9.6,
      },
    },
    { at: 13.4, event: { type: "fare", state: "locked", meter: 126, quoted: null } },
    {
      at: 14.0,
      event: {
        type: "transcript",
        id: "t_3",
        speaker: "you",
        text: "मेन रोड से चलिए",
        translation: "ಮೇನ್ ರೋಡ್‌ನಲ್ಲಿ ಹೋಗಿ",
        lang: "hi-IN",
        ts: 14.0,
      },
    },
    {
      at: 19.4,
      event: {
        type: "transcript",
        id: "t_4",
        speaker: "driver",
        text: "ಸರಿ ಮೇಡಂ, ಮೇನ್ ರೋಡಲ್ಲೇ ಹೋಗೋಣ",
        translation: "ठीक है मैडम, मेन रोड से ही चलते हैं",
        lang: "kn-IN",
        ts: 19.4,
      },
    },
    { at: 24.0, event: { type: "route_alert", kind: "detour", state: "asking" } },
    { at: 24.4, event: { type: "ask_user", id: "q_1", prompt_text: "रास्ता बदल गया है। सब ठीक है?" } },
    { at: 28.6, event: { type: "route_alert", kind: "detour", state: "ok" } },
    { at: 30.1, event: { type: "sos_state", state: "armed" } },
    { at: 30.6, event: { type: "sos_state", state: "alerting" } },
    { at: 31.2, event: { type: "sos_state", state: "countdown" } },
    { at: 37.6, event: { type: "sos_state", state: "simulated_112" } },
  ],
};
