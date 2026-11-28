"use client";

import Image from "next/image";
import { AnimatePresence, motion } from "motion/react";
import { BellRing, CircleAlert, Flag, IndianRupee, Route, ShieldCheck, type LucideIcon } from "lucide-react";
import { useAlertLog } from "@/lib/ride/RideProvider";
import type { LogEntry, LogKind } from "@/lib/ride/store";
import { PHOTOS } from "@/lib/photos";
import { formatClock } from "@/lib/format";
import { cn } from "@/lib/cn";
import { popItem, springPop, stagger } from "@/lib/motion";

const KIND: Record<LogKind, { icon: LucideIcon; tone: string; label: string }> = {
  sos: { icon: BellRing, tone: "bg-coral text-wine", label: "Alert" },
  route: { icon: Route, tone: "bg-mustard text-wine", label: "Route" },
  fare: { icon: IndianRupee, tone: "bg-teal text-wine", label: "Fare" },
  error: { icon: CircleAlert, tone: "bg-peach/15 text-peach", label: "Error" },
  ride: { icon: Flag, tone: "bg-peach text-crimson", label: "Ride" },
};

function Row({ item }: { item: LogEntry }) {
  // "Silent alarm ready" and "cancelled" are status, not alarms: show them calmly.
  const calm = item.kind === "sos" && (item.sos === "armed" || item.sos === "cancelled");
  const { icon: Icon, tone, label } = calm ? { icon: ShieldCheck, tone: "bg-teal text-wine", label: "Status" } : KIND[item.kind];
  return (
    <motion.li variants={popItem} layout="position" className="flex items-center gap-3 rounded-[20px] bg-peach/10 p-3 ring-1 ring-peach/15 backdrop-blur">
      <span className={cn("grid size-10 shrink-0 place-items-center rounded-full", tone)} aria-label={label}>
        <Icon aria-hidden className="size-5" strokeWidth={2.1} />
      </span>
      <div className="min-w-0 flex-1">
        <p className="leading-snug font-bold text-cream">{item.title}</p>
        <p className="mt-0.5 truncate text-[0.82rem] text-peach/65 tabular-nums">
          {formatClock(item.ts)}
          {item.detail && <span> · {item.detail}</span>}
        </p>
      </div>
    </motion.li>
  );
}

/**
 * The only place SOS events are ever shown. Newest first. The header stays put; only the list
 * scrolls, so the screen itself never does.
 */
export default function AlertLogPage() {
  const log = useAlertLog();
  const newestFirst = [...log].reverse();
  const sosCount = log.filter((e) => e.kind === "sos").length;

  return (
    <div className="flex min-h-0 flex-1 flex-col">
      <header className="shrink-0 px-5 pt-5 pb-3">
        <div className="flex items-end justify-between gap-3">
          <h1 className="font-display text-[2rem] leading-none font-extrabold text-peach">Alert log</h1>
          {log.length > 0 && (
            <span className="rounded-full bg-peach/10 px-3 py-1 text-[0.8rem] font-bold text-peach ring-1 ring-peach/20">
              {log.length} events{sosCount > 0 && ` · ${sosCount} alert`}
            </span>
          )}
        </div>
        <p className="mt-2 text-[0.92rem] leading-snug text-peach/75">What Hera did quietly in the background. 112 is always simulated.</p>
      </header>

      {newestFirst.length === 0 ? (
        <motion.div
          className="flex flex-1 flex-col items-center justify-center px-8 pb-6 text-center"
          initial={{ opacity: 0, y: 20 }}
          animate={{ opacity: 1, y: 0 }}
          transition={springPop}
        >
          <div className="relative">
            <div className="relative size-[clamp(7rem,22dvh,9.5rem)] overflow-hidden rounded-full ring-4 ring-peach/25">
              <Image src={PHOTOS.callHome.src} alt="" fill sizes="160px" className="object-cover" placeholder="blur" />
            </div>
            <span className="absolute -right-1 bottom-1 grid size-11 place-items-center rounded-full bg-teal text-wine ring-4 ring-wine">
              <ShieldCheck aria-hidden className="size-6" strokeWidth={2} />
            </span>
          </div>
          <p className="mt-5 font-display text-[1.4rem] font-bold text-peach">All quiet</p>
          <p className="mt-1 max-w-[28ch] text-[0.95rem] text-peach/70">Route checks, fare locks and alerts from your rides show up here.</p>
        </motion.div>
      ) : (
        <motion.ul
          className="min-h-0 flex-1 space-y-2 overflow-y-auto overscroll-contain px-4 pb-4 scrollbar-none"
          initial="hidden"
          animate="show"
          variants={{ show: { transition: stagger(0.05) } }}
        >
          <AnimatePresence initial={false}>
            {newestFirst.map((item) => (
              <Row key={item.id} item={item} />
            ))}
          </AnimatePresence>
        </motion.ul>
      )}
    </div>
  );
}
