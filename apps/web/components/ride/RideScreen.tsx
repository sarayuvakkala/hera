"use client";

import { useEffect, useRef, useState } from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { AnimatePresence, motion } from "motion/react";
import { ArrowRight, CirclePlay, Flag, ScanLine, UserRoundCog, Users, WifiOff } from "lucide-react";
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
 * Both states fit one phone screen: nothing scrolls except the conversation itself.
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

  const hint = !loaded
    ? " "
    : !profile
      ? "Set up once so Hera knows your voice."
      : !voiceReady
        ? "Wake phrase needs the voice AI key."
        : wake.state === "listening"
          ? null
          : wake.state === "checking"
            ? "Checking…"
            : wake.state === "denied"
              ? "Microphone blocked. Allow it in the browser."
              : wake.state === "unavailable"
                ? "Couldn't listen right now. Tap Start ride."
                : null;

  return (
    <motion.div
      className="flex min-h-full flex-1 flex-col px-6 pt-4 pb-3"
      initial="hidden"
      animate="show"
      exit={{ opacity: 0, y: -24, transition: exitFast }}
      variants={{ show: { transition: stagger(0.08) } }}
    >
      <motion.header variants={popItem} className="flex items-center justify-between">
        <Logo size={32} />
        <span className="rounded-full bg-peach/10 px-3 py-1 text-[0.8rem] font-bold text-peach ring-1 ring-peach/20 backdrop-blur">हिंदी ⇄ ಕನ್ನಡ</span>
      </motion.header>

      <motion.h1 variants={popItem} className="mt-[clamp(0.75rem,3.5dvh,2.5rem)] font-display text-[clamp(2.1rem,10vw,2.7rem)] leading-[1.02] font-extrabold text-peach">
        Speak Hindi.
        <br />
        He hears <span className="rounded-[0.2em] bg-salmon px-[0.12em] text-wine">Kannada.</span>
      </motion.h1>

      <motion.div variants={popItem} className="flex flex-1 flex-col items-center justify-center py-3">
        <button
          type="button"
          onClick={() => {
            unlockAudio();
            if (wake.state === "listening" || wake.state === "checking") wake.stop();
            else void wake.start();
          }}
          disabled={!profile || !voiceReady}
          className="rounded-full disabled:cursor-default"
          aria-label={wake.state === "off" ? `Listen for “${wakePhrase}”` : "Stop listening"}
        >
          <ListeningOrb state={orbState} caption={false} />
        </button>
        <p className="mt-3 text-center text-[0.95rem] text-peach/80" aria-live="polite">
          {hint ?? (
            <>
              {wake.state === "listening" ? "Listening for " : "Tap, then say "}
              <span lang="hi" className="font-bold text-peach">
                “{wakePhrase}”
              </span>
            </>
          )}
        </p>
      </motion.div>

      <motion.div variants={popItem} className="flex flex-col gap-2.5">
        {loaded && !profile && (
          <Link href="/app/setup" className="press flex items-center justify-center gap-2 rounded-full bg-peach/10 py-3.5 text-[1.05rem] font-extrabold text-peach ring-1 ring-peach/30 backdrop-blur">
            <UserRoundCog aria-hidden className="size-5" /> Set up (2 min)
          </Link>
        )}
        {profile && (
          <button type="button" onClick={() => setSheet(true)} className="press flex items-center justify-center gap-2 rounded-full bg-peach/10 py-3.5 text-[1.05rem] font-extrabold text-peach ring-1 ring-peach/30 backdrop-blur">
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
          className="flex items-center justify-center gap-2.5 rounded-full bg-peach py-4 text-[1.1rem] font-extrabold text-crimson shadow-[0_16px_40px_-14px_rgba(254,229,202,0.55)]"
        >
          <CirclePlay aria-hidden className="size-6" strokeWidth={2.2} />
          Play the demo ride
          <ArrowRight aria-hidden className="size-5" />
        </motion.button>
        {!profile && <p className="text-center text-[0.8rem] text-peach/60">No keys or microphone needed for the demo.</p>}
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

  // Keep the newest turn in view as the conversation grows (inside its own panel only).
  useEffect(() => {
    if (ride.transcripts.length === 0) return;
    const reduce = window.matchMedia("(prefers-reduced-motion: reduce)").matches;
    lastBubble.current?.scrollIntoView({ behavior: reduce ? "auto" : "smooth", block: "end" });
  }, [ride.transcripts.length, ride.ask, ride.routeAlert]);

  const endRide = () => {
    engine.endRide();
    router.push("/app/summary");
  };

  // Demo taps on a check-in. Only a route check-in becomes a route event; any other question
  // (e.g. "is ₹126 OK?") is simply answered, so the Alert log isn't given a fake route entry.
  const answerRoute = (ok: boolean) => {
    if (!ride.routeAlert) {
      dispatch({ type: "ask/answered" });
      return;
    }
    dispatch({ type: "server", event: { type: "route_alert", kind: ride.routeAlert.kind, state: ok ? "ok" : "escalating" } });
    if (ok) engine.backOnRoute();
  };

  return (
    <motion.div
      className="flex h-full min-h-0 flex-1 flex-col"
      initial={{ opacity: 0, y: 40 }}
      animate={{ opacity: 1, y: 0, transition: springSoft }}
      exit={{ opacity: 0, y: 30, transition: exitFast }}
    >
      <div className="flex shrink-0 flex-col gap-2.5 px-4 pt-3.5">
        <header className="flex items-center justify-between gap-3">
          <div className="min-w-0">
            <p className="font-display text-[1.35rem] leading-none font-extrabold tracking-wide text-peach tabular-nums">{formatPlate(ride.plate ?? "")}</p>
            <p className="mt-1 flex items-center gap-1.5 truncate text-[0.85rem] text-peach/75">
              <Users aria-hidden className="size-3.5 shrink-0 text-teal" strokeWidth={2.2} />
              Shared with {ride.mode === "demo" && !profile ? "Mom, Priya" : contactNames(profile?.contacts ?? [])}
            </p>
          </div>
          <div className="flex shrink-0 items-center gap-2">
            {ride.mode === "live" && ride.connection !== "open" && (
              <span className="flex items-center gap-1.5 rounded-full bg-mustard px-2.5 py-1.5 text-[0.78rem] font-bold text-wine" role="status">
                <WifiOff aria-hidden className="size-3.5" /> Reconnecting
              </span>
            )}
            {ride.mode === "demo" && engine.demo.playing && (
              <span className="relative flex size-2.5" role="img" aria-label="Demo playing">
                <span className="absolute inset-0 animate-ripple rounded-full bg-coral" />
                <span className="relative size-2.5 rounded-full bg-coral" />
              </span>
            )}
            <DemoDrawer />
          </div>
        </header>

        <MapStrip />

        {ride.fare && <FareCard fare={ride.fare} onChoose={(choice) => (choice === "end_ride" ? endRide() : dispatch({ type: "fare/choose", choice }))} />}
      </div>

      {/* The only part of the screen that scrolls. */}
      <section aria-label="Conversation" className="relative min-h-0 flex-1 overflow-y-auto overscroll-contain px-4 pt-3 pb-2 scrollbar-none">
        {ride.transcripts.length === 0 ? (
          <p className="py-6 text-center text-peach/70">
            Say where you want to go. <span lang="hi">“Indiranagar metro jaana hai.”</span>
          </p>
        ) : (
          <ul className="flex flex-col gap-3" aria-live="polite">
            {ride.transcripts.map((item) => (
              <TranscriptBubble key={item.id} item={item} />
            ))}
          </ul>
        )}
        <div ref={lastBubble} aria-hidden />
      </section>

      <div className="relative z-10 shrink-0">
        {/* The check-in sits above the dock, in the layout (not floating): the conversation above it gets shorter and
            scrolls, so a question never covers what was just said. */}
        <AnimatePresence initial={false}>
          {(ride.routeAlert || ride.ask) && (
            <motion.div key="route" className="px-3 pb-2" exit={{ opacity: 0, height: 0, transition: exitFast }}>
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
          <p role="status" className="mx-3 mb-2 rounded-[16px] bg-peach/10 px-4 py-2.5 text-[0.88rem] text-peach ring-1 ring-peach/20">
            {engine.mic === "denied" ? "Microphone is blocked. Allow it, then hold to talk." : "Hands-free listening isn't available here. Hold to talk instead."}
          </p>
        )}
        <div className="flex items-center gap-2.5 overflow-hidden border-t border-peach/10 bg-wine/50 px-3.5 py-2.5 backdrop-blur-xl">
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
            className="flex items-center gap-1.5 rounded-full bg-peach/10 px-3.5 py-3 font-bold text-peach ring-1 ring-peach/25"
          >
            <Flag aria-hidden className="size-4" /> End
          </motion.button>
        </div>
      </div>
    </motion.div>
  );
}
