"use client";

import Link from "next/link";
import { motion } from "motion/react";
import { Clock3, Gauge, MapPinned, ShieldAlert } from "lucide-react";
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
        alerts: rideLog.filter((e) => e.kind === "sos" || e.kind === "route").length,
        sample: false,
      }
    : SAMPLE;

  const stats = [
    { icon: Gauge, label: "Fare", value: data.fare !== null ? `₹${data.fare}` : "Not locked" },
    { icon: Clock3, label: "Time", value: formatDuration(data.durationS) },
    { icon: ShieldAlert, label: "Alerts", value: String(data.alerts) },
  ];

  return (
    <motion.div className="px-5 pt-7 pb-10" initial="hidden" animate="show" variants={{ show: { transition: stagger(0.07) } }}>
      <motion.p variants={popItem} className="text-[0.85rem] font-bold tracking-wide text-mute uppercase">
        {data.sample ? "Sample ride" : "Ride ended"}
      </motion.p>
      <motion.h1 variants={popItem} className="mt-1 text-[2rem] font-extrabold">
        {data.sample ? "Your last ride shows up here" : "You've arrived"}
      </motion.h1>
      <motion.p variants={popItem} className="mt-1 flex items-center gap-1.5 text-paper-2">
        <MapPinned aria-hidden className="size-4 text-leaf" /> Auto {formatPlate(data.plate)} to Indiranagar Metro
      </motion.p>

      <motion.div variants={popItem} className="mt-7 rounded-surface bg-rose p-6 text-rose-ink">
        <p className="text-[0.9rem] font-bold uppercase">Pay the driver</p>
        <motion.p initial={{ scale: 0.6, rotate: -6 }} animate={{ scale: 1, rotate: 0 }} transition={{ ...springPop, delay: 0.25 }} className="mt-1 origin-left font-display text-[4rem] leading-none font-extrabold tabular-nums">
          {data.fare !== null ? `₹${data.fare}` : "Meter"}
        </motion.p>
        <p lang="kn" className="mt-3 text-[1.05rem] font-semibold">
          {data.fare !== null ? `ಒಪ್ಪಿದ ದರ ₹${data.fare}` : "ಮೀಟರ್ ದರ"}
        </p>
      </motion.div>

      <motion.dl variants={popItem} className="mt-4 grid grid-cols-3 gap-2">
        {stats.map(({ icon: Icon, label, value }) => (
          <div key={label} className="rounded-control bg-ink-3 p-3 ring-1 ring-line">
            <dt className="flex items-center gap-1 text-[0.8rem] font-bold text-mute">
              <Icon aria-hidden className="size-3.5" /> {label}
            </dt>
            <dd className="mt-1 font-display text-[1.25rem] font-bold tabular-nums">{value}</dd>
          </div>
        ))}
      </motion.dl>

      <motion.div variants={popItem} className="mt-8 flex flex-col gap-3">
        <Link href="/app/alerts" className="press rounded-control bg-ink-3 py-3.5 text-center font-bold ring-1 ring-line">
          See the alert log
        </Link>
        <Link href="/app" className="press rounded-control py-3 text-center font-bold text-mute hover:text-paper">
          Back to start
        </Link>
      </motion.div>
    </motion.div>
  );
}
