"use client";

import { AnimatePresence, motion } from "motion/react";
import { BadgeIndianRupee, Gauge, Lock, X } from "lucide-react";
import type { FareEvent } from "@/lib/contract";
import type { FareChoice } from "@/lib/ride/store";
import { cn } from "@/lib/cn";
import { exitFast, springPop, springSoft } from "@/lib/motion";

/**
 * Fare agreement. Quoted → both say yes → a "Fare locked" stamp lands with a bounce.
 * Disputed shows the driver's ask against the meter, with three big choices.
 */
export function FareCard({ fare, onChoose }: { fare: FareEvent; onChoose: (choice: FareChoice) => void }) {
  const locked = fare.state === "locked";
  const disputed = fare.state === "disputed";
  const amount = locked ? fare.quoted ?? fare.meter : fare.meter;

  return (
    <motion.section
      layout
      aria-label="Fare"
      initial={{ opacity: 0, y: 30, scale: 0.9 }}
      animate={{ opacity: 1, y: 0, scale: 1 }}
      transition={springSoft}
      className={cn(
        "relative overflow-hidden rounded-surface p-5",
        locked ? "bg-leaf-soft ring-1 ring-leaf/50" : disputed ? "bg-signal-soft ring-1 ring-signal/50" : "bg-ink-3 ring-1 ring-line",
      )}
    >
      <div className="flex items-start justify-between gap-4">
        <div>
          <p className="flex items-center gap-1.5 text-[0.85rem] font-bold tracking-wide text-mute uppercase">
            <Gauge aria-hidden className="size-4" strokeWidth={2} />
            {locked ? "Fare locked" : disputed ? "Fare disputed" : "Meter fare"}
          </p>
          <AnimatePresence mode="popLayout" initial={false}>
            <motion.p
              key={`${fare.state}-${amount}`}
              initial={{ y: 24, opacity: 0, scale: 0.8 }}
              animate={{ y: 0, opacity: 1, scale: 1, transition: springPop }}
              exit={{ y: -16, opacity: 0, transition: exitFast }}
              className="mt-1 font-display text-hero font-extrabold tabular-nums"
            >
              ₹{amount}
            </motion.p>
          </AnimatePresence>
          <p className="mt-1 text-[0.95rem] text-paper-2">
            {locked
              ? "Both of you agreed. Hera will remind him at the end."
              : disputed
                ? `Driver asked ₹${fare.quoted ?? "?"}. Meter says ₹${fare.meter}.`
                : "Waiting for both of you to say yes."}
          </p>
        </div>
        <AnimatePresence>
          {locked && (
            <motion.div
              key="stamp"
              initial={{ scale: 2.2, rotate: -30, opacity: 0 }}
              animate={{ scale: 1, rotate: -8, opacity: 1, transition: springPop }}
              className="grid size-16 shrink-0 place-items-center rounded-full bg-leaf text-ink"
              aria-hidden
            >
              <Lock className="size-7" strokeWidth={2.2} />
            </motion.div>
          )}
        </AnimatePresence>
      </div>

      {disputed && (
        <motion.div
          initial={{ opacity: 0, y: 12 }}
          animate={{ opacity: 1, y: 0 }}
          transition={{ ...springSoft, delay: 0.1 }}
          className="mt-4 grid grid-cols-1 gap-2"
        >
          <button type="button" onClick={() => onChoose("accept_quote")} className="press flex items-center justify-center gap-2 rounded-control bg-paper py-3.5 font-bold text-ink">
            <BadgeIndianRupee aria-hidden className="size-5" /> Accept ₹{fare.quoted}
          </button>
          <button type="button" onClick={() => onChoose("use_meter")} className="press flex items-center justify-center gap-2 rounded-control bg-ink-4 py-3.5 font-bold ring-1 ring-line">
            <Gauge aria-hidden className="size-5" /> Use meter ₹{fare.meter}
          </button>
          <button type="button" onClick={() => onChoose("end_ride")} className="press flex items-center justify-center gap-2 rounded-control py-3 font-bold text-signal">
            <X aria-hidden className="size-5" /> End ride
          </button>
        </motion.div>
      )}
    </motion.section>
  );
}
