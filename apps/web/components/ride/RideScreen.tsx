"use client";

import { useEffect, useRef, useState } from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { AnimatePresence, motion } from "motion/react";
import { CirclePlay, Flag, ScanLine, UserRoundCog, Users, WifiOff } from "lucide-react";
import { useVoiceAiReady } from "@/lib/health";
import { EXAMPLE_WAKE, contactNames, useProfile } from "@/lib/profile";
import { useWakeListener } from "@/lib/ride/useWakeListener";
import { StartRideSheet } from "@/components/start/StartRideSheet";
import { Logo } from "@/components/brand/Logo";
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
import { HoldToTalk } from "./HoldToTalk";
import { PhraseChips } from "./PhraseChips";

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
  const { demo, unlockAudio } = useEngine();
  const { profile, loaded } = useProfile();
  const voiceReady = useVoiceAiReady();
  const [sheet, setSheet] = useState(false);
  const wake = useWakeListener({
    wakeText: profile?.wakeText ?? EXAMPLE_WAKE,
    voiceprint: profile?.voiceprint ?? null,
    onMatch: () => setSheet(true),
  });
  const wakePhrase = profile?.wakeText ?? EXAMPLE_WAKE;
  const orbState = wake.state === "listening" ? "listening" : wake.state === "checking" ? "translating" : "idle";

  return (
    <motion.div
      className="relative isolate flex min-h-full flex-col px-6 pt-8 pb-8"
      initial="hidden"
      animate="show"
      exit={{ opacity: 0, y: -24, transition: exitFast }}
      variants={{ show: { transition: stagger(0.08) } }}
    >
      {/* Warm crimson light from the top and a coral glow behind the orb, so the screen isn't flat. */}
      <div
        aria-hidden
        className="pointer-events-none absolute inset-0 -z-10 bg-[radial-gradient(90%_45%_at_50%_0%,color-mix(in_oklab,var(--color-crimson)_60%,transparent),transparent),radial-gradient(45%_25%_at_50%_58%,color-mix(in_oklab,var(--color-coral)_22%,transparent),transparent)]"
      />
      <motion.header variants={popItem} className="flex items-center justify-between">
        <Logo size={34} tone="theme" />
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

      <motion.div variants={popItem} className="my-auto py-8">
        <button
          type="button"
          onClick={() => {
            unlockAudio();
            if (wake.state === "listening" || wake.state === "checking") wake.stop();
            else void wake.start();
          }}
          disabled={!profile || !voiceReady}
          className="mx-auto block rounded-full disabled:cursor-default"
          aria-label={wake.state === "off" ? `Listen for “${wakePhrase}”` : "Stop listening"}
        >
          <ListeningOrb state={orbState} caption={false} />
        </button>
        <p className="mt-4 text-center text-[0.95rem] text-mute" aria-live="polite">
          {!loaded ? (
            "\u00a0"
          ) : !profile ? (
            "Set up once so Hera knows your voice."
          ) : !voiceReady ? (
            "Wake phrase needs the voice AI key. Try the demo."
          ) : wake.state === "listening" ? (
            <>
              Listening for <span lang="hi" className="font-bold text-paper">“{wakePhrase}”</span>
            </>
          ) : wake.state === "checking" ? (
            "Checking…"
          ) : wake.state === "denied" ? (
            "Microphone blocked. Allow it in the browser settings."
          ) : wake.state === "unavailable" ? (
            "Couldn't listen right now. Tap Start ride instead."
          ) : (
            <>
              Tap the circle, then say <span lang="hi" className="font-bold text-paper">“{wakePhrase}”</span>
            </>
          )}
        </p>
      </motion.div>

      <motion.div variants={popItem} className="flex flex-col gap-3">
        {loaded && !profile && (
          <Link href="/app/setup" className="press flex items-center justify-center gap-2 rounded-control bg-paper py-4 text-lead font-extrabold text-ink">
            <UserRoundCog aria-hidden className="size-5" /> Set up (2 min)
          </Link>
        )}
        {profile && (
          <button type="button" onClick={() => setSheet(true)} className="press flex items-center justify-center gap-2 rounded-control bg-paper py-4 text-lead font-extrabold text-ink">
            <ScanLine aria-hidden className="size-5" /> Start ride
          </button>
        )}
        <motion.button
          type="button"
          onClick={() => {
            wake.stop();
            void demo.start();
          }}
          whileHover={{ scale: 1.02 }}
          whileTap={{ scale: 0.94 }}
          transition={springPop}
          className="flex items-center justify-center gap-2.5 rounded-control bg-rose py-4 text-lead font-extrabold text-rose-ink shadow-[0_12px_40px_-12px_var(--color-rose)]"
        >
          <CirclePlay aria-hidden className="size-6" strokeWidth={2.2} />
          Demo ride
        </motion.button>
        <p className="text-center text-[0.85rem] text-mute">The demo plays a scripted ride. No keys or microphone needed.</p>
      </motion.div>

      <StartRideSheet open={sheet} onClose={() => setSheet(false)} />
    </motion.div>
  );
}

function ActiveRide() {
  const ride = useRide();
  const dispatch = useRideDispatch();
  const engine = useEngine();
  const router = useRouter();
  const lastBubble = useRef<HTMLDivElement>(null);
  const { profile } = useProfile();
  const handsFreeOff = ride.mode === "live" && (engine.mic === "hold_only" || engine.mic === "denied");

  // Keep the newest turn in view as the conversation grows.
  useEffect(() => {
    if (ride.transcripts.length === 0) return;
    const reduce = window.matchMedia("(prefers-reduced-motion: reduce)").matches;
    lastBubble.current?.scrollIntoView({ behavior: reduce ? "auto" : "smooth", block: "end" });
  }, [ride.transcripts.length]);

  const endRide = () => {
    engine.endRide();
    router.push("/app/summary");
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
              Trip shared with {ride.mode === "demo" && !profile ? "Mom, Priya" : contactNames(profile?.contacts ?? [])}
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
                <span className="absolute inset-0 animate-ripple rounded-full bg-rose" />
                <span className="relative size-2.5 rounded-full bg-rose" />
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
        <PhraseChips items={ride.chips} />
        {handsFreeOff && (
          <p role="status" className="mx-3 mb-2 rounded-control bg-ink-3 px-4 py-2.5 text-[0.9rem] text-paper-2 ring-1 ring-line">
            {engine.mic === "denied" ? "Microphone is blocked. Allow it, then hold to talk." : "Hands-free listening isn't available here. Hold to talk instead."}
          </p>
        )}
      <div className="flex items-center gap-3 border-t border-line/60 bg-ink/90 px-4 py-3 backdrop-blur">
        <div aria-live="polite" className="shrink-0">
          <ListeningOrb state={ride.listen} size="sm" caption={false} />
          <span className="sr-only">{ride.listen}</span>
        </div>
        <HoldToTalk disabled={ride.mode !== "live"} label={ride.mode === "live" ? "Hold to talk" : "Hold to talk (live)"} />
        <motion.button
          type="button"
          onClick={endRide}
          whileTap={{ scale: 0.9 }}
          transition={springPop}
          aria-label="End ride"
          className="flex items-center gap-2 rounded-control bg-ink-3 px-3.5 py-3.5 font-bold ring-1 ring-line"
        >
          <Flag aria-hidden className="size-5" /> End
        </motion.button>
      </div>
      </div>
    </motion.div>
  );
}
