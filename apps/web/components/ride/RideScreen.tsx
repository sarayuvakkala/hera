"use client";

import { useEffect, useRef } from "react";
import { useRouter } from "next/navigation";
import { AnimatePresence, motion } from "motion/react";
import { CirclePlay, Flag, Users, WifiOff } from "lucide-react";
import { useRide, useRideDispatch } from "@/lib/ride/RideProvider";
import { useEngine } from "@/lib/ride/engine";
import { formatPlate } from "@/lib/format";
import { exitFast, popItem, springPop, springSoft, stagger } from "@/lib/motion";
import { ListeningOrb } from "./ListeningOrb";
import { TranscriptBubble } from "./TranscriptBubble";
import { FareCard } from "./FareCard";
import { RouteAlertCard } from "./RouteAlertCard";
import { MapStrip } from "./MapStrip";
import { DemoDrawer } from "./DemoDrawer";

/**
 * The Ride screen. It reads `useRide()` only, never the Alert log, so an SOS can't change it.
 */
export function RideScreen() {
  const ride = useRide();
  const active = ride.mode === "live" || ride.mode === "demo";
  return (
    <AnimatePresence mode="wait" initial={false}>
      {active ? <ActiveRide key="active" /> : <IdleHome key="idle" />}
    </AnimatePresence>
  );
}

function IdleHome() {
  const { demo } = useEngine();

  return (
    <motion.div
      className="flex min-h-full flex-col px-6 pt-8 pb-8"
      initial="hidden"
      animate="show"
      exit={{ opacity: 0, y: -24, transition: exitFast }}
      variants={{ show: { transition: stagger(0.08) } }}
    >
      <motion.header variants={popItem} className="flex items-center justify-between">
        <p className="font-display text-[1.6rem] font-extrabold tracking-tight">
          Hera<span className="text-auto">.</span>
        </p>
        <span className="rounded-chip bg-ink-3 px-2.5 py-1 text-[0.8rem] font-bold text-mute ring-1 ring-line">हिंदी ⇄ ಕನ್ನಡ</span>
      </motion.header>

      <motion.h1 variants={popItem} className="mt-10 text-hero font-extrabold">
        Speak Hindi.
        <br />
        He hears Kannada.
      </motion.h1>
      <motion.p variants={popItem} className="mt-3 max-w-[30ch] text-lead text-paper-2">
        Say your wake phrase when you get in the auto. Hera does the rest, hands-free.
      </motion.p>

      <motion.div variants={popItem} className="my-auto py-10">
        <ListeningOrb state="idle" />
        <p className="mt-3 text-center text-[0.95rem] text-mute">
          Wake phrase: <span lang="hi" className="font-bold text-paper">“Chalo Meera”</span>
        </p>
      </motion.div>

      <motion.div variants={popItem} className="flex flex-col gap-3">
        <motion.button
          type="button"
          onClick={() => demo.start()}
          whileHover={{ scale: 1.02 }}
          whileTap={{ scale: 0.94 }}
          transition={springPop}
          className="flex items-center justify-center gap-2.5 rounded-control bg-auto py-4 text-lead font-extrabold text-auto-ink shadow-[0_12px_40px_-12px_var(--color-auto)]"
        >
          <CirclePlay aria-hidden className="size-6" strokeWidth={2.2} />
          Demo ride
        </motion.button>
        <p className="text-center text-[0.85rem] text-mute">Plays a scripted ride. No keys or microphone needed.</p>
      </motion.div>
    </motion.div>
  );
}

function ActiveRide() {
  const ride = useRide();
  const dispatch = useRideDispatch();
  const engine = useEngine();
  const router = useRouter();
  const lastBubble = useRef<HTMLDivElement>(null);

  // Keep the newest turn in view as the conversation grows.
  useEffect(() => {
    if (ride.transcripts.length === 0) return;
    const reduce = window.matchMedia("(prefers-reduced-motion: reduce)").matches;
    lastBubble.current?.scrollIntoView({ behavior: reduce ? "auto" : "smooth", block: "end" });
  }, [ride.transcripts.length]);

  const endRide = () => {
    engine.endRide();
    router.push("/summary");
  };

  const answerRoute = (ok: boolean) => {
    const kind = ride.routeAlert?.kind ?? "detour";
    dispatch({ type: "server", event: { type: "route_alert", kind, state: ok ? "ok" : "escalating" } });
    if (ok) engine.backOnRoute();
  };

  return (
    <motion.div
      className="flex min-h-full flex-col"
      initial={{ opacity: 0, y: 40 }}
      animate={{ opacity: 1, y: 0, transition: springSoft }}
      exit={{ opacity: 0, y: 30, transition: exitFast }}
    >
      <div className="flex flex-col gap-4 px-5 pt-5">
        <header className="flex items-center justify-between gap-3">
          <div>
            <p className="font-display text-[1.45rem] leading-none font-extrabold tracking-wide tabular-nums">{formatPlate(ride.plate ?? "")}</p>
            <p className="mt-1.5 flex items-center gap-1.5 text-[0.9rem] text-paper-2">
              <Users aria-hidden className="size-4 text-leaf" strokeWidth={2} />
              Trip shared with Mom, Priya
            </p>
          </div>
          <div className="flex items-center gap-2">
            {ride.mode === "live" && ride.connection !== "open" && (
              <span className="flex items-center gap-1.5 rounded-chip bg-signal-soft px-2.5 py-1.5 text-[0.8rem] font-bold text-signal" role="status">
                <WifiOff aria-hidden className="size-3.5" /> Reconnecting
              </span>
            )}
            {ride.mode === "demo" && engine.demo.playing && (
              <span className="relative flex size-2.5" role="img" aria-label="Demo playing">
                <span className="absolute inset-0 animate-ripple rounded-full bg-auto" />
                <span className="relative size-2.5 rounded-full bg-auto" />
              </span>
            )}
            <DemoDrawer />
          </div>
        </header>

        <MapStrip />

        {ride.fare && <FareCard fare={ride.fare} onChoose={(choice) => (choice === "end_ride" ? endRide() : dispatch({ type: "fare/choose", choice }))} />}
      </div>

      <section aria-label="Conversation" className="flex-1 px-5 pt-6 pb-4">
        {ride.transcripts.length === 0 ? (
          <p className="py-8 text-center text-mute">Say where you want to go. “Indiranagar metro jaana hai.”</p>
        ) : (
          <ul className="flex flex-col gap-4" aria-live="polite">
            {ride.transcripts.map((item) => (
              <TranscriptBubble key={item.id} item={item} />
            ))}
          </ul>
        )}
        <div ref={lastBubble} aria-hidden className="scroll-mb-28" />
      </section>

      <div className="sticky bottom-0 z-10">
        {/* The check-in is pinned above the dock so it can't scroll out of sight. */}
        <AnimatePresence initial={false}>
          {(ride.routeAlert || ride.ask) && (
            <motion.div key="route" className="px-3 pb-2" exit={{ opacity: 0, y: 40, transition: exitFast }}>
              <RouteAlertCard
                alert={ride.routeAlert}
                ask={ride.ask}
                // Live answers go by voice (the contract has no button event); the demo takes taps.
                onAnswer={ride.mode === "demo" ? answerRoute : undefined}
              />
            </motion.div>
          )}
        </AnimatePresence>
      <div className="flex items-center gap-3 border-t border-line/60 bg-ink/90 px-5 py-3 backdrop-blur">
        <ListeningOrb state={ride.listen} size="sm" caption={false} />
        <p className="flex-1 text-[0.95rem] font-bold text-paper-2">{ride.listen === "idle" ? "Paused" : ride.listen[0]?.toUpperCase() + ride.listen.slice(1)}</p>
        <motion.button
          type="button"
          onClick={endRide}
          whileTap={{ scale: 0.92 }}
          transition={springPop}
          className="flex items-center gap-2 rounded-control bg-ink-3 px-4 py-3 font-bold ring-1 ring-line"
        >
          <Flag aria-hidden className="size-5" /> End ride
        </motion.button>
      </div>
      </div>
    </motion.div>
  );
}
