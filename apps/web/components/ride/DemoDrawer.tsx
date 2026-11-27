"use client";

import { useState } from "react";
import { motion } from "motion/react";
import { BadgeIndianRupee, FlaskConical, MessageSquareWarning, Route, Timer, Undo2 } from "lucide-react";
import { useEngine } from "@/lib/ride/engine";
import { useRide } from "@/lib/ride/RideProvider";
import { popItem, springPop, stagger } from "@/lib/motion";
import { Sheet } from "@/components/ui/Sheet";

/**
 * Small "Demo" button that opens a bottom sheet with the route simulators (PRD step 5),
 * plus a couple of demo-only triggers so judges can see every Ride screen state.
 */
export function DemoDrawer() {
  const [open, setOpen] = useState(false);
  const engine = useEngine();
  const ride = useRide();

  const run = (fn: () => void) => {
    fn();
    setOpen(false);
  };

  const actions = [
    { icon: Route, label: "Simulate detour", hint: "Auto leaves the route", onClick: () => engine.simulate("detour") },
    { icon: Timer, label: "Simulate long stop", hint: "Auto stops for 3+ minutes", onClick: () => engine.simulate("long_stop") },
    { icon: Undo2, label: "Back on route", hint: "Resume normal driving", onClick: engine.backOnRoute },
    ...(ride.mode === "demo"
      ? [
          { icon: BadgeIndianRupee, label: "Driver asks ₹200", hint: "Shows the fare dispute", onClick: () => engine.demoQuote(200) },
          { icon: MessageSquareWarning, label: "Hera mishears twice", hint: "Shows the Kannada phrase chips", onClick: engine.demoChips },
        ]
      : []),
  ];

  return (
    <>
      <motion.button
        type="button"
        onClick={() => setOpen(true)}
        whileTap={{ scale: 0.9 }}
        transition={springPop}
        aria-haspopup="dialog"
        aria-expanded={open}
        className="flex min-h-11 items-center gap-1.5 rounded-control bg-ink-3 px-3 text-[0.88rem] font-bold text-paper-2 ring-1 ring-line"
      >
        <FlaskConical aria-hidden className="size-4" strokeWidth={2} /> Demo
      </motion.button>

      <Sheet open={open} onClose={() => setOpen(false)} title="Demo controls">
        <p className="mt-1 text-[0.9rem] text-mute">For judges and testing. A real ride detects these from GPS.</p>
        <motion.ul className="mt-4 grid gap-2" initial="hidden" animate="show" variants={{ show: { transition: stagger(0.05, 0.08) } }}>
          {actions.map(({ icon: Icon, label, hint, onClick }) => (
            <motion.li key={label} variants={popItem}>
              <button type="button" onClick={() => run(onClick)} className="press flex w-full items-center gap-3 rounded-control bg-ink-3 p-3.5 text-left ring-1 ring-line hover:bg-ink-4">
                <span className="grid size-10 place-items-center rounded-full bg-ink-4 text-auto">
                  <Icon aria-hidden className="size-5" strokeWidth={2} />
                </span>
                <span>
                  <span className="block font-bold">{label}</span>
                  <span className="block text-[0.88rem] text-mute">{hint}</span>
                </span>
              </button>
            </motion.li>
          ))}
        </motion.ul>
      </Sheet>
    </>
  );
}
