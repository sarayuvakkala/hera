"use client";

import { MIN_SPEECH_MS, TURN_END_SILENCE_MS } from "../contract";
import { durationMs, resample, samplesToWavBase64, TARGET_SAMPLE_RATE } from "./wav";

/** Mic settings from the PRD: echo cancellation and noise suppression always on. */
export const MIC_CONSTRAINTS: MediaStreamConstraints = {
  audio: {
    channelCount: 1,
    echoCancellation: true,
    noiseSuppression: true,
    autoGainControl: true,
  },
  video: false,
};

export function micSupported(): boolean {
  return typeof navigator !== "undefined" && !!navigator.mediaDevices?.getUserMedia && window.isSecureContext;
}

export interface Turn {
  wavBase64: string;
  durationMs: number;
}

export interface VadHandlers {
  onSpeechStart?: () => void;
  onTurn: (turn: Turn) => void;
  onMisfire?: () => void;
}

export interface VadListener {
  start: () => Promise<void>;
  pause: () => Promise<void>;
  destroy: () => Promise<void>;
}

/**
 * Hands-free turn detection with Silero VAD. A turn ends after TURN_END_SILENCE_MS of silence;
 * anything shorter than MIN_SPEECH_MS is dropped as a misfire (horns, taps, coughs).
 * Throws if the model can't load, so the caller can fall back to hold-to-talk.
 */
export async function createVadListener(handlers: VadHandlers): Promise<VadListener> {
  const { MicVAD } = await import("@ricky0123/vad-web");
  const vad = await MicVAD.new({
    model: "v5",
    baseAssetPath: "/vad/",
    onnxWASMBasePath: "/vad/",
    startOnLoad: false,
    positiveSpeechThreshold: 0.5,
    negativeSpeechThreshold: 0.35,
    redemptionMs: TURN_END_SILENCE_MS,
    minSpeechMs: MIN_SPEECH_MS,
    preSpeechPadMs: 300,
    submitUserSpeechOnPause: false,
    getStream: () => navigator.mediaDevices.getUserMedia(MIC_CONSTRAINTS),
    onSpeechRealStart: () => handlers.onSpeechStart?.(),
    onVADMisfire: () => handlers.onMisfire?.(),
    onSpeechEnd: (audio: Float32Array) => {
      // vad-web hands us 16 kHz mono samples already.
      handlers.onTurn({ wavBase64: samplesToWavBase64(audio, TARGET_SAMPLE_RATE), durationMs: durationMs(audio) });
    },
  });
  return {
    start: () => vad.start(),
    pause: () => vad.pause(),
    destroy: async () => {
      try {
        await vad.destroy();
      } catch {
        // The mic never fully started (or is already gone): nothing left to release.
      }
    },
  };
}

/**
 * Hold-to-talk fallback (and the recorder for setup clips): MediaRecorder captures while the
 * button is held, then we decode, mix to mono and resample to 16 kHz.
 */
export async function startRecording(): Promise<{ stop: () => Promise<Turn | null>; cancel: () => void }> {
  const stream = await navigator.mediaDevices.getUserMedia(MIC_CONSTRAINTS);
  const recorder = new MediaRecorder(stream);
  const chunks: Blob[] = [];
  recorder.ondataavailable = (e) => {
    if (e.data.size > 0) chunks.push(e.data);
  };
  recorder.start();

  const release = () => stream.getTracks().forEach((t) => t.stop());

  return {
    cancel: () => {
      if (recorder.state !== "inactive") recorder.stop();
      release();
    },
    stop: () =>
      new Promise<Turn | null>((resolve) => {
        recorder.onstop = async () => {
          release();
          try {
            const blob = new Blob(chunks, { type: recorder.mimeType });
            const ctx = new AudioContext();
            const decoded = await ctx.decodeAudioData(await blob.arrayBuffer());
            void ctx.close();
            const mono = new Float32Array(decoded.length);
            for (let c = 0; c < decoded.numberOfChannels; c += 1) {
              const channel = decoded.getChannelData(c);
              for (let i = 0; i < channel.length; i += 1) mono[i] = (mono[i] ?? 0) + (channel[i] ?? 0) / decoded.numberOfChannels;
            }
            const at16k = resample(mono, decoded.sampleRate, TARGET_SAMPLE_RATE);
            const ms = durationMs(at16k);
            if (ms < MIN_SPEECH_MS) return resolve(null);
            resolve({ wavBase64: samplesToWavBase64(at16k), durationMs: ms });
          } catch {
            resolve(null);
          }
        };
        if (recorder.state !== "inactive") recorder.stop();
        else resolve(null);
      }),
  };
}
