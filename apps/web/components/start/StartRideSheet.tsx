"use client";

import { useState } from "react";
import Link from "next/link";
import { AnimatePresence, motion } from "motion/react";
import { Check, CirclePlay, Loader2, LocateFixed, Pencil, Share2, UserRoundCog } from "lucide-react";
import { api, isDemoSite } from "@/lib/api";
import { useEngine } from "@/lib/ride/engine";
import { useProfile } from "@/lib/profile";
import { FALLBACK_START } from "@/lib/ride/route-sim";
import { failureText, locateOnce } from "@/lib/geo";
import { formatPlate, normalisePlate } from "@/lib/format";
import { plateFromText } from "@/lib/plate-text";
import { shareTripText, waShareUrl } from "@/lib/share";
import { exitFast, springPop, springSoft } from "@/lib/motion";
import { Sheet } from "@/components/ui/Sheet";
import { PlateAlternatives } from "./PlateAlternatives";
import { PlateCamera } from "./PlateCamera";


type Phase = "plate" | "confirm" | "locating" | "starting" | "unavailable" | "resetup";

/**
 * Wake phrase matched (or "Start ride" tapped) → the number plate by camera, by voice or typed →
 * Hera reads it back → POST /ride/start → the live ride begins.
 */
export function StartRideSheet({ open, onClose }: { open: boolean; onClose: () => void }) {
  const engine = useEngine();
  const { profile } = useProfile();
  const [phase, setPhase] = useState<Phase>("plate");
  const [shoot, setShoot] = useState(false); // the in-app plate camera
  const [typed, setTyped] = useState("");
  const [plate, setPlate] = useState<string | null>(null);

  const close = () => {
    onClose();
    // Reset after the exit animation.
    window.setTimeout(() => {
      setPhase("plate");
      setShoot(false);
      setTyped("");
      setPlate(null);
    }, 300);
  };

  const accept = (p: string) => {
    setPlate(p);
    setShoot(false); // the camera is already off; do not reopen it when she comes back to change the number
    setPhase("confirm");
  };

  const start = async () => {
    if (!plate || !profile) return;
    // Real start point: the phone asks permission the first time (HTTPS or localhost only).
    // Declined, unsupported or no fix within 8 s → the demo start point, so the ride still starts.
    setPhase("locating");
    const located = await locateOnce();
    const origin = located.ok ? located.position : FALLBACK_START.position;
    setPhase("starting");
    const res = await api.rideStart({
      language: profile.language,
      contacts: profile.contacts,
      wake_text: profile.wakeText,
      safe_text: profile.safeText,
      end_text: profile.endText ?? null,
      voiceprint: profile.voiceprint,
      voice_id: profile.voiceId,
      voice_sample: profile.voiceSample ?? null,
      clone_consent: profile.consent,
      plate,
      origin,
      driver_language: "kn-IN",
    });
    if (!res.ok) {
      // 422 = the server rejected her saved phrases (e.g. set up before the 3-word rule): send her
      // back to Setup instead of blaming missing keys.
      setPhase(res.reason === "http_error" && res.status === 422 ? "resetup" : "unavailable");
      return;
    }
    close();
    await engine.startLive({
      rideId: res.data.ride_id,
      wsUrl: res.data.ws_url,
      plate,
      announcement: res.data.announcement,
      origin,
      gps: located.ok,
      fallbackReason: located.ok ? undefined : failureText(located.reason),
    });
  };

  const typedPlate = plateFromText(typed) ?? (normalisePlate(typed).length >= 6 ? normalisePlate(typed) : null);

  return (
    <Sheet open={open} onClose={close} title="Start ride">
      <AnimatePresence mode="wait" initial={false}>
        <motion.div
          key={phase}
          initial={{ opacity: 0, y: 16 }}
          animate={{ opacity: 1, y: 0, transition: springSoft }}
          exit={{ opacity: 0, y: -10, transition: exitFast }}
          className="mt-4"
        >
          {phase === "plate" && (
            <div className="grid gap-4">
              {shoot && <PlateCamera onPlate={accept} onClose={() => setShoot(false)} />}
              <PlateAlternatives
                onPlate={accept}
                onCamera={() => setShoot(true)}
                onBusy={() => setShoot(false)}
              />
              <form
                onSubmit={(e) => {
                  e.preventDefault();
                  if (typedPlate) accept(typedPlate);
                }}
              >
                <label className="block">
                  <span className="text-[0.9rem] font-bold text-peach/65">Or type / dictate the number plate</span>
                  <input
                    value={typed}
                    onChange={(e) => setTyped(e.target.value)}
                    onFocus={() => setShoot(false)}
                    placeholder="KA 05 AB 1234"
                    autoCapitalize="characters"
                    autoComplete="off"
                    className="mt-1.5 w-full rounded-[18px] bg-peach/10 px-4 py-3.5 font-display text-[1.4rem] font-bold tracking-wide uppercase ring-1 ring-peach/20 placeholder:text-peach/40 focus:ring-2 focus:ring-coral focus:outline-none"
                  />
                </label>
                <button type="submit" disabled={!typedPlate} className="press mt-3 w-full rounded-[18px] bg-peach py-3.5 font-extrabold text-crimson disabled:bg-peach/15 disabled:text-peach/40">
                  Use this number
                </button>
              </form>
            </div>
          )}

          {phase === "confirm" && plate && (
            <div className="text-center">
              <p className="text-peach/65">Hera reads it back:</p>
              <motion.p initial={{ scale: 0.7 }} animate={{ scale: 1 }} transition={springPop} className="mt-2 font-display text-[2.4rem] font-extrabold tracking-wide">
                {formatPlate(plate)}
              </motion.p>
              <p lang="hi" className="mt-1 text-lead">
                सही है?
              </p>
              {!profile && <p className="mt-4 text-[0.95rem] text-mustard">Finish Setup first so Hera knows your voice and your family.</p>}
              {/* A tap-to-send convenience for a calm moment before the ride. Not the safety alert: that is silent and sent by the server. */}
              <a
                href={waShareUrl(shareTripText(plate))}
                target="_blank"
                rel="noopener noreferrer"
                className="press mt-5 flex items-center justify-center gap-2 rounded-[18px] bg-peach/10 py-3 text-[0.95rem] font-bold ring-1 ring-peach/20"
              >
                <Share2 aria-hidden className="size-4" /> Share the number on WhatsApp
              </a>
              <div className="mt-6 grid grid-cols-2 gap-2">
                <button type="button" onClick={() => setPhase("plate")} className="press flex items-center justify-center gap-2 rounded-[18px] bg-peach/10 py-3.5 font-bold ring-1 ring-peach/20">
                  <Pencil aria-hidden className="size-4" /> Change
                </button>
                <button type="button" onClick={start} disabled={!profile} className="press flex items-center justify-center gap-2 rounded-[18px] bg-peach py-3.5 font-extrabold text-crimson disabled:opacity-40">
                  <Check aria-hidden className="size-5" /> Haan, start
                </button>
              </div>
            </div>
          )}

          {phase === "locating" && (
            <div className="py-8 text-center" role="status">
              <p className="flex items-center justify-center gap-2 font-bold text-peach/90">
                <LocateFixed aria-hidden className="size-5 animate-pulse text-teal" /> Finding where you are…
              </p>
              <p className="mx-auto mt-2 max-w-[30ch] text-[0.9rem] text-peach/65">
                Allow location so the fare is measured from here. If you don&apos;t, Hera starts from {FALLBACK_START.name}.
              </p>
            </div>
          )}

          {phase === "starting" && (
            <p className="flex items-center justify-center gap-2 py-10 font-bold text-peach/80" role="status">
              <Loader2 aria-hidden className="size-5 animate-spin" /> Sharing your trip…
            </p>
          )}

          {phase === "resetup" && (
            <div>
              <p className="text-lead font-bold">Your saved phrases need updating</p>
              <p className="mt-1 text-peach/80">Hera now needs a wake phrase and a safe phrase of at least three words each. Set them up again; it takes a minute.</p>
              <Link
                href="/app/setup"
                onClick={close}
                className="press mt-5 flex w-full items-center justify-center gap-2 rounded-[18px] bg-peach py-3.5 font-extrabold text-crimson"
              >
                <UserRoundCog aria-hidden className="size-5" /> Open Setup
              </Link>
            </div>
          )}

          {phase === "unavailable" && (
            <div>
              {isDemoSite() ? (
                <>
                  <p className="text-lead font-bold">Live rides need the Hera server</p>
                  <p className="mt-1 text-peach/80">
                    This demo site has no voice server. Run <code className="font-bold text-peach">docker compose up</code> with a Sarvam key for live voice, translation and your cloned voice. The demo ride plays the whole flow.
                  </p>
                </>
              ) : (
                <>
                  <p className="text-lead font-bold">The live ride isn&apos;t available yet</p>
                  <p className="mt-1 text-peach/80">It needs the Hera server running with voice AI keys. The demo ride shows the whole flow without them.</p>
                </>
              )}
              <button
                type="button"
                onClick={() => {
                  close();
                  void engine.demo.start();
                }}
                className="press mt-5 flex w-full items-center justify-center gap-2 rounded-[18px] bg-peach py-3.5 font-extrabold text-crimson"
              >
                <CirclePlay aria-hidden className="size-5" /> Play the demo ride
              </button>
            </div>
          )}
        </motion.div>
      </AnimatePresence>
    </Sheet>
  );
}
