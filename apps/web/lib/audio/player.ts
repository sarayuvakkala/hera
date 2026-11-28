"use client";

import type { Codec } from "../contract";
import { base64ToBytes } from "./wav";

export interface ClipRequest {
  /** base64 audio, or a URL (demo audio served by the API) */
  audioB64?: string | null;
  url?: string | null;
  codec?: Codec | null;
  /** Play the "Translated · AI voice" chime first. */
  chime: boolean;
  /** Whose words this clip carries, so their avatar lights up while it plays. */
  who?: "you" | "driver" | null;
}

type Listener = (playing: boolean) => void;
type ClipListener = (clip: ClipRequest | null) => void;

/**
 * A strict one-at-a-time Web Audio queue. Translated clips are preceded by a short two-note
 * chime so nobody mistakes the AI voice for a person. iOS needs `unlock()` from a tap first.
 */
export class AudioQueue {
  private ctx: AudioContext | null = null;
  private queue: ClipRequest[] = [];
  private running = false;
  private listeners = new Set<Listener>();
  private clipListeners = new Set<ClipListener>();

  /** Call from a user gesture (the first tap) so Safari lets us play later. */
  unlock(): void {
    const ctx = this.context();
    if (!ctx) return;
    if (ctx.state === "suspended") void ctx.resume();
    // A one-sample silent buffer is the classic iOS unlock.
    const src = ctx.createBufferSource();
    src.buffer = ctx.createBuffer(1, 1, 22050);
    src.connect(ctx.destination);
    src.start(0);
  }

  onChange(listener: Listener): () => void {
    this.listeners.add(listener);
    return () => this.listeners.delete(listener);
  }

  /** Called as each clip starts, and with null when the queue goes quiet. */
  onClip(listener: ClipListener): () => void {
    this.clipListeners.add(listener);
    return () => this.clipListeners.delete(listener);
  }

  enqueue(clip: ClipRequest): void {
    this.queue.push(clip);
    if (!this.running) void this.drain();
  }

  clear(): void {
    this.queue = [];
  }

  private context(): AudioContext | null {
    if (typeof window === "undefined") return null;
    if (!this.ctx) {
      const Ctor = window.AudioContext ?? (window as unknown as { webkitAudioContext?: typeof AudioContext }).webkitAudioContext;
      if (!Ctor) return null;
      this.ctx = new Ctor();
    }
    return this.ctx;
  }

  private emit(playing: boolean) {
    this.listeners.forEach((l) => l(playing));
  }

  private async drain() {
    const ctx = this.context();
    if (!ctx) {
      this.queue = [];
      return;
    }
    this.running = true;
    this.emit(true);
    while (this.queue.length > 0) {
      const clip = this.queue.shift();
      if (!clip) continue;
      this.clipListeners.forEach((l) => l(clip));
      try {
        if (clip.chime) await this.chime(ctx);
        const buffer = await this.decode(ctx, clip);
        if (buffer) await this.play(ctx, buffer);
        else if (clip.chime) await wait(900); // demo with no audio: hold "speaking" briefly
      } catch {
        // A broken clip must never stall the queue.
      }
    }
    this.running = false;
    this.clipListeners.forEach((l) => l(null));
    this.emit(false);
  }

  private async decode(ctx: AudioContext, clip: ClipRequest): Promise<AudioBuffer | null> {
    let data: ArrayBuffer | null = null;
    if (clip.audioB64) {
      const bytes = base64ToBytes(clip.audioB64);
      data = bytes.buffer.slice(bytes.byteOffset, bytes.byteOffset + bytes.byteLength) as ArrayBuffer;
    } else if (clip.url) {
      const res = await fetch(clip.url, { signal: AbortSignal.timeout(8000) });
      if (!res.ok) return null;
      data = await res.arrayBuffer();
    }
    if (!data) return null;
    return ctx.decodeAudioData(data);
  }

  private play(ctx: AudioContext, buffer: AudioBuffer): Promise<void> {
    if (ctx.state === "suspended") void ctx.resume();
    return new Promise((resolve) => {
      const src = ctx.createBufferSource();
      src.buffer = buffer;
      src.connect(ctx.destination);
      src.onended = () => resolve();
      src.start();
    });
  }

  /** Two soft sine notes, a rising fourth. Short enough not to slow the conversation. */
  private chime(ctx: AudioContext): Promise<void> {
    if (ctx.state === "suspended") void ctx.resume();
    const now = ctx.currentTime;
    const notes: Array<[number, number]> = [
      [880, 0],
      [1174.66, 0.11],
    ];
    for (const [freq, at] of notes) {
      const osc = ctx.createOscillator();
      const gain = ctx.createGain();
      osc.type = "sine";
      osc.frequency.value = freq;
      gain.gain.setValueAtTime(0.0001, now + at);
      gain.gain.exponentialRampToValueAtTime(0.18, now + at + 0.015);
      gain.gain.exponentialRampToValueAtTime(0.0001, now + at + 0.22);
      osc.connect(gain).connect(ctx.destination);
      osc.start(now + at);
      osc.stop(now + at + 0.25);
    }
    return wait(380);
  }
}

function wait(ms: number) {
  return new Promise<void>((r) => setTimeout(r, ms));
}
