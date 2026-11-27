"use client";

import { useEffect, useState } from "react";
import { createPortal } from "react-dom";
import { AnimatePresence, motion, type PanInfo } from "motion/react";
import { BadgeIndianRupee, FlaskConical, Route, Timer, Undo2, X } from "lucide-react";
import { useEngine } from "@/lib/ride/engine";
import { useRide } from "@/lib/ride/RideProvider";
import { exitFast, popItem, springPop, springSoft, stagger } from "@/lib/motion";

/**
 * Small "Demo" button that opens a bottom sheet with the route simulators (PRD step 5).
 * The sheet springs up, can be flung down to close, and renders inside the phone frame.
 */
export function DemoDrawer() {
  const [open, setOpen] = useState(false);
  const [frame, setFrame] = useState<Element | null>(null);
  const engine = useEngine();
  const ride = useRide();

  useEffect(() => {
    if (!open) return;
    const onKey = (e: KeyboardEvent) => e.key === "Escape" && setOpen(false);
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [open]);

  const run = (fn: () => void) => {
    fn();
    setOpen(false);
  };

  const onDragEnd = (_: unknown, info: PanInfo) => {
    if (info.offset.y > 80 || info.velocity.y > 500) setOpen(false);
  };

  const actions = [
    { icon: Route, label: "Simulate detour", hint: "Auto leaves the route", onClick: () => engine.simulate("detour") },
    { icon: Timer, label: "Simulate long stop", hint: "Auto stops for 3+ minutes", onClick: () => engine.simulate("long_stop") },
    { icon: Undo2, label: "Back on route", hint: "Resume normal driving", onClick: engine.backOnRoute },
    ...(ride.mode === "demo"
      ? [{ icon: BadgeIndianRupee, label: "Driver asks ₹200", hint: "Shows the fare dispute", onClick: () => engine.demoQuote(200) }]
      : []),
  ];

  return (
    <>
      <motion.button
        type="button"
        onClick={() => {
          // Render the sheet inside the phone frame, not over the laptop stage.
          setFrame(document.querySelector("[data-app-frame]"));
          setOpen(true);
        }}
        whileTap={{ scale: 0.9 }}
        transition={springPop}
        aria-haspopup="dialog"
        aria-expanded={open}
        className="flex items-center gap-1.5 rounded-chip bg-ink-3 px-2.5 py-1.5 text-[0.82rem] font-bold text-paper-2 ring-1 ring-line"
      >
        <FlaskConical aria-hidden className="size-4" strokeWidth={2} /> Demo
      </motion.button>

      {frame &&
        createPortal(
          <AnimatePresence>
            {open && (
              <>
                <motion.div
                  key="scrim"
                  className="absolute inset-0 z-40 bg-black/55"
                  initial={{ opacity: 0 }}
                  animate={{ opacity: 1 }}
                  exit={{ opacity: 0, transition: exitFast }}
                  onClick={() => setOpen(false)}
                />
                <motion.div
                  key="sheet"
                  role="dialog"
                  aria-modal="true"
                  aria-label="Demo controls"
                  className="absolute inset-x-0 bottom-0 z-50 rounded-t-surface bg-ink-2 px-5 pt-3 pb-[max(1.5rem,env(safe-area-inset-bottom))] ring-1 ring-line"
                  initial={{ y: "100%" }}
                  animate={{ y: 0, transition: springSoft }}
                  exit={{ y: "100%", transition: { duration: 0.28, ease: [0.7, 0, 0.84, 0] } }}
                  drag="y"
                  dragConstraints={{ top: 0, bottom: 0 }}
                  dragElastic={{ top: 0.05, bottom: 0.6 }}
                  onDragEnd={onDragEnd}
                >
                  <div className="mx-auto mb-4 h-1.5 w-12 rounded-full bg-line" aria-hidden />
                  <div className="flex items-center justify-between">
                    <h2 className="text-lead font-bold">Demo controls</h2>
                    <button type="button" onClick={() => setOpen(false)} className="press grid size-10 place-items-center rounded-full bg-ink-3" aria-label="Close">
                      <X aria-hidden className="size-5" />
                    </button>
                  </div>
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
                </motion.div>
              </>
            )}
          </AnimatePresence>,
          frame,
        )}
    </>
  );
}
