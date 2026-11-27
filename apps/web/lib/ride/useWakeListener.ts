"use client";

import { useCallback, useEffect, useRef, useState } from "react";
import { api } from "../api";
import { createVadListener, micSupported, type VadListener } from "../audio/mic";

export type WakeState = "off" | "listening" | "checking" | "unavailable" | "denied";

/**
 * Idle listening for her wake phrase (PRD step 2). Each VAD turn goes to POST /wake/check with her
 * stored wake text and voiceprint; a match calls `onMatch`. Started from a tap, because browsers
 * only grant the microphone after a user gesture.
 */
export function useWakeListener(opts: { wakeText: string; voiceprint: string | null; onMatch: () => void }) {
  const [state, setState] = useState<WakeState>("off");
  const vad = useRef<VadListener | null>(null);
  const optsRef = useRef(opts);
  useEffect(() => {
    optsRef.current = opts;
  }, [opts]);

  const stop = useCallback(() => {
    void vad.current?.destroy();
    vad.current = null;
    setState("off");
  }, []);

  const start = useCallback(async () => {
    if (!micSupported()) {
      setState("unavailable");
      return;
    }
    setState("listening");
    try {
      vad.current = await createVadListener({
        onTurn: async (turn) => {
          setState("checking");
          const { wakeText, voiceprint } = optsRef.current;
          const res = await api.wakeCheck({ audio_b64: turn.wavBase64, wake_text: wakeText, voiceprint });
          if (res.ok && res.data.matched) {
            void vad.current?.destroy();
            vad.current = null;
            setState("off");
            optsRef.current.onMatch();
            return;
          }
          if (!res.ok) {
            void vad.current?.destroy();
            vad.current = null;
            setState("unavailable");
            return;
          }
          setState("listening");
        },
      });
      await vad.current.start();
    } catch (err) {
      setState(err instanceof DOMException && err.name === "NotAllowedError" ? "denied" : "unavailable");
    }
  }, []);

  useEffect(() => () => void vad.current?.destroy(), []);

  return { state, start, stop };
}
