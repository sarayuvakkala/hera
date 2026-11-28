"use client";

import { AnimatePresence, motion } from "motion/react";
import { BadgeIndianRupee, Gauge, Lock, X } from "lucide-react";
import type { FareEvent } from "@/lib/contract";
import type { FareChoice } from "@/lib/ride/store";
import { cn } from "@/lib/cn";
import { exitFast, springPop, springSoft } from "@/lib/motion";

/**
 * Fare agreement, compact enough to share one screen with the map and the conversation.
 * Quoted → both say yes → a teal "locked" stamp lands with a bounce.
 * Disputed shows the driver's ask against the meter, with three choices in one row.
 */
export function FareCard({ fare, onChoose, compact = false }: { fare: FareEvent; onChoose: (choice: FareChoice) => void; compact?: boolean }) {
  const locked = fare.state === "locked";
  const disputed = fare.state === "disputed";
  const amount = locked ? fare.quoted ?? fare.meter : fare.meter;

  return (
    <motion.section
      layout
      aria-label="Fare"
      initial={{ opacity: 0, y: 24, scale: 0.92 }}
      animate={{ opacity: 1, y: 0, scale: 1 }}
      transition={springSoft}
      className={cn(
        "relative overflow-hidden backdrop-blur",
        compact ? "rounded-[16px] px-3 py-1.5" : "rounded-[22px] px-4 py-3",
        locked ? "bg-teal/15 ring-1 ring-teal/60" : disputed ? "bg-mustard/15 ring-1 ring-mustard/60" : "bg-peach/10 ring-1 ring-peach/20",
      )}
    >
      <div className="flex items-center gap-3">
        <div className="min-w-0 flex-1">
          <p className={cn("flex items-center gap-1.5 text-[0.75rem] font-bold tracking-wide uppercase", locked ? "text-teal" : disputed ? "text-mustard" : "text-peach/70")}>
            <Gauge aria-hidden className="size-3.5" strokeWidth={2.2} />
            {locked ? "Fare locked" : disputed ? "Fare disputed" : "Meter fare"}
          </p>
          <p className="mt-0.5 truncate text-[0.85rem] text-peach/80">
            {locked ? "Both of you agreed." : disputed ? `Driver asked ₹${fare.quoted ?? "?"}. Meter ₹${fare.meter}.` : "Waiting for both to say yes."}
          </p>
        </div>
        <AnimatePresence mode="popLayout" initial={false}>
          <motion.p
            key={`${fare.state}-${amount}`}
            initial={{ y: 20, opacity: 0, scale: 0.8 }}
            animate={{ y: 0, opacity: 1, scale: 1, transition: springPop }}
            exit={{ y: -14, opacity: 0, transition: exitFast }}
            className={cn("font-display leading-none font-extrabold text-peach tabular-nums", compact ? "text-[1.55rem]" : "text-[2.1rem]")}
          >
            ₹{amount}
          </motion.p>
        </AnimatePresence>
        <AnimatePresence>
          {locked && (
            <motion.span
              key="stamp"
              initial={{ scale: 2.2, rotate: -30, opacity: 0 }}
              animate={{ scale: 1, rotate: -8, opacity: 1, transition: springPop }}
              className={cn("grid shrink-0 place-items-center rounded-full bg-teal text-wine", compact ? "size-8" : "size-11")}
              aria-hidden
            >
              <Lock className="size-5" strokeWidth={2.4} />
            </motion.span>
          )}
        </AnimatePresence>
      </div>

      {disputed && (
        <motion.div initial={{ opacity: 0, y: 10 }} animate={{ opacity: 1, y: 0 }} transition={{ ...springSoft, delay: 0.08 }} className="mt-2.5 grid grid-cols-3 gap-1.5">
          <button type="button" onClick={() => onChoose("accept_quote")} className="press flex items-center justify-center gap-1 rounded-full bg-peach py-2.5 text-[0.88rem] font-bold text-crimson">
            <BadgeIndianRupee aria-hidden className="size-4" /> ₹{fare.quoted}
          </button>
          <button type="button" onClick={() => onChoose("use_meter")} className="press flex items-center justify-center gap-1 rounded-full bg-peach/15 py-2.5 text-[0.88rem] font-bold text-peach ring-1 ring-peach/30" aria-label={`Use meter, ₹${fare.meter}`}>
            <Gauge aria-hidden className="size-4" /> Meter
          </button>
          <button type="button" onClick={() => onChoose("end_ride")} className="press flex items-center justify-center gap-1 rounded-full py-2.5 text-[0.88rem] font-bold text-mustard ring-1 ring-mustard/40">
            <X aria-hidden className="size-4" /> End
          </button>
        </motion.div>
      )}
    </motion.section>
  );
}
