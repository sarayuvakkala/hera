"use client";

import { motion } from "motion/react";
import { AudioLines } from "lucide-react";
import type { TranscriptItem } from "@/lib/ride/store";
import { cn } from "@/lib/cn";
import { springSoft } from "@/lib/motion";

function langAttr(code: string): string {
  return code.split("-")[0] ?? "en";
}

/** The other language in the conversation: her Hindi goes to Kannada, his Kannada to Hindi. */
function translationLang(item: TranscriptItem): string {
  return item.speaker === "driver" ? "hi" : "kn";
}

/**
 * One turn of the conversation, captioned in HER language only. Her lines sit right in a warm yellow tint, the
 * driver's sit left in cool ink. Her line shows what she said; the driver's shows what he said translated into her
 * language (she does not read Kannada). The Kannada is not shown on screen: it is spoken out loud for the driver.
 * Every translated line carries the "Translated · AI voice" label.
 */
export function TranscriptBubble({ item }: { item: TranscriptItem }) {
  const mine = item.speaker === "you";
  const who = item.speaker === "you" ? "You" : item.speaker === "driver" ? "Driver" : "Someone";

  return (
    <motion.li
      layout="position"
      initial={{ opacity: 0, y: 24, scale: 0.92, x: mine ? 24 : -24 }}
      animate={{ opacity: 1, y: 0, scale: 1, x: 0 }}
      transition={springSoft}
      className={cn("flex flex-col gap-1.5", mine ? "items-end" : "items-start")}
    >
      <span className={cn("px-1 text-[0.72rem] font-bold tracking-wide uppercase", mine ? "text-coral" : "text-teal")}>{who}</span>
      <div
        className={cn(
          "max-w-[88%] px-3.5 py-2.5 backdrop-blur",
          mine
            ? "rounded-[20px] rounded-br-[6px] bg-coral/20 ring-1 ring-coral/45"
            : "rounded-[20px] rounded-bl-[6px] bg-peach/10 ring-1 ring-peach/20",
        )}
      >
        <p lang={mine ? langAttr(item.lang) : translationLang(item)} className="text-[1.1rem] leading-snug font-semibold text-cream">
          {mine ? item.text : (item.translation ?? item.text)}
        </p>
        {item.translation && (
          <p className="mt-1.5 flex items-center gap-1.5 border-t border-peach/15 pt-1.5 text-[0.72rem] font-bold text-peach/55">
            <AudioLines aria-hidden className="size-3.5" strokeWidth={2} />
            {mine ? "Said to the driver in Kannada · AI voice" : (item.audioLabel ?? "Translated · AI voice")}
            {item.voice && <span className="font-normal">({item.voice === "cloned" ? "your voice" : "Hera voice"})</span>}
          </p>
        )}
      </div>
    </motion.li>
  );
}
