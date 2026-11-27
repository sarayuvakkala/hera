/**
 * Neutral voices she can pick for the driver's lines (heard in Hindi) when cloning is off,
 * too slow (> CLONE_TIMEOUT_SECONDS) or the driver says "no voice copy".
 *
 * Sarvam bulbul:v4-flash persona IDs, from https://docs.sarvam.ai/api/api-guides-tutorials/text-to-speech/voices
 * (read 27 Nov). The docs don't list gender, so we describe them by name only.
 * Sent as `neutral_voice` in POST /ride/start (agreed with Sarayu on 27 Nov).
 */
export interface VoiceOption {
  id: string;
  name: string;
  style: string;
}

export const DRIVER_VOICES: VoiceOption[] = [
  { id: "simran_hi_assistant", name: "Simran", style: "Calm assistant" },
  { id: "ritu_hi_customer", name: "Ritu", style: "Friendly, clear" },
  { id: "shubh_hi_customer", name: "Shubh", style: "Friendly, clear" },
  { id: "aayan_hi_conversational", name: "Aayan", style: "Conversational" },
];

export const DEFAULT_DRIVER_VOICE = "simran_hi_assistant";

/** Line used for the preview: something a driver would actually say. */
export const PREVIEW_LINE = "ठीक है मैडम, मेन रोड से चलता हूँ।";
