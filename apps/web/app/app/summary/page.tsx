"use client";

import Link from "next/link";
import { motion } from "motion/react";
import { ArrowRight, Clock3, Gauge, MapPinned, ScrollText, ShieldAlert } from "lucide-react";
import { useAlertLog, useRide } from "@/lib/ride/RideProvider";
import { rideDurationSeconds } from "@/lib/ride/store";
import { formatDuration, formatPlate } from "@/lib/format";
import { popItem, springPop, stagger } from "@/lib/motion";

/** Shown before any ride has ended, so the screen is never blank. */
const SAMPLE = { plate: "KA05AB1234", fare: 126, durationS: 1260, alerts: 1, sample: true };

export default function SummaryPage() {
  const ride = useRide();
  const log = useAlertLog();

  const ended = ride.mode === "ended" && ride.startedAt !== null;
  const rideLog = ended ? log.filter((e) => e.ts >= (ride.startedAt ?? 0)) : [];
  const data = ended
    ? {
        plate: ride.plate ?? "",
        fare: ride.fare?.state === "locked" ? ride.fare.quoted ?? ride.fare.meter : null,
        durationS: rideDurationSeconds(ride),
        alerts: rideLog.filter((e) => e.alert).length,
        sample: false,
      }
    : SAMPLE;

  const stats = [
    { icon: Gauge, label: "Fare", value: data.fare !== null ? `₹${data.fare}` : "Meter", tone: "text-teal" },
    { icon: Clock3, label: "Time", value: formatDuration(data.durationS), tone: "text-salmon" },
    { icon: ShieldAlert, label: "Alerts", value: String(data.alerts), tone: "text-mustard" },
  ];

  return (
    <motion.div
      className="flex min-h-0 flex-1 flex-col overflow-y-auto px-5 pt-5 pb-4 [@media(max-height:760px)]:pt-4"
      initial="hidden"
      animate="show"
      variants={{ show: { transition: stagger(0.07) } }}
    >
      <motion.p variants={popItem} className="w-fit shrink-0 rounded-full bg-peach/10 px-3 py-1 text-[0.78rem] font-bold tracking-wide text-peach uppercase ring-1 ring-peach/20">
        {data.sample ? "Sample ride" : "Ride ended"}
      </motion.p>
      <motion.h1 variants={popItem} className="mt-3 shrink-0 font-display text-[clamp(1.8rem,8vw,2.2rem)] [@media(max-height:760px)]:mt-2 leading-[1.05] font-extrabold text-peach">
        {data.sample ? "Your last ride lands here" : "You've arrived"}
      </motion.h1>
      <motion.p variants={popItem} className="mt-1.5 flex shrink-0 items-center gap-1.5 text-[0.92rem] text-peach/75">
        <MapPinned aria-hidden className="size-4 shrink-0 text-teal" /> Auto {formatPlate(data.plate)} · Indiranagar Metro
      </motion.p>

      <motion.div variants={popItem} className="relative mt-[clamp(0.75rem,3dvh,1.5rem)] shrink-0 overflow-hidden rounded-[28px] bg-peach p-5 text-crimson [@media(max-height:760px)]:px-5 [@media(max-height:760px)]:py-4 shadow-[0_24px_60px_-24px_rgba(254,229,202,0.45)]">
        <div aria-hidden className="absolute -top-10 -right-8 size-36 rounded-full bg-salmon/60 blur-2xl" />
        <p className="relative text-[0.82rem] font-bold tracking-wide uppercase">Pay the driver</p>
        <motion.p
          initial={{ scale: 0.6, rotate: -6 }}
          animate={{ scale: 1, rotate: 0 }}
          transition={{ ...springPop, delay: 0.25 }}
          className="relative mt-1 origin-left font-display text-[clamp(3rem,14vw,4rem)] leading-none [@media(max-height:760px)]:text-[3rem] font-extrabold tabular-nums"
        >
          {data.fare !== null ? `₹${data.fare}` : "Meter"}
        </motion.p>
        <p lang="kn" className="relative mt-2 text-[1rem] [@media(max-height:760px)]:mt-1 font-semibold text-wine/80">
          {data.fare !== null ? `ಒಪ್ಪಿದ ದರ ₹${data.fare}` : "ಮೀಟರ್ ದರ"}
        </p>
      </motion.div>

      <motion.dl variants={popItem} className="mt-3 grid shrink-0 grid-cols-3 gap-2">
        {stats.map(({ icon: Icon, label, value, tone }) => (
          <div key={label} className="rounded-[20px] bg-peach/10 p-3 ring-1 [@media(max-height:760px)]:py-2.5 ring-peach/15 backdrop-blur">
            <dt className="flex items-center gap-1 text-[0.78rem] font-bold text-peach/70">
              <Icon aria-hidden className={`size-3.5 ${tone}`} /> {label}
            </dt>
            <dd className="mt-1 font-display text-[1.2rem] font-bold text-cream tabular-nums">{value}</dd>
          </div>
        ))}
      </motion.dl>

      <motion.div variants={popItem} className="mt-auto flex shrink-0 flex-col gap-2 pt-4 [@media(max-height:760px)]:pt-3">
        <Link href="/app" className="press flex items-center justify-center gap-2 rounded-full bg-peach py-3.5 text-[1.05rem] font-extrabold text-crimson">
          New ride <ArrowRight aria-hidden className="size-5" />
        </Link>
        <Link href="/app/alerts" className="press flex items-center justify-center gap-2 rounded-full bg-peach/10 py-3 font-bold text-peach ring-1 ring-peach/25">
          <ScrollText aria-hidden className="size-4" /> See the alert log
        </Link>
      </motion.div>
    </motion.div>
  );
}
