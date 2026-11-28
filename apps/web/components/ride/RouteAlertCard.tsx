"use client";

import { motion } from "motion/react";
import { Check, MessageCircleQuestion, Route, Timer, X } from "lucide-react";
import type { AskUserEvent, RouteAlertEvent } from "@/lib/contract";
import { springPop, springSoft } from "@/lib/motion";

/**
 * The quiet check-in after a detour or a long stop (PRD step 5). Visible to her, worded so it
 * looks like an ordinary navigation prompt if the driver glances at the screen.
 * Answers go by voice ("haan" / "nahi"); the buttons are a fallback.
 */
export function RouteAlertCard({
  alert,
  ask,
  onAnswer,
}: {
  alert: RouteAlertEvent | null;
  ask: AskUserEvent | null;
  onAnswer?: (ok: boolean) => void;
}) {
  // A question with no route alert behind it (for example "is the fare OK?") must not say "Route changed".
  const aboutRoute = alert !== null;
  const Icon = !aboutRoute ? MessageCircleQuestion : alert?.kind === "long_stop" ? Timer : Route;
  const heading = !aboutRoute ? "Hera has a question" : alert?.kind === "long_stop" ? "Stopped for a while" : "Route changed";
  const prompt = ask?.prompt_text ?? (alert?.kind === "long_stop" ? "Gaadi kaafi der se ruki hai. Sab theek hai?" : "Raasta badal gaya hai. Sab theek hai?");

  return (
    <motion.section
      layout
      aria-live="assertive"
      aria-label={heading}
      initial={{ opacity: 0, y: 24 }}
      animate={{ opacity: 1, y: 0 }}
      transition={springSoft}
      className="rounded-[20px] bg-wine/90 px-3.5 py-3 ring-2 ring-mustard/70"
    >
      <div className="flex items-start gap-2.5">
        <span className="mt-0.5 grid size-8 shrink-0 place-items-center rounded-full bg-mustard text-wine">
          <Icon aria-hidden className="size-[1.15rem]" strokeWidth={2.2} />
        </span>
        <div className="min-w-0 flex-1">
          {/* Nothing here ever says an alarm is going out: the driver may glance at this screen (PRD rule 6). */}
          <h2 className="text-[0.92rem] font-bold text-mustard">{heading}</h2>
          <p lang="hi" className="mt-0.5 text-[1rem] leading-snug font-semibold text-cream">
            {prompt}
          </p>
          <p className="mt-0.5 text-[0.78rem] text-peach/65">Say “haan” or “nahi”.</p>
        </div>
      </div>
      {onAnswer && (
        <div className="mt-2.5 grid grid-cols-2 gap-2">
          <motion.button whileTap={{ scale: 0.92 }} transition={springPop} type="button" onClick={() => onAnswer(true)} className="flex items-center justify-center gap-2 rounded-full bg-peach py-2 font-bold text-crimson">
            <Check aria-hidden className="size-5" /> Haan
          </motion.button>
          <motion.button whileTap={{ scale: 0.92 }} transition={springPop} type="button" onClick={() => onAnswer(false)} className="flex items-center justify-center gap-2 rounded-full bg-peach/10 py-2 font-bold text-peach ring-1 ring-peach/30">
            <X aria-hidden className="size-5" /> Nahi
          </motion.button>
        </div>
      )}
    </motion.section>
  );
}
