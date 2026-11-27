"use client";

import dynamic from "next/dynamic";
import { useSyncExternalStore } from "react";
import { motion } from "motion/react";
import { Navigation } from "lucide-react";
import { useEngine } from "@/lib/ride/engine";
import { DESTINATION } from "@/lib/ride/route-sim";
import { springSoft } from "@/lib/motion";

// Leaflet touches `window` on import, so it only loads in the browser.
const LeafletMap = dynamic(() => import("./LeafletMap"), {
  ssr: false,
  loading: () => <div className="size-full animate-pulse bg-ink-3" />,
});

const MODE_LABEL = { driving: "On route", detour: "Off route", long_stop: "Stopped", arrived: "Arrived" } as const;

export function MapStrip() {
  const { sim } = useEngine();
  const snap = useSyncExternalStore(sim.subscribe, sim.getSnapshot, sim.getSnapshot);
  const off = snap.mode === "detour" || snap.mode === "long_stop";

  return (
    <div className="relative h-40 overflow-hidden rounded-surface ring-1 ring-line" aria-label={`Map. Heading to ${DESTINATION.name}. ${MODE_LABEL[snap.mode]}.`} role="region">
      <LeafletMap sim={sim} />
      <motion.p
        key={snap.mode}
        initial={{ y: 12, opacity: 0 }}
        animate={{ y: 0, opacity: 1 }}
        transition={springSoft}
        className={`pointer-events-none absolute top-3 left-3 z-[500] flex items-center gap-1.5 rounded-chip px-2.5 py-1 text-[0.8rem] font-bold ${off ? "bg-signal text-ink" : "bg-ink/85 text-paper"}`}
      >
        <Navigation aria-hidden className="size-3.5" strokeWidth={2.2} />
        {MODE_LABEL[snap.mode]} · {Math.round(snap.progress * 100)}%
      </motion.p>
    </div>
  );
}
