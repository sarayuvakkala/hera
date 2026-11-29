"use client";

import { AnimatePresence, motion, useReducedMotion } from "motion/react";
import { Languages, Mic, MicOff } from "lucide-react";
import type { ListenState } from "@/lib/ride/store";
import { cn } from "@/lib/cn";
import { exitFast, springPop } from "@/lib/motion";

const COPY: Record<ListenState, { label: string; hindi: string }> = {
  idle: { label: "Not listening", hindi: "अभी नहीं सुन रही" },
  listening: { label: "Listening", hindi: "सुन रही हूँ" },
  translating: { label: "Translating", hindi: "अनुवाद हो रहा है" },
  speaking: { label: "Speaking", hindi: "बोल रही हूँ" },
};

/** Five bars that bounce while Hera is speaking: a tiny audio visualiser. */
function Bars() {
  const reduce = useReducedMotion();
  if (reduce) {
    return (
      <div className="flex h-9 items-center gap-[5px]" aria-hidden>
        {[14, 26, 32, 22, 12].map((h, i) => (
          <span key={i} className="w-[5px] rounded-full bg-wine" style={{ height: h }} />
        ))}
      </div>
    );
  }
  return (
    <div className="flex h-9 items-center gap-[5px]" aria-hidden>
      {[0.55, 0.9, 1, 0.75, 0.5].map((peak, i) => (
        <motion.span
          key={i}
          className="w-[5px] rounded-full bg-wine"
          initial={{ height: 6 }}
          animate={{ height: [6, 36 * peak, 10, 30 * peak, 6] }}
          transition={{ duration: 1.1, repeat: Infinity, delay: i * 0.09, ease: [0.45, 0, 0.55, 1] }}
        />
      ))}
    </div>
  );
}

/**
 * The big voice-state indicator. Listening ripples outward; speaking shows bouncing bars;
 * every state change lands with a springy pop so it reads from arm's length.
 */
export function ListeningOrb({ state, size = "lg", caption = true }: { state: ListenState; size?: "lg" | "sm"; caption?: boolean }) {
  const lit = state !== "idle";
  const big = size === "lg";
  const Icon = state === "idle" ? MicOff : state === "translating" ? Languages : Mic;

  return (
    <div className="flex flex-col items-center gap-4">
      <div className={cn("relative grid place-items-center", big ? "size-[clamp(7rem,21dvh,11rem)] [@media(max-height:820px)]:size-[6.5rem]" : "size-14")} role="img" aria-label={`Hera: ${COPY[state].label}`}>
        {state === "listening" &&
          [0, 0.6, 1.2].map((delay) => (
            <span
              key={delay}
              aria-hidden
              className="absolute inset-0 animate-ripple rounded-full border-2 border-coral/70"
              style={{ animationDelay: `${delay}s` }}
            />
          ))}
        <motion.div
          className={cn(
            "relative grid place-items-center rounded-full",
            big ? "size-[clamp(5.75rem,17dvh,9rem)] [@media(max-height:820px)]:size-[5.25rem]" : "size-12",
            lit ? "bg-coral text-wine shadow-[0_0_60px_-8px_var(--color-coral)]" : "bg-peach/10 text-peach ring-1 ring-peach/25 backdrop-blur",
            state === "idle" && big && "animate-breathe",
          )}
          animate={{ scale: state === "speaking" ? 1.06 : state === "translating" ? 0.94 : 1 }}
          transition={springPop}
        >
          <AnimatePresence mode="popLayout" initial={false}>
            <motion.div
              key={state === "speaking" ? "bars" : state}
              initial={{ scale: 0.4, opacity: 0, rotate: -20 }}
              animate={{ scale: 1, opacity: 1, rotate: 0, transition: springPop }}
              exit={{ scale: 0.6, opacity: 0, transition: exitFast }}
            >
              {state === "speaking" && big ? (
                <Bars />
              ) : (
                <Icon aria-hidden className={big ? "size-11" : "size-5"} strokeWidth={1.75} />
              )}
            </motion.div>
          </AnimatePresence>
        </motion.div>
      </div>
      {caption && big && (
        <div className="text-center" aria-live="polite">
          <AnimatePresence mode="wait" initial={false}>
            <motion.p
              key={state}
              initial={{ y: 10, opacity: 0 }}
              animate={{ y: 0, opacity: 1, transition: springPop }}
              exit={{ y: -8, opacity: 0, transition: exitFast }}
              className="font-display text-lead font-bold"
            >
              {COPY[state].label}
              <span lang="hi" className="mt-0.5 block text-[0.95rem] font-normal text-peach/70">
                {COPY[state].hindi}
              </span>
            </motion.p>
          </AnimatePresence>
        </div>
      )}
    </div>
  );
}
