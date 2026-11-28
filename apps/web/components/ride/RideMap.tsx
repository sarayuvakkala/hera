"use client";

import dynamic from "next/dynamic";
import { useSyncExternalStore } from "react";
import { AnimatePresence, motion } from "motion/react";
import { MapPin, Navigation } from "lucide-react";
import { useEngine } from "@/lib/ride/engine";
import { useRide } from "@/lib/ride/RideProvider";
import { DESTINATION, FALLBACK_START } from "@/lib/ride/route-sim";
import { cn } from "@/lib/cn";
import { exitFast, springSoft } from "@/lib/motion";
import type { RideMapProps } from "./RideMapInner";

// MapLibre needs `window`, so the map only loads in the browser.
export const RideMap = dynamic<RideMapProps>(() => import("./RideMapInner"), {
  ssr: false,
  loading: () => <div className="absolute inset-0 bg-[#1a050d]" />,
});

const MODE_LABEL = { driving: "On route", detour: "Off route", long_stop: "Stopped", arrived: "Arrived", live: "Live location" } as const;

/** Small status chips over the map: route state, where distances are measured from, where she's going. */
export function RideMapChips() {
  const { sim, startPoint } = useEngine();
  const ride = useRide();
  const snap = useSyncExternalStore(sim.subscribe, sim.getSnapshot, sim.getSnapshot);
  const off = snap.mode === "detour" || snap.mode === "long_stop";
  const live = snap.mode === "live";
  const place = live ? (ride.fare?.destination ?? null) : DESTINATION.name;
  const km = live && ride.fare?.distance_km != null ? ride.fare.distance_km : null;
  const startLabel =
    startPoint?.source === "gps" ? "From your location" : startPoint?.source === "fallback" ? `${startPoint.reason} · from ${FALLBACK_START.name}` : null;

  return (
    <div className="flex flex-wrap items-center gap-1.5" role="status" aria-label={`Map. ${place ? `Heading to ${place}. ` : ""}${MODE_LABEL[snap.mode]}.`}>
      <AnimatePresence mode="popLayout" initial={false}>
        <motion.span
          key={snap.mode}
          initial={{ y: 10, opacity: 0, scale: 0.9 }}
          animate={{ y: 0, opacity: 1, scale: 1, transition: springSoft }}
          exit={{ opacity: 0, transition: exitFast }}
          className={cn(
            "flex items-center gap-1.5 rounded-full px-2.5 py-1 text-[0.75rem] font-bold shadow-[0_6px_16px_-8px_rgba(0,0,0,0.8)]",
            off ? "bg-mustard text-wine" : "bg-wine/85 text-peach ring-1 ring-peach/20 backdrop-blur",
          )}
        >
          <Navigation aria-hidden className="size-3.5" strokeWidth={2.2} />
          {MODE_LABEL[snap.mode]}
          {!live && <> · {Math.round(snap.progress * 100)}%</>}
        </motion.span>
      </AnimatePresence>
      {place && (
        <span className="flex max-w-[60%] items-center gap-1 rounded-full bg-wine/85 px-2.5 py-1 text-[0.75rem] font-bold text-peach ring-1 ring-peach/20 backdrop-blur">
          <span aria-hidden>→</span>
          <span className="truncate">
            {place}
            {km !== null && <> · {km} km</>}
          </span>
        </span>
      )}
      {startLabel && (
        <span
          className={cn(
            "flex max-w-full items-center gap-1 truncate rounded-full px-2.5 py-1 text-[0.75rem] font-bold",
            startPoint?.source === "gps" ? "bg-teal text-wine" : "bg-wine/85 text-peach ring-1 ring-peach/20 backdrop-blur",
          )}
        >
          <MapPin aria-hidden className="size-3 shrink-0" strokeWidth={2.4} />
          <span className="truncate">{startLabel}</span>
        </span>
      )}
    </div>
  );
}
