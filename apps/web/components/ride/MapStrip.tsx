"use client";

import dynamic from "next/dynamic";
import { useSyncExternalStore } from "react";
import { motion } from "motion/react";
import { MapPin, Navigation } from "lucide-react";
import { useEngine } from "@/lib/ride/engine";
import { useRide } from "@/lib/ride/RideProvider";
import { DESTINATION, FALLBACK_START } from "@/lib/ride/route-sim";
import { springSoft } from "@/lib/motion";

// Leaflet touches `window` on import, so it only loads in the browser.
const LeafletMap = dynamic(() => import("./LeafletMap"), {
  ssr: false,
  loading: () => <div className="size-full animate-pulse bg-peach/10" />,
});

const MODE_LABEL = { driving: "On route", detour: "Off route", long_stop: "Stopped", arrived: "Arrived", live: "Live location" } as const;

export function MapStrip() {
  const { sim, startPoint } = useEngine();
  const ride = useRide();
  // Live rides only: say where distances (and so the fare) are measured from.
  const startLabel =
    startPoint?.source === "gps" ? "From your location" : startPoint?.source === "fallback" ? `${startPoint.reason} · from ${FALLBACK_START.name}` : null;
  const snap = useSyncExternalStore(sim.subscribe, sim.getSnapshot, sim.getSnapshot);
  const off = snap.mode === "detour" || snap.mode === "long_stop";
  // The demo ride always goes to Indiranagar. A live ride goes where she said, once the server has found it.
  const live = snap.mode === "live";
  const place = live ? (ride.fare?.destination ?? null) : DESTINATION.name;
  const km = live && ride.fare?.distance_km != null ? ride.fare.distance_km : null;

  return (
    <div className="relative isolate h-[clamp(5.5rem,15dvh,8.5rem)] shrink-0 overflow-hidden rounded-[22px] ring-1 ring-peach/20" aria-label={`Map. ${place ? `Heading to ${place}. ` : ""}${MODE_LABEL[snap.mode]}.`} role="region">
      <LeafletMap sim={sim} />
      <motion.p
        key={snap.mode}
        initial={{ y: 12, opacity: 0 }}
        animate={{ y: 0, opacity: 1 }}
        transition={springSoft}
        className={`pointer-events-none absolute top-3 left-3 z-[500] flex items-center gap-1.5 rounded-full px-2.5 py-1 text-[0.78rem] font-bold ${off ? "bg-mustard text-wine" : "bg-wine/85 text-peach"}`}
      >
        <Navigation aria-hidden className="size-3.5" strokeWidth={2.2} />
        {MODE_LABEL[snap.mode]}
        {snap.mode !== "live" && <> · {Math.round(snap.progress * 100)}%</>}
      </motion.p>
      {live && place && (
        <p className="pointer-events-none absolute right-2 bottom-2 z-[500] flex max-w-[52%] items-center gap-1 rounded-full bg-wine/90 px-2.5 py-1 text-[0.72rem] font-bold text-peach">
          <span aria-hidden>→</span>
          <span className="truncate">
            {place}
            {km !== null && <> · {km} km</>}
          </span>
        </p>
      )}
      {startLabel && (
        <p
          className={`pointer-events-none absolute bottom-2 left-2 z-[500] flex ${live && place ? "max-w-[44%]" : "max-w-[calc(100%-1rem)]"} items-center gap-1 truncate rounded-full px-2.5 py-1 text-[0.72rem] font-bold ${startPoint?.source === "gps" ? "bg-teal text-wine" : "bg-wine/85 text-peach"}`}
        >
          <MapPin aria-hidden className="size-3 shrink-0" strokeWidth={2.4} />
          <span className="truncate">{startLabel}</span>
        </p>
      )}
    </div>
  );
}
