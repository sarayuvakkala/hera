"use client";

import { useEffect, useState } from "react";
import { AnimatePresence, motion } from "motion/react";
import { House, Loader2, MapPinPlus, Search, X } from "lucide-react";
import { searchPlace, type Home, type PlaceHit } from "@/lib/places";
import { FALLBACK_START } from "@/lib/ride/route-sim";
import { exitFast, springPop, springSoft } from "@/lib/motion";

/**
 * Optional: pin where a contact lives, so their home shows on the ride map. She searches by area or
 * landmark (OpenStreetMap search); the pin is kept on this phone only.
 */
export function HomePinField({ name, home, onPick }: { name: string; home: Home | undefined; onPick: (hit: PlaceHit | null) => void }) {
  const [open, setOpen] = useState(false);
  const [q, setQ] = useState("");
  const [result, setResult] = useState<{ q: string; hits: PlaceHit[] }>({ q: "", hits: [] });
  const who = name.trim() || "their";
  const searching = open && q.trim().length >= 3;
  const hits = searching && result.q === q ? result.hits : [];
  const busy = searching && result.q !== q;

  useEffect(() => {
    if (!searching) return;
    let alive = true;
    // Wait until she stops typing: one search per pause, not per letter.
    const id = window.setTimeout(() => {
      void searchPlace(q, FALLBACK_START.position).then((r) => {
        if (alive) setResult({ q, hits: r });
      });
    }, 450);
    return () => {
      alive = false;
      window.clearTimeout(id);
    };
  }, [searching, q]);

  if (home && !open) {
    return (
      <div className="mt-1.5 flex items-center gap-2 rounded-full bg-salmon/15 py-1.5 pr-1.5 pl-3 text-[0.88rem] text-peach ring-1 ring-salmon/40">
        <House aria-hidden className="size-4 shrink-0 text-salmon" />
        <span className="min-w-0 flex-1 truncate">
          Home: <span className="font-bold">{home.name}</span>
        </span>
        <button type="button" onClick={() => setOpen(true)} className="press rounded-full px-2.5 py-1 font-bold text-peach/80">
          Change
        </button>
        <button type="button" onClick={() => onPick(null)} aria-label={`Remove ${who} home`} className="press grid size-7 place-items-center rounded-full bg-peach/10">
          <X aria-hidden className="size-4" />
        </button>
      </div>
    );
  }

  if (!open) {
    return (
      <button type="button" onClick={() => setOpen(true)} className="press mt-1.5 flex items-center gap-1.5 text-[0.85rem] font-bold text-salmon">
        <MapPinPlus aria-hidden className="size-4" /> Pin {name.trim() ? `${name.trim()}'s` : "their"} home on the map (optional)
      </button>
    );
  }

  return (
    <motion.div initial={{ opacity: 0, y: -6 }} animate={{ opacity: 1, y: 0 }} transition={springSoft} className="mt-1.5 rounded-[18px] bg-peach/5 p-2 ring-1 ring-salmon/30">
      <div className="flex items-center gap-2 rounded-control bg-peach/10 px-3 ring-1 ring-peach/20 focus-within:ring-2 focus-within:ring-salmon">
        {busy ? <Loader2 aria-hidden className="size-4 shrink-0 animate-spin text-peach/60" /> : <Search aria-hidden className="size-4 shrink-0 text-peach/60" />}
        <input
          value={q}
          onChange={(e) => setQ(e.target.value)}
          placeholder="Area or landmark, e.g. Domlur"
          aria-label={`Where ${who} lives`}
          autoComplete="off"
          autoFocus
          className="min-w-0 flex-1 bg-transparent py-2.5 text-[1rem] text-cream placeholder:text-peach/40 focus:outline-none"
        />
        <button type="button" onClick={() => setOpen(false)} aria-label="Cancel" className="press grid size-7 place-items-center rounded-full">
          <X aria-hidden className="size-4 text-peach/70" />
        </button>
      </div>
      <ul className="mt-1.5 grid gap-1">
        <AnimatePresence initial={false}>
          {hits.map((h, i) => (
            <motion.li key={`${h.name}-${h.position.lat}-${h.position.lng}`} initial={{ opacity: 0, y: 6 }} animate={{ opacity: 1, y: 0, transition: { ...springPop, delay: i * 0.04 } }} exit={{ opacity: 0, transition: exitFast }}>
              <button
                type="button"
                onClick={() => {
                  onPick(h);
                  setOpen(false);
                  setQ("");
                }}
                className="press flex w-full items-start gap-2 rounded-[14px] px-2.5 py-2 text-left hover:bg-peach/10"
              >
                <House aria-hidden className="mt-0.5 size-4 shrink-0 text-salmon" />
                <span className="min-w-0">
                  <span className="block truncate font-bold text-cream">{h.name}</span>
                  {h.detail && <span className="block truncate text-[0.8rem] text-peach/60">{h.detail}</span>}
                </span>
              </button>
            </motion.li>
          ))}
        </AnimatePresence>
      </ul>
      <p className="mt-1 px-1 text-[0.75rem] leading-snug text-peach/55">Only the words you type go to OpenStreetMap search. The pin stays on this phone.</p>
    </motion.div>
  );
}
