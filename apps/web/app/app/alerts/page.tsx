"use client";

import { AnimatePresence, motion } from "motion/react";
import { BellRing, CircleAlert, Flag, IndianRupee, Route, ShieldCheck, type LucideIcon } from "lucide-react";
import { useAlertLog } from "@/lib/ride/RideProvider";
import type { LogEntry, LogKind } from "@/lib/ride/store";
import { formatClock } from "@/lib/format";
import { cn } from "@/lib/cn";
import { popItem, stagger } from "@/lib/motion";

const KIND: Record<LogKind, { icon: LucideIcon; tone: string }> = {
  sos: { icon: BellRing, tone: "bg-signal text-ink" },
  route: { icon: Route, tone: "bg-signal-soft text-signal ring-1 ring-signal/40" },
  fare: { icon: IndianRupee, tone: "bg-leaf-soft text-leaf ring-1 ring-leaf/40" },
  error: { icon: CircleAlert, tone: "bg-ink-4 text-mute" },
  ride: { icon: Flag, tone: "bg-ink-4 text-paper" },
};

function Row({ item }: { item: LogEntry }) {
  const { icon: Icon, tone } = KIND[item.kind];
  return (
    <motion.li variants={popItem} layout="position" className="flex gap-3.5">
      <span className={cn("mt-0.5 grid size-10 shrink-0 place-items-center rounded-full", tone)}>
        <Icon aria-hidden className="size-5" strokeWidth={2} />
      </span>
      <div className="min-w-0 flex-1 border-b border-line/60 pb-4">
        <p className="font-bold leading-snug">{item.title}</p>
        <p className="mt-0.5 text-[0.88rem] text-mute tabular-nums">
          {formatClock(item.ts)}
          {item.detail && <span> · {item.detail}</span>}
        </p>
      </div>
    </motion.li>
  );
}

/**
 * The only place SOS events are ever shown. Newest first.
 */
export default function AlertLogPage() {
  const log = useAlertLog();
  const newestFirst = [...log].reverse();

  return (
    <div className="px-5 pt-7 pb-10">
      <h1 className="text-[2rem] font-extrabold">Alert log</h1>
      <p className="mt-1 text-paper-2">What Hera did in the background, and when. 112 is always simulated.</p>

      {newestFirst.length === 0 ? (
        <div className="mt-16 flex flex-col items-center text-center">
          <span className="grid size-16 place-items-center rounded-full bg-leaf-soft text-leaf">
            <ShieldCheck aria-hidden className="size-8" strokeWidth={1.75} />
          </span>
          <p className="mt-4 text-lead font-bold">Nothing here yet</p>
          <p className="mt-1 max-w-[28ch] text-mute">Route checks, fare locks and alerts from your rides show up here.</p>
        </div>
      ) : (
        <motion.ul className="mt-7 flex flex-col gap-4" initial="hidden" animate="show" variants={{ show: { transition: stagger(0.05) } }}>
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
