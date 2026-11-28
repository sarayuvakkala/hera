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
      initial={{ opacity: 0, y: 60, scale: 0.94 }}
      animate={{ opacity: 1, y: 0, scale: 1 }}
      transition={springSoft}
      className="rounded-[24px] bg-wine/90 p-4 shadow-[0_-20px_50px_-10px_rgba(0,0,0,0.7)] ring-2 ring-mustard/70 backdrop-blur-xl"
    >
      <div className="flex items-center gap-3">
        <motion.span
          className="grid size-10 place-items-center rounded-full bg-mustard text-wine"
          animate={{ rotate: [0, -12, 10, -6, 0] }}
          transition={{ duration: 0.7, ease: "easeOut" }}
        >
          <Icon aria-hidden className="size-6" strokeWidth={2} />
        </motion.span>
        <div>
          <h2 className="text-[1.1rem] font-bold text-mustard">{heading}</h2>
          {alert?.state === "escalating" && <p className="text-[0.88rem] text-peach/80">No answer. Telling your family.</p>}
        </div>
      </div>
      <p lang="hi" className="mt-2.5 text-[1.15rem] leading-snug font-semibold text-cream">
        {prompt}
      </p>
      <p className="mt-0.5 text-[0.85rem] text-peach/65">Say “haan” or “nahi”.</p>
      {onAnswer && (
        <div className="mt-3 grid grid-cols-2 gap-2">
          <motion.button whileTap={{ scale: 0.92 }} transition={springPop} type="button" onClick={() => onAnswer(true)} className="flex items-center justify-center gap-2 rounded-full bg-peach py-2.5 font-bold text-crimson">
            <Check aria-hidden className="size-5" /> Haan
          </motion.button>
          <motion.button whileTap={{ scale: 0.92 }} transition={springPop} type="button" onClick={() => onAnswer(false)} className="flex items-center justify-center gap-2 rounded-full bg-peach/10 py-2.5 font-bold text-peach ring-1 ring-peach/30">
            <X aria-hidden className="size-5" /> Nahi
          </motion.button>
        </div>
      )}
    </motion.section>
  );
}
