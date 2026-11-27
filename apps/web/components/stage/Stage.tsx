"use client";

import { AnimatePresence, motion } from "motion/react";
import { BellRing, CirclePlay, MapPin, Siren, Volume2 } from "lucide-react";
import { useAlertLog, useRide } from "@/lib/ride/RideProvider";
import { useEngine } from "@/lib/ride/engine";
import { formatClock, formatPlate } from "@/lib/format";
import { exitFast, popItem, springPop, springSoft, stagger } from "@/lib/motion";

/** The neutral Kannada line Hera says to the driver on a route alert (PRD step 5; native check pending). */
const ROUTE_LINE_KN = "ರೂಟ್ ಬದಲಾಗಿದೆ, ದಯವಿಟ್ಟು ಮೇನ್ ರೋಡ್‌ಗೆ ಬನ್ನಿ.";

/**
 * Laptop-only "stage" beside the phone frame, for judges and the demo video:
 *  - what the driver hears (Kannada), turn by turn;
 *  - the family's phone, which receives the alert when the safe phrase is said.
 * This is NOT her screen. Her Ride screen inside the frame never shows any of the SOS state.
 */
export function Stage() {
  const ride = useRide();
  const log = useAlertLog();
  const { demo } = useEngine();

  const driverHears = [
    ...ride.transcripts
      .filter((t) => t.speaker === "you" && t.translation)
      .map((t) => ({ id: t.id, text: t.translation ?? "", kind: "her" as const })),
    ...(ride.routeAlert?.state === "asking" ? [{ id: "route", text: ROUTE_LINE_KN, kind: "hera" as const }] : []),
  ];

  const since = ride.startedAt ?? 0;
  const sos = log.filter((e) => e.kind === "sos" && e.ts >= since);
  const alerted = sos.find((e) => e.sos === "alerting");
  const dispatched = sos.find((e) => e.sos === "simulated_112");
  const cancelled = sos.find((e) => e.sos === "cancelled");
  const active = ride.mode === "live" || ride.mode === "demo";

  return (
    <aside aria-label="Demo stage" className="hidden w-[min(480px,38vw)] max-w-[480px] flex-col gap-6 self-center lg:flex">
      <motion.div initial="hidden" animate="show" variants={{ show: { transition: stagger(0.08) } }}>
        <motion.p variants={popItem} className="font-display text-[3.2rem] leading-[0.95] font-extrabold tracking-tight">
          Hera<span className="text-auto">.</span>
        </motion.p>
        <motion.p variants={popItem} className="mt-3 max-w-[38ch] text-lead text-paper-2">
          A hands-free ride companion. She speaks Hindi, the auto driver hears Kannada, and one everyday sentence quietly alerts her family.
        </motion.p>
        <motion.div variants={popItem} className="mt-5 flex items-center gap-3">
          <motion.button
            type="button"
            onClick={() => void demo.start()}
            disabled={active}
            whileHover={{ scale: 1.03 }}
            whileTap={{ scale: 0.94 }}
            transition={springPop}
            className="flex items-center gap-2 rounded-control bg-auto px-5 py-3 font-extrabold text-auto-ink disabled:opacity-40"
          >
            <CirclePlay aria-hidden className="size-5" /> {active ? "Ride in progress" : "Play demo ride"}
          </motion.button>
          <p className="text-[0.9rem] text-mute">{demo.playing ? "Playing the scripted ride…" : "No keys or mic needed."}</p>
        </motion.div>
      </motion.div>

      <section aria-label="What the driver hears" className="rounded-surface bg-ink-2 p-5 ring-1 ring-line">
        <h2 className="flex items-center gap-2 text-[0.85rem] font-bold tracking-wide text-mute uppercase">
          <Volume2 aria-hidden className="size-4 text-mint" /> What the driver hears
        </h2>
        {driverHears.length === 0 ? (
          <p className="mt-3 text-mute">Her sentences, spoken to him in Kannada, appear here.</p>
        ) : (
          <ul className="mt-3 flex max-h-56 flex-col gap-2 overflow-y-auto scrollbar-none" aria-live="polite">
            <AnimatePresence initial={false}>
              {driverHears.slice(-4).map((line) => (
                <motion.li
                  key={line.id}
                  layout="position"
                  initial={{ opacity: 0, x: -30, scale: 0.95 }}
                  animate={{ opacity: 1, x: 0, scale: 1, transition: springSoft }}
                  exit={{ opacity: 0, transition: exitFast }}
                  className="rounded-control bg-ink-3 px-4 py-3"
                >
                  <p lang="kn" className="text-[1.15rem] font-semibold">
                    {line.text}
                  </p>
                  <p className="mt-0.5 text-[0.8rem] font-bold text-mute">{line.kind === "her" ? "Her words · AI voice" : "Hera · neutral voice"}</p>
                </motion.li>
              ))}
            </AnimatePresence>
          </ul>
        )}
      </section>

      <section aria-label="Family's phone, demo view" className="rounded-surface bg-[#e9e4d8] p-5 text-[#12191c] ring-1 ring-line">
        <h2 className="flex items-center justify-between text-[0.85rem] font-bold tracking-wide uppercase opacity-70">
          <span>Family&apos;s phone · Telegram</span>
          <span className="normal-case">demo view</span>
        </h2>
        <AnimatePresence mode="popLayout" initial={false}>
          {!alerted ? (
            <motion.p key="quiet" exit={{ opacity: 0, transition: exitFast }} className="mt-3 opacity-70">
              Nothing yet. Family only hears from Hera if something is wrong.
            </motion.p>
          ) : (
            <motion.div key="alert" className="mt-3 flex flex-col gap-2">
              <motion.div
                initial={{ y: -30, opacity: 0, scale: 0.9, rotate: -2 }}
                animate={{ y: 0, opacity: 1, scale: 1, rotate: 0, transition: springPop }}
                className="rounded-control bg-white p-4 shadow-[0_10px_30px_-12px_rgba(0,0,0,0.35)]"
              >
                <p className="flex items-center gap-2 font-bold">
                  <BellRing aria-hidden className="size-5 text-[#c43d12]" /> Hera alert
                </p>
                <p className="mt-1">She may need help. Auto {formatPlate(ride.plate ?? "KA05AB1234")}, heading to Indiranagar Metro.</p>
                <p className="mt-2 flex items-center gap-1.5 text-[0.9rem] font-bold text-[#1f7d50]">
                  <MapPin aria-hidden className="size-4" /> Live location shared
                </p>
                <p className="mt-1 text-[0.8rem] opacity-60">{formatClock(alerted.ts)}</p>
              </motion.div>
              {dispatched && (
                <motion.div initial={{ y: -20, opacity: 0, scale: 0.92 }} animate={{ y: 0, opacity: 1, scale: 1, transition: springPop }} className="rounded-control bg-[#12191c] p-4 text-[#f4efe5]">
                  <p className="flex items-center gap-2 font-bold">
                    <Siren aria-hidden className="size-5 text-[#f6c514]" /> 112 message (simulated)
                  </p>
                  <p className="mt-1 text-[0.95rem]">Automated alert from Hera. Woman in danger in auto {formatPlate(ride.plate ?? "KA05AB1234")}. She speaks Hindi.</p>
                </motion.div>
              )}
              {cancelled && <p className="font-bold text-[#1f7d50]">Cancelled by her voice.</p>}
            </motion.div>
          )}
        </AnimatePresence>
      </section>
    </aside>
  );
}
