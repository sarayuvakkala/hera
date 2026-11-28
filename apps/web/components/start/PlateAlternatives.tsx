"use client";

import { useRef, useState } from "react";
import { Camera, Loader2, Mic, Square } from "lucide-react";
import { api } from "@/lib/api";
import { micSupported, startRecording } from "@/lib/audio/mic";
import { readPlateFromImage } from "@/lib/plate-ocr";
import { cn } from "@/lib/cn";

type Phase = "idle" | "photo" | "listening" | "sending";

const BUTTON =
  "press flex items-center justify-center gap-2 rounded-[18px] bg-peach/10 py-3 px-2 text-[0.95rem] font-bold ring-1 ring-peach/20 disabled:opacity-50";

/**
 * Two ways to give the number plate without typing, next to the QR scan:
 *   - photograph the back of the auto (read on her phone; the photo is never uploaded or kept)
 *   - say the number (a short recording goes to Hera's server to be turned into text, then is dropped)
 * Either way the app reads the number back to her before anything starts, so a misread is caught.
 */
export function PlateAlternatives({ onPlate, onBusy }: { onPlate: (plate: string) => void; onBusy?: () => void }) {
  const [phase, setPhase] = useState<Phase>("idle");
  const [note, setNote] = useState<string | null>(null);
  const file = useRef<HTMLInputElement>(null);
  const rec = useRef<Awaited<ReturnType<typeof startRecording>> | null>(null);
  const canSpeak = typeof window === "undefined" || micSupported();

  const photo = async (picked: File | undefined) => {
    if (!picked) return;
    setNote(null);
    setPhase("photo");
    const plate = await readPlateFromImage(picked);
    setPhase("idle");
    if (plate) onPlate(plate);
    else setNote("Hera couldn't read a number plate in that photo. Try again closer and straight on, or say or type the number.");
  };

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
      else if (res.code === "key_not_set") setNote("Speaking the number needs the voice AI key, which isn't set. Take a photo or type the number.");
      else setNote("Hera couldn't reach the server to hear the number. Take a photo or type it.");
      return;
    }
    try {
      onBusy?.();
      rec.current = await startRecording();
      setPhase("listening");
    } catch {
      setNote("Hera couldn't use the microphone. Allow it in the browser, or take a photo or type the number.");
    }
  };

  const busy = phase === "photo" || phase === "sending";
  return (
    <div>
      <div className="grid grid-cols-2 gap-2">
        <button
          type="button"
          disabled={busy || phase === "listening"}
          onClick={() => {
            onBusy?.();
            file.current?.click();
          }}
          className={BUTTON}
        >
          {phase === "photo" ? <Loader2 aria-hidden className="size-5 animate-spin" /> : <Camera aria-hidden className="size-5" />}
          {phase === "photo" ? "Reading…" : "Photograph the plate"}
        </button>
        {canSpeak && (
          <button type="button" disabled={busy} onClick={speak} aria-pressed={phase === "listening"} className={cn(BUTTON, phase === "listening" && "bg-coral text-wine ring-coral")}>
            {phase === "sending" ? <Loader2 aria-hidden className="size-5 animate-spin" /> : phase === "listening" ? <Square aria-hidden className="size-4" /> : <Mic aria-hidden className="size-5" />}
            {phase === "listening" ? "Tap when done" : phase === "sending" ? "Listening…" : "Say the plate"}
          </button>
        )}
      </div>
      <input
        ref={file}
        type="file"
        accept="image/*"
        capture="environment"
        className="sr-only"
        aria-label="Photo of the number plate"
        onChange={(e) => {
          void photo(e.target.files?.[0]);
          e.target.value = "";
        }}
      />
      {phase === "listening" && <p className="mt-2 text-[0.85rem] text-peach/70">Say it one letter or digit at a time: K A zero five A B one two three four.</p>}
      {note && (
        <p role="status" className="mt-2 text-[0.85rem] text-mustard">
          {note}
        </p>
      )}
    </div>
  );
}
