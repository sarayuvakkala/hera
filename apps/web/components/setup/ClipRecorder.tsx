"use client";

import { useRef, useState } from "react";
import { AnimatePresence, motion } from "motion/react";
import { Check, Mic, RotateCcw, Square } from "lucide-react";
import { micSupported, startRecording } from "@/lib/audio/mic";
import { cn } from "@/lib/cn";
import { exitFast, springPop } from "@/lib/motion";

/**
 * Tap to record, tap to stop. Used for the three reading clips and the phrase takes.
 * `clips` is controlled by the parent: one base64 WAV per take.
 */
export function ClipRecorder({
  takes,
  clips,
  onChange,
  prompt,
  promptLang,
}: {
  takes: number;
  clips: string[];
  onChange: (clips: string[]) => void;
  prompt?: string;
  promptLang?: string;
}) {
  const [recording, setRecording] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const rec = useRef<Awaited<ReturnType<typeof startRecording>> | null>(null);
  const done = clips.length >= takes;
  const supported = typeof window === "undefined" || micSupported();

  const toggle = async () => {
    setError(null);
    if (recording) {
      const r = rec.current;
      rec.current = null;
      setRecording(false);
      const turn = await r?.stop();
      if (!turn) {
        setError("That was too short. Try again, a little slower.");
        return;
      }
      onChange([...clips, turn.wavBase64]);
      return;
    }
    try {
      rec.current = await startRecording();
      setRecording(true);
    } catch {
      setError("Hera couldn't use the microphone. Allow it in the browser and try again.");
    }
  };

  return (
    <div className="rounded-surface bg-ink-3 p-5 ring-1 ring-line">
      {prompt && (
        <p lang={promptLang} className="text-[1.3rem] leading-snug font-semibold">
          {prompt}
        </p>
      )}
      <div className="mt-4 flex items-center gap-4">
        <motion.button
          type="button"
          onClick={toggle}
          disabled={(done && !recording) || !supported}
          whileTap={{ scale: 0.88 }}
          transition={springPop}
          aria-pressed={recording}
          aria-label={recording ? "Stop recording" : "Record"}
          className={cn(
            "relative grid size-16 shrink-0 place-items-center rounded-full disabled:opacity-40",
            recording ? "bg-signal text-ink" : "bg-rose text-rose-ink",
          )}
        >
          {recording && <span aria-hidden className="absolute inset-0 animate-ripple rounded-full bg-signal" />}
          {recording ? <Square aria-hidden className="relative size-6" fill="currentColor" /> : <Mic aria-hidden className="size-7" strokeWidth={2} />}
        </motion.button>
        <div className="flex-1">
          <p className="font-bold">{recording ? "Recording… tap to stop" : done ? "All takes recorded" : `Take ${clips.length + 1} of ${takes}`}</p>
          <ol className="mt-2 flex gap-2" aria-label="Takes">
            {Array.from({ length: takes }, (_, i) => (
              <li key={i} className="relative size-8 rounded-full bg-ink-4 ring-1 ring-line">
                <AnimatePresence>
                  {i < clips.length && (
                    <motion.span
                      initial={{ scale: 0 }}
                      animate={{ scale: 1, transition: springPop }}
                      exit={{ scale: 0, transition: exitFast }}
                      className="absolute inset-0 grid place-items-center rounded-full bg-leaf text-ink"
                    >
                      <Check aria-label={`Take ${i + 1} done`} className="size-4" strokeWidth={3} />
                    </motion.span>
                  )}
                </AnimatePresence>
              </li>
            ))}
          </ol>
        </div>
        {clips.length > 0 && !recording && (
          <button type="button" onClick={() => onChange([])} className="press grid size-11 place-items-center rounded-full bg-ink-4 text-mute" aria-label="Record again">
            <RotateCcw aria-hidden className="size-5" />
          </button>
        )}
      </div>
      {!supported && <p className="mt-3 text-[0.9rem] text-signal">Recording needs HTTPS or localhost.</p>}
      {error && (
        <p role="alert" className="mt-3 text-[0.9rem] text-signal">
          {error}
        </p>
      )}
    </div>
  );
}
