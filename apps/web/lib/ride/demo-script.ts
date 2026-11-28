import type { DemoScript } from "../contract";

/**
 * Bundled copy of the demo ride, used when GET /demo/ride can't be reached
 * (e.g. the web app is deployed alone). Same shape as demo/script.json.
 * Kannada and Hindi lines still need a native-speaker check before the video.
 *
 * Note what is NOT here: her safe phrase is never transcribed or translated,
 * and the sos_state events only ever reach the Alert log.
 */
export const BUNDLED_DEMO: DemoScript = {
  title: "Hera demo ride (bundled)",
  placeholder: true,
  duration_s: 27,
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
    { at: 3.6, event: { type: "fare", state: "quoted", meter: 126, quoted: null } },
    {
      at: 5.6,
      event: {
        type: "transcript",
        id: "t_2",
        speaker: "driver",
        text: "ಸರಿ, ಮೀಟರ್ ಹಾಕ್ತೀನಿ",
        translation: "ठीक है, मीटर से चलूँगा",
        lang: "kn-IN",
        ts: 5.6,
      },
    },
    { at: 7.2, event: { type: "fare", state: "locked", meter: 126, quoted: null } },
    {
      at: 9.2,
      event: {
        type: "transcript",
        id: "t_3",
        speaker: "you",
        text: "मेन रोड से चलिए",
        translation: "ಮೇನ್ ರೋಡ್‌ನಲ್ಲಿ ಹೋಗಿ",
        lang: "hi-IN",
        ts: 9.2,
      },
    },
    {
      at: 11.2,
      event: {
        type: "transcript",
        id: "t_4",
        speaker: "driver",
        text: "ಸರಿ, ಹೋಗ್ತೀನಿ",
        translation: "ठीक है, चलता हूँ",
        lang: "kn-IN",
        ts: 11.2,
      },
    },
    { at: 13.4, event: { type: "route_alert", kind: "detour", state: "asking" } },
    { at: 13.8, event: { type: "ask_user", id: "q_1", prompt_text: "रास्ता बदल गया है। सब ठीक है?" } },
    { at: 16.0, event: { type: "route_alert", kind: "detour", state: "ok" } },
    { at: 17.5, event: { type: "sos_state", state: "armed" } },
    { at: 18.0, event: { type: "sos_state", state: "alerting" } },
    { at: 18.6, event: { type: "sos_state", state: "countdown" } },
    { at: 25.0, event: { type: "sos_state", state: "simulated_112" } },
  ],
};
