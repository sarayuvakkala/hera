"use client";

import { useState } from "react";
import { AnimatePresence, motion } from "motion/react";
import { Flag, House, Shield } from "lucide-react";
import { cn } from "@/lib/cn";
import { springPop } from "@/lib/motion";

export type PinKind = "police" | "home" | "destination";

const PIN: Record<PinKind, { icon: typeof Shield; className: string; label: string }> = {
  police: { icon: Shield, className: "bg-teal text-wine", label: "Police station" },
  home: { icon: House, className: "bg-salmon text-wine", label: "Home" },
  destination: { icon: Flag, className: "bg-mustard text-wine", label: "Destination" },
};

/**
 * A place on the map: a round icon that pops in with a spring and wiggles when tapped (the
 * animated-icon treatment from 21st.dev, on lucide icons). Homes and the destination always show
 * their name; police stations show it on tap, so the map stays readable.
 */
export function PlacePin({ kind, name, tag, delay = 0 }: { kind: PinKind; name: string; tag?: string; delay?: number }) {
  const [open, setOpen] = useState(false);
  const { icon: Icon, className, label } = PIN[kind];
  const alwaysNamed = kind !== "police";
  const text = tag ?? name;

  return (
    <motion.button
      type="button"
      onClick={() => setOpen((v) => !v)}
      initial={{ scale: 0, y: 8 }}
      animate={{ scale: 1, y: 0 }}
      transition={{ ...springPop, delay }}
      whileTap={{ scale: 0.85, rotate: [0, -12, 10, 0] }}
      className="relative flex flex-col items-center"
      aria-label={`${label}: ${name}`}
    >
      <span className={cn("grid size-8 place-items-center rounded-full shadow-[0_6px_16px_-4px_rgba(0,0,0,0.7)] ring-2 ring-wine", className)}>
        <Icon aria-hidden className="size-4" strokeWidth={2.4} />
      </span>
      <AnimatePresence>
        {(alwaysNamed || open) && (
          <motion.span
            initial={{ opacity: 0, y: -4, scale: 0.9 }}
            animate={{ opacity: 1, y: 0, scale: 1 }}
            exit={{ opacity: 0, scale: 0.9 }}
            transition={springPop}
            className="pointer-events-none absolute top-full mt-1 max-w-[9rem] truncate rounded-full bg-wine/90 px-2 py-0.5 text-[0.7rem] font-bold whitespace-nowrap text-peach ring-1 ring-peach/20"
          >
            {open && kind === "police" ? name : text}
          </motion.span>
        )}
      </AnimatePresence>
    </motion.button>
  );
}

/** Where she is: a white dot with a soft coral pulse. */
export function HerDot() {
  return (
    <span className="relative grid size-6 place-items-center" role="img" aria-label="You are here">
      <span aria-hidden className="absolute inset-[-6px] animate-ripple rounded-full bg-coral/45" />
      <span aria-hidden className="relative size-[18px] rounded-full border-[3px] border-wine bg-cream shadow-[0_0_0_3px_rgba(255,100,100,0.55)]" />
    </span>
  );
}
