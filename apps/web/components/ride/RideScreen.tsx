"use client";

import { useCallback, useEffect, useRef, useState, type RefObject } from "react";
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
import { cn } from "@/lib/cn";
import type { FareChoice } from "@/lib/ride/store";
import { exitFast, popItem, springPop, springSoft, stagger } from "@/lib/motion";
import { usePrefs } from "@/lib/prefs";
import { AvatarPicker } from "@/components/avatar/AvatarPicker";
import { Sheet } from "@/components/ui/Sheet";
import { ListeningOrb } from "./ListeningOrb";
import { TranscriptBubble } from "./TranscriptBubble";
import { FareCard } from "./FareCard";
import { RouteAlertCard } from "./RouteAlertCard";
import { RideMap, RideMapChips } from "./RideMap";
import { DemoDrawer } from "./DemoDrawer";
import { HoldToTalk } from "./HoldToTalk";
import { PhraseChips } from "./PhraseChips";
import { SpeakerAvatars } from "./SpeakerAvatars";
import { TranscriptShelf } from "./TranscriptShelf";

type Insets = { top: number; bottom: number };
type SetInsets = (next: Insets) => void;

/** Report an element's height (for the map's clear area) whenever it changes. */
function useReportHeight(ref: RefObject<HTMLElement | null>, report: (h: number) => void) {
  useEffect(() => {
    const el = ref.current;
    if (!el) return;
    const ro = new ResizeObserver(() => report(el.offsetHeight));
    ro.observe(el);
    report(el.offsetHeight);
    return () => ro.disconnect();
  }, [ref, report]);
}

/**
 * The Ride screen: a full-screen map (police stations, friends' homes, the route, her) with the ride
 * floating over it, like a ride-hailing app. It reads `useRide()` only, never the Alert log, so an SOS
 * can't change it. Nothing on the page scrolls; only the conversation in its shelf does.
 */
export function RideScreen() {
  const ride = useRide();
  const active = ride.mode === "live" || ride.mode === "demo";
  const [insets, setInsetsState] = useState<Insets>({ top: 0, bottom: 0 });
  const setInsets = useCallback<SetInsets>(
    (next) => setInsetsState((prev) => (Math.abs(prev.top - next.top) < 2 && Math.abs(prev.bottom - next.bottom) < 2 ? prev : next)),
    [],
  );
  return (
    <div className="relative min-h-0 flex-1 overflow-hidden">
      {/* One map for both states, so starting a ride glides instead of reloading the map. */}
      <RideMap variant={active ? "ride" : "idle"} insets={insets} />
      <AnimatePresence mode="wait" initial={false}>
        {active ? <ActiveRide key="active" setInsets={setInsets} /> : <IdleHome key="idle" setInsets={setInsets} />}
      </AnimatePresence>
    </div>
  );
}

function IdleHome({ setInsets }: { setInsets: SetInsets }) {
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
  const headRef = useRef<HTMLDivElement>(null);
  const footRef = useRef<HTMLDivElement>(null);
  const tops = useRef({ top: 0, bottom: 0 });
  const reportTop = useCallback((h: number) => {
    tops.current.top = h;
    setInsets({ ...tops.current });
  }, [setInsets]);
  const reportBottom = useCallback((h: number) => {
    tops.current.bottom = h;
    setInsets({ ...tops.current });
  }, [setInsets]);
  useReportHeight(headRef, reportTop);
  useReportHeight(footRef, reportBottom);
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
      className="pointer-events-none absolute inset-0 flex flex-col px-6 pt-4 pb-3 [&_a]:pointer-events-auto [&_button]:pointer-events-auto"
      initial="hidden"
      animate="show"
      exit={{ opacity: 0, y: -24, transition: exitFast }}
      variants={{ show: { transition: stagger(0.08) } }}
    >
      <div ref={headRef}>
      <motion.header variants={popItem} className="flex items-center justify-between">
        <Logo size={32} />
        <span className="rounded-full bg-peach/10 px-3 py-1 text-[0.8rem] font-bold text-peach ring-1 ring-peach/20 backdrop-blur">हिंदी ⇄ ಕನ್ನಡ</span>
      </motion.header>

      <motion.h1 variants={popItem} className="mt-[clamp(0.75rem,3.5dvh,2.5rem)] font-display text-[clamp(2.1rem,10vw,2.7rem)] [@media(max-height:820px)]:mt-3 leading-[1.02] font-extrabold text-peach">
        Speak Hindi.
        <br />
        He hears <span className="rounded-[0.2em] bg-salmon px-[0.12em] text-wine">Kannada.</span>
      </motion.h1>
      </div>

      <motion.div variants={popItem} className="flex flex-1 flex-col items-center justify-center py-3 [@media(max-height:820px)]:py-2">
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
        <p className="mt-3 rounded-full bg-wine/70 px-3.5 py-1.5 text-center text-[0.95rem] text-peach/85 backdrop-blur-md" aria-live="polite">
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

      <motion.div ref={footRef} variants={popItem} className="flex flex-col gap-2.5">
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

function ActiveRide({ setInsets }: { setInsets: SetInsets }) {
  const ride = useRide();
  const dispatch = useRideDispatch();
  const engine = useEngine();
  const router = useRouter();
  const { profile } = useProfile();
  const { faces, setFaces } = usePrefs();
  const [facesOpen, setFacesOpen] = useState(false);
  const [shelfH, setShelfH] = useState(0);
  const [headH, setHeadH] = useState(0);
  const [shelfDown, setShelfDown] = useState(true);
  const onSnap = useCallback((snap: string) => setShelfDown(snap === "peek"), []);
  const headRef = useRef<HTMLDivElement>(null);
  const insets = useRef({ top: 0, bottom: 0 });
  const handsFreeOff = ride.mode === "live" && (engine.mic === "hold_only" || engine.mic === "denied");

  const reportTop = useCallback((h: number) => {
    insets.current.top = h;
    setHeadH(h);
    setInsets({ ...insets.current });
  }, [setInsets]);
  const reportShelf = useCallback((h: number) => {
    insets.current.bottom = h;
    setShelfH(h);
    setInsets({ ...insets.current });
  }, [setInsets]);
  const latest = ride.transcripts.at(-1);
  const chooseFare = (choice: FareChoice) => (choice === "end_ride" ? endRide() : dispatch({ type: "fare/choose", choice }));
  useReportHeight(headRef, reportTop);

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
      className="pointer-events-none absolute inset-0"
      initial={{ opacity: 0, y: 40 }}
      animate={{ opacity: 1, y: 0, transition: springSoft }}
      exit={{ opacity: 0, y: 30, transition: exitFast }}
    >
      {/* Floating over the top of the map: who is driving, who knows, the fare and the route state. */}
      <div ref={headRef} className="pointer-events-auto absolute inset-x-0 top-0 z-10 flex flex-col gap-2 px-3 pt-3">
        <header className="rounded-[22px] bg-wine/85 p-2 pl-4 shadow-[0_14px_34px_-16px_rgba(0,0,0,0.9)] ring-1 ring-peach/15 backdrop-blur-xl">
          <div className="flex items-center justify-between gap-3">
          <div className="min-w-0">
            <p className="font-display text-[1.3rem] leading-none font-extrabold tracking-wide text-peach tabular-nums">{formatPlate(ride.plate ?? "")}</p>
            <p className="mt-1 flex items-center gap-1.5 truncate text-[0.82rem] text-peach/75">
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
          </div>
          {/* The fare rides in the header; a dispute needs its three buttons, so it gets the full card below. */}
          {ride.fare && ride.fare.state !== "disputed" && (
            <div className="mt-2 -ml-2">
              <FareCard fare={ride.fare} onChoose={chooseFare} compact />
            </div>
          )}
        </header>
        {ride.fare?.state === "disputed" && <FareCard fare={ride.fare} onChoose={chooseFare} />}
      </div>

      {/* Route state, just above the shelf, on the map itself (hidden while the conversation is pulled up). */}
      <AnimatePresence>
        {shelfDown && (
          <motion.div
            className="pointer-events-auto absolute right-16 left-3 z-10"
            style={{ bottom: shelfH + 26 }}
            initial={{ opacity: 0, y: 10 }}
            animate={{ opacity: 1, y: 0, transition: springSoft }}
            exit={{ opacity: 0, transition: exitFast }}
          >
            <RideMapChips />
          </motion.div>
        )}
      </AnimatePresence>

      <TranscriptShelf
        count={ride.transcripts.length}
        onVisibleHeight={reportShelf}
        onSnap={onSnap}
        reserveTop={headH}
        latest={
          // While Hera asks a question, the card is what matters: the newest line waits in the full shelf.
          ride.ask || ride.routeAlert ? null : latest ? (
            <p className="flex min-w-0 items-center gap-2 text-left">
              <span className={cn("shrink-0 text-[0.72rem] font-bold uppercase", latest.speaker === "you" ? "text-coral" : "text-teal")}>
                {latest.speaker === "you" ? "You" : latest.speaker === "driver" ? "Driver" : "Someone"}
              </span>
              <span lang={latest.speaker === "driver" ? "hi" : latest.lang.split("-")[0]} className="truncate text-[1rem] font-semibold text-cream">
                {latest.speaker === "driver" ? (latest.translation ?? latest.text) : latest.text}
              </span>
            </p>
          ) : (
            <p className="truncate text-[0.95rem] text-peach/70">
              Say where you want to go. <span lang="hi">“Indiranagar metro jaana hai.”</span>
            </p>
          )
        }
        top={<SpeakerAvatars onEdit={() => setFacesOpen(true)} />}
        bottom={
          <>
            <AnimatePresence initial={false}>
              {(ride.routeAlert || ride.ask) && (
                <motion.div key="route" className="px-3 pt-1 pb-2" exit={{ opacity: 0, height: 0, transition: exitFast }}>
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
            <div className="flex items-center gap-2.5 border-t border-peach/10 px-3.5 py-2.5">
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
          </>
        }
      >
        {ride.transcripts.length === 0 ? (
          <p className="pt-2 pb-1 text-center text-peach/70">
            Say where you want to go. <span lang="hi">“Indiranagar metro jaana hai.”</span>
          </p>
        ) : (
          <ul className="flex flex-col gap-3 pb-1" aria-live="polite">
            {ride.transcripts.map((item) => (
              <TranscriptBubble key={item.id} item={item} />
            ))}
          </ul>
        )}
      </TranscriptShelf>

      <Sheet open={facesOpen} onClose={() => setFacesOpen(false)} title="Faces for your rides">
        <p className="mb-3 text-[0.92rem] text-peach/75">Pick a face and a colour for you and for the driver. They light up when that person speaks.</p>
        <AvatarPicker value={faces} onChange={setFaces} />
      </Sheet>
    </motion.div>
  );
}
