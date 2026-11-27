"use client";

import { MapPin } from "lucide-react";

/** Placeholder route sketch until the Leaflet map lands (Block 2). */
export function MapStrip() {
  return (
    <div className="relative h-36 overflow-hidden rounded-surface bg-ink-3 ring-1 ring-line" aria-label="Route map" role="img">
      <svg viewBox="0 0 400 140" className="absolute inset-0 size-full" aria-hidden>
        <path d="M30 110 C 120 100, 140 40, 220 50 S 330 30, 370 26" fill="none" stroke="var(--color-auto)" strokeWidth="5" strokeLinecap="round" />
        <circle cx="30" cy="110" r="8" fill="var(--color-paper)" />
        <circle cx="370" cy="26" r="8" fill="var(--color-leaf)" />
      </svg>
      <p className="absolute bottom-3 left-4 flex items-center gap-1.5 text-[0.85rem] font-bold">
        <MapPin aria-hidden className="size-4 text-leaf" /> Indiranagar Metro
      </p>
    </div>
  );
}
