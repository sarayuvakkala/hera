import type { PlayAudioEvent, Speaker } from "../contract";

/** Whose avatar is lit on the Ride screen. */
export type Talker = "you" | "driver";

/**
 * Who is speaking right now, for the two avatars. A tiny external store (read with
 * useSyncExternalStore) kept apart from the ride state, so it can never carry anything about an SOS
 * and lighting an avatar never re-renders the rest of the Ride screen.
 *
 *  - While a translated clip plays, its owner is lit: `target: "speaker"` is her words said aloud
 *    to the driver in Kannada (her avatar); `target: "earphone"` is the driver's words in her
 *    language (his avatar).
 *  - A new line of the conversation with no clip yet (the demo, or before the audio arrives)
 *    lights its speaker briefly.
 */
export class SpeakingStore {
  private talker: Talker | null = null;
  private clipTalker: Talker | null = null;
  private pulseTimer: ReturnType<typeof setTimeout> | null = null;
  private listeners = new Set<() => void>();

  subscribe = (listener: () => void) => {
    this.listeners.add(listener);
    return () => {
      this.listeners.delete(listener);
    };
  };

  getSnapshot = () => this.talker;

  /** The audio queue started a clip (or stopped: null). */
  clip(who: Talker | null) {
    this.clipTalker = who;
    if (who) this.clearPulse();
    this.set(who);
  }

  /** A line arrived: light its speaker for a moment, unless a clip is already speaking. */
  pulse(who: Talker | null, ms = 1800) {
    if (!who || this.clipTalker) return;
    this.clearPulse();
    this.set(who);
    this.pulseTimer = setTimeout(() => {
      this.pulseTimer = null;
      if (!this.clipTalker) this.set(null);
    }, ms);
  }

  reset() {
    this.clearPulse();
    this.clipTalker = null;
    this.set(null);
  }

  private clearPulse() {
    if (this.pulseTimer) clearTimeout(this.pulseTimer);
    this.pulseTimer = null;
  }

  private set(next: Talker | null) {
    if (next === this.talker) return;
    this.talker = next;
    this.listeners.forEach((l) => l());
  }
}

/** Out loud on the phone speaker = her words for the driver; in her earphone = the driver's words for her. */
export function talkerForTarget(target: PlayAudioEvent["target"]): Talker {
  return target === "speaker" ? "you" : "driver";
}

export function talkerForSpeaker(speaker: Speaker): Talker | null {
  return speaker === "you" || speaker === "driver" ? speaker : null;
}
