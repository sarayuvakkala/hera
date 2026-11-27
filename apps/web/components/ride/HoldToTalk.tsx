"use client";

import { motion } from "motion/react";
import { Mic } from "lucide-react";
import { useEngine } from "@/lib/ride/engine";
import { cn } from "@/lib/cn";
import { springPop } from "@/lib/motion";

/**
 * Fallback for when hands-free listening isn't working (noise, no VAD, blocked mic).
 * Press and hold to record one turn; release to send it as `source: "hold"`.
 * Space/Enter work too, for keyboard users.
 */
export function HoldToTalk({ disabled, label = "Hold to talk" }: { disabled?: boolean; label?: string }) {
  const { hold } = useEngine();

  const down = () => {
    if (!disabled && !hold.active) void hold.start();
  };
  const up = () => {
    if (hold.active) void hold.stop();
  };

  return (
    <motion.button
      type="button"
      disabled={disabled}
      onPointerDown={(e) => {
        e.currentTarget.setPointerCapture(e.pointerId);
        down();
      }}
      onPointerUp={up}
      onPointerCancel={up}
      onKeyDown={(e) => {
        if ((e.key === " " || e.key === "Enter") && !e.repeat) {
          e.preventDefault();
          down();
        }
      }}
      onKeyUp={(e) => (e.key === " " || e.key === "Enter") && up()}
      onContextMenu={(e) => e.preventDefault()}
      animate={{ scale: hold.active ? 1.06 : 1 }}
      transition={springPop}
      aria-pressed={hold.active}
      className={cn(
        "relative flex flex-1 touch-none items-center justify-center gap-2 overflow-hidden rounded-control py-3.5 font-bold select-none disabled:opacity-45",
        hold.active ? "bg-rose text-rose-ink" : "bg-ink-3 ring-1 ring-line",
      )}
    >
      {hold.active && <span aria-hidden className="absolute inset-0 animate-ripple rounded-control bg-rose/40" />}
      <Mic aria-hidden className="relative size-5" strokeWidth={2.2} />
      <span className="relative">{hold.active ? "Listening… release to send" : label}</span>
    </motion.button>
  );
}
