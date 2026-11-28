/**
 * Hera must not listen to itself. A phone or laptop speaker sits next to its own microphone, so the translated
 * voice comes straight back in, and the speech-to-text turns it into a made-up sentence from "the driver". While
 * Hera's voice plays, and for a moment after, a turn heard by the microphone is Hera hearing itself, so it is dropped.
 * (Hold-to-talk is a deliberate press and is always sent.)
 */
export const PLAYBACK_TAIL_MS = 700;

export function heraIsSpeaking(playing: boolean, playEndedAt: number | null, now: number, tailMs = PLAYBACK_TAIL_MS): boolean {
  return playing || (playEndedAt !== null && now - playEndedAt < tailMs);
}

/** Drop this microphone turn? It began while Hera was speaking, or Hera is speaking now. */
export function isOwnVoiceEcho(startedWhileSpeaking: boolean, playing: boolean, playEndedAt: number | null, now: number): boolean {
  return startedWhileSpeaking || heraIsSpeaking(playing, playEndedAt, now);
}
