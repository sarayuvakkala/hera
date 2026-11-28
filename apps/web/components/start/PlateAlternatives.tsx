"use client";

import { useRef, useState } from "react";
import { Camera, Loader2, Mic, Square } from "lucide-react";
import { api } from "@/lib/api";
import { micSupported, startRecording } from "@/lib/audio/mic";
import { cn } from "@/lib/cn";

type Phase = "idle" | "listening" | "sending";

const BUTTON =
  "press flex items-center justify-center gap-2 rounded-[18px] bg-peach/10 py-3 px-2 text-[0.95rem] font-bold ring-1 ring-peach/20 disabled:opacity-50";

/**
 * Two ways to give the number plate without typing (typing stays below them):
 *   - point the in-app camera at the back of the auto (read on her phone; nothing is saved or uploaded)
 *   - say the number (a short recording goes to Hera's server to be turned into text, then is dropped)
 * Either way the app reads the number back to her before anything starts, so a misread is caught.
 */
export function PlateAlternatives({ onPlate, onCamera, onBusy }: { onPlate: (plate: string) => void; onCamera: () => void; onBusy?: () => void }) {
  const [phase, setPhase] = useState<Phase>("idle");
  const [note, setNote] = useState<string | null>(null);
  const rec = useRef<Awaited<ReturnType<typeof startRecording>> | null>(null);
  const canSpeak = typeof window === "undefined" || micSupported();

  const speak = async () => {
    setNote(null);
    if (phase === "listening") {
      const recording = rec.current;
      rec.current = null;
      setPhase("sending");
      const turn = await recording?.stop();
      if (!turn) {
        setPhase("idle");
        setNote("That was too short. Tap and say the number again.");
        return;
      }
      const res = await api.plateRead(turn.wavBase64);
      setPhase("idle");
      if (res.ok && res.data.plate) onPlate(res.data.plate);
      else if (res.ok) setNote("Hera didn't catch a plate number. Say it one letter or digit at a time, like K A zero five A B one two three four.");
      else if (res.code === "key_not_set") setNote("Speaking the number needs the voice AI key, which isn't set. Use the camera or type the number.");
      else setNote("Hera couldn't reach the server to hear the number. Use the camera or type it.");
      return;
    }
    try {
      onBusy?.();
      rec.current = await startRecording();
      setPhase("listening");
    } catch {
      setNote("Hera couldn't use the microphone. Allow it in the browser, or use the camera or type the number.");
    }
  };

  const busy = phase === "sending";
  return (
    <div>
      <div className="grid grid-cols-2 gap-2">
        <button type="button" disabled={busy || phase === "listening"} onClick={onCamera} className={BUTTON}>
          <Camera aria-hidden className="size-5" />
          Read the plate with the camera
        </button>
        {canSpeak && (
          <button type="button" disabled={busy} onClick={speak} aria-pressed={phase === "listening"} className={cn(BUTTON, phase === "listening" && "bg-coral text-wine ring-coral")}>
            {phase === "sending" ? <Loader2 aria-hidden className="size-5 animate-spin" /> : phase === "listening" ? <Square aria-hidden className="size-4" /> : <Mic aria-hidden className="size-5" />}
            {phase === "listening" ? "Tap when done" : phase === "sending" ? "Listening…" : "Say the plate"}
          </button>
        )}
      </div>
      {phase === "listening" && <p className="mt-2 text-[0.85rem] text-peach/70">Say it one letter or digit at a time: K A zero five A B one two three four.</p>}
      {note && (
        <p role="status" className="mt-2 text-[0.85rem] text-mustard">
          {note}
        </p>
      )}
    </div>
  );
}
