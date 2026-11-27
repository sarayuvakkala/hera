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
 * One turn of the conversation. Her lines sit right in a warm yellow tint, the driver's sit
 * left in cool ink. The original is big; the translation underneath is what the other person
 * heard, labelled as AI voice.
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
      <span className={cn("px-1 text-[0.8rem] font-bold tracking-wide uppercase", mine ? "text-rose" : "text-blush")}>{who}</span>
      <div
        className={cn(
          "max-w-[88%] px-4 py-3",
          mine
            ? "rounded-[20px] rounded-br-[6px] bg-rose/14 ring-1 ring-rose/35"
            : "rounded-[20px] rounded-bl-[6px] bg-ink-3 ring-1 ring-line",
        )}
      >
        <p lang={langAttr(item.lang)} className="text-[1.2rem] leading-snug font-semibold">
          {item.text}
        </p>
        {item.translation && (
          <div className="mt-2 border-t border-paper/10 pt-2">
            <p lang={translationLang(item)} className="text-[1rem] leading-snug text-paper-2">
              {item.translation}
            </p>
            <p className="mt-1.5 flex items-center gap-1.5 text-[0.78rem] font-bold text-mute">
              <AudioLines aria-hidden className="size-3.5" strokeWidth={2} />
              {item.audioLabel ?? "Translated · AI voice"}
              {item.voice && <span className="font-normal">({item.voice === "cloned" ? "their voice" : "Hera voice"})</span>}
            </p>
          </div>
        )}
      </div>
    </motion.li>
  );
}
