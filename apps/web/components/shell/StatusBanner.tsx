"use client";

import { AnimatePresence, motion } from "motion/react";
import { CloudOff, KeyRound } from "lucide-react";
import { useHealth } from "@/lib/health";
import { exitFast, springSoft } from "@/lib/motion";

/** "Voice AI key not set — demo mode" when Sarvam has no key, or when the API is unreachable. */
export function StatusBanner() {
  const health = useHealth();

  let message: { icon: typeof KeyRound; text: string; hint: string } | null = null;
  if (health.state === "offline") {
    message = { icon: CloudOff, text: "Server not reachable — demo mode", hint: "Demo ride still works." };
  } else if (health.state === "online" && health.health.providers.sarvam === "key_not_set") {
    message = { icon: KeyRound, text: "Voice AI key not set — demo mode", hint: "Try the Demo ride." };
  }

  return (
    <AnimatePresence initial={false}>
      {message && (
        <motion.div
          key={message.text}
          role="status"
          initial={{ height: 0, opacity: 0 }}
          animate={{ height: "auto", opacity: 1, transition: springSoft }}
          exit={{ height: 0, opacity: 0, transition: exitFast }}
          className="overflow-hidden"
        >
          <div className="relative flex items-center gap-2.5 bg-mustard px-5 py-2 text-wine">
            <message.icon aria-hidden className="size-[18px] shrink-0" strokeWidth={2} />
            <p className="truncate text-[0.88rem] leading-tight font-bold" title={message.hint}>
              {message.text}
            </p>
          </div>
        </motion.div>
      )}
    </AnimatePresence>
  );
}
