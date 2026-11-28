"use client";

import { useSyncExternalStore } from "react";
import { AnimatePresence, motion, useReducedMotion } from "motion/react";
import { AudioLines, Languages, Mic, MicOff } from "lucide-react";
import { colorHex, type AvatarChoice } from "@/lib/avatars";
import { usePrefs } from "@/lib/prefs";
import { useEngine } from "@/lib/ride/engine";
import { useRide } from "@/lib/ride/RideProvider";
import type { Talker } from "@/lib/ride/speaking";
import type { ListenState } from "@/lib/ride/store";
import { cn } from "@/lib/cn";
import { exitFast, springPop } from "@/lib/motion";
import { Face } from "@/components/avatar/AvatarPicker";

const STATE: Record<ListenState, { label: string; icon: typeof Mic }> = {
  idle: { label: "Not listening", icon: MicOff },
  listening: { label: "Listening", icon: Mic },
  translating: { label: "Translating", icon: Languages },
  speaking: { label: "Speaking", icon: AudioLines },
};

const noTalker = () => null;

/**
 * Her face and the driver's. Whoever is speaking grows, and rings and little voice notes ripple out of
 * them in their colour. Tap a face to change it. Reads the ride's listening state, never the Alert log.
 */
export function SpeakerAvatars({ onEdit }: { onEdit: () => void }) {
  const { speaking } = useEngine();
  const talker = useSyncExternalStore(speaking.subscribe, speaking.getSnapshot, noTalker);
  const { listen } = useRide();
  const { faces } = usePrefs();
  const { label, icon: Icon } = STATE[listen];

  return (
    <div className="flex items-center justify-between gap-2 px-2">
      <Speaker who="you" name="You" choice={faces.me} talker={talker} onEdit={onEdit} />
      <div className="relative flex min-w-0 flex-1 flex-col items-center">
        <VoiceLink talker={talker} color={talker ? colorHex(talker === "you" ? faces.me.color : faces.driver.color) : null} />
        <AnimatePresence mode="popLayout" initial={false}>
          <motion.p
            key={listen}
            initial={{ y: 8, opacity: 0, scale: 0.9 }}
            animate={{ y: 0, opacity: 1, scale: 1, transition: springPop }}
            exit={{ opacity: 0, transition: exitFast }}
            className={cn(
              "relative mt-1 flex items-center gap-1.5 rounded-full px-2.5 py-1 text-[0.78rem] font-bold",
              listen === "idle" ? "bg-peach/10 text-peach/70" : "bg-coral text-wine",
            )}
            aria-live="polite"
          >
            <Icon aria-hidden className="size-3.5" strokeWidth={2.4} />
            {label}
          </motion.p>
        </AnimatePresence>
      </div>
      <Speaker who="driver" name="Driver" choice={faces.driver} talker={talker} onEdit={onEdit} />
    </div>
  );
}

function Speaker({ who, name, choice, talker, onEdit }: { who: Talker; name: string; choice: AvatarChoice; talker: Talker | null; onEdit: () => void }) {
  const reduce = useReducedMotion();
  const active = talker === who;
  const quiet = talker !== null && !active;
  const color = colorHex(choice.color);

  return (
    <button
      type="button"
      onClick={onEdit}
      className="relative flex w-[4.2rem] shrink-0 flex-col items-center"
      aria-label={`${name}${active ? ", speaking" : ""}. Change faces`}
    >
      <motion.span
        className="relative grid place-items-center"
        style={{ ["--glow" as string]: color }}
        animate={{ scale: active ? 1.2 : quiet ? 0.88 : 1, opacity: quiet ? 0.7 : 1 }}
        transition={springPop}
      >
        <AnimatePresence>
          {active &&
            !reduce &&
            [0, 0.45, 0.9].map((delay) => (
              <motion.span
                key={delay}
                aria-hidden
                className="absolute inset-0 rounded-full border-2"
                style={{ borderColor: color }}
                initial={{ scale: 1, opacity: 0.8 }}
                animate={{ scale: 1.9, opacity: 0 }}
                // The exit needs its own short transition: the looping one would never finish leaving.
                exit={{ opacity: 0, transition: { duration: 0.2 } }}
                transition={{ duration: 1.35, repeat: Infinity, delay, ease: "easeOut" }}
              />
            ))}
        </AnimatePresence>
        {active && reduce && <span aria-hidden className="absolute inset-[-5px] rounded-full border-2" style={{ borderColor: color }} />}
        <Face choice={choice} size={46} className={cn(active && "shadow-[0_0_34px_-4px_var(--glow)]")} />
        {active && !reduce && <VoiceNotes color={color} side={who === "you" ? 1 : -1} />}
      </motion.span>
      <span className={cn("mt-1.5 text-[0.75rem] leading-none font-bold", active ? "text-cream" : "text-peach/70")}>
        {name}
      </span>
    </button>
  );
}

/** Little "voice note" bars that float up and out of the speaking face. */
function VoiceNotes({ color, side }: { color: string; side: 1 | -1 }) {
  return (
    <span aria-hidden className="pointer-events-none absolute inset-0">
      {[0, 1, 2, 3].map((i) => (
        <motion.span
          key={i}
          className="absolute top-1/2 left-1/2 rounded-full"
          style={{ background: color, width: 4, height: 8 + (i % 2) * 6 }}
          initial={{ x: 0, y: 0, opacity: 0 }}
          animate={{ x: side * (22 + i * 7), y: [-4, -30 - i * 6], opacity: [0, 1, 0], scaleY: [0.6, 1.4, 0.8] }}
          transition={{ duration: 1.1, repeat: Infinity, delay: i * 0.22, ease: [0.16, 1, 0.3, 1] }}
        />
      ))}
    </span>
  );
}

/** A thin line between the two faces; while someone speaks, a wave runs along it toward the listener. */
function VoiceLink({ talker, color }: { talker: Talker | null; color: string | null }) {
  const reduce = useReducedMotion();
  return (
    <svg aria-hidden viewBox="0 0 120 16" preserveAspectRatio="none" className="h-4 w-full">
      <line x1="0" y1="8" x2="120" y2="8" stroke="rgba(254,229,202,0.18)" strokeWidth="2" strokeDasharray="2 5" />
      {talker && color && !reduce && (
        <motion.path
          key={talker}
          d="M0 8 Q 7.5 0 15 8 T 30 8 T 45 8 T 60 8 T 75 8 T 90 8 T 105 8 T 120 8"
          fill="none"
          stroke={color}
          strokeWidth="2.5"
          strokeLinecap="round"
          initial={{ pathLength: 0.25, pathOffset: talker === "you" ? 0 : 0.75 }}
          animate={{ pathOffset: talker === "you" ? [0, 0.75] : [0.75, 0] }}
          transition={{ duration: 0.9, repeat: Infinity, ease: "linear" }}
        />
      )}
    </svg>
  );
}
