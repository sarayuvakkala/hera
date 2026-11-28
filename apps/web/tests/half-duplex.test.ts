import { describe, expect, it } from "vitest";
import { PLAYBACK_TAIL_MS, heraIsSpeaking, isOwnVoiceEcho } from "@/lib/ride/half-duplex";

describe("Hera not listening to itself", () => {
  it("is speaking while audio plays", () => {
    expect(heraIsSpeaking(true, null, 1000)).toBe(true);
  });

  it("is still 'speaking' for a short tail after the audio ends, then not", () => {
    expect(heraIsSpeaking(false, 1000, 1000 + PLAYBACK_TAIL_MS - 1)).toBe(true);
    expect(heraIsSpeaking(false, 1000, 1000 + PLAYBACK_TAIL_MS)).toBe(false);
  });

  it("is not speaking before anything has played", () => {
    expect(heraIsSpeaking(false, null, 5000)).toBe(false);
  });

  it("drops a turn that began during playback, even if the audio has since ended", () => {
    expect(isOwnVoiceEcho(true, false, 1000, 99_999)).toBe(true);
  });

  it("drops a turn that ends while Hera is speaking", () => {
    expect(isOwnVoiceEcho(false, true, null, 1000)).toBe(true);
  });

  it("keeps a turn that began and ended in silence", () => {
    expect(isOwnVoiceEcho(false, false, 1000, 1000 + PLAYBACK_TAIL_MS + 50)).toBe(false);
  });
});
